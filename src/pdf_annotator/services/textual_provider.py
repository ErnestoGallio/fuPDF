"""Text-only provider submissions through the application review scheduler."""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import replace
from decimal import Decimal, DecimalException
import json
from typing import TYPE_CHECKING

from ..domain.textual_review_limits import MAX_SESSION_PROPOSALS
from .review_contract.metrics import estimated_cost, get_usage
from .review_contract.prompt_profiles import PROMPT_PROFILES
from .review_contract.responses import RunFailure
from .review_contract.textual import (
    ProposalEnvelopeError, TextualPrompt, input_tokens, parse_proposals, planned_cost,
)
from .review_jobs import Cycle, MAX_REQUEST_BYTES, ReviewJob, ReviewProgress, ReviewScheduler
from .review_transport import MAX_RATE_WAIT, OpenAIReviewTransport, TransportResult
from .review_worker import ReviewWorkerError

if TYPE_CHECKING:
    from .textual_review import TextualBatch, TextualBatches, TextualReply


MAX_SESSION_REPLY_BYTES = 16 * 1024 * 1024


class TextualProviderReview:
    def __init__(self, scheduler: ReviewScheduler, job: ReviewJob, pages: int, sizes: list[int]) -> None:
        self.scheduler = scheduler
        self.job = job
        self.sizes = sizes
        self.cycle = Cycle()
        self.batches = [{"batch": number, "status": "not_reviewed", "received": 0, "attempts": []}
                        for number in range(1, len(sizes) + 1)]
        self.replies: list[TextualReply] = []
        self.proposals = 0
        self.reply_bytes = 0
        instructions = PROMPT_PROFILES[job.settings.profile].path.read_text(encoding="utf-8")
        if isinstance(job._transport, OpenAIReviewTransport):
            job._transport.check_local_metadata(instructions)
        self.prompt = TextualPrompt(instructions, job._context)
        self.overhead = self.prompt.overhead_bytes()
        settings = job.settings
        self.planned_usd = sum((planned_cost(input_tokens(size, self.overhead), settings.max_output_tokens,
                                             settings.pricing, settings.model) for size in sizes), Decimal(0))
        job.progress = ReviewProgress(pages, len(sizes), planned_cost_usd=self.planned_usd)
        scheduler._rates.configure(job._project, settings.family, settings.project_limits, settings.model_limits)

    async def review(self, reader: TextualBatches) -> None:
        # Fetch one payload at a time from the owner. Only the HTTPS tasks
        # overlap, and results are admitted to the plan in batch order.
        pending = deque()
        try:
            for number, expected_size in enumerate(self.sizes, 1):
                if self.cycle.suspended or self.scheduler._stop_reason(self.job, self.cycle):
                    break
                batch = await reader.read(number)
                if len(batch.payload) != expected_size:
                    raise ReviewWorkerError("review_response_identity")
                row = self.batches[number - 1]
                row["sha256"] = batch.sha256
                pending.append(asyncio.create_task(self._review_batch(batch, row)))
                if len(pending) >= 2:
                    await self._collect(pending.popleft())
        finally:
            while pending:
                await self._collect(pending.popleft())
            self.job.progress = replace(self.job.progress, batches_failed=self.failed)

    async def _collect(self, pending: asyncio.Task) -> None:
        reply, row = await pending
        if reply is not None:
            count = len(reply.proposals)
            size = len(json.dumps(reply.proposals, ensure_ascii=True, separators=(",", ":")))
            if (self.proposals + count > MAX_SESSION_PROPOSALS
                    or self.reply_bytes + size > MAX_SESSION_REPLY_BYTES):
                row.update(status="failed", error="session_proposal_limit")
            else:
                row["status"] = "completed"
                self.proposals += count
                self.reply_bytes += size
                self.replies.append(reply)
        progress = self.job.progress
        self.job.progress = replace(progress, batches_completed=progress.batches_completed + int(
            row["status"] == "completed"), batches_failed=progress.batches_failed + int(
            row["status"] != "completed"), corrections=progress.corrections + row["received"])

    @property
    def failed(self) -> int:
        return sum(row["status"] != "completed" for row in self.batches)

    @property
    def error(self) -> str | None:
        errors = {row.get("error") for row in self.batches}
        for code in ("session_proposal_limit", "batch_proposal_limit", "proposal_size_limit"):
            if code in errors:
                return code
        return self.cycle.suspended or next((row["error"] for row in self.batches if row.get("error")), None)

    async def _review_batch(self, batch: TextualBatch, row: dict) -> tuple[TextualReply | None, dict]:
        scheduler, job, cycle = self.scheduler, self.job, self.cycle
        settings, batch_id = job.settings, str(batch.number)
        project, family = job._project, settings.family
        estimate = input_tokens(len(batch.payload), self.overhead, conservative=True) + settings.max_output_tokens
        if estimate > settings.context_window:
            row.update(status="failed", error="model_context_exceeded")
            return None, row
        body = self.prompt.request(batch.payload, settings.model, settings.reasoning, settings.max_output_tokens)
        if len(body) > MAX_REQUEST_BYTES:
            row.update(status="failed", error="request_size_limit")
            return None, row
        if isinstance(job._transport, OpenAIReviewTransport) and job._transport.contains_credential(
                batch.payload.decode("utf-8")):
            row.update(status="failed", error="payload_contains_active_credential")
            return None, row

        began = retry_at = scheduler._clock()
        count = 0
        retried_uncertain = False
        try:
            while True:
                reason = scheduler._stop_reason(job, cycle)
                now = scheduler._clock()
                delay, blocked = scheduler._rates.availability(
                    project, family, estimate, now, check_global_slots=False)
                if reason or blocked:
                    row.update(status="cancelled" if reason == "cancelled" else "not_reviewed",
                               error=reason or blocked)
                    return None, row
                delay = max(delay, retry_at - now)
                cycle.set_rate_wait(job, batch_id, delay > 0 and (
                    retry_at > now or scheduler._rates.budget_delay(project, family, estimate, now) > 0))
                if delay > 0:
                    if now + delay - began > MAX_RATE_WAIT:
                        row.update(status="failed", error="rate_wait_exceeded")
                        return None, row
                    await scheduler._sleep(min(delay, .25))
                    continue
                async with scheduler._staging:
                    now = scheduler._clock()
                    if (scheduler._stop_reason(job, cycle) or scheduler._rates.availability(
                            project, family, estimate, now) != (0.0, None)):
                        reservation = None
                    else:
                        reservation = scheduler._rates.reserve(project, family, estimate, now)
                if reservation is None:
                    await scheduler._sleep(.05)
                    continue

                count += 1
                result = await asyncio.to_thread(scheduler._post, job, cycle, body)
                usage = get_usage(result.body)
                now = scheduler._clock()
                backoff = (2 ** (count - 1)) * (1 + scheduler._jitter())
                retry_at = scheduler._rates.finish(reservation, result, usage, 1, now, backoff,
                                                   track_page_estimate=False)
                error = result.error
                proposals = None
                if error is None:
                    try:
                        proposals = parse_proposals(result.body)
                    except RunFailure as exc:
                        error = str(exc)
                        if isinstance(exc, ProposalEnvelopeError):
                            row["received"] = exc.received
                self._record_attempt(row, result, error, usage, now - reservation.started)
                if proposals is not None:
                    row["received"] = len(proposals)
                    return batch.reply(self._bind(batch.number, proposals)), row
                if result.systemic:
                    cycle.suspended = error
                    if error == "request_rejected":
                        cycle.error = error
                transient_connection = (not result.sent and error in ("connection_timeout", "connection_failed"))
                uncertain = result.uncertain and not retried_uncertain
                if (count < 3 and (result.retryable or transient_connection or uncertain)
                        and not scheduler._stop_reason(job, cycle)):
                    retried_uncertain |= uncertain
                    retry_at = max(retry_at, now + backoff)
                    continue
                status = "cancelled" if error == "cancelled" else "uncertain" if result.uncertain else "failed"
                row.update(status=status, error=error)
                return None, row
        finally:
            cycle.set_rate_wait(job, batch_id, False)

    def _bind(self, batch: int, proposals: list[object]) -> list[dict]:
        transport = self.job._transport
        bound = []
        for index, proposal in enumerate(proposals, 1):
            if isinstance(transport, OpenAIReviewTransport) and isinstance(proposal, dict) and (
                    transport.contains_credential(*proposal.values())):
                proposal = None
            bound.append({"proposal_id": f"{batch}.{index}", "proposal": proposal})
        return bound

    def _record_attempt(self, row: dict, result: TransportResult, error: str | None,
                        usage: dict, elapsed: float) -> None:
        job = self.job
        try:
            cost = estimated_cost(usage, job.settings.pricing, job.settings.model) if result.sent else None
        except DecimalException:
            cost = None
        row["attempts"].append({"sent": result.sent, "error": error, "http_status": result.status,
                                "request_id": result.headers.get("x-request-id"), "usage": usage,
                                "usage_cost_usd": str(cost) if cost is not None else None,
                                "elapsed_seconds": round(elapsed, 3)})
        if result.sent:
            progress = job.progress
            job.progress = replace(progress, cost_usd=(
                progress.cost_usd if cost is None else (progress.cost_usd or Decimal(0)) + cost),
                unknown_cost_attempts=progress.unknown_cost_attempts + int(cost is None))
