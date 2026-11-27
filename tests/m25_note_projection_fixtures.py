"""Pure native-source fixtures, independent of PDFs and recognition thresholds."""

from dataclasses import replace

from pdf_annotator.domain.note_evidence import (
    NativeLine, NativeSpan, NoteCandidate, NoteDiagnostics, NoteSegment,
    PageEvidence, ReferenceCandidate, placement,
)


def build(name: str = "simple") -> tuple[tuple[PageEvidence, ...], NoteDiagnostics]:
    count = 3 if name == "three_pages" else 2 if name in ("two_pages", "continuation_before_new") else 1
    multiple = name in ("multiple", "reordered")
    sep = "\r\n" if name == "newlines" else "\n"
    unicode = name == "unicode"
    pages = []
    owned = []
    markers = []
    for p in range(1, count+1):
        texts = [("Questo corpo contiene parole e un richiamo¹" if unicode else
                  "Questo corpo contiene parole e un richiamo1", 100, 12)]
        if name == "repeated_references":
            texts.append(("Un altro richiamo alla medesima nota1", 118, 12))
        if multiple:
            texts.append(("Questo altro passaggio contiene il richiamo2", 118, 12))
        if p == 1:
            texts.append(("1 Nota con \ufffd, e\u0300, Ω e 😀." if unicode else
                          "1 Una nota conserva il suo testo.  ", 600, 9))
            if name == "multiparagraph":
                texts.append(("Un secondo paragrafo con spazi  interni.", 618, 9))
        else:
            texts.append(("una continuazione della stessa nota.", 600, 9))
        if multiple or name == "continuation_before_new" and p == 2:
            if p == 2:
                texts.insert(1,("Un nuovo passaggio con un secondo richiamo2",118,12))
            texts.append(("2 Una seconda nota indipendente.", 650, 9))
        texts.append((str(p), 770, 11))
        lines = []
        cursor = len("\t\n") if name == "newlines" else 0
        for i,(text,y,size) in enumerate(texts):
            marker = size == 12 and (p == 1 or text.endswith("2"))
            spans = (NativeSpan(0,len(text)-1,size,"Times",0,y),
                     NativeSpan(len(text)-1,len(text),7,"Times",1,y-4)) if marker else (
                     NativeSpan(0,1,6,"Times",1,y-3),
                     NativeSpan(1,len(text),size,"Times",0,y)) if size == 9 and text[0].isdigit() else (
                     NativeSpan(0,len(text),size,"Times",0,y),)
            line=NativeLine(p,i,0,text,(50,y-10,440,y+2),size,spans,(None,)*len(text),cursor)
            lines.append(line)
            cursor += len(text)+len(sep)
            if marker:
                markers.append((text[-1],line))
        native=("\t\n" if name == "newlines" else "") + sep.join(l.text for l in lines)+sep
        pages.append(PageEvidence(p,600,800,native,tuple(lines)))
        owned.extend(l for l in lines if l.size == 9 and not l.text.startswith("2 "))
    first=owned[0]
    parts=tuple(placement(l) for l in owned)
    segments=tuple(NoteSegment(p,tuple(x for x in parts if x.page == p),
        "initial" if p == 1 else "continuation", ("confirmed_note_start",) if p == 1 else
        ("unfinished_previous_tail","same_font_size_and_lane","isolated_small_text_after_body"))
        for p in range(1,count+1))
    n=NoteCandidate("n1","footnote",1,"\n".join(l.text for l in owned),"1",placement(first,0,1),
        parts,(0,1) if name == "multiparagraph" else (0,),
        ("leading_label_and_prose","smaller_than_body","below_body_in_overlapping_lane","matching_body_marker"),
        "recognizable",logical_id="logical:1",segments=segments,content_integrity="bounded",
        integrity_evidence=("closed_short_tail","following_page_footer","native_ranges_recorded"))
    notes=[n]
    if multiple or name == "continuation_before_new":
        l=next(l for p in pages for l in p.lines if l.text.startswith("2 Una"))
        notes.append(replace(n,id="n2",logical_id="logical:2",page=l.page,label="2",
            original_text=l.text,label_placement=placement(l,0,1),content=(placement(l),),paragraph_starts=(0,),
            segments=(NoteSegment(l.page,(placement(l),),"initial",("confirmed_note_start",)),)))
    refs=[]
    for i,(label,l) in enumerate(markers):
        normalized="1" if label == "¹" else label
        target="n"+normalized
        loc=placement(l,len(l.text)-1)
        refs.append(ReferenceCandidate(f"r{i}",l.page,label,normalized,loc,loc.native_range[0],None,l.text,
            ("unicode_superscript" if label == "¹" else "small_elevated_span","prose_context"),
            "recognizable",(target,),"recognizable"))
    notes=[replace(n,reference_candidates=tuple(r.id for r in refs if n.id in r.note_candidates)) for n in notes]
    if name == "ambiguous":
        notes[0]=replace(notes[0],status="ambiguous")
    if name == "partial":
        notes[0]=replace(notes[0],content_integrity="potentially_partial")
    if name == "no_link":
        refs=[]
        notes[0]=replace(notes[0],reference_candidates=())
    if name == "missing_provenance":
        changed=replace(notes[0].content[0],native_range=None)
        notes[0]=replace(notes[0],content=(changed,),segments=(replace(notes[0].segments[0],lines=(changed,)),))
    if name == "incoherent_segments":
        notes[0]=replace(notes[0],segments=(replace(notes[0].segments[0],page=99),))
    if name == "overlap":
        notes.append(replace(notes[0],id="n2",logical_id="logical:2",reference_candidates=("overlap_ref",)))
        refs.append(replace(refs[0],id="overlap_ref",note_candidates=("n2",)))
    if name == "no_notes":
        notes=[]
        refs=[]
    if name == "reordered":
        notes.reverse()
        refs.reverse()
    return tuple(pages),NoteDiagnostics(tuple(notes),tuple(refs),())
