"""Editorial link evidence, generated independently of the real PDFs."""
from pathlib import Path


def create(root: Path) -> None:
    import pymupdf
    from pdf_annotator.domain.note_detection import detect_notes
    from pdf_annotator.worker.note_evidence import extract_note_evidence

    root.mkdir(parents=True, exist_ok=True)

    def page(doc):
        p=doc.new_page(width=650,height=800)
        p.insert_text((600,770),str(len(doc)),fontsize=11)
        return p

    def body(p,text,label="",y=100,raised=True):
        p.insert_text((50,y),text,fontsize=12)
        if label:
            p.insert_text((50+pymupdf.get_text_length(text,fontsize=12),y-4 if raised else y),
                          label,fontsize=7 if raised else 12)

    def note(p,label="1",text="Una spiegazione editoriale ordinaria.",y=600):
        p.insert_text((50,y-3),label,fontsize=6)
        p.insert_text((50+pymupdf.get_text_length(label,fontsize=6),y)," "+text,fontsize=9)

    def save(name,build):
        path=root/(name+".pdf")
        with pymupdf.open() as doc:
            build(doc)
            doc.save(path)
        with pymupdf.open(path) as doc:
            pages=tuple(extract_note_evidence(doc,i) for i in range(len(doc)))
        (root/(name+".json")).write_text(detect_notes(pages).json(pages),encoding="utf-8")

    def year(doc):
        p=page(doc)
        body(p,"Il provvedimento fu discusso nel 1987","3")
        note(p,"3")
    save("year_marker",year)

    def legal(doc):
        p=page(doc)
        body(p,"Il decreto legislativo n. 42/2006","5")
        note(p,"5","Una citazione normativa della legge 42/2006: chiarimenti.")
    save("legal_marker",legal)

    def math(doc):
        p=page(doc)
        body(p,"Il quadrato del numero si calcola come x","2")
        body(p," = 4",y=140)
        note(p,"2")
    save("true_exponent",math)

    def numerical_math(doc):
        p=page(doc)
        body(p,"Il calcolo della potenza del 1987","3")
        note(p,"3")
    save("year_shaped_power",numerical_math)

    def orphan(doc):
        p=page(doc)
        body(p,"Il provvedimento fu discusso nel 1987","3")
        note(p,"8")
    save("unmatched_superscript",orphan)

    def bibliography(doc):
        p=page(doc)
        body(p,"Questo contributo descrive alcuni fatti rilevanti","1")
        note(p,"1","A. Studioso, Titolo di un libro, 2011; pp. 20 e ss.")
    save("bibliographic_footnote",bibliography)

    def bibliography_entry(doc):
        p=page(doc)
        body(p,"Questo testo introduce una raccolta di fonti.")
        p.insert_text((50,400),"Bibliografia",fontsize=14)
        note(p,"1","A. Studioso, Titolo di un libro, 2011; pp. 20 e ss.")
        note(p,"2","B. Studiosa, Un secondo volume, 2004; pp. 40 e ss.",630)
    save("standalone_bibliography",bibliography_entry)

    def restart(doc):
        for number in (1,2):
            p=page(doc)
            p.insert_text((50,50),f"Capitolo {number}",fontsize=16)
            body(p,"Questo testo contiene una citazione nel 1987","1")
            note(p,"1",f"A. Studioso, Titolo del capitolo {number}, 2011; pp. 20 e ss.")
    save("chapter_restarts",restart)

    def late_heading(doc):
        for number in (1,2):
            p=page(doc)
            body(p,"Questo testo contiene un richiamo editoriale","1")
            p.insert_text((50,50),f"Capitolo {number}",fontsize=16)
            note(p,"1",f"Una spiegazione distinta per il capitolo {number}.")
    save("late_native_heading",late_heading)

    def duplicate(doc):
        p=page(doc)
        body(p,"Il provvedimento fu discusso nel 1987","1")
        note(p,"1","Una prima nota con etichetta ripetuta.")
        note(p,"1","Una seconda nota con etichetta ripetuta.",640)
    save("two_equal_labels",duplicate)

    def multiple(doc):
        p=page(doc)
        body(p,"Questo testo contiene un richiamo editoriale","1")
        body(p,"Anche questo passaggio ripete lo stesso richiamo","1",y=118)
        note(p)
    save("repeated_references",multiple)

    def short(doc,adjacent=True):
        p=page(doc)
        body(p,"Il ragionamento prosegue lungo una riga con molte parole")
        body(p,"due parole","1",y=118 if adjacent else 300)
        note(p)
    save("short_context",short)
    save("disconnected_short_context",lambda d:short(d,False))
    save("genuinely_ambiguous",duplicate)

    def no_notes(doc):
        p=page(doc)
        body(p,"Il testo contiene gli anni 1987 e 2006.")
        body(p,"La legge n. 42/2006 contiene alcuni numeri.",y=118)
    save("no_notes",no_notes)

    def unraised(doc):
        p=page(doc)
        body(p,"Il provvedimento risale al 1987","3",raised=False)
        note(p,"3")
    save("ordinary_baseline_number",unraised)

    def no_semantic_context(doc):
        p=page(doc)
        body(p,"Questo valore astratto viene descritto come 1987","3")
        note(p,"3")
    save("numeric_suffix_without_citation_context",no_semantic_context)

    def reference_sentence(doc):
        p=page(doc)
        body(p,"References to previous sections are useful","1")
        note(p,"1","A. Studioso, Titolo di un libro, 2011; pp. 20 e ss.")
    save("ordinary_reference_sentence",reference_sentence)


if __name__=="__main__":
    import sys
    create(Path(sys.argv[1]))
