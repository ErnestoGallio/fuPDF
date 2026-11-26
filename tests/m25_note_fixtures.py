"""Controlled native PDFs. Run in a standalone PDF-owning process."""

from pathlib import Path


def create(output: Path, *, diagnostics: bool = False) -> None:
    import pymupdf
    from pdf_annotator.domain.note_detection import detect_notes
    from pdf_annotator.worker.note_evidence import extract_note_evidence
    from pdf_annotator.worker.structured_text import extract_page
    import json

    output.mkdir(parents=True, exist_ok=True)

    def body(page, labels=("1",), x=50, y=100):
        for index in range(5):
            text = "Questo testo principale contiene diverse parole."
            page.insert_text((x, y + 18 * index), text, fontsize=12)
            if index < len(labels):
                page.insert_text((x + pymupdf.get_text_length(text, fontsize=12), y + 18 * index - 4),
                                 labels[index], fontsize=7)

    def note(page, text="1 Prima nota esplicativa con testo originale.", x=50, y=600, separator=True):
        if separator:
            page.draw_line((x, y - 20), (x + 120, y - 20))
        page.insert_text((x, y), text, fontsize=9)

    preservation = {}

    def save(name, build):
        path = output / (name + ".pdf")
        with pymupdf.open() as doc:
            build(doc)
            doc.save(path)
        if diagnostics:
            with pymupdf.open(path) as doc:
                before_m24 = tuple(extract_page(doc, i) for i in range(doc.page_count))
                before_objects = tuple(doc.xref_object(i) for i in range(1, doc.xref_length()))
                before_rotation = tuple(page.rotation for page in doc)
                assert not doc.is_dirty
                pages = tuple(extract_note_evidence(doc, i) for i in range(doc.page_count))
                assert not doc.is_dirty
                assert tuple(page.rotation for page in doc) == before_rotation
                assert tuple(doc.xref_object(i) for i in range(1, doc.xref_length())) == before_objects
                assert tuple(extract_page(doc, i) for i in range(doc.page_count)) == before_m24
                preservation[name] = {"pdf_objects_unchanged": True, "m24_unchanged": True,
                                      "rotations_unchanged": True, "document_clean": True}
            (output / (name + ".json")).write_text(detect_notes(pages).json(pages), encoding="utf-8")

    def simple(doc):
        page = doc.new_page(width=650, height=800)
        body(page)
        note(page)
        page.add_text_annot((500, 500), "ANNOTATION_ONLY_SENTINEL")

    save("simple", simple)

    def two(doc):
        page = doc.new_page(width=650, height=800)
        body(page, ("1", "2", "1"))
        note(page)
        note(page, "2 Seconda nota esplicativa distinta.", y=640, separator=False)

    save("two_notes", two)

    def multiline(doc):
        page = doc.new_page(width=650, height=800)
        body(page)
        note(page)
        page.insert_text((50, 612), "Continuazione della stessa nota su altra riga.", fontsize=9)

    save("multiline", multiline)

    def paragraphs(doc):
        multiline(doc)
        doc[-1].insert_text((60, 636), "Secondo paragrafo appartenente alla stessa nota.", fontsize=9)

    save("multiple_paragraphs", paragraphs)
    save("superscript", simple)

    def no_notes(doc):
        page = doc.new_page(width=650, height=800)
        body(page, ())
        page.insert_text((310, 760), "1", fontsize=9)
        page.insert_text((50, 500), "Figura 1. Una didascalia in corpo ridotto.", fontsize=9)
        page.insert_text((50, 540), "1. Un normale elemento di elenco numerato.", fontsize=12)

    save("page_number", no_notes)
    save("no_notes", no_notes)

    def endnotes(doc):
        page = doc.new_page(width=650, height=800)
        page.insert_text((50, 60), "Capitolo 1", fontsize=16)
        body(page, ("1", "2"))
        page = doc.new_page(width=650, height=800)
        page.insert_text((50, 60), "Note", fontsize=14)
        page.insert_text((50, 100), "1 Prima nota finale del capitolo.", fontsize=12)
        page.insert_text((50, 130), "2 Seconda nota finale del capitolo.", fontsize=12)

    save("chapter_endnotes", endnotes)

    def restart(doc):
        endnotes(doc)
        page = doc.new_page(width=650, height=800)
        page.insert_text((50, 60), "Capitolo 2", fontsize=16)
        body(page, ("1",))
        page = doc.new_page(width=650, height=800)
        page.insert_text((50, 60), "Note", fontsize=14)
        page.insert_text((50, 100), "1 Prima nota finale del secondo capitolo.", fontsize=12)

    save("numbering_restart", restart)

    def ambiguous(doc):
        simple(doc)
        note(doc[-1], "1 Altra nota con la stessa etichetta visibile.", y=640, separator=False)

    save("ambiguous_reference", ambiguous)

    def orphan(doc):
        page = doc.new_page(width=650, height=800)
        body(page, ())
        note(page, separator=False, y=300)

    save("orphan_midpage", orphan)

    def columns(doc):
        page = doc.new_page(width=800, height=800)
        # Right column comes first in the native stream, deliberately.
        body(page, ("2",), x=410)
        note(page, "2 Destra: nota della colonna.", x=410, y=330)
        body(page, ("1",), x=40)
        note(page, "1 Sinistra: nota della colonna.", x=40, y=400)

    save("columns_native_order", columns)

    def exponent(doc):
        page = doc.new_page(width=650, height=800)
        body(page, ())
        page.insert_text((50, 220), "Formula x", fontsize=12)
        page.insert_text((101, 216), "2", fontsize=7)
        page.insert_text((107, 220), " = 4", fontsize=12)
        note(page, "2 Una nota che non autorizza legami matematici.")

    save("math_exponent", exponent)

    def title(doc):
        page = doc.new_page(width=650, height=800)
        body(page, ())
        page.insert_text((50, 300), "Note", fontsize=14)
        page.insert_text((50, 330), "Testo normale senza successioni numerate.", fontsize=12)

    save("title_only", title)

    def bibliography(doc):
        page = doc.new_page(width=650, height=800)
        page.insert_text((50, 60), "Note", fontsize=14)
        page.insert_text((50, 100), "1 Autore, Titolo, DOI 10.1000/example.", fontsize=10)
        page.insert_text((50, 130), "2 Autore, Altro titolo, ISBN 123456.", fontsize=10)

    save("bibliography_ambiguity", bibliography)

    def unscoped(doc):
        endnotes(doc)
        # Remove the explicit chapter signal by creating a separate example.
        doc.delete_pages(0, doc.page_count - 1)
        page = doc.new_page(width=650, height=800)
        body(page)
        for index in range(2):
            page = doc.new_page(width=650, height=800)
            page.insert_text((50, 60), "Note", fontsize=14)
            page.insert_text((50, 100), "1 Nota finale con ambito non dimostrato.", fontsize=10)

    save("unscoped_restart", unscoped)

    def symbols(doc):
        page = doc.new_page(width=650, height=800)
        body(page, ("*",))
        note(page, "* Nota contrassegnata da un simbolo.")

    save("symbol_label", symbols)

    for name, label, prefix in (("letter_label", "a", "a)"), ("roman_label", "iv", "iv."),
                                ("bracket_label", "[1]", "[1]"),
                                ("parenthesis_label", "(1)", "(1)"),
                                ("unicode_superscript", "¹", "1")):
        def labeled(doc, label=label, prefix=prefix):
            page = doc.new_page(width=650, height=800)
            body(page, (label,))
            note(page, prefix + " Nota con etichetta alternativa.")
        save(name, labeled)

    def repeated_footer(doc):
        for _ in range(2):
            page = doc.new_page(width=650, height=800)
            body(page, ())
            note(page, "1 Copyright informazione ripetuta nel footer.", separator=False)

    save("repeated_footer", repeated_footer)

    def bare_words(doc):
        page = doc.new_page(width=650, height=800)
        body(page, ())
        for index, value in enumerate(("il punteggio della prova", "di primo grado",
                                       "i messaggi sullo schermo", "e altre parole normali")):
            note(page, value, y=500 + 30 * index, separator=False)

    save("bare_words", bare_words)

    def numbered_exercises(doc):
        page = doc.new_page(width=650, height=800)
        body(page, ())
        for index in range(3):
            note(page, f"{index + 1}. Una voce numerata di esercizio.", y=500 + 25 * index, separator=False)

    save("numbered_exercises", numbered_exercises)

    for rotation in (0, 90, 180, 270):
        def rotated(doc, rotation=rotation):
            simple(doc)
            page = doc[-1]
            page.set_cropbox(pymupdf.Rect(20, 30, 630, 790))
            page.set_rotation(rotation)
        save(f"crop_rotation_{rotation}", rotated)

    if diagnostics:
        (output / "preservation.json").write_text(json.dumps(preservation, indent=2), encoding="utf-8")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--diagnostics", action="store_true")
    args = parser.parse_args()
    create(args.output, diagnostics=args.diagnostics)
