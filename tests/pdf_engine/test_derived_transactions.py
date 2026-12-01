"""Fault injection confined to the PDF-owning test process."""

from dataclasses import asdict

import pymupdf
import pytest

from pdf_annotator.util.paths import identify_file, identify_save_target
from pdf_annotator.worker import derived_documents as derived
from pdf_annotator.worker.derived_structure import _object
from pdf_annotator.worker.save_validation import semantic_digest
from pdf_annotator.worker.thumbnail import PageLabels


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "source.pdf"
    with pymupdf.open() as doc:
        for index in range(4):
            page = doc.new_page()
            page.insert_text((20, 30), f"page {index}")
        doc.save(path)
    return path


def options(*targets, indices=None, mode="split", overwrite=False):
    return {"mode": mode, "indices": [1] if indices is None else indices,
            "revision": 0, "overwrite": overwrite,
            "targets": [asdict(identify_save_target(str(path))) for path in targets]}


def generate(source, data, cancelled=lambda: False):
    with pymupdf.open(source) as doc:
        return derived.derive_documents(doc, identify_file(source), 0, data, cancelled)


def test_failed_final_install_restores_overwritten_and_preserves_late_file(source, tmp_path, monkeypatch):
    first, late = tmp_path / "old.pdf", tmp_path / "late.pdf"
    first.write_bytes(b"Existing destination")
    data = options(first, late, overwrite=True)
    install = derived._install

    def race(candidate, target):
        if target == late:
            late.write_bytes(b"Concurrent writer")
        install(candidate, target)

    monkeypatch.setattr(derived, "_install", race)
    with pytest.raises(derived.DeriveError, match="Origine o destinazione"):
        generate(source, data)
    assert first.read_bytes() == b"Existing destination"
    assert late.read_bytes() == b"Concurrent writer"
    assert not list(tmp_path.glob(".pdf-annotator-*.pdf"))

    monkeypatch.setattr(derived, "_install", install)
    data = options(first, late, overwrite=True)
    assert generate(source, data)["page_counts"] == [2, 2]
    with pymupdf.open(first) as a, pymupdf.open(late) as b:
        assert "page 0" in a[0].get_text() and "page 2" in b[0].get_text()


@pytest.mark.parametrize("fail", ["write", "cancel"])
def test_all_candidates_precede_publication(source, tmp_path, monkeypatch, fail):
    first, second = tmp_path / "old.pdf", tmp_path / "new.pdf"
    first.write_bytes(b"Existing destination")
    original = source.read_bytes()
    stop = False
    write = derived.write_validated_derivative

    def write_then_fault(*args, **kwargs):
        nonlocal stop
        assert not second.exists()
        assert first.read_bytes() == b"Existing destination"
        if fail == "write" and not kwargs["verify_snapshot"]:
            raise OSError("fault injected while writing")
        write(*args, **kwargs)
        stop = fail == "cancel"

    monkeypatch.setattr(derived, "write_validated_derivative", write_then_fault)
    with pytest.raises(derived.DeriveError) as failed:
        generate(source, options(first, second, overwrite=True), lambda: stop)
    assert failed.value.code == {"write": "DERIVE_FAILED", "cancel": "DERIVE_CANCELLED"}[fail]
    assert source.read_bytes() == original and first.read_bytes() == b"Existing destination"
    assert not second.exists() and not list(tmp_path.glob(".pdf-annotator-*.pdf"))


@pytest.mark.parametrize("indices", [[], [-1], [3], [0, 0], [True], [1.5], [4]])
def test_invalid_split_points(source, tmp_path, indices):
    with pytest.raises(derived.DeriveError) as failed:
        generate(source, options(tmp_path / "a.pdf", tmp_path / "b.pdf", indices=indices))
    assert failed.value.code == "DERIVE_INVALID_REQUEST"
    assert set(tmp_path.iterdir()) == {source}


def test_destination_preconditions(source, tmp_path):
    old, new = tmp_path / "old.pdf", tmp_path / "new.pdf"
    old.write_bytes(b"Existing file")
    plans = [
        options(old, new),
        options(new, new),
        options(source, new, overwrite=True),
        {**options(new, old, overwrite=True),
         "targets": [{"canonical_path": str(tmp_path / "missing" / "new.pdf"), "existing": None},
                     asdict(identify_save_target(str(old)))]},
    ]
    for data in plans:
        with pytest.raises(derived.DeriveError):
            generate(source, data)
    assert old.read_bytes() == b"Existing file"
    assert set(tmp_path.iterdir()) == {source, old}


def test_label_ranges_preserve_escaped_unicode_prefix_and_prefix_only_rules(source, tmp_path):
    prefix = pymupdf.get_pdf_str("頁 / (A) \\ ")
    with pymupdf.open(source) as doc:
        leaf = doc.get_new_xref()
        doc.update_object(leaf, f"<< /Nums [0 << /P {prefix} /S /r /St 7 >> 3 << /P (Appendix) >>] >>")
        doc.xref_set_key(doc.pdf_catalog(), "PageLabels", f"<< /Kids [{leaf} 0 R] >>")
        doc.saveIncr()
    output = tmp_path / "labelled.pdf"
    assert generate(source, options(output, indices=[0, 2, 3], mode="extract"))["page_counts"] == [3]
    with pymupdf.open(output) as doc:
        nums = doc.xref_get_key(doc.pdf_catalog(), "PageLabels/Nums")[1]
        assert nums.lower().count(prefix.lower()) == 2
        assert "/St 7" in nums and "/St 9" in nums and "/P(Appendix)" in nums
        labels = PageLabels(doc)
        assert [labels.label(i) for i in range(doc.page_count)] == [
            "頁 / (A) \\ vii", "頁 / (A) \\ ix", "Appendix"]


def test_empty_acroform_preserves_default_resources_in_split_and_extract(source, tmp_path):
    def form_digest(doc):
        form = _object(doc, doc.pdf_catalog())["/AcroForm"]
        return semantic_digest(doc, roots={"form": form})

    with pymupdf.open(source) as doc:
        page = doc[0]
        annotation = page.add_freetext_annot((50, 45, 200, 85), "Editorial note")
        font = page.get_fonts()[0][0]
        # Exercise an indirect empty field array and a default resource
        # linked to a native object, as found in editorial PDFs.
        fields = doc.get_new_xref()
        doc.update_object(fields, "[]")
        form = doc.get_new_xref()
        doc.update_object(form, f"<< /Fields {fields} 0 R /DA (/F1 0 Tf 0 g) /DR << /Font << /F1 {font} 0 R >> >> >>")
        doc.xref_set_key(doc.pdf_catalog(), "AcroForm", f"{form} 0 R")
        doc.saveIncr()
        note_xref = annotation.xref
        expected = form_digest(doc)
    original_bytes = source.read_bytes()
    first, second, extract = [tmp_path / name for name in ("first.pdf", "second.pdf", "extract.pdf")]
    assert generate(source, options(first, second))["page_counts"] == [2, 2]
    assert generate(source, options(extract, indices=[0, 2], mode="extract"))["page_counts"] == [2]
    assert source.read_bytes() == original_bytes
    for output in (first, second, extract):
        with pymupdf.open(output) as doc:
            assert form_digest(doc) == expected
            assert not doc.is_form_pdf
            if output != second:
                page = doc[0]
                assert page.load_annot(note_xref).info["content"] == "Editorial note"


@pytest.mark.parametrize("indices", [[1], [0, 1, 2, 3]])
def test_xfa_without_provable_appearance_remains_unsupported(source, tmp_path, indices):
    with pymupdf.open(source) as doc:
        doc.xref_set_key(doc.pdf_catalog(), "AcroForm", "<< /Fields [] /XFA [(template) 1 0 R] >>")
        doc.saveIncr()
    output = tmp_path / "out.pdf"
    with pytest.raises(derived.DeriveError, match="/XFA") as failed:
        generate(source, options(output, indices=indices, mode="extract"))
    assert failed.value.code == "DERIVE_UNSUPPORTED"
    assert not output.exists()


@pytest.mark.parametrize("indices", [[1], [0, 1, 2, 3]])
def test_orphan_widget_with_static_appearance(source, tmp_path, indices):
    with pymupdf.open(source) as doc:
        page = doc[1]
        widget = pymupdf.Widget()
        widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
        widget.field_name = "Field"
        widget.field_value = "Value"
        widget.rect = pymupdf.Rect(30, 40, 150, 70)
        page.add_widget(widget)
        doc.xref_set_key(doc.pdf_catalog(), "AcroForm", "<< /Fields [] >>")
        doc.saveIncr()
    output = tmp_path / "out.pdf"
    assert generate(source, options(output, indices=indices, mode="extract"))["page_counts"] == [len(indices)]
    with pymupdf.open(source) as before, pymupdf.open(output) as after:
        page = after[indices.index(1)]
        assert "Value" in page.get_text()
        assert page.get_pixmap().samples == before[1].get_pixmap().samples
        assert list(page.widgets()) == []
        assert not after.is_form_pdf


def test_document_attachment_removed_only_from_partial_derivative(source, tmp_path):
    with pymupdf.open(source) as doc:
        doc.embfile_add("example", b"Embedded attachment")
        doc.saveIncr()
    partial, full = tmp_path / "partial.pdf", tmp_path / "full.pdf"
    assert generate(source, options(partial, indices=[0, 2], mode="extract"))["page_counts"] == [2]
    assert generate(source, options(full, indices=[0, 1, 2, 3], mode="extract"))["page_counts"] == [4]
    with pymupdf.open(partial) as doc:
        assert doc.embfile_count() == 0
        assert b"Embedded attachment" not in partial.read_bytes()
    with pymupdf.open(full) as doc:
        assert doc.embfile_get("example") == b"Embedded attachment"


@pytest.mark.parametrize("relation", ["reply", "group", "motivation"])
def test_cross_page_relationship_adaptation(source, tmp_path, relation):
    with pymupdf.open(source) as doc:
        page = doc[0]
        parent = page.add_text_annot((45, 55), "Parent").xref
        page = doc[2]
        annot = page.add_text_annot((45, 55), "Reply")
        if relation == "motivation":
            annot.set_info(subject="Motivazione")
        reply = annot.xref
        doc.xref_set_key(reply, "IRT", f"{parent} 0 R")
        doc.xref_set_key(reply, "RT", "/Group" if relation == "group" else "/R")
        doc.saveIncr()
    output = tmp_path / "out.pdf"
    if relation != "reply":
        with pytest.raises(derived.DeriveError, match="separerebbe") as failed:
            generate(source, options(output, indices=[2], mode="extract"))
        assert failed.value.code == "DERIVE_UNSUPPORTED"
        assert not output.exists()
    else:
        generate(source, options(output, indices=[2], mode="extract"))
        with pymupdf.open(output) as doc:
            page = doc[0]
            assert page.load_annot(reply).info["content"] == "Reply"
            assert page.load_annot(reply).has_popup
            assert doc.xref_get_key(reply, "IRT")[0] == "null"
            assert doc.xref_get_key(reply, "RT")[0] == "null"
    both = tmp_path / "both.pdf"
    generate(source, options(both, indices=[0, 2], mode="extract"))
    with pymupdf.open(both) as doc:
        assert doc.xref_get_key(reply, "IRT") == ("xref", f"{parent} 0 R")
