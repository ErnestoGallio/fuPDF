"""Exercise the production route with a fake Responses transport and real PDF workers."""

from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
import subprocess
import sys
from threading import Event, get_ident

import pytest

from pdf_annotator.domain.kinds import AnnotationKind
from pdf_annotator.domain.textual_review_limits import MAX_BATCH_PROPOSALS, MAX_SESSION_PROPOSALS
from pdf_annotator.services.review_contract.metrics import SOL_MODEL
from pdf_annotator.services.review_contract.prompt_profiles import PROMPT_PROFILES, TEXTUAL_PROMPT_PROFILE
from pdf_annotator.services.review_jobs import ReviewSettings
from pdf_annotator.services.review_limits import RateLimits
from pdf_annotator.services.review_transport import TransportResult, classify_response
from .conftest import wait_until
from .test_review_application import _make_pdf, _native_state, scheduler
from .test_review_dialog import click, opened, report_for, show_dialog, window
from .test_save_m15 import _opened, manager, save
from .test_textual_review_application import settled


class TextTransport:
    def __init__(self, response):
        self.response = response
        self.calls = []
        self.qt_thread = get_ident()

    def post(self, body):
        assert get_ident() != self.qt_thread
        request = json.loads(body)
        material = request["input"][-1]["content"][0]["text"]
        self.calls.append((request, material))
        return self.response(json.loads(material), len(self.calls))


def response(proposals=(), *, raw=None, incomplete=False):
    return TransportResult(200, {
        "status": "incomplete" if incomplete else "completed",
        "incomplete_details": {"reason": "max_output_tokens"} if incomplete else None,
        "output": [{"type": "message", "status": "completed", "content": [{
            "type": "output_text", "text": json.dumps({"proposals": list(proposals)}) if raw is None else raw,
        }]}],
        "usage": {"input_tokens": 100, "output_tokens": 10,
                  "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0}},
    })


def proposal(item, action, **fields):
    return {"id": item["id"], "action": action, "reason": "Motivazione È.", **fields}


def start(manager, scheduler, session, transport, **options):
    return manager.review_application.start_textual(scheduler, session.document_id, transport=transport,
                                                    project="test", **options)


def test_textual_dialog_native_save_reopen_and_usage(tmp_path, window):
    source = _make_pdf(tmp_path / "source.pdf")
    before = source.read_bytes()
    baseline = _native_state(source)
    session = opened(window, source)

    def proposals(payload, _):
        rows = []
        for item in payload["blocks"]:
            text = item["text"]
            if "Frase da modificare" in text:
                rows.append(proposal(item, "replace", original="Frase da modificare", replacement="Nuova frase"))
            if "Elimina questa parola" in text:
                rows.append(proposal(item, "delete", original="parola"))
            if "return 0;" in text:
                rows.append(proposal(item, "insert", before="return ", after="0;", replacement="1 + à "))
            if "Annota qui." in text:
                rows.append(proposal(item, "comment", original="Annota"))
        return response([*rows, None, {"id": "b-unknown", "action": "comment", "reason": "Sbagliato"},
                         {"id": "b1", "action": "comment", "reason": "\ud800"}])

    transport = TextTransport(proposals)
    window.reviews._transport_factory = lambda _key: transport
    dialog = show_dialog(window)
    dialog.profile.setCurrentIndex(dialog.profile.findData(TEXTUAL_PROMPT_PROFILE))
    dialog.model.setCurrentIndex(dialog.model.findData(SOL_MODEL))
    notice = dialog.notice.text()
    assert "analizza il testo e le note" in notice
    assert "A OpenAI viene inviato solo il testo da analizzare" in notice
    assert "Il PDF resta sul computer" in notice
    assert "eventuali brani adiacenti e note pertinenti da altre pagine" in notice
    assert "Le annotazioni sono applicate soltanto alle pagine selezionate" in notice
    wait_until(lambda: dialog.notice.height() >= dialog.notice.heightForWidth(dialog.notice.width()))
    assert dialog.notice.geometry().top() > dialog.configuration.geometry().bottom()
    context = {"opera": "Edizione è", "indicazioni_aggiuntive": "Mantieni Ω\nContesto editoriale."}
    for key, value in context.items():
        dialog.context[key].setPlainText(value)
    click(dialog.start_button)
    entry = report_for(window, session)
    report = entry.report
    assert report["status"] == "completed", report
    assert report["proposals_received"] == 7 and report["batches_completed"] == 1
    assert report["application"]["counts"] == {"applied": 4, "invalid_proposal": 3}
    assert report["selected_pages"] == [1, session.page_count]
    assert report["binding"]["document_id"] == session.document_id
    assert "proposal_archive" not in report and not (entry.job.store.directory / "textual_proposals.json").exists()
    assert Decimal(report["usage_cost_usd"]) == Decimal("0.0003")
    assert Decimal(report["estimated_cost_usd"]) > Decimal(report["usage_cost_usd"])
    assert "Stima prudenziale" in dialog.progress.text() and "Costo da consumo API" in dialog.progress.text()
    assert "Applicate 4" in dialog.summary.text() and "Rifiutate 3" in dialog.summary.text()
    assert dialog.report_button.isVisible()
    (request, material), = transport.calls
    assert request["instructions"] == PROMPT_PROFILES[TEXTUAL_PROMPT_PROFILE].path.read_text(encoding="utf-8")
    assert request["text"]["format"]["type"] == "json_schema" and request["store"] is False
    assert request["model"] == SOL_MODEL and request["max_output_tokens"] == 16384
    assert all(block["type"] == "input_text" for msg in request["input"] for block in msg["content"])
    context_text = request["input"][0]["content"][0]["text"]
    assert json.loads(context_text.split("\n", 1)[1]) == context
    assert set(json.loads(material)) <= {"blocks", "notes"}
    assert report["batches"][0]["sha256"] == sha256(material.encode()).hexdigest()
    assert "data:application/pdf" not in json.dumps(request)
    assert set(model.kind for model in session.annotations.values()) == {
        AnnotationKind.REPLACE_TEXT, AnnotationKind.DELETE_TEXT, AnnotationKind.INSERT_TEXT, AnnotationKind.STICKY_NOTE}
    dest = tmp_path / "annotated.pdf"
    save(window.manager, session, dest)
    state = _native_state(dest)
    assert source.read_bytes() == before and state["content"] == baseline["content"]
    rows = [state["annotations"][0][r["annotation_id"]] for r in report["outcomes"][:3]]
    assert [row["Subtype"] for row in rows] == ["/Caret", "/StrikeOut", "/Caret"]
    assert rows[0]["IT"] == "/Replace" and rows[2]["Contents"] == "1 + à "
    assert all(row["T"] == "Revisione IA" for row in rows)
    assert set(state["ai_reply_targets"][0]) >= {r["annotation_id"] for r in report["outcomes"][:3]}
    assert entry.job.snapshot is None and "pymupdf" not in sys.modules


def test_textual_proposal_archive_is_opt_in_and_sanitizes_invalid_items(tmp_path, window):
    session = opened(window, _make_pdf(tmp_path / "source.pdf"))
    secret = "sk-proj-test-secret-not-for-disk"

    def proposals(payload, _):
        item = payload["blocks"][0]
        return response([proposal(item, "replace", original="An absent quote", replacement="Use this"),
                         {"id": item["id"], "action": "comment", "reason": secret,
                          "after": {"Authorization": f"Bearer {secret}"}, "extra": "unwanted field"}, None])

    transport = TextTransport(proposals)
    window.reviews._transport_factory = lambda _key: transport
    dialog = show_dialog(window)
    assert dialog.archive_proposals.isHidden() and not dialog.archive_proposals.isChecked()
    dialog.profile.setCurrentIndex(dialog.profile.findData(TEXTUAL_PROMPT_PROFILE))
    assert dialog.archive_proposals.isVisible()
    dialog.archive_proposals.setChecked(True)
    click(dialog.start_button)
    entry = report_for(window, session)
    path = entry.job.store.directory / entry.report["proposal_archive"]
    raw = path.read_text(encoding="utf-8")
    assert secret not in raw and "Authorization" not in raw and "unwanted field" not in raw
    archive = json.loads(raw)
    assert archive["job_id"] == entry.job.job_id
    assert archive["snapshot_id"] == entry.report["binding"]["snapshot_id"]
    assert archive["extraction_sha256"] == entry.report["prepared"]["extraction"]
    rows = archive["proposals"]
    assert [r["slot"] for r in rows] == [0,1,2]
    assert all(r["batch_sha256_utf8"] == entry.report["batches"][0]["sha256"] for r in rows)
    assert rows[0]["proposal"]["original"] == "An absent quote" and rows[0]["status"] == "not_found"
    assert rows[1]["invalid_fields"] == ["after"] and rows[1]["redacted_fields"] == ["reason"]
    assert rows[1]["status"] == rows[2]["status"] == "invalid_proposal" and rows[2]["proposal"] is None
    assert not dialog.archive_proposals.isChecked()


@pytest.mark.parametrize(("first", "last"), [(0, 0), (0, 1)])
def test_selected_pages_with_linked_note_on_another_page(tmp_path, manager, scheduler, first, last):
    subprocess.run([sys.executable, "-B", "-m", "tests.m25_note_fixtures", str(tmp_path)],
                   check=True, capture_output=True, timeout=30)
    session = _opened(manager, tmp_path / "chapter_endnotes.pdf")

    def proposals(payload, _):
        note = next(note for note in payload["notes"] if "Prima nota finale" in note["text"])
        assert any(note["id"] in block.get("refs", ()) for block in payload["blocks"])
        heading = next(block for block in payload["blocks"] if "Capitolo 1" in block["text"])
        return response([proposal(heading, "replace", original="Capitolo 1", replacement="Capitolo I"),
                         proposal(note, "replace", original="Prima", replacement="Prima vera"),
                         proposal(note, "comment")])

    transport = TextTransport(proposals)
    report = settled(start(manager, scheduler, session, transport, first=first, last=last))
    assert report["status"] == "completed", report
    assert report["selected_pages"] == [1, last + 1]
    assert report["batches_completed"] == 1
    payload = json.loads(transport.calls[0][1])
    assert any(note["pages"] == [2] for note in payload["notes"])
    if last == 0:
        assert all(1 in block["pages"] for block in payload["blocks"])
        assert report["application"]["counts"] == {"applied": 1, "outside_selection": 2}
        assert {model.page_index for model in session.annotations.values()} == {0}
    else:
        assert report["application"]["counts"] == {"applied": 3}
        assert {model.page_index for model in session.annotations.values()} == {0, 1}


def test_page_interval_omits_unrelated_blocks(tmp_path, manager, scheduler):
    session = _opened(manager, _make_pdf(tmp_path / "interval.pdf"))
    transport = TextTransport(lambda *_: response())
    report = settled(start(manager, scheduler, session, transport, first=1, last=3))
    assert report["status"] == "completed" and report["selected_pages"] == [2, 4], report
    blocks = [block for _, payload in transport.calls for block in json.loads(payload)["blocks"]]
    selected = {2, 3, 4}
    assert all(selected.intersection(block["pages"]) for block in blocks)
    assert selected <= {page for block in blocks for page in block["pages"]}
    assert report["proposals_received"] == 0 and session.document_revision == 0


def test_partial_batches_malformed_truncated_rate_limit_timeout(tmp_path, manager, scheduler):
    session = _opened(manager, _make_pdf(tmp_path / "partial.pdf"))
    attempts = Counter()

    def proposals(payload, _):
        key = payload["blocks"][0]["id"]
        attempts[key] += 1
        if any("Frase da modificare" in item["text"] for item in payload["blocks"]):
            item = next(item for item in payload["blocks"] if "Frase da modificare" in item["text"])
            if attempts[key] == 1:
                return classify_response(429, {}, {"retry-after": "1"})
            if attempts[key] == 2:
                return TransportResult(error="remote_outcome_unknown", uncertain=True)
            return response([proposal(item, "replace", original="Frase da modificare", replacement="Frase nuova")])
        if any("Correzione per pagina 5." in item["text"] for item in payload["blocks"]):
            return response(raw="{")
        if any("return 0;" in item["text"] for item in payload["blocks"]):
            return response(incomplete=True)
        return response()

    report = settled(start(manager, scheduler, session, TextTransport(proposals), characters=64))
    assert report["status"] == "partial", report
    assert report["batches_completed"] > 1 and report["batches_without_result"] == 2
    assert {r.get("error") for r in report["batches"] if r["status"] != "completed"} == {
        "invalid_proposal_json", "response_incomplete"}
    retried, = [r for r in report["batches"] if len(r["attempts"]) > 1]
    assert [a["error"] for a in retried["attempts"]] == ["rate_limited", "remote_outcome_unknown", None]
    assert report["application"]["counts"] == {"applied": 1}
    assert report["unknown_cost_attempts"] == 2 and session.document_revision == 1


def test_repeated_notes_plan_duplicates_and_conflicts_across_provider_batches(tmp_path, manager, scheduler):
    subprocess.run([sys.executable, "-B", "-m", "tests.m25_note_fixtures", str(tmp_path)],
                   check=True, capture_output=True, timeout=30)
    session = _opened(manager, tmp_path / "two_notes.pdf")
    appearances = 0

    def proposals(payload, _):
        nonlocal appearances
        rows = []
        for note in payload.get("notes", ()):
            if "Prima nota esplicativa" in note["text"]:
                appearances += 1
                rows.append(proposal(note, "replace", original="esplicativa", replacement="illustrativa"))
                if appearances > 1:
                    rows.append(proposal(note, "delete", original="nota esplicativa"))
                rows.append(proposal(note, "comment", original="originale"))
        return response(rows)

    report = settled(start(manager, scheduler, session, TextTransport(proposals), characters=85))
    assert report["status"] == "completed", report
    assert appearances > 1 and report["application"]["counts"] == {
        "conflict": 2 * appearances - 1, "applied": 1, "duplicate": appearances - 1}
    assert session.document_revision == 1
    assert {model.kind for model in session.annotations.values()} == {AnnotationKind.STICKY_NOTE}


def test_out_of_order_provider_answers_wait_for_complete_plan(tmp_path, manager, scheduler):
    session = _opened(manager, _make_pdf(tmp_path / "parallel.pdf"))
    first_ready, second_finished, release = Event(), Event(), Event()

    def proposals(payload, _):
        for block in payload["blocks"]:
            if "Frase da modificare" in block["text"]:
                first_ready.set()
                assert release.wait(15)
                return response([proposal(block, "replace", original="Frase da modificare", replacement="Modifica")])
        second_finished.set()
        return response()

    settings = ReviewSettings(profile=TEXTUAL_PROMPT_PROFILE, project_limits=RateLimits(rpm=120, tpm=1_000_000))
    job = start(manager, scheduler, session, TextTransport(proposals), settings=settings, characters=45)
    try:
        wait_until(lambda: first_ready.is_set() and second_finished.is_set())
        assert session.document_revision == 0 and not session.dirty
    finally:
        release.set()
    report = settled(job)
    assert report["status"] == "completed", report
    assert report["application"]["applied"] == 1 and session.document_revision == 1


@pytest.mark.parametrize("exceed", ["neither", "batch", "session"])
def test_proposal_limits_are_explicit_and_accept_more_than_replay(tmp_path, manager, scheduler, exceed):
    session = _opened(manager, _make_pdf(tmp_path / "limits.pdf"))
    counts = {"neither": 150, "batch": MAX_BATCH_PROPOSALS + 1, "session": MAX_BATCH_PROPOSALS}

    def proposals(payload, _):
        rows = [None] * counts[exceed]
        for block in payload["blocks"]:
            if "Frase da modificare" in block["text"]:
                rows[0] = proposal(block, "replace", original="Frase da modificare", replacement="Frase nuova")
        return response(rows)

    report = settled(start(manager, scheduler, session, TextTransport(proposals), characters=45))
    assert report["proposals_received"] > 512, report
    if exceed == "neither":
        assert report["status"] == "completed" and report["application"]["applied"] == 1
        assert len(report["outcomes"]) == report["proposals_received"]
    elif exceed == "batch":
        assert report["status"] == "failed" and report["error"] == "batch_proposal_limit"
        assert not report["outcomes"]
    else:
        assert report["status"] == "partial" and report["error"] == "session_proposal_limit"
        assert len(report["outcomes"]) == MAX_SESSION_PROPOSALS and report["application"]["applied"] == 1


def test_cancellation_after_provider_admission_with_document_switch(tmp_path, manager, scheduler):
    origin = _opened(manager, _make_pdf(tmp_path / "origin.pdf"))
    entered, release = Event(), Event()

    def held(payload, _):
        entered.set()
        assert release.wait(15)
        item = next(item for item in payload["blocks"] if "Frase da modificare" in item["text"])
        return response([proposal(item, "delete", original="Frase da modificare")])

    job = start(manager, scheduler, origin, TextTransport(held))
    try:
        wait_until(entered.is_set)
        other = _opened(manager, _make_pdf(tmp_path / "other.pdf"))
        assert manager.active_id == other.document_id
        job.cancel()
    finally:
        release.set()
    report = settled(job)
    assert report["status"] == "interrupted" and report["error"] == "cancelled"
    assert report["batches_completed"] == 1 and report["proposals_received"] == 1
    assert report["application"]["applied"] == 0 and job.snapshot is None
    assert origin.document_revision == other.document_revision == 0 and "pymupdf" not in sys.modules


def test_context_limit_blocks_provider_before_send(tmp_path, manager, scheduler):
    session = _opened(manager, _make_pdf(tmp_path / "context.pdf"))
    transport = TextTransport(lambda *_: response())
    settings = ReviewSettings(profile=TEXTUAL_PROMPT_PROFILE, model_context_tokens=100)
    report = settled(start(manager, scheduler, session, transport, settings=settings))
    assert not transport.calls and report["status"] == "failed", report
    assert report["error"] == "model_context_exceeded"
