"""Native-domain boundary fixtures independent of editorial corpus labels/pages."""
from dataclasses import replace

from pdf_annotator.domain.note_evidence import NativeLine,NativeSpan,PageEvidence


CASES=("bibliographic_wrap","dotted_initial","roman_page","final_bibliography","short_continuation",
       "short_new_note","consecutive_notes","multipage","changed_indent","internal_list","similar_body",
       "false_competitor","uncertain_tail","possible_residual_tail","no_notes","repeated_numbering",
       "genuine_letter_note","different_font","outside_lane","separate_bibliography")


def native_case(name):
    assert name in CASES
    body_labels=("17","18") if name in ("short_new_note","consecutive_notes") else ("17","Q") if name=="genuine_letter_note" else ("17",)
    rows=[]
    def row(page,block,line,text,y,size=9,*,marker=None,x=50,font="Times"):
        spans=(NativeSpan(0,len(marker),6,font,1,y-3),NativeSpan(len(marker),len(text),size,font,0,y)) if marker else (
            NativeSpan(0,len(text),size,font,0,y),)
        advance=min(size*.48,450/max(1,len(text)))
        quads=tuple(((x+i*advance,y-10),(x+(i+1)*advance,y-10),
                     (x+i*advance,y+2),(x+(i+1)*advance,y+2)) for i in range(len(text)))
        rows.append(NativeLine(page,block,line,text,(x,y-10,x+len(text)*advance,y+2),size,spans,quads,0))
    count=2 if name in ("multipage","changed_indent") else 1
    for page in range(1,count+1):
        for i in range(5):
            label=body_labels[i] if page==1 and i<len(body_labels) else None
            text="Questo testo principale contiene molte parole e un richiamo"+(label or ".")
            row(page,i,0,text,100+18*i,12)
            if label:
                l=rows[-1]; a=len(text)-len(label)
                rows[-1]=replace(l,spans=(NativeSpan(0,a,12,"Times",0,100+18*i),
                    NativeSpan(a,len(text),7,"Times",1,96+18*i)))
        if name=="no_notes": continue
        if page==2:
            row(2,10,0,"nella regione delle note dove si conclude il riferimento.",600,x=58 if name=="changed_indent" else 50)
            continue
        first="17 Si veda il riferimento bibliografico in"
        if name in ("roman_page","false_competitor","short_continuation"):
            first="17 A. Autrice, Titolo del volume, Editore, Roma 2009,"
        if name=="dotted_initial": first="17 Si confrontino A. Autrice, B. Autore;"
        if name=="final_bibliography": first="17 Per il riferimento completo see"
        if name=="internal_list": first="17 La disposizione contiene un elenco: «1. Una prima regola."
        if name in ("uncertain_tail","possible_residual_tail","similar_body","different_font","outside_lane","separate_bibliography"):
            first="17 Una nota apparentemente conclusa."
        if name in ("multipage","changed_indent"): first="17 Una nota con diverse parole che prosegue"
        row(1,10,0,first,600,marker="17")
        if name in ("bibliographic_wrap","final_bibliography","dotted_initial"):
            row(1,10,1,"Q. Scrittrice, Titolo del volume, Editore, Milano 2011.",612)
            row(1,10,2,"Ulteriori dettagli della stessa citazione bibliografica.",624)
        elif name in ("roman_page","false_competitor"):
            row(1,10,1,"p. XIV.",612)
            row(1,11,0,"18 Una nota successiva autentica.",636,marker="18")
        elif name=="short_continuation": row(1,10,1,"pp. 8.",612)
        elif name in ("short_new_note","consecutive_notes"):
            row(1,11,0,"18 Breve nota autentica.",624,marker="18")
        elif name=="internal_list":
            row(1,10,1,"2. Un secondo elemento con parole esplicative.",612)
            row(1,10,2,"3. Il terzo elemento chiude la citazione».",624)
        elif name=="genuine_letter_note": row(1,11,0,"Q. Scrittrice, una nota alfabetica distinta.",612,marker="Q")
        elif name=="repeated_numbering": row(1,11,0,"17 Una diversa nota con numerazione ripetuta.",624,marker="17")
        elif name=="similar_body": row(1,11,0,"Figura 6. Questa didascalia appartiene al corpo.",612,font="Other")
        elif name=="different_font": row(1,11,0,"Q. Un passaggio autonomo con font differente.",612,font="Other")
        elif name=="outside_lane": row(1,11,0,"Q. Un testo indipendente nella colonna laterale.",612,x=350)
        elif name=="separate_bibliography":
            row(1,11,0,"Bibliografia",624,12)
            row(1,12,0,"Q. Scrittrice, Volume bibliografico autonomo.",640)
        elif name=="uncertain_tail": row(1,11,0,"Z. Una voce non sufficientemente delimitata.",612)
        elif name=="possible_residual_tail": row(1,11,0,"Una coda non attribuita.",660)
    pages=[]
    for page in range(1,count+1):
        selected=[l for l in rows if l.page==page]
        # Native footer precedes page text in some real PDFs; retain that order.
        row(page,99,0,str(page),770,11)
        selected=[rows[-1],*selected]
        cursor=0; bound=[]
        for l in selected:
            bound.append(replace(l,native_start=cursor)); cursor+=len(l.text)+1
        pages.append(PageEvidence(page,600,800,"".join(l.text+"\n" for l in bound),tuple(bound)))
    return tuple(pages)
