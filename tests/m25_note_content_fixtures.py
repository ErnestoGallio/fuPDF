"""M25.2a.1 generated integration cases, no dependency on the real corpus."""
from pathlib import Path


def create(root: Path) -> None:
    import pymupdf
    from pdf_annotator.domain.note_detection import detect_notes
    from pdf_annotator.worker.note_evidence import extract_note_evidence

    root.mkdir(parents=True, exist_ok=True)

    def page(doc, label="1", *, body=True):
        p = doc.new_page(width=600, height=800)
        if body:
            for row in range(5):
                value = "Questo testo principale contiene un riferimento."
                p.insert_text((50,100+18*row), value, fontsize=12)
                if row==0 and label:
                    p.insert_text((50+pymupdf.get_text_length(value,fontsize=12),96),label,fontsize=7)
        p.insert_text((550,770),str(doc.page_count),fontsize=11)
        return p

    def start(p, label, text, y=600):
        p.insert_text((50,y-3),label,fontsize=6)
        p.insert_text((50+pymupdf.get_text_length(label,fontsize=6),y)," "+text,fontsize=9)

    def row(p,text,y=612):
        p.insert_text((50,y),text,fontsize=9)

    def save(name, build):
        path=root/(name+".pdf")
        with pymupdf.open() as doc:
            build(doc)
            doc.save(path)
        with pymupdf.open(path) as doc:
            evidence=tuple(extract_note_evidence(doc,i) for i in range(doc.page_count))
        (root/(name+".json")).write_text(detect_notes(evidence).json(evidence),encoding="utf-8")

    def author(doc):
        p=page(doc)
        start(p,"1","Riferimenti di A. Autore, B. Autore,")
        row(p,"D. Scrittrice, Titolo del volume, editore.")
    save("author_initial",author)

    def numbered(doc):
        p=page(doc)
        start(p,"1","La disposizione stabilisce: «1. Una prima regola.")
        row(p,"2. Una seconda regola con diverse parole.")
        row(p,"Una continuazione della seconda regola.",624)
        row(p,"3. La terza regola chiude la citazione». ",636)
    save("internal_numbering",numbered)

    def consecutive(doc):
        p=page(doc,"1")
        start(p,"1","Questa citazione resta aperta: «testo")
        # A real new raised marker wins over an unclosed quotation.
        start(p,"2","Questa e una seconda nota autentica.",624)
    save("consecutive_notes",consecutive)

    def paragraphs(doc):
        p=page(doc)
        start(p,"1","Primo paragrafo breve.")
        row(p,"Secondo paragrafo piu lungo con spiegazioni ulteriori.")
        row(p,"La stessa spiegazione termina qui.",624)
    save("same_leading_paragraphs",paragraphs)

    def continuation(doc, next_note=False, next_body=True):
        p=page(doc)
        start(p,"1","Questa nota inizia con diverse parole e prosegue")
        p=page(doc,"2" if next_note else "",body=next_body)
        row(p,"nella regione delle note sulla pagina successiva.",600)
        if next_note:
            start(p,"2","Una nuova nota distinta e correttamente delimitata.",636)
    save("continuation",lambda d: continuation(d))
    save("continuation_before_new_note",lambda d: continuation(d,True))
    save("ambiguous_continuation",lambda d: continuation(d,next_body=False))

    def top_prose(doc):
        p=page(doc)
        start(p,"1","Una nota che rimane chiaramente incompiuta")
        p=page(doc,"")
        p.insert_text((50,50),"Questo inizio di pagina appartiene al corpo del testo.",fontsize=12)
    save("top_page_body",top_prose)

    def no_notes(doc):
        page(doc,"")
    save("no_notes",no_notes)

    def restart(doc):
        p=page(doc)
        p.insert_text((50,50),"Capitolo 1",fontsize=16)
        start(p,"1","Una nota finisce correttamente.")
        p=page(doc)
        p.insert_text((50,50),"Capitolo 2",fontsize=16)
        start(p,"1","La numerazione riparte con una nuova identita.")
    save("chapter_restart",restart)

    def gap(doc):
        p=page(doc)
        start(p,"1","Un contenuto con una parte mancante")
        row(p,"Questo testo compatibile dopo un ampio salto resta incerto.",660)
    save("uncertain_gap",gap)

    def three_pages(doc):
        p=page(doc)
        start(p,"1","Una nota comincia e continua")
        p=page(doc,"")
        row(p,"su una seconda pagina e ancora prosegue",600)
        p=page(doc,"")
        row(p,"sulla terza pagina dove termina.",600)
    save("three_page_continuation",three_pages)

    def end_of_document(doc):
        p=page(doc)
        start(p,"1","Il documento termina con una nota senza conclusione")
    save("unfinished_document",end_of_document)

    def unproved(doc):
        p=doc.new_page(width=600,height=800)
        p.insert_text((50,100),"Questo corpo principale contiene molte parole.",fontsize=12)
        start(p,"1","Una nota sembra conclusa.")
    save("unproved_complete",unproved)

    def body_quote(doc):
        p=page(doc,"")
        row(p,"a) Questa citazione in corpo ridotto resta aperta",600)
        p=page(doc,"")
        row(p,"segue un altro passaggio della citazione nel corpo.",600)
    save("body_quote_not_continuation",body_quote)

    def legal_number(doc):
        p=page(doc)
        start(p,"1","Si veda il testo del decreto legislativo n.")
        row(p,"731 recante alcune disposizioni di carattere generale.")
        start(p,"2","Una nota autentica successiva resta distinta.",636)
    save("numeric_citation",legal_number)


if __name__=="__main__":
    import sys
    create(Path(sys.argv[1]))
