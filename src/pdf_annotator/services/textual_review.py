"""Textual review on the existing scheduler and mutation handoff."""

import asyncio
from collections import Counter
from contextlib import aclosing
from dataclasses import dataclass
from hashlib import sha256
from time import monotonic, perf_counter
from typing import AsyncIterator, Callable

from ..domain.errors import MutationErrorCode
from ..domain.identifiers import new_command_id
from ..domain.serialization import command_from_payload
from .review_store import write_json
from .review_worker import ReviewWorkerError
from .textual_provider import TextualProviderReview
from .textual_proposal_archive import FILENAME, TextualProposalArchive


@dataclass(frozen=True, slots=True)
class TextualBatch:
    number: int
    payload: bytes
    sha256: str

    def reply(self, proposals) -> "TextualReply":
        return TextualReply(self.number, self.sha256, tuple(proposals))


@dataclass(frozen=True, slots=True)
class TextualReply:
    batch: int
    sha256: str
    proposals: tuple[dict, ...]


class TextualBatches:
    def __init__(self, count: int, request):
        self.count = count
        self._request = request
        self._reads: set[asyncio.Task] = set()

    async def read(self, batch: int) -> TextualBatch:
        read = asyncio.create_task(self._request("batch", batch=batch))
        self._reads.add(read)
        try:
            # Once admitted, let the transport claim the worker's reply even
            # when the simulator waiting for it is cancelled.
            reply = await asyncio.shield(read)
        finally:
            if read.done():
                self._reads.discard(read)
        payload = reply["json"].encode("utf-8")
        if reply["batch"] != batch or sha256(payload).hexdigest() != reply["sha256"]:
            raise ReviewWorkerError("review_response_identity")
        return TextualBatch(batch, payload, reply["sha256"])

    async def replies(self, simulator, stopping):
        source = aiter(simulator(self))
        try:
            while not stopping():
                pending = asyncio.ensure_future(anext(source))
                while not pending.done():
                    if stopping():
                        pending.cancel()
                        await asyncio.gather(pending, return_exceptions=True)
                        raise ReviewWorkerError("cancelled")
                    await asyncio.wait((pending,), timeout=.02)
                try:
                    reply = pending.result()
                except StopAsyncIteration:
                    return
                yield reply
            raise ReviewWorkerError("cancelled")
        finally:
            if close := getattr(source, "aclose", None):
                await close()
            await asyncio.gather(*self._reads, return_exceptions=True)
            self._reads.clear()


# Retain the existing simulator entry point and its reply DTO.
SimulatedReply = TextualReply
Simulator = Callable[[TextualBatches], AsyncIterator[TextualReply]]


async def _send_command(job, request, submit, row):
    stop = job._cancel.is_set
    deadline = monotonic() + 600
    while not stop() and monotonic() < deadline:
        command_id = new_command_id()
        response = await request("confirm", slot=row["slot"], command_id=command_id)
        command = command_from_payload(response["command"])
        context = command.context
        if (command.annotation_id.value != row["annotation_id"] or context.command_id != command_id
                or context.document_id != job.snapshot.document_id
                or context.document_generation != job.snapshot.document_generation
                or context.review_snapshot_id != job.snapshot.snapshot_id):
            raise ReviewWorkerError("review_response_identity")
        started = perf_counter()
        delivery = await submit(job._worker.client, command, stop)
        if delivery.status == "deferred":
            await asyncio.sleep(.02)
            continue
        row["conversion_ms"] = response["conversion_ms"]
        row["application_ms"] = (perf_counter() - started) * 1000
        if delivery.status in ("cancelled", "session_invalid"):
            raise ReviewWorkerError(delivery.status)
        result = delivery.result
        if (result is None or result.command_id != command_id or result.document_id != context.document_id
                or result.document_generation != context.document_generation):
            raise ReviewWorkerError("application_uncertain")
        if not result.success:
            code = result.error.code if result.error else MutationErrorCode.PROTOCOL_ERROR
            if code == MutationErrorCode.REVIEW_DOCUMENT_CHANGED:
                raise ReviewWorkerError("REVIEW_SOURCE_CHANGED")
            if code in (MutationErrorCode.PROTOCOL_ERROR, MutationErrorCode.WORKER_FAILURE,
                        MutationErrorCode.CANCELLED, MutationErrorCode.DUPLICATE_COMMAND):
                raise ReviewWorkerError("application_uncertain")
            row.update(status="conflict" if code == MutationErrorCode.REVIEW_CONFLICT else "command_error",
                       diagnostic=code.value)
            return
        if result.annotation is None or result.annotation_id != command.annotation_id or (
                result.annotation.backing is None or result.annotation.backing.pdf_nm != row["annotation_id"]):
            raise ReviewWorkerError("application_uncertain")
        row.update(status="applied", diagnostic="native_acknowledged", revision=result.document_revision)
        return
    raise ReviewWorkerError("cancelled" if stop() else "worker_admission_timeout")


async def run_textual(scheduler, job, simulator: Simulator | None, submit, first, last, characters, max_bytes):
    started = perf_counter()
    status = "completed"
    error = None
    prepared, plan, rows = {}, {}, []
    provider = None
    archive = TextualProposalArchive(job._transport) if job.settings.archive_textual_proposals else None
    slots = 0
    binding = {}
    timing = {}
    worker, stop = job._worker, job._cancel.is_set
    job.phase = "textual_preparation"

    async def request(action, **fields):
        return await worker.textual(dict(action=action, job_id=job.job_id, snapshot_id=job.snapshot.snapshot_id,
                                         **fields), stop)

    try:
        job.snapshot = await worker.capture(stop)
        capture_ms = (perf_counter()-started)*1000
        binding = {"document_id": job.snapshot.document_id, "document_generation": job.snapshot.document_generation,
                   "snapshot_id": job.snapshot.snapshot_id}
        options = {k: v for k, v in (("characters", characters), ("max_bytes", max_bytes)) if v is not None}
        if job._transport is not None:
            last = job.snapshot.page_count - 1 if last is None else last
            options.update(first=first, last=last)
        prepared = await request("prepare", **options)
        prepared["timing_ms"]["snapshot"] = capture_ms
        reader = TextualBatches(prepared["batches"], request)
        if job._transport is not None:
            sizes = prepared["payload_bytes"]
            if len(sizes) != reader.count:
                raise ReviewWorkerError("review_response_identity")
            job.phase = "textual_batches"
            provider = TextualProviderReview(scheduler, job, last - first + 1, sizes)
            sent_started = perf_counter()
            await provider.review(reader)
            timing["provider"] = (perf_counter() - sent_started) * 1000
            if provider.failed:
                status = "partial" if provider.failed < reader.count else "failed"
                error = provider.error
            replies = reader.replies(lambda _: _collected_replies(provider.replies), stop)
        else:
            replies = reader.replies(simulator, stop)
        job.phase = "textual_localization"
        localization_started = perf_counter()
        async with aclosing(replies) as stream:
            async for reply in stream:
                if not isinstance(reply, TextualReply):
                    raise ValueError("Expected a bound textual batch reply")
                if reply.proposals:
                    saved = archive.remember(reply, slots) if archive is not None else None
                    try:
                        await request("add", batch=reply.batch, sha256=reply.sha256, proposals=list(reply.proposals))
                    except ReviewWorkerError:
                        if saved is not None:
                            archive.mark_uncollected(saved)
                        raise
                    slots += len(reply.proposals)
        plan = await request("plan")
        rows = plan["outcomes"]
        timing["localization_and_plan"] = (perf_counter() - localization_started) * 1000
        job.phase = "application"
        application_started = perf_counter()
        for row in rows:
            if stop():
                raise ReviewWorkerError("cancelled")
            if row["status"] == "applicable":
                try:
                    await _send_command(job, request, submit, row)
                except ReviewWorkerError as exc:
                    if str(exc) == "application_uncertain":
                        row.update(status="uncertain", diagnostic=str(exc))
                    raise
        timing["application"] = (perf_counter() - application_started) * 1000
    except (ReviewWorkerError, OSError, ValueError, KeyError, TypeError) as exc:
        error = str(exc) if isinstance(exc, ReviewWorkerError) else "textual_review_failed"
        status = "interrupted" if error in ("cancelled", "session_invalid", "worker_unavailable") else "failed"
    finally:
        cleanup_error = await scheduler._try_release(job)
        job.phase = "finished"
    for row in rows:
        if row["status"] == "applicable":
            row.update(status="not_attempted", diagnostic=error or "aborted")
    counts = Counter(row["status"] for row in rows)
    result = {"job_id": job.job_id, "status": status, "error": error, "cleanup_error": cleanup_error,
              "prepared": prepared, "application": {"applied": counts.get("applied", 0), "counts": dict(counts)},
              "outcomes": rows, "geometry": {k: plan[k] for k in ("raw_pages", "hydrated_rows") if k in plan},
              "elapsed_ms": (perf_counter()-started)*1000}
    if job._transport is not None:
        progress = job.progress
        result.update(profile=job.settings.profile, model=job.settings.model, binding=binding,
                      selected_pages=[first + 1, last + 1] if last is not None else None, timing_ms=timing,
                      batches=provider.batches if provider else [], proposals_received=progress.corrections if progress else 0,
                      batches_completed=progress.batches_completed if progress else 0,
                      batches_without_result=provider.failed if provider else 0,
                      estimated_cost_usd=str(provider.planned_usd) if provider else None,
                      usage_cost_usd=str(progress.cost_usd) if progress and progress.cost_usd is not None else None,
                      unknown_cost_attempts=progress.unknown_cost_attempts if progress else 0)
        result["application"]["rejected"] = sum(counts[k] for k in counts if k not in (
            "applied", "duplicate", "conflict", "unsupported", "uncertain", "not_attempted"))
        if status == "completed" and counts.get("command_error"):
            result["status"] = "partial"
    try:
        job.store.directory.mkdir(parents=True, exist_ok=True)
        if archive is not None:
            try:
                archive.write(job, prepared, rows, provider.replies if provider is not None else (), binding)
                result["proposal_archive"] = FILENAME
            except (OSError, ValueError):
                result["proposal_archive_error"] = "persistence_failed"
        write_json(job.store.directory / "textual_report.json", result)
    except OSError:
        result["archive_error"] = "persistence_failed"
    return result


async def _collected_replies(replies):
    for reply in replies:
        yield reply
