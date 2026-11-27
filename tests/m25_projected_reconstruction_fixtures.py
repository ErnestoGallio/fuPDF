"""Native-domain integration cases; reuse M25.2b.1 DTO fixtures and policy."""
from dataclasses import replace

from pdf_annotator.domain.note_evidence import NativeLine,NativeSpan,placement
from pdf_annotator.domain.note_projection import project_notes
from pdf_annotator.domain.normalization_ledger import NativeLineOrigin,NativeTextSource
from pdf_annotator.domain.projected_boundaries import NativeM24Context
from tests.m25_note_projection_fixtures import build


def case(name):
    aliases={"none":"no_notes","simple":"simple","two":"multiple","paragraphs":"multiparagraph",
        "multipage":"two_pages","three_pages":"three_pages","tail_carry":"two_pages","head_carry":"two_pages",
        "new_after_continuation":"continuation_before_new","isolated":"simple","blank_rows":"simple",
        "internal":"simple","hyphen":"simple","superscript":"unicode","multiple_refs":"repeated_references",
        "excluded":"ambiguous","partial":"partial","unicode":"unicode","crlf":"newlines",
        "confirmed":"two_pages","uncertain":"two_pages","same_text":"simple",
        "note_only_page":"three_pages","intervening_page":"multiple","no_separator":"simple",
        "protected_excluded_whitespace":"multiple","crlf_confirmed":"two_pages"}
    pages,diag=build(aliases[name])
    if name=="intervening_page":
        p=pages[0]
        n2=diag.notes[1]
        moved={x.block for x in n2.content}|{r.visible_label.block for r in diag.references if r.note_candidates==("n2",)}
        first=tuple(l for l in p.lines if l.block not in moved and l.size!=11)
        last=tuple(replace(l,page=3,text="continua con altre parole e il richiamo2" if l.size==12 else l.text)
                   for l in p.lines if l.block in moved)
        middle=replace(first[0],page=2,block=90,text="continua sulla pagina intermedia priva di note")
        pages=(replace(p,lines=first),replace(p,page=2,lines=(middle,)),replace(p,page=3,lines=last))
        def move(loc): return replace(loc,page=3)
        n2=replace(n2,page=3,label_placement=move(n2.label_placement),content=tuple(move(x) for x in n2.content),
                   segments=tuple(replace(s,page=3,lines=tuple(move(x) for x in s.lines)) for s in n2.segments))
        diag=replace(diag,notes=(diag.notes[0],n2),references=tuple(replace(r,page=3,visible_label=move(r.visible_label))
            if r.note_candidates==("n2",) else r for r in diag.references))
    updated=[]
    carry=name in ("tail_carry","head_carry","three_pages","confirmed","uncertain","note_only_page","crlf_confirmed")
    for p in pages:
        lines=list(p.lines)
        if name=="protected_excluded_whitespace":
            second=next(l for l in lines if l.text.startswith("2 Una"))
            first=next(l for l in lines if l.text.startswith("1 Una"))
            blank=NativeLine(1,91,0,"   ",(50,660,70,672),9,(),(None,)*3,0)
            lines=[l for l in lines if l not in (first,second) and l.size!=11]+[second,blank,first]
        if carry or name in ("isolated","blank_rows","internal","hyphen","no_separator"):
            lines=[l for l in lines if not (l.size==11 and l.text.strip().isdigit())]
        if carry:
            for i,l in enumerate(lines):
                if l.size==12:
                    text="Questo ragionamento prosegue con il richiamo1" if p.page==1 else "continua nella pagina seguente con ulteriori parole"
                    if name=="uncertain" and p.page==2: text="Questo apre invece un paragrafo diverso"
                    lines[i]=replace(l,text=text)
        if name=="head_carry" and p.page==2:
            lines=[l for l in lines if l.size==9]+[l for l in lines if l.size!=9]
        if name=="note_only_page" and p.page==2:
            lines=[l for l in lines if l.size==9]
        if name in ("internal","hyphen","same_text","no_separator"):
            if name=="hyphen":
                lines[0]=replace(lines[0],text="Il richiamo1 accompagna la parola ana-")
            text="lizzare sarebbe un accostamento pericoloso" if name=="hyphen" else "continua un altro passaggio del corpo originale"
            if name=="same_text": text=next(l.text for l in lines if l.size==9)
            lines.append(NativeLine(p.page,80,0,text,(50,290,440,302),12,(),(None,)*len(text),0))
        if name=="blank_rows":
            blank=NativeLine(p.page,81,0,"   ",(50,500,70,512),12,(),(None,)*3,0)
            lines.insert(1,blank)
            lines.append(replace(blank,block=82,text="\t",quads=(None,)))
        cursor=0
        bound=[]
        separator="\r\n" if name in ("crlf","crlf_confirmed") else "" if name=="no_separator" else "\n"
        for l in lines:
            marker=next((r.original_text for r in diag.references if
                         (r.page,r.visible_label.block,r.visible_label.line)==(l.page,l.block,l.line)),None)
            if marker:
                pos=l.text.index(marker) # fixture authoring, never normalized-text alignment
                spans=(NativeSpan(0,pos,12,"Times",0,100),NativeSpan(pos,pos+len(marker),7,"Times",1,96),
                       NativeSpan(pos+len(marker),len(l.text),12,"Times",0,100))
            elif l.size==9 and l.text[:1].isdigit():
                spans=(NativeSpan(0,1,6,"Times",1,597),NativeSpan(1,len(l.text),9,"Times",0,600))
            else: spans=(NativeSpan(0,len(l.text),l.size,"Times",0,l.bbox[1]+10),)
            bound.append(replace(l,native_start=cursor,quads=(None,)*len(l.text),spans=spans))
            cursor+=len(l.text)+len(separator)
        updated.append(replace(p,lines=tuple(bound),native_text=separator.join(l.text for l in bound)+separator))
    source={(l.page,l.block,l.line):l for p in updated for l in p.lines}
    def full(loc): return placement(source[(loc.page,loc.block,loc.line)])
    notes=[]
    for n in diag.notes:
        content=tuple(full(x) for x in n.content)
        first=source[(n.label_placement.page,n.label_placement.block,n.label_placement.line)]
        notes.append(replace(n,original_text="\n".join(source[(x.page,x.block,x.line)].text for x in n.content),
            label_placement=placement(first,*n.label_placement.line_range),content=content,
            segments=tuple(replace(s,lines=tuple(full(x) for x in s.lines)) for s in n.segments)))
    refs=[]
    for r in diag.references:
        l=source[(r.page,r.visible_label.block,r.visible_label.line)]
        start=l.text.index(r.original_text)
        loc=placement(l,start,start+len(r.original_text))
        refs.append(replace(r,visible_label=loc,insertion_offset=loc.native_range[0],context=l.text))
    diag=replace(diag,notes=tuple(notes),references=tuple(refs))
    if name=="protected_excluded_whitespace":
        note=diag.notes[1]
        blank=placement(source[(1,91,0)])
        note=replace(note,status="ambiguous",content=note.content+(blank,),original_text=note.original_text+"\n   ",
                     segments=(replace(note.segments[0],lines=note.segments[0].lines+(blank,)),))
        diag=replace(diag,notes=(diag.notes[0],note))
    projection=project_notes(tuple(updated),diag)
    contexts=[]
    for p in updated:
        paragraphs=frozenset()
        if name in ("confirmed","crlf_confirmed") and p.page==1:
            l=next(l for l in p.lines if l.size==12)
            paragraphs=frozenset({l.native_start+len(l.text)+(name=="crlf_confirmed")})
        native=NativeTextSource(p.page,p.native_text,tuple(NativeLineOrigin(l.block,l.line,l.native_start,
                                                    l.native_start+len(l.text)) for l in p.lines))
        contexts.append(NativeM24Context(native,paragraphs,frozenset()))
    return projection,tuple(contexts)
