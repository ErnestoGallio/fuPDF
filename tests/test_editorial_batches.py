from dataclasses import replace
from itertools import chain
import json

import pytest

from pdf_annotator.domain.editorial_batches import BatchPolicy, build_editorial_batches
from pdf_annotator.domain.editorial_classification import classify_editorial
from pdf_annotator.domain.normalization_ledger import NativeOriginResolver, validate_ledger
from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_evidence import placement
from pdf_annotator.domain.note_projection import NativeInterval, UncertainResidual
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected
from tests.m25_note_delimitation_fixtures import native_case
from tests.m25_note_projection_fixtures import build
from tests.test_editorial_layout import WRAP, body_row, flow_pages, page, rebuild
from tests.test_editorial_note_projection import contexts, editorial


def batches(view, characters=12000, max_bytes=65536, accessories=False):
    return build_editorial_batches(view, "test-extraction", BatchPolicy(characters, max_bytes, accessories))


def decoded(output):
    return [json.loads(b.payload) for b in output.batches]


def view_fixture(name):
    pages, facts = build(name)
    return classify_editorial(reconstruct_projected(editorial(pages, facts), contexts(pages), layout=True))


def items(output, key):
    return list(chain.from_iterable(b.get(key, ()) for b in decoded(output)))


def test_compact_utf8_optional_fields_and_separate_local_identity():
    view = view_fixture("unicode")
    result = batches(view)
    document, = decoded(result)
    assert set(document) == {"blocks", "notes"}
    note, = document["notes"]
    assert set(note) == {"id", "pages", "text"}
    assert note["text"] == "1 Nota con �, e\u0300, Ω e 😀."
    assert all("refs" not in block or block["refs"] == [note["id"]] for block in document["blocks"])
    assert any("¹" in block["text"] and block["refs"] == [note["id"]] for block in document["blocks"])
    payload = result.batches[0].payload
    assert "😀".encode() in payload and b"\\u" not in payload
    assert b'"id": "' not in payload and b"\n" not in payload
    assert b"test-extraction" not in payload
    assert result.manifest()["extraction_id"] == "test-extraction"
    independently_bound = build_editorial_batches(view, "test-extraction", session_id="other-session")
    assert independently_bound.manifest()["session_id"] == "other-session"
    assert independently_bound.batches == result.batches
    assert batches(view).manifest() == result.manifest()
    assert batches(view).batches == result.batches


def test_mixed_paragraph_excludes_only_marked_portion_and_preserves_original():
    view = classify_editorial(rebuild(page(1, [body_row("Titolo corrente. Testo da inviare.", 100)])))
    original, = view.elements
    split = original.paragraph.text.index("Testo")
    first = replace(original, role="running_header", output_range=(0, split))
    second = replace(original, id="remainder", role="unknown", output_range=(split, len(original.paragraph.text)))
    view = replace(view, elements=(first, second))
    minimal = batches(view)
    full = batches(view, accessories=True)
    second_block, = items(minimal, "blocks")
    assert second_block["type"] == "unknown"
    assert second_block == items(full, "blocks")[1]
    assert "".join(row["text"] for row in items(full, "blocks")) == original.paragraph.text
    assert "notes" not in decoded(minimal)[0]
    assert minimal.ledger is view.source.ledger


def test_folios_are_optional_and_multipage_provenance_uses_ledger():
    source = rebuild(*flow_pages(WRAP + " senza chiusura", "continua il periodo della pagina precedente"))
    view = classify_editorial(source)
    result = batches(view)
    full = batches(view, accessories=True)
    assert not any(row["type"] == "page_number" for row in items(result, "blocks"))
    assert [row["text"].strip() for row in items(full, "blocks") if row["type"] == "page_number"] == ["7", "8"]
    assert any(row["pages"] == [1, 2] for row in items(result, "blocks"))
    assert any(c.synthetic for row in items(result, "blocks")
               for c in NativeOriginResolver(result.ledger).origins(result.origins[row["id"]].span))


def test_uncertain_residual_is_kept_even_if_its_view_has_an_accessory_role():
    view = classify_editorial(rebuild(page(1, [body_row("Intervallo incerto da conservare", 100)])))
    element, = view.elements
    projection = replace(view.source.projection, uncertain=(UncertainResidual(
        NativeInterval(1, 2, 9), ("unconfirmed",), ("fixture",)),))
    view = replace(view, source=replace(view.source, projection=projection),
                   elements=(replace(element, role="running_header"),))
    row, = items(batches(view), "blocks")
    assert row["text"] == view.text(element)


def test_unlinked_notes_are_sent_once_with_no_invented_references():
    view = view_fixture("no_link")
    result = batches(view)
    assert len(items(result, "notes")) == 1
    assert not any("refs" in row for row in items(result, "blocks"))
    assert len(decoded(result)) == 1
    note, = (e for e in view.elements if e.role == "note")
    dedicated, = decoded(batches(replace(view, elements=(note,))))
    assert dedicated["blocks"] == [] and dedicated["notes"] == items(result, "notes")


def test_partial_note_only_uses_its_owned_prefix_and_keeps_verified_reference():
    pages = native_case("uncertain_tail")
    source = reconstruct_projected(editorial(pages, detect_notes(pages)), contexts(pages), layout=True)
    view = classify_editorial(source)
    result = batches(view)
    note, = items(result, "notes")
    tail, = [r.text for r in pages[0].lines if r.block == 11]
    assert note["partial"] is True and tail not in note["text"]
    assert tail in "".join(row["text"] for row in items(result, "blocks"))
    assert any(note["id"] in row.get("refs", []) for row in items(result, "blocks"))
    origin = result.origins[note["id"]]
    assert validate_ledger(result.ledger, expected={origin.span.unit: note["text"]})["standard_outputs_checked"] == 1


def test_repeated_reference_deduplicates_within_batch_and_reuses_id_across_batches():
    view = view_fixture("repeated_references")
    together = batches(view)
    assert len(items(together, "notes")) == 1
    both, other, note = view.elements
    split = both.paragraph.text.index("Un altro")
    first = replace(both, output_range=(0, split))
    second = replace(both, id="second-reference", output_range=(split, len(both.paragraph.text)))
    separated = batches(replace(view, elements=(first, second, other, note)), characters=80)
    reference_batches = [d for d in decoded(separated) if any("refs" in b for b in d["blocks"])]
    assert len(reference_batches) == 2
    assert reference_batches[0]["notes"] == reference_batches[1]["notes"]
    assert all(d["notes"][0]["id"] == d["blocks"][0]["refs"][0] for d in reference_batches)


def test_multipage_note_has_exact_intervals_and_synthetic_join():
    result = batches(view_fixture("two_pages"))
    note, = items(result, "notes")
    assert note["pages"] == [1, 2]
    assert "\n" not in note["text"]
    spans = NativeOriginResolver(result.ledger).origins(result.origins[note["id"]].span)
    joined, = [c for c in spans if c.synthetic]
    assert len(joined.context) == 2 and note["text"][joined.output.start:joined.output.end] == " "
    assert [n.page for c in spans for n in c.native] == [1, 2]


def test_fragmentation_preserves_existing_body_dehyphenation():
    first, second = flow_pages(WRAP + " inter\u00ad", "pagina continua lo stesso discorso")
    view = classify_editorial(rebuild(first, second))
    expected = [view.text(e) for e in view.elements if e.role != "page_number"]
    result = batches(view, characters=70)
    assert "".join(row["text"] for row in items(result, "blocks")) == "".join(expected)
    assert any(op.kind == "cross_page_discretionary_hyphen" for op in result.ledger.operations)


def test_long_block_fragments_preserve_unicode_text_and_repeated_offsets():
    repeat = 'e\u0300🇮🇹👩\u200d💻 «é». '
    view = classify_editorial(rebuild(page(1, [body_row(repeat * 18, 100)])))
    output = batches(view, characters=25, max_bytes=139)
    fragments = items(output, "blocks")
    original = view.text(view.elements[0])
    assert len(fragments) > 4
    assert "".join(f["text"] for f in fragments) == original
    assert len({f["id"] for f in fragments}) == len(fragments)
    assert sum(f["text"].count("👩\u200d💻") for f in fragments) == 18
    assert sum(f["text"].count("e\u0300") for f in fragments) == 18
    assert sum(f["text"].count("🇮🇹") for f in fragments) == 18
    assert all(len(b.payload) <= 139 for b in output.batches)
    for f in fragments:
        span = output.ledger_range(f["id"], 0, len(f["text"]))
        assert original[span.start:span.end] == f["text"]
    with pytest.raises(ValueError, match="outside"):
        output.ledger_range(fragments[0]["id"], 0, len(original) + 1)


def test_oversized_linked_note_retains_distinct_fragments_and_real_reference():
    view = view_fixture("multiparagraph")
    result = batches(view, characters=44, max_bytes=165)
    notes = items(result, "notes")
    ids = [n["id"] for n in notes]
    assert len(notes) >= 2 and ids == list(dict.fromkeys(ids))
    assert any(not d["blocks"] and d.get("notes") for d in decoded(result))
    assert all(n["fragment"] is True and "partial" not in n for n in notes)
    assert_local_refs(result)
    assert set(chain.from_iterable(b.get("refs", ()) for b in items(result, "blocks"))) == {"n1"}
    assert all(result.origins[key].note_id == "n1" for key in ids)
    element, = [e for e in view.elements if e.role == "note"]
    recovered = "".join(n["text"] for n in sorted(notes, key=lambda n: result.origins[n["id"]].span.start))
    assert recovered == view.text(element).replace("\n", " ")


def assert_local_refs(output):
    for batch in decoded(output):
        ids = {n["id"] for n in batch.get("notes", ())}
        assert all(set(b.get("refs", ())) <= ids for b in batch["blocks"])


def sized_linked_view(body, note, *, before=None):
    _, facts = build("simple")
    native, context = page(1, [*([body_row(before, 70)] if before else []), body_row(body, 100),
                              (note, 60, 600, 540, 0)], (0,) if before else ())
    body_line, note_line = native.lines[-2:]
    content = placement(note_line)
    label = placement(note_line,0,1)
    old_note, = facts.notes
    old_ref, = facts.references
    note = replace(old_note, original_text=note, label_placement=label, content=(content,),
                   evidence=old_note.evidence+("near_horizontal_separator",),
                   segments=(replace(old_note.segments[0], lines=(content,)),))
    marker = placement(body_line,len(body)-1,len(body))
    reference = replace(old_ref, visible_label=marker, insertion_offset=marker.native_range[0], context=body)
    projection = editorial((native,), replace(facts, notes=(note,), references=(reference,)))
    return classify_editorial(reconstruct_projected(projection,(context,),layout=True))


def test_ordinary_paragraph_and_note_may_exceed_soft_character_target_together():
    body = ("Paragrafo con testo continuo. " * 380)[:10999] + "1"
    note = "1 " + ("Nota con testo completo. " * 90)[:1998]
    view = sized_linked_view(body,note)
    output = batches(view)
    assert_local_refs(output)
    [bundle] = [d for d in decoded(output) if any(b.get("refs") for b in d["blocks"])]
    assert [b["text"].strip() for b in bundle["blocks"]] == [body]
    assert [n["text"] for n in bundle["notes"]] == [note]
    assert sum(len(r["text"]) for r in bundle["blocks"]+bundle["notes"]) >= 13000


def test_linked_note_moves_with_block_when_only_block_fits_current_batch():
    view = sized_linked_view("Un richiamo ben visibile1", "1 Una nota associata al testo.",
                             before="Una breve parte precedente senza richiami.")
    output = batches(view, characters=70)
    assert_local_refs(output)
    first, second = decoded(output)
    assert "precedente" in first["blocks"][0]["text"] and "notes" not in first
    assert second["blocks"][0]["refs"] == [second["notes"][0]["id"]]


def test_all_references_on_one_block_have_local_notes_with_byte_pressure():
    output = batches(view_fixture("multiple"), characters=65, max_bytes=160)
    assert_local_refs(output)
    assert {n for b in items(output,"blocks") for n in b.get("refs",())} == {"n1","n2"}
    bigger = batches(view_fixture("multiple"), characters=1000)
    assert any(b["refs"] == ["n1","n2"] for b in items(bigger,"blocks") if "refs" in b)


def test_linked_marker_with_note_metadata_cannot_fit_impossible_byte_ceiling():
    with pytest.raises(ValueError, match="indivisible"):
        batches(view_fixture("multiparagraph"), characters=44, max_bytes=128)


def test_packing_fragment_does_not_replace_editorial_partial_flag():
    view = view_fixture("multiparagraph")
    altered = replace(view, elements=tuple(replace(e,incomplete=True) if e.role=="note" else e for e in view.elements))
    output = batches(altered, characters=44, max_bytes=175)
    assert_local_refs(output)
    notes = items(output,"notes")
    assert len(notes) >= 2 and all(n["fragment"] and n["partial"] for n in notes)


def test_heading_moves_into_next_batch_with_its_following_block():
    view = classify_editorial(rebuild(page(1, [body_row("A" * 22, 100), body_row("Titolo", 130),
                                               body_row("Corpo della sezione", 160)], (0, 1))))
    assert len(view.elements) == 3
    view = replace(view, elements=tuple(replace(e, role="heading" if i == 1 else "paragraph")
                                        for i,e in enumerate(view.elements)))
    sends = decoded(batches(view, characters=32))
    assert [[b["type"] for b in batch["blocks"]] for batch in sends] == [["paragraph"], ["heading", "paragraph"]]


def test_impossible_byte_limit_fails_even_when_cluster_is_indivisible():
    view = classify_editorial(rebuild(page(1, [body_row("a" + "\u0301" * 80, 100)])))
    with pytest.raises(ValueError, match="indivisible"):
        batches(view, characters=8, max_bytes=120)
    assert len(items(batches(view, characters=8), "blocks")) == 1
