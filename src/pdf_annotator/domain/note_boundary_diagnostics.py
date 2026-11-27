"""Explicit line-level boundary evidence, without glyph-geometry duplication."""
from .note_content import editorial_start_supported,internal_start,key
from .note_detection import _start,_label,_label_range,_references,_continuation
from .note_evidence import ALGORITHM_VERSION,TEXT_SOURCE,NativeLine,NoteDiagnostics,PageEvidence
from .note_projection import NoteProjection,validate_projection


def _relation(a: NativeLine | None,b: NativeLine | None) -> dict | None:
    if a is None or b is None: return None
    return {'from':[a.page,a.block,a.line],'to':[b.page,b.block,b.line],
        'vertical_step':b.bbox[1]-a.bbox[1], 'left_shift':b.bbox[0]-a.bbox[0],
        'size_difference':b.size-a.size,
        'shared_content_fonts':sorted({s.font for s in a.spans if s.size>=.9*a.size}
                                    &{s.font for s in b.spans if s.size>=.9*b.size}),
        'same_block':a.page==b.page and a.block==b.block,
        'horizontal_overlap':max(a.bbox[0],b.bbox[0])<min(a.bbox[2],b.bbox[2])}


def boundary_payload(pages: tuple[PageEvidence,...], diagnostics: NoteDiagnostics, *,
                     projection: NoteProjection | None = None, selected_pages: tuple[int,...] | None = None) -> dict:
    """Describe actual owners and reusable boundary decisions; never changes them."""
    if projection is not None:
        if projection.original!=pages or projection.evidence!=diagnostics:
            raise ValueError('Boundary diagnostic and projection sources differ')
        validate_projection(projection)
    available={p.page for p in pages}
    if selected_pages is not None and (len(set(selected_pages))!=len(selected_pages)
            or any(type(p) is not int or p not in available for p in selected_pages)):
        raise ValueError('Unknown or duplicated diagnostic page')
    selected=available if selected_pages is None else set(selected_pages)
    source={key(l):l for p in pages for l in p.lines}
    owners={}
    for n in diagnostics.notes:
        for i,p in enumerate(n.content): owners.setdefault((p.page,p.block,p.line),[]).append((n,i))
    raw_references=[r for p in pages for l in p.lines for r in _references(l,None)]
    rows=[]
    for page in pages:
        if page.page not in selected: continue
        for index,line in enumerate(page.lines):
            match=_start(line)
            claims=owners.get(key(line),[])
            decisions=[]
            for note,i in claims:
                first=source[(note.content[0].page,note.content[0].block,note.content[0].line)]
                if i==0:
                    decisions.append({'note_id':note.id,'role':'candidate_start',
                        'editorial_start_supported':editorial_start_supported(note,source),
                        'start_evidence':note.evidence})
                else:
                    previous=source[(note.content[i-1].page,note.content[i-1].block,note.content[i-1].line)]
                    role=None
                    if match and previous.page==line.page:
                        a,b=_label_range(match); label=_label(line.text[a:b])
                        marker=any(r.page==line.page and r.label==label and r.visible_label.bbox[3]<line.bbox[1]
                                   and 'possible_math_exponent' not in r.evidence for r in raw_references)
                        content=[source[(p.page,p.block,p.line)] for p in note.content[:i]]
                        role=internal_start(first,previous,line,content,b,note.label_placement.line_range[1],marker)
                    decisions.append({'note_id':note.id,'role':role or ('physical_page_continuation' if previous.page!=line.page else 'native_adjacent_continuation'),
                        'relation_to_note_predecessor':_relation(previous,line),
                        'same_page_continuation_supported':_continuation(previous,line,first,internal=role is not None) if previous.page==line.page else None})
                if i==len(note.content)-1:
                    decisions[-1]['tail_integrity']=note.content_integrity
                    decisions[-1]['tail_evidence']=note.integrity_evidence
            admitted=[]
            if projection is not None and line.native_start is not None:
                admitted=[p.note_id for p in projection.intervals if p.note_id is not None and p.source.page==line.page
                    and max(line.native_start,p.source.start)<min(line.native_start+len(line.text),p.source.end)]
            unresolved=[{'note_candidates':h.note_candidates,'evidence':h.evidence} for h in diagnostics.continuations
                        if any((p.page,p.block,p.line)==key(line) for p in h.lines)]
            rows.append({'page':page.page,'block':line.block,'line':line.line,'native_order':index,'text':line.text,
                'native_range':None if line.native_start is None else [line.native_start,line.native_start+len(line.text)],
                'bbox':line.bbox,'size':line.size,'horizontal':line.horizontal,
                'spans':[{'start':s.start,'end':s.end,'font':s.font,'size':s.size,'flags':s.flags,'baseline':s.baseline} for s in line.spans],
                'raw_start_label':_label(line.text[slice(*_label_range(match))]) if match else None,
                'recognized_note_owners':[n.id for n,_ in claims],'admitted_native_owners':admitted if projection is not None else None,
                'competing_claims':len(claims)>1,'unresolved_continuation_claims':unresolved,
                'native_previous':_relation(page.lines[index-1] if index else None,line),
                'native_next':_relation(line,page.lines[index+1] if index+1<len(page.lines) else None),
                'decisions':decisions})
    return {'kind':'note-boundary-evidence','schema_version':1,'algorithm':ALGORITHM_VERSION,
        'native_contract':TEXT_SOURCE,'reading_order':'native; neighbour metrics do not reorder lines',
        'selected_pages':sorted(selected),'rows':rows,
        'notes':[{'id':n.id,'label':n.label,'page':n.page,'logical_id':n.logical_id,'status':n.status,
                  'content_integrity':n.content_integrity,'integrity_evidence':n.integrity_evidence}
                 for n in diagnostics.notes if any(p.page in selected for p in n.content)]}
