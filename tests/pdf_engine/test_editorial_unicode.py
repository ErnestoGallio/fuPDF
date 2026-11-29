from hashlib import file_digest
from pathlib import Path
from zlib import compress

import pymupdf
import pytest

from pdf_annotator.domain.editorial_batches import BatchPolicy
from pdf_annotator.domain.editorial_localization import EditorialLocalizer
from pdf_annotator.worker.editorial_geometry import EditorialGeometry
from pdf_annotator.worker.textual_review import prepare_textual_document
from pdf_annotator.worker.unicode_font import FontEvidence
from pdf_annotator.worker.unicode_pdf import UnsupportedUnicodeEvidence, bounded_stream, unicode_map
from pdf_annotator.worker.unicode_resolver import MAX_GLYPH_CACHE, UnicodeResolver
from tests.m27_unicode_fixture import font_bytes, make_pdf


def test_unicode_lookup_requires_script_context_and_complete_inverse():
    font = FontEvidence(font_bytes())
    assert font.resolve(6, (), (), "")[0] == "ffi"
    assert font.resolve(7, (), (), "") is None  # fl and st
    assert font.resolve(8, (), (), "") is None
    assert font.resolve(9, (), (2,), "i")[0] == "f"
    assert font.resolve(9, (), (3,), "l") is None
    assert font.resolve(10, (), (), "") is None  # Unsupported flags
    assert FontEvidence(font_bytes(alternate=True)).resolve(6, (), (), "")[0] == "fl"
    with pytest.raises(UnsupportedUnicodeEvidence):
        FontEvidence(b"malformed embedded font")


def test_decompression_and_to_unicode_validation():
    assert unicode_map(b"2 beginbfchar <0200> <00660069> <0200> <0066006C> endbfchar") == {
        512: {"fi", "fl"}}
    with pytest.raises(UnsupportedUnicodeEvidence):
        unicode_map(b"1 beginbfrange <0100> <0101> <FFFF> endbfrange")
    with pymupdf.open() as pdf:
        xref = pdf.get_new_xref()
        pdf.update_object(xref, "<<>>")
        pdf.update_stream(xref, compress(b"x"*1024), compress=False)
        pdf.xref_set_key(xref, "Filter", "/FlateDecode")
        with pytest.raises(UnsupportedUnicodeEvidence, match="decoded_stream_limit"):
            bounded_stream(pdf, xref, 100)


def test_unicode_cache_bounds_negative_results_and_releases_on_snapshot_end():
    resolver = UnicodeResolver()
    resolver._programs["program"] = FontEvidence(font_bytes())
    for code in range(MAX_GLYPH_CACHE+1):
        assert resolver._candidates("program", 1, 0, "/F0", code, 8, (), (), "") is None
    assert resolver._candidates.cache_info().currsize == MAX_GLYPH_CACHE
    assert resolver._candidates("program", 1, 0, "/F0", MAX_GLYPH_CACHE, 8, (), (), "") is None
    assert resolver.metrics()["cache_hits"] == 1
    resolver.clear()
    assert resolver._candidates.cache_info().currsize == 0 and resolver.metrics()["programs"] == 0

def test_unicode_pdf_binding_and_atomic_ledger(tmp_path: Path):
    source = tmp_path / "source.pdf"
    make_pdf(source)
    with source.open("rb") as stream:
        extraction = file_digest(stream, "sha256").hexdigest()
    with pymupdf.open(source) as doc:
        scan, batches, metrics, _ = prepare_textual_document(doc, extraction, BatchPolicy())
        assert metrics["font_recovered"] == 3
        proofs = list(batches.ledger.unicode_readings.values())
        ligatures = [p for p in proofs if p.glyph.gid == 6]
        assert {p.glyph.code for p in ligatures} == {0x300}
        assert {p.text for p in ligatures} == {"ffi", "fl"}
        assert len({p.glyph.font_xref for p in ligatures}) == 2
        assert sum(len(p) for p in batches.unresolved_unicode.values()) == 4
        localizer = EditorialLocalizer("test", extraction, batches, batches.manifest(), EditorialGeometry(doc,scan.pages))
        import json
        [batch] = batches.batches
        payload = json.loads(batch.payload)
        item = next(i for i in payload["blocks"] if "ffi" in i["text"])
        assert any("\uf0b7" in i["text"] for i in payload["blocks"])
        proof = {"id": item["id"], "action": "replace", "reason": "test", "replacement": "x"}
        whole = localizer.resolve(localizer.binding(1), batch.payload, "whole", proof | {"original": "ffi"})
        partial = localizer.resolve(localizer.binding(1), batch.payload, "partial", proof | {"original": "ff"})
        missing = localizer.resolve(localizer.binding(1), batch.payload, "missing",
                                    proof | {"original": "\ufffd\ufffd"})
        assert whole.status == "applicable" and sum(len(g.quads) for g in whole.geometry) == 1
        assert partial.status == "unverified_provenance"
        assert missing.status == "extraction_artifact"
        _, full, _, _ = prepare_textual_document(doc, extraction, BatchPolicy(), geometry_mode="full")
        assert [b.payload for b in full.batches] == [b.payload for b in batches.batches]
