"""M35.1 policy cases on the worker transaction and reopened output."""

import logging

import pymupdf
import pytest

from pdf_annotator.worker import derived_documents as derived
from pdf_annotator.worker import derived_structure as structure
from pdf_annotator.worker.save_validation import base_page_text
from tests.pdf_engine.test_derived_transactions import generate, options, source


def new_object(doc, value):
    xref = doc.get_new_xref()
    doc.update_object(xref, value)
    return xref


def add_widget(page, kind, value="", *, y=120):
    widget = pymupdf.Widget()
    widget.field_type = kind
    widget.field_name = f"field-{y}"
    widget.field_value = value
    widget.rect = pymupdf.Rect(30, y, 160, y + 24)
    return page.add_widget(widget).xref


def test_combined_vendor_tags_form_certification_and_attachments(source, tmp_path, caplog):
    with pymupdf.open(source) as doc:
        catalog = doc.pdf_catalog()
        page = doc[0]
        layer = doc.add_ocg("Production artwork")
        page.draw_rect((25, 50, 165, 80), color=None, fill=(0.2, 0.6, 0.4), oc=layer)
        doc.add_layer("Alternate view", on=[layer])
        retained = page.add_freetext_annot((30, 82, 200, 115), "Native note").xref
        widget = add_widget(page, pymupdf.PDF_WIDGET_TYPE_TEXT, "Static value")
        signature = add_widget(page, pymupdf.PDF_WIDGET_TYPE_SIGNATURE, y=150)
        doc.xref_set_key(signature, "Rect", "[0 0 0 0]")
        sig = new_object(doc, "<< /Type /Sig /ByteRange [0 40 80 20] /Contents <abcd> >>")
        doc.xref_set_key(signature, "V", f"{sig} 0 R")
        doc.xref_set_key(catalog, "Perms", f"<< /DocMDP {sig} 0 R >>")
        doc.xref_set_key(catalog, "DSS", "<< /VRI << >> >>")
        excluded = doc[1].get_contents()[0]
        vendor = new_object(doc, f"<< /Dependencies [{excluded} 0 R {layer} 0 R] /Private (private-token) >>")
        doc.xref_set_key(catalog, "FICL:Enfocus", f"{vendor} 0 R")
        doc.xref_set_key(catalog, "UnknownVendor", "<< /CAD (vendor data) >>")
        doc.xref_set_key(page.xref, "RetainedExtension", f"{layer} 0 R")
        doc.xref_set_key(page.xref, "PieceInfo", f"<< /Vendor << /Private {excluded} 0 R >> >>")
        doc.xref_set_key(page.xref, "StructParents", "0")
        doc.xref_set_key(retained, "StructParent", "1")
        doc.xref_set_key(catalog, "StructTreeRoot", f"<< /Type /StructTreeRoot /K << /Pg {doc.page_xref(1)} 0 R >> >>")
        doc.xref_set_key(catalog, "MarkInfo", "<< /Marked true >>")
        doc.xref_set_key(catalog, "OpenAction", f"[{doc.page_xref(1)} 0 R /Fit]")
        doc.xref_set_key(page.xref, "AA", f"<< /O << /S /GoTo /D [{doc.page_xref(1)} 0 R /Fit] >> >>")
        doc.embfile_add("example", b"private-attachment")
        doc.saveIncr()
    original = source.read_bytes()
    first, second, extract = (tmp_path / name for name in ("first.pdf", "second.pdf", "extract.pdf"))
    with caplog.at_level(logging.INFO, logger="pdf_annotator"):
        assert generate(source, options(first, second, indices=[0]))["page_counts"] == [1, 3]
        assert generate(source, options(extract, indices=[0, 2], mode="extract"))["page_counts"] == [2]
    assert "catalogo proprietario o accessorio" in caplog.text
    assert "appearance statiche" in caplog.text
    assert "private-token" not in caplog.text
    assert source.read_bytes() == original
    with pymupdf.open(source) as before:
        original_page = before[0]
        for output in (first, extract):
            with pymupdf.open(output) as after:
                page = after[0]
                assert page.get_pixmap().samples == original_page.get_pixmap().samples
                assert base_page_text(page).startswith(base_page_text(original_page))
                assert "Static value" in base_page_text(page)
                assert after.xref_stream(original_page.get_contents()[0]) == before.xref_stream(
                    original_page.get_contents()[0])
                assert after.get_ocgs() == before.get_ocgs()
                assert after.get_layers() == before.get_layers()
                assert after.xref_get_key(page.xref, "RetainedExtension") == ("xref", f"{layer} 0 R")
                assert page.load_annot(retained).info["content"] == "Native note"
                assert after.xref_get_key(retained, "AP") == before.xref_get_key(retained, "AP")
                assert after.xref_get_key(retained, "StructParent")[0] == "null"
                assert all(after.xref_get_key(page.xref, key)[0] == "null"
                           for key in ("PieceInfo", "AA", "StructParents"))
                for key in ("Perms", "DSS", "AcroForm", "StructTreeRoot", "MarkInfo", "FICL:Enfocus",
                            "UnknownVendor", "OpenAction"):
                    assert after.xref_get_key(after.pdf_catalog(), key)[0] == "null"
                assert after.get_sigflags() < 1 and not after.embfile_count()
                assert not {widget, signature} & {xref for xref, _, _ in page.annot_xrefs()}
                assert not after.xref_is_stream(excluded)
            assert b"private-token" not in output.read_bytes()
            assert b"private-attachment" not in output.read_bytes()
        with pymupdf.open(second) as after:
            assert [page.get_text().strip() for page in after] == ["page 1", "page 2", "page 3"]


@pytest.mark.parametrize("kind", ["screen_only", "stale_form", "visible_signature", "essential_ref"])
def test_unsafe_transformations_preserve_the_destination(source, tmp_path, kind):
    with pymupdf.open(source) as doc:
        page = doc[0]
        if kind == "essential_ref":
            # A private key on an actual page resource cannot be discarded
            # just because the same spelling would be accessory in a catalog.
            font = page.get_fonts()[0][0]
            doc.xref_set_key(font, "PrivateKey", f"{doc[1].get_contents()[0]} 0 R")
        elif kind == "visible_signature":
            xref = add_widget(page, pymupdf.PDF_WIDGET_TYPE_SIGNATURE)
            sig = new_object(doc, "<< /Type /Sig /ByteRange [0 40 80 20] /Contents <aa> >>")
            doc.xref_set_key(xref, "V", f"{sig} 0 R")
        else:
            xref = add_widget(page, pymupdf.PDF_WIDGET_TYPE_TEXT, "value")
            if kind == "screen_only":
                doc.xref_set_key(xref, "F", "0")
            else:
                doc.xref_set_key(doc.pdf_catalog(), "AcroForm/NeedAppearances", "true")
        doc.saveIncr()
    output = tmp_path / "existing.pdf"
    output.write_bytes(b"existing destination")
    original = source.read_bytes()
    with pytest.raises(derived.DeriveError) as failed:
        generate(source, options(output, indices=[0, 2], mode="extract", overwrite=True))
    assert failed.value.code == "DERIVE_UNSUPPORTED"
    assert output.read_bytes() == b"existing destination"
    assert source.read_bytes() == original
    assert set(tmp_path.iterdir()) == {source, output}


def test_navigation_adapts_chained_unresolved_and_visible_links(source, tmp_path):
    with pymupdf.open(source) as doc:
        page = doc[0]
        for i in range(3):
            page.insert_link({"kind": pymupdf.LINK_GOTO, "page": 2, "to": pymupdf.Point(3, 5),
                              "from": pymupdf.Rect(15 + i * 30, 60, 38 + i * 30, 80)})
        page = doc.reload_page(page)
        chained, unresolved, visible = [xref for xref, _, _ in page.annot_xrefs()]
        doc.xref_set_key(chained, "A/Next", f"<< /S /GoTo /D [{doc.page_xref(1)} 0 R /Fit] >>")
        doc.xref_set_key(unresolved, "A/D", "(unknown)")
        doc.xref_set_key(visible, "A/D", f"[{doc.page_xref(1)} 0 R /Fit]")
        doc.xref_set_key(visible, "BS/W", "2")
        doc.saveIncr()
    output = tmp_path / "out.pdf"
    generate(source, options(output, indices=[0, 2], mode="extract"))
    with pymupdf.open(output) as doc:
        assert doc[0].get_links()[0]["page"] == 1
        assert {xref for xref, _, _ in doc[0].annot_xrefs()} == {chained, visible}
        assert doc.xref_get_key(chained, "A/Next")[0] == "null"
        assert doc.xref_get_key(visible, "A")[0] == "null"
        assert doc.xref_get_key(visible, "BS/W") == ("int", "2")


def test_full_extract_removes_escaped_vendor_keys_and_keeps_metadata(source, tmp_path):
    with pymupdf.open(source) as doc:
        catalog = doc.pdf_catalog()
        pages = doc.xref_get_key(catalog, "Pages")[1]
        doc.update_object(catalog, f"<< /Type /Catalog /Pages {pages} /Test#20Vendor#2FKey (private) >>")
        doc.set_metadata({"title": "Public title"})
        doc.saveIncr()
    output = tmp_path / "out.pdf"
    generate(source, options(output, indices=[0, 1, 2, 3], mode="extract"))
    with pymupdf.open(output) as doc:
        assert doc.metadata["title"] == "Public title"
        assert "Test#20Vendor#2FKey" not in doc.xref_object(doc.pdf_catalog())
    assert b"(private)" not in output.read_bytes()


def test_candidate_reopen_rejects_annotation_loss(source, tmp_path, monkeypatch):
    with pymupdf.open(source) as doc:
        page = doc[0]
        annotation = page.add_text_annot((45, 80), "Original")
        doc.saveIncr()
        xref = annotation.xref
    writer = structure.write_snapshot

    def corrupted_candidate(doc, path, *, garbage):
        writer(doc, path, garbage=garbage)
        with pymupdf.open(path) as candidate:
            candidate.xref_set_key(xref, "Contents", "(Changed)")
            candidate.saveIncr()

    monkeypatch.setattr(structure, "write_snapshot", corrupted_candidate)
    output = tmp_path / "out.pdf"
    with pytest.raises(derived.DeriveError) as failed:
        generate(source, options(output, indices=[0, 2], mode="extract"))
    assert failed.value.code == "DERIVE_FAILED"
    assert not output.exists()
