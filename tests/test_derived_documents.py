"""Production IPC and fuPDF persistence for native PDF derivatives."""

from dataclasses import asdict
import multiprocessing
import subprocess
import sys

from pdf_annotator.domain.annotation_commands import (
    CommandContext, CreateCallout, CreateFreeText, CreateHighlight, Undo,
)
from pdf_annotator.domain.annotation_inventory import external_command_annotation_id
from pdf_annotator.domain.external_edits import EditExternalAnnotation, ExternalEditKind
from pdf_annotator.domain.geometry import PdfPoint, PdfRect
from pdf_annotator.domain.styles import FreeTextStyle, HighlightStyle
from pdf_annotator.domain.targets import CalloutTarget, RectTarget
from pdf_annotator.util.paths import identify_file, identify_save_target
from pdf_annotator.worker.document_service import DocumentSource, document_worker_main
from pdf_annotator.worker.protocol import MAX_FRAME_BYTES, Operation, Request, decode, encode
from tests.conftest import request, wait_until
from tests.test_motivated_corrections_m192 import command, inspect, range_target
from tests.test_review_snapshot import checkpoint
from tests.test_save_m15 import _opened, ink, manager, save, submit


def derivation(session, mode, indices, targets, *, overwrite=False):
    return {"mode": mode, "indices": indices, "revision": session.document_revision,
            "targets": [asdict(identify_save_target(str(path))) for path in targets], "overwrite": overwrite}


def derive(session, mode, indices, *targets):
    response = request(session.worker, Operation.DERIVE_PDF, derivation(session, mode, indices, targets))
    assert response.success, response.error
    return response.payload


def fixture(operation, *paths):
    subprocess.run([sys.executable, "-m", "tests.derived_pdf_fixture", operation, *map(str, paths)],
                   check=True, timeout=40)


def test_native_subset_navigation_geometry_and_resources(manager, tmp_path):
    source, output = (tmp_path / name for name in ("source.pdf", "extracted.pdf"))
    fixture("make", source)
    original = source.read_bytes()
    session = _opened(manager, source)
    payload = derive(session, "extract", [3, 0, 2, 3], output)
    assert payload["page_counts"] == [3]
    fixture("verify", source, output)
    assert source.read_bytes() == original
    assert session.canonical_path == str(source.resolve())
    assert manager.workers_started == 1
    assert not {"pymupdf", "fitz"} & sys.modules.keys()


def test_unsaved_managed_corrections_survive_split_extract_and_fupdf_edit(manager, tmp_path, m19_samples):
    source = m19_samples / "m19_source.pdf"
    original = source.read_bytes()
    session = _opened(manager, source)
    corrections = [command(session, kind) for kind in ("replace", "delete", "insert")]
    def context():
        return CommandContext.create(session.document_id, session.document_generation)

    ink_command = ink(session)
    tools = [ink_command,
             CreateHighlight(context(), range_target(session, "relazione", page_index=0), HighlightStyle()),
             CreateFreeText(context(), RectTarget(0, PdfRect(40, 260, 280, 310)), "città", FreeTextStyle()),
             CreateCallout(context(), CalloutTarget(0, PdfRect(310, 260, 540, 310), PdfPoint(270, 230)),
                           "Verifica", FreeTextStyle())]
    for edit in [*corrections, *tools]:
        submit(manager, edit)
    state = checkpoint(session)
    pid = session.worker.pid
    first, second, third, extract, full = [
        tmp_path / name for name in ("part1.pdf", "part2.pdf", "part3.pdf", "extract.pdf", "full.pdf")]
    assert derive(session, "split", [1, 0], first, second, third)["page_counts"] == [
        1, 1, session.page_count - 2]
    assert derive(session, "extract", [0, 1], extract)["page_counts"] == [2]
    assert derive(session, "extract", list(range(session.page_count)), full)["page_counts"] == [session.page_count]
    assert source.read_bytes() == original
    assert checkpoint(session) == state and session.worker.pid == pid

    def native_rows(path):
        return [(item["xref"], item["keys"]) for item in inspect(path)["annotations"]]

    full_rows = native_rows(full)
    assert [row for path in (first, second, third) for row in native_rows(path)] == full_rows
    assert native_rows(extract) == [row for path in (first, second) for row in native_rows(path)]
    groups = [group for path in (first, second, third) for group in inspect(path)["groups"]]
    assert groups == inspect(full)["groups"] and len(groups) == 3
    assert all(len(group["replies"]) == 1 for group in groups)
    reopened = _opened(manager, first)
    manager.start_annotation_inventory(reopened.document_id)
    wait_until(lambda: reopened.inventory_complete)
    assert {"replace_text", "ink"} <= {item.kind for item in reopened.annotation_inventory.values()}
    imported_box = next(item for item in reopened.annotation_inventory.values() if item.kind == "text_box")
    assert imported_box.native_name == tools[2].annotation_id.value
    assert imported_box.capabilities.movable
    submit(manager, EditExternalAnnotation(CommandContext.create(
        reopened.document_id, reopened.document_generation),
        external_command_annotation_id(imported_box.logical_id), imported_box.logical_id,
        imported_box.page_index, ExternalEditKind.MOVE, delta=(10, 0)))
    save(manager, reopened)
    assert checkpoint(session) == state and source.read_bytes() == original
    submit(manager, Undo(CommandContext.create(session.document_id, session.document_generation)))
    assert session.can_redo


def test_stale_revision_targeted_delivery_and_cancellation(manager, tmp_path, pdf_fixture_copy):
    source = pdf_fixture_copy(tmp_path / "source.pdf")
    output = tmp_path / "out.pdf"
    session = _opened(manager, source)
    stale = derivation(session, "extract", [0], [output])
    submit(manager, ink(session))
    rejected = request(session.worker, Operation.DERIVE_PDF, stale)
    assert rejected.error.code == "DERIVE_STALE_REVISION"
    assert not output.exists()

    worker = session.worker
    rid = worker.submit(Operation.DERIVE_PDF, derivation(session, "split", [0, 1],
                        [output, tmp_path / "part2.pdf", tmp_path / "part3.pdf"]))
    assert rid is not None and worker.cancel_derivation(rid)
    assert not worker.cancel_derivation(rid + 1)
    wait_until(lambda: worker.completed_counts[Operation.DERIVE_PDF] == 2)
    assert worker.poll(include_review=False) is None
    with worker.poll(rid) as delivery:
        assert delivery.response.error.code == "DERIVE_CANCELLED"
    assert not output.exists()
    assert not list(tmp_path.glob(".pdf-annotator-*.pdf"))
    assert derive(session, "extract", [0], output)["page_counts"] == [1]


def test_worker_rejects_wrong_document_and_generation(tmp_path, pdf_fixture_copy):
    source = pdf_fixture_copy(tmp_path / "source.pdf")
    output = tmp_path / "untouched.pdf"
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe()
    worker = context.Process(target=document_worker_main, args=(
        child, "owner", DocumentSource(identify_file(source))))
    worker.start()
    child.close()

    def exchange(envelope):
        parent.send_bytes(encode(envelope))
        assert parent.poll(15)
        return decode(parent.recv_bytes(MAX_FRAME_BYTES))

    payload = {"mode": "extract", "indices": [0], "revision": 0, "overwrite": False,
               "targets": [asdict(identify_save_target(str(output)))]}
    try:
        assert exchange(Request("owner", 1, 1, Operation.OPEN_DOCUMENT)).success
        assert not exchange(Request("another", 1, 2, Operation.DERIVE_PDF, payload)).success
        assert not exchange(Request("owner", 2, 3, Operation.DERIVE_PDF, payload)).success
        assert not output.exists()
        assert exchange(Request("owner", 1, 4, Operation.DERIVE_PDF, payload)).success
        assert exchange(Request("owner", 1, 5, Operation.CLOSE)).success
    finally:
        parent.close()
        worker.join(15)
        if worker.is_alive():
            worker.terminate()
            worker.join(5)
    assert worker.exitcode == 0
    worker.close()
