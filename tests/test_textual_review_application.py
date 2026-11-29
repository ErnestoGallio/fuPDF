"""GUI-process tests for the simulated M26.6a path (PyMuPDF stays in owners)."""

import asyncio
from functools import partial
import json
import subprocess
import sys
from threading import Event

import pytest

from pdf_annotator.domain.annotation_commands import CommandContext, DeleteAnnotation, Redo, Undo
from pdf_annotator.domain.identifiers import AnnotationId
from pdf_annotator.worker import document_service
from .conftest import wait_until
from .m192_helpers import fault_worker
from .test_review_application import _make_pdf, _native_state, scheduler
from .test_save_m15 import _opened, manager, save, submit


def proposal(label, item, action, **fields):
    return {"proposal_id": label, "proposal": {"id": item, "action": action,
                                               "reason": f"Motivazione {label}.", **fields}}


async def application_responses(reader):
    for i in range(1, reader.count + 1):
        batch = await reader.read(i)
        data = json.loads(batch.payload)
        output = []
        for item in data["blocks"]:
            ident, text = item["id"], item["text"]
            if "Frase da modificare" in text:
                output += [proposal("replace", ident, "replace", original="Frase da modificare", replacement="Nuova frase"),
                           {"proposal_id": "duplicate", "proposal": proposal("replace", ident, "replace",
                               original="Frase da modificare", replacement="Nuova frase")["proposal"]}]
            if "Elimina questa parola" in text:
                output.append(proposal("delete", ident, "delete", original="parola"))
            if "return 0;" in text:
                output.append(proposal("insert", ident, "insert", before="return ", after="0;", replacement="1+"))
            if "Annota qui." in text:
                output += [proposal("comment", ident, "comment", original="Annota"),
                           proposal("fallback", ident, "comment")]
            if "Ambigua Ambigua" in text:
                output += [proposal("ambiguous", ident, "delete", original="Ambigua"),
                           proposal("conflict1", ident, "replace", original="Conserva", replacement="Mantieni"),
                           proposal("conflict2", ident, "delete", original="Conserva Ambigua")]
        if output:
            yield batch.reply(output)


def settled(job):
    wait_until(job.future.done, timeout=60)
    return job.future.result()


def test_textual_simulation_native_undo_redo_delete_and_save(tmp_path, manager, scheduler):
    source = _make_pdf(tmp_path / "source.pdf")
    before = source.read_bytes()
    baseline = _native_state(source)
    session = _opened(manager, source)
    job = manager.review_application.start_textual(scheduler, session.document_id, application_responses,
                                                   characters=64)
    report = settled(job)
    assert report["status"] == "completed", report
    states = {row["proposal_id"]: row for row in report["outcomes"]}
    assert {k: v["status"] for k,v in states.items()} == dict(replace="applied",duplicate="duplicate",
        delete="applied",insert="applied",comment="applied",fallback="unsupported",ambiguous="ambiguous",
        conflict1="conflict",conflict2="conflict")
    assert report["prepared"]["batches"] > 1 and session.document_revision == 4 and session.dirty
    assert {row["annotation_id"] for row in states.values() if row["status"] == "applied"} <= set(
        session.annotation_inventory
    )
    root = states["replace"]["annotation_id"]
    changed = DeleteAnnotation(CommandContext.create(session.document_id, session.document_generation), AnnotationId(root), 0)
    submit(manager, changed)
    assert root not in session.annotations
    submit(manager, Undo(CommandContext.create(session.document_id, session.document_generation)))
    assert root in session.annotations
    submit(manager, Redo(CommandContext.create(session.document_id, session.document_generation)))
    assert root not in session.annotations
    submit(manager, Undo(CommandContext.create(session.document_id, session.document_generation)))
    dest = tmp_path / "annotated.pdf"
    save(manager, session, dest)
    state = _native_state(dest)
    assert baseline["content"] == state["content"] and source.read_bytes() == before
    assert {root, states["delete"]["annotation_id"], states["insert"]["annotation_id"]} <= set(state["ai_reply_targets"][0])
    assert state["annotations"][0][root]["IT"] == "/Replace"
    assert sys.modules.get("pymupdf") is None and job.snapshot is None


def test_textual_atomic_failure_cleans_group_and_allows_next_target(tmp_path, manager, scheduler, monkeypatch):
    monkeypatch.setattr(document_service, "document_worker_main", partial(fault_worker, stage="reason"))
    source = _make_pdf(tmp_path / "fault.pdf")
    session = _opened(manager, source)
    report = settled(manager.review_application.start_textual(scheduler, session.document_id, application_responses,
                                                              characters=64))
    statuses = {r["proposal_id"]: r for r in report["outcomes"]}
    assert statuses["replace"]["status"] == "command_error", report
    assert statuses["delete"]["status"] == "applied"
    assert session.document_revision == 3
    dest = tmp_path / "fault-annotated.pdf"
    save(manager, session, dest)
    state = _native_state(dest)
    failed = statuses["replace"]["annotation_id"]
    assert not any(name.startswith(failed) for a in state["annotations"] for name in a)


def test_textual_conflict_with_correction_from_previous_snapshot(tmp_path, manager, scheduler):
    session = _opened(manager, _make_pdf(tmp_path / "previous.pdf"))

    async def correction(reader, action, fields):
        batch = await reader.read(1)
        block = next(b for b in json.loads(batch.payload)["blocks"] if "Frase da modificare" in b["text"])
        yield batch.reply([proposal("target", block["id"], action, original="Frase da modificare", **fields)])

    initial = settled(manager.review_application.start_textual(
        scheduler, session.document_id, lambda reader: correction(reader, "replace", {"replacement": "Nuova frase"})))
    [applied] = initial["outcomes"]
    assert applied["status"] == "applied"
    closed = manager.review_application.close(session.document_id)
    wait_until(closed.done)
    closed.result()
    replay = settled(manager.review_application.start_textual(
        scheduler, session.document_id, lambda reader: correction(reader, "delete", {})))
    [blocked] = replay["outcomes"]
    assert (blocked["status"], blocked["diagnostic"]) == ("conflict", "review_conflict")
    assert set(session.annotations) == {applied["annotation_id"]} and session.document_revision == 1


@pytest.mark.parametrize("termination", ["cancel", "close"])
def test_textual_cancellation_and_other_document_isolation(tmp_path, manager, scheduler, termination):
    a = _opened(manager, _make_pdf(tmp_path / "a.pdf"))
    entered = Event()

    async def simulator(reader):
        async for reply in application_responses(reader):
            yield reply
            entered.set()
            while True:
                await asyncio.sleep(.01)

    job = manager.review_application.start_textual(scheduler, a.document_id, simulator, characters=64)
    wait_until(entered.is_set)
    b = _opened(manager, _make_pdf(tmp_path / "b.pdf"))
    if termination == "close":
        assert manager.request_close(a.document_id)
        wait_until(lambda: a.document_id not in manager.sessions)
    else:
        job.cancel()
    result = settled(job)
    assert result["status"] == "interrupted" and job.snapshot is None
    assert not a.dirty and not b.dirty and a.document_revision == b.document_revision == 0


def _invalidating_worker(conn, document_id, source):
    from pdf_annotator.worker.textual_review import TextualReviewWorker

    original = TextualReviewWorker.confirm

    def invalidate(self, data, service, identity):
        service.document[0].insert_text((40, 250), "Pagina cambiata nella fixture")
        return original(self, data, service, identity)

    TextualReviewWorker.confirm = invalidate
    document_service.run_document_worker(conn, document_id, source)


def test_textual_rejects_changed_page_before_issuing_command(tmp_path, manager, scheduler, monkeypatch):
    monkeypatch.setattr(document_service, "document_worker_main", _invalidating_worker)
    source = _make_pdf(tmp_path / "invalidate.pdf")
    on_disk = source.read_bytes()
    session = _opened(manager, source)
    job = manager.review_application.start_textual(scheduler, session.document_id, application_responses, characters=64)
    report = settled(job)
    assert report["error"] == "REVIEW_SOURCE_CHANGED" and report["application"]["applied"] == 0
    assert session.document_revision == 0 and source.read_bytes() == on_disk and job.snapshot is None


def test_textual_note_repeated_in_distinct_batches_applies_once(tmp_path, manager, scheduler):
    subprocess.run([sys.executable, '-B', '-m', 'tests.m25_note_fixtures', str(tmp_path)],
                   check=True, capture_output=True, timeout=30)
    session = _opened(manager, tmp_path / 'two_notes.pdf')

    async def simulated(reader):
        for i in range(1, reader.count+1):
            batch = await reader.read(i)
            content = json.loads(batch.payload)
            for note in content.get('notes', []):
                if 'Prima nota esplicativa' in note['text']:
                    yield batch.reply([proposal('same-note', note['id'], 'replace', original='esplicativa',
                                                replacement='illustrativa')])

    report = settled(manager.review_application.start_textual(scheduler, session.document_id, simulated, characters=85))
    assert report["status"] == "completed", report
    outcomes = report["outcomes"]
    assert len({r['batch'] for r in outcomes}) >= 2, report
    assert [r['status'] for r in outcomes] == ['applied'] + ['duplicate']*(len(outcomes)-1)
    assert session.document_revision == 1


def test_textual_same_range_and_caret_conflicts_allow_comment(tmp_path, manager, scheduler):
    session = _opened(manager, _make_pdf(tmp_path / "conflicts.pdf"))

    async def simulator(reader):
        for number in range(1, reader.count + 1):
            batch = await reader.read(number)
            proposals = []
            for item in json.loads(batch.payload)["blocks"]:
                ident, text = item["id"], item["text"]
                if "Frase da modificare" in text:
                    proposals.extend([
                        proposal("replace-a", ident, "replace", original="Frase da modificare", replacement="Prima"),
                        proposal("replace-b", ident, "replace", original="Frase da modificare", replacement="Seconda"),
                        proposal("comment", ident, "comment", original="Frase da modificare"),
                    ])
                if "return 0;" in text:
                    proposals.extend([
                        proposal("insert-a", ident, "insert", before="return ", after="0;", replacement="1+"),
                        proposal("insert-b", ident, "insert", before="return ", after="0;", replacement="2+"),
                    ])
            if proposals:
                yield batch.reply(proposals)

    report = settled(manager.review_application.start_textual(scheduler, session.document_id, simulator, characters=64))
    assert report["status"] == "completed", report
    assert {row["proposal_id"]: row["status"] for row in report["outcomes"]} == {
        "replace-a": "conflict", "replace-b": "conflict", "insert-a": "conflict", "insert-b": "conflict",
        "comment": "applied",
    }
    assert session.document_revision == 1
