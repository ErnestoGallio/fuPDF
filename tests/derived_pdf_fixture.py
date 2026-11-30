"""Build and inspect the navigation/resource fixture in a PDF-owning subprocess."""

from pathlib import Path
import sys

import pymupdf

from pdf_annotator.worker.save_validation import base_page_text


def make(path: Path) -> None:
    with pymupdf.open() as doc:
        font = Path("src/pdf_annotator/assets/fonts/SourceSans3-Regular.ttf")
        image = pymupdf.Pixmap(pymupdf.csRGB, 2, 2, b"\x20\x60\xc0" * 4, False)
        layer = doc.add_ocg("Fixture layer")
        for index in range(5):
            page = doc.new_page(width=400 + index, height=500)
            page.insert_font(fontname="Embedded", fontfile=str(font))
            page.insert_text((50, 70), f"Pagina {index + 1} — città", fontname="Embedded")
            page.draw_rect(pymupdf.Rect(50, 80, 220, 100), color=(0, .5, .3), oc=layer)
            page.insert_image(pymupdf.Rect(51, 101, 63, 113), pixmap=image)
            page.set_cropbox(pymupdf.Rect(5 + index, 8, 360, 470))
            page.set_rotation(index % 4 * 90)

        page = doc[0]
        link = {"kind": pymupdf.LINK_GOTO, "to": pymupdf.Point(40, 30)}
        for index in (1, 2, 3, 4):
            page.insert_link({**link, "page": index, "from": pymupdf.Rect(20 * index, 155, 20 * index + 15, 169)})
        page.insert_link({"kind": pymupdf.LINK_URI, "uri": "https://example.com",
                          "from": pymupdf.Rect(110, 155, 129, 169)})
        root = page.add_text_annot((60, 115), "Original note")
        reply = page.add_text_annot((95, 139), "Native reply")
        reply.set_irt_xref(root.xref)
        page = doc.reload_page(page)
        named_keep, named_drop = [xref for xref, kind, _ in page.annot_xrefs()
                                  if kind == pymupdf.PDF_ANNOT_LINK][2:4]
        doc.xref_set_key(named_keep, "A", "<< /S /GoTo /D (keep) >>")
        doc.xref_set_key(named_drop, "A", "<< /S /GoTo /D (drop) >>")
        doc.xref_set_key(doc.pdf_catalog(), "Names",
                         f"<< /Dests << /Names [(drop) [{doc.page_xref(4)} 0 R /Fit]"
                         f" (keep) [{doc.page_xref(2)} 0 R /Fit]] >> >>")
        doc.set_toc([[1, "Group heading", 2], [2, "Kept child", 3],
                     [2, "Excluded child", 5], [1, "End", 4]])
        doc.set_page_labels([{"startpage": 0, "prefix": "Intro-", "style": "r", "firstpagenum": 3},
                             {"startpage": 2, "prefix": "A-", "style": "D", "firstpagenum": 5}])
        doc.set_metadata({"title": "Synthetic document", "author": "fuPDF"})
        doc.set_xml_metadata("<xmpmeta>Synthetic document</xmpmeta>")
        doc.save(path)


def verify(source: Path, derived: Path) -> None:
    with pymupdf.open(source) as original, pymupdf.open(derived) as output:
        assert output.page_count == 3
        assert original.metadata == output.metadata
        assert original.get_xml_metadata() == output.get_xml_metadata()
        assert original.get_ocgs() == output.get_ocgs()
        assert output.get_toc() == [[1, "Group heading", -1], [2, "Kept child", 2], [1, "End", 3]]
        assert list(output.resolve_names()) == ["keep"]
        assert output.resolve_names()["keep"]["page"] == 1
        links = output[0].get_links()
        assert len(links) == 3
        assert sorted(link["page"] for link in links if "page" in link) == [1, 1]
        assert any(link.get("uri") == "https://example.com" for link in links)
        for source_index, page in zip((0, 2, 3), output, strict=True):
            before = original[source_index]
            assert (page.rect, page.cropbox, page.mediabox, page.rotation) == (
                before.rect, before.cropbox, before.mediabox, before.rotation)
            assert before.get_label() == page.get_label()
            assert base_page_text(before) == base_page_text(page)
            assert "città" in base_page_text(page)
            assert page.get_pixmap().samples == before.get_pixmap().samples
        notes = [item for item in output[0].annot_xrefs() if item[1] == pymupdf.PDF_ANNOT_TEXT]
        assert len(notes) == 2
        root, reply = [item[0] for item in notes]
        assert output.xref_get_key(reply, "IRT") == ("xref", f"{root} 0 R")
        for xref in (root, reply):
            assert original.xref_object(xref) == output.xref_object(xref)


if __name__ == "__main__":
    operation, *paths = sys.argv[1:]
    {"make": make, "verify": verify}[operation](*map(Path, paths))
