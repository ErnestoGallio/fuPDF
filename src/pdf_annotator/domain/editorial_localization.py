"""Resolve simulated textual review proposals against their exact sent snapshot."""

from copy import copy
from dataclasses import dataclass, replace
from functools import lru_cache
from hashlib import sha256
import json
from math import hypot
from time import perf_counter
from typing import Iterator, Literal, Protocol
from unicodedata import category, normalize

from .editorial_batches import EditorialBatchSet, _boundaries
from .editorial_unicode import STANDARD_LIGATURES, UNICODE_READING
from .geometry import PageBounds, PdfPoint, PdfQuad
from .note_evidence import NativeLine
from .normalization_ledger import NativeOriginResolver, NativeRange, TextRange, validate_ledger
from .targets import BoundaryAffinity, MAX_TEXT_QUADS, plain_text


Action = Literal['replace','delete','insert','comment']
Status = Literal['applicable','ambiguous','not_found','unverified_provenance','insufficient_geometry',
                 'extraction_artifact','invalid_proposal','unsupported','stale_snapshot']


@dataclass(frozen=True, slots=True)
class SentBatch:
    document_id: str
    session_id: str
    extraction_id: str
    batch_id: int


@dataclass(frozen=True, slots=True)
class Proposal:
    id: str
    action: Action
    reason: str
    original: str = ''
    replacement: str = ''
    before: str = ''
    after: str = ''

    @classmethod
    def parse(cls, payload: object) -> 'Proposal':
        if not isinstance(payload,dict) or set(payload)-{'id','action','reason','original','replacement','before','after'}:
            raise ValueError('unexpected_proposal_fields')
        action=payload.get('action')
        if action not in ('replace','delete','insert','comment'):
            raise ValueError('unsupported_proposal_action')
        fields={k:plain_text(payload[k]) for k in ('original','replacement','before','after') if k in payload}
        if ((action in ('replace','delete') and 'original' not in fields)
                or ('replacement' in fields)!=(action in ('replace','insert'))
                or action=='insert' and ('original' in fields or not (fields.keys() & {'before','after'}))
                or action=='comment' and 'original' not in fields and fields.keys() & {'before','after'}
                or action=='replace' and fields.get('original')==fields.get('replacement')):
            raise ValueError('action_fields_disagree')
        reason=plain_text(payload.get('reason'))
        if not reason.strip():
            raise ValueError('missing_reason')
        item_id = plain_text(payload.get('id'))
        for value in (item_id, reason, *fields.values()):
            value.encode("utf-8")
        return cls(item_id,action,reason,**fields)


@dataclass(frozen=True, slots=True)
class LineGeometry:
    source: NativeRange
    quads: tuple[PdfQuad, ...]


@dataclass(frozen=True, slots=True)
class CaretGeometry:
    page: int
    native_offset: int
    affinity: BoundaryAffinity
    top: PdfPoint
    bottom: PdfPoint


@dataclass(frozen=True, slots=True)
class EditorialLocation:
    proposal_id: str
    status: Status
    diagnostic: str
    binding: SentBatch
    proposal: Proposal | None = None
    transmitted: tuple[int,int] | None = None
    ledger_span: TextRange | None = None
    native: tuple[NativeRange, ...] = ()
    geometry: tuple[LineGeometry, ...] = ()
    caret: CaretGeometry | None = None
    comment_anchor: tuple[int,PdfPoint] | None = None
    target_key: str | None = None
    match_method: str | None = None
    timings: tuple[tuple[str,float], ...] = ()


class GeometrySource(Protocol):
    def line(self, native: NativeRange) -> tuple[NativeLine,PageBounds]: ...
    def comment(self, page: int) -> PdfPoint: ...


class GeometryUnavailable(ValueError):
    pass


def _positions(text: str, query: str):
    pos=text.find(query)
    while pos>=0:
        yield pos,pos+len(query)
        pos=text.find(query,pos+1)


def _graphemes(text: str) -> tuple[int,...]:
    return (0,*_boundaries(text)[0])


def _matches(text: str, proposal: Proposal, boundaries: tuple[int,...]) -> tuple[tuple[tuple[int,int],...],str]:
    def candidates(value,query,before,after,offsets):
        matches=((p,p) for p in offsets) if proposal.action=='insert' else _positions(value,query)
        return tuple((offsets[a],offsets[b]) for a,b in matches if a in offsets and b in offsets
                     and (not before or value.endswith(before,0,a))
                     and (not after or value.startswith(after,b)))

    args=(proposal.original,proposal.before,proposal.after)
    exact=candidates(text,*args,{i:i for i in boundaries})
    if exact or (text.isascii() and all(s.isascii() for s in args)):
        return exact,'exact'
    parts=[]
    offsets={0:0}
    end=0
    for a,b in zip(boundaries,boundaries[1:]):
        part=normalize('NFC',text[a:b])
        parts.append(part)
        end+=len(part)
        offsets[end]=b
    return candidates(''.join(parts),*(normalize('NFC',s) for s in args),offsets),'canonical'


def _merge_ranges(parts: list[NativeRange]) -> tuple[NativeRange,...]:
    result=[]
    for n in parts:
        if result and replace(result[-1],start=n.start,end=n.end)==n and result[-1].end==n.start:
            result[-1]=replace(result[-1],end=n.end)
        else:
            result.append(n)
    return tuple(result)


class EditorialLocalizer:
    """One caller-owned immutable PDF/extraction. Create on the PDF owner thread."""

    def __init__(self, document_id: str, source_sha256: str, batches: EditorialBatchSet,
                 manifest: dict, geometry: GeometrySource) -> None:
        if (not document_id or source_sha256!=batches.extraction_id
                or not isinstance(manifest,dict)
                or json.dumps(manifest,sort_keys=True)!=json.dumps(batches.manifest(),sort_keys=True)):
            raise ValueError('snapshot_manifest_mismatch')
        self.ledger=copy(batches.ledger)
        for name,value in vars(batches.ledger).items():
            setattr(self.ledger,name,value.copy())
        validate_ledger(self.ledger)
        self.document_id=document_id
        self.extraction_id=batches.extraction_id
        self.session_id=batches.session_id
        self.origins=batches.origins.copy()
        self.unresolved=batches.unresolved_unicode.copy()
        self.batches={b.id:b.payload for b in batches.batches}
        self.sources=self.ledger.sources
        self.resolver=NativeOriginResolver(self.ledger)
        self.geometry=geometry
        self._recovered_marks = {
            (r.page,r.block,r.line,r.offset): r
            for r in self.ledger.unicode_readings.values() if r.cluster_base is not None
        }
        self._decoded={}
        self._clusters=lru_cache(maxsize=128)(_graphemes)

    def binding(self,batch_id: int) -> SentBatch:
        return SentBatch(self.document_id,self.session_id,self.extraction_id,batch_id)

    def resolve(self,binding: SentBatch,payload: bytes,proposal_id: str,fields: object) -> EditorialLocation:
        started=perf_counter()
        phases=[]
        tick=started

        def phase(name):
            nonlocal tick
            now=perf_counter()
            phases.append((name,now-tick))
            tick=now

        base=EditorialLocation(proposal_id,'invalid_proposal','',binding)

        def finish(status,diagnostic,**values):
            return replace(base,status=status,diagnostic=diagnostic,timings=(*phases,('total',perf_counter()-started)),**values)

        if (binding!=self.binding(binding.batch_id) or type(binding.batch_id) is not int
                or not isinstance(payload,bytes) or self.batches.get(binding.batch_id)!=payload):
            phase('validation')
            return finish('stale_snapshot','document_extraction_or_payload_mismatch')
        try:
            proposal=Proposal.parse(fields)
            plain_text(proposal_id)
        except ValueError:
            phase('validation')
            return finish('invalid_proposal','invalid_action_or_fields')
        base=replace(base,proposal=proposal)
        if binding.batch_id not in self._decoded:
            data=json.loads(payload)
            self._decoded[binding.batch_id]={x['id']:x for x in (*data['blocks'],*data.get('notes',()))}
        row=self._decoded[binding.batch_id].get(proposal.id)
        phase('validation')
        if row is None:
            return finish('invalid_proposal','item_not_in_sent_batch')
        origin=self.origins.get(proposal.id)
        text=row['text']
        if (origin is None or tuple(row['pages'])!=origin.pages or origin.span.end-origin.span.start!=len(text)
                or origin.span.unit not in self.ledger.units
                or not 0<=origin.span.start<=origin.span.end<=self.ledger.units[origin.span.unit].length):
            return finish('unverified_provenance','invalid_item_binding')
        if proposal.action=='comment' and not proposal.original:
            if len(origin.pages)!=1:
                return finish('unsupported','comment_has_no_single_page')
            try:
                page,=origin.pages
                point=self.geometry.comment(page)
            except GeometryUnavailable:
                return finish('insufficient_geometry','comment_page_unavailable')
            phase('geometry')
            target=self._key(('comment-page',page,origin.element_id))
            return finish('applicable','page_comment_fallback',comment_anchor=(page,point),target_key=target)
        candidates,method=_matches(text,proposal,self._clusters(text))
        phase('search')
        if len(candidates)!=1:
            return finish('ambiguous' if candidates else 'not_found','multiple_matches' if candidates else 'no_confirmed_match')
        a,b=candidates[0]
        query=TextRange(origin.span.unit,origin.span.start+a,origin.span.start+b)
        base=replace(base,transmitted=(a,b),ledger_span=query,match_method=method)
        if (any(a<=i<b for i in self.unresolved.get(proposal.id,())) or '\ufffd' in text[a:b]
                or proposal.action=='insert' and '\ufffd' in text[max(0,a-1):a+1]):
            return finish('extraction_artifact','unresolved_unicode')
        try:
            if proposal.action=='insert':
                left=self._edge_native(query,text,a,-1) if a else ()
                right=self._edge_native(query,text,a,1) if a<len(text) else ()
                native=left+right
            else:
                native,synthetic=self._native(query,text[a:b])
        except (ValueError,KeyError):
            phase('ledger')
            return finish('unverified_provenance','ledger_does_not_replay_sent_slice')
        phase('ledger')
        base=replace(base,native=native)
        if proposal.action=='insert':
            return self._insert(left,right,a,len(text),finish,phase)
        spacing_only = (proposal.action=='replace' and
                        ''.join(text[a:b].split())==''.join(proposal.replacement.split()))
        affected_space = spacing_only and (synthetic or any(
            op.output.unit==query.unit and query.start<=op.output.start<=query.end
            and op.kind in ('editorial_join_space','editorial_edge_space') for op in self.ledger.operations))
        if not native or not text[a:b].strip() or affected_space:
            return finish('extraction_artifact','only_spacing_or_synthetic_text')
        try:
            geometry=tuple(LineGeometry(n,self._quads(n)) for n in native)
        except GeometryUnavailable as e:
            phase('geometry')
            return finish('insufficient_geometry',str(e))
        phase('geometry')
        key=self._key(tuple((n.page,n.start,n.end) for n in native))
        if (len({n.page for n in native})!=1 or sum(len(g.quads) for g in geometry)>MAX_TEXT_QUADS
                or proposal.action!='comment' and not self._continuous(native)):
            return finish('unsupported','native_annotation_requires_safe_single_page_range',geometry=geometry,target_key=key)
        anchor=(native[0].page,next(q for g in geometry for q in g.quads).upper_right) if proposal.action=='comment' else None
        return finish('applicable','verified_range',geometry=geometry,target_key=key,comment_anchor=anchor)

    def _key(self,target) -> str:
        return sha256(repr((self.document_id,self.extraction_id,target)).encode()).hexdigest()

    def _edge_native(self, query: TextRange, text: str, at: int, direction: int) -> tuple[NativeRange, ...]:
        a,b = (at-1,at) if direction < 0 else (at,at+1)
        base = query.start-at
        [part] = self.resolver.origins(TextRange(query.unit,base+a,base+b))
        if part.partial_replacement:
            proof = next((self.ledger.unicode_readings[i] for i in part.operations if i in self.ledger.unicode_readings),None)
            if proof is None:
                raise ValueError("unverified partial replacement")
            if direction < 0:
                a = at-len(proof.text)
            else:
                b = at+len(proof.text)
            if not 0 <= a < b <= len(text):
                raise ValueError("partial editorial glyph")
        return self._native(TextRange(query.unit,base+a,base+b),text[a:b])[0]

    def _native(self,span: TextRange,text: str) -> tuple[tuple[NativeRange,...],bool]:
        native=[]
        synthetic=False
        cursor=span.start
        for c in self.resolver.origins(span):
            if c.output.start!=cursor or c.unresolved:
                raise ValueError('unbound contribution')
            expected=text[c.output.start-span.start:c.output.end-span.start]
            cursor=c.output.end
            if c.synthetic and not c.native and c.context and expected==' ':
                if not any(self.ledger.operations[i-1].generated==expected for i in c.operations):
                    raise ValueError('unknown synthetic contribution')
                synthetic=True
                continue
            if c.synthetic or len(c.native)!=1 or c.partial_replacement:
                raise ValueError('non invertible contribution')
            n,=c.native
            source=self.sources[n.page]
            if n.text_source!=source.text_source or n.block is None or n.line is None:
                raise ValueError('native text mismatch')
            replacements = [self.ledger.operations[i-1] for i in c.operations if self.ledger.operations[i-1].mode=='replace']
            if replacements:
                if len(replacements) != 1:
                    raise ValueError("multiple replacements")
                op, = replacements
                proof = self.ledger.unicode_readings.get(op.id)
                if (op.kind != UNICODE_READING or proof is None or op.generated != expected or proof.text != expected
                        or (proof.page,proof.block,proof.line,proof.offset) != (n.page,n.block,n.line,n.start)
                        or n.end != n.start+1 or proof.source != source.text[n.start:n.end]
                        or (proof.source == "\ufffd" and (proof.glyph is None or not proof.glyph.rules))
                        or (proof.source != "\ufffd" and STANDARD_LIGATURES.get(proof.source) != proof.text)):
                    raise ValueError("invalid Unicode evidence")
            elif source.text[n.start:n.end]!=expected:
                raise ValueError('native text mismatch')
            native.append(n)
        if cursor!=span.end:
            raise ValueError('incomplete ledger span')
        return _merge_ranges(native),synthetic

    def _line(self,n: NativeRange) -> tuple[NativeLine,PageBounds]:
        line,bounds=self.geometry.line(n)
        root=self.sources[n.page]
        if (line.page,line.block,line.line)!=(n.page,n.block,n.line) or line.native_start is None:
            raise GeometryUnavailable('native_row_identity_mismatch')
        start=line.native_start
        end=start+len(line.text)
        if (not start<=n.start<n.end<=end or root.text[start:end]!=line.text
                or not line.geometry_acquired or len(line.quads)!=len(line.text)
                or not any((l.block,l.line,l.start,l.end)==(n.block,n.line,start,end) for l in root.lines)):
            raise GeometryUnavailable('native_geometry_inventory_mismatch')
        return line,bounds

    def _native_boundaries(self,line):
        edges = self._clusters(line.text)
        if not self._recovered_marks or "\ufffd" not in line.text:
            return edges
        return tuple(i for i in edges if self._mark(line,i) is None)

    def _mark(self,line,i):
        if not 0 < i < len(line.text) or line.text[i] != "\ufffd":
            return None
        offset = line.native_start+i
        proof = self._recovered_marks.get((line.page,line.block,line.line,offset))
        return proof if proof is not None and proof.cluster_base == offset-1 and category(proof.text).startswith("M") else None

    def _quads(self,n: NativeRange) -> tuple[PdfQuad,...]:
        line,bounds=self._line(n)
        a,b=n.start-line.native_start,n.end-line.native_start
        edges=self._native_boundaries(line)
        if a not in edges or b not in edges:
            raise GeometryUnavailable('target_splits_native_cluster')
        result=[]
        cluster_has_quad=False
        for i in range(a,b):
            if i in edges: cluster_has_quad=False
            char=line.text[i]
            quad=self._quad(line.quads[i],bounds)
            if quad is None:
                if char.isspace() or cluster_has_quad and (category(char).startswith('M') or self._mark(line,i)):
                    continue
                raise GeometryUnavailable('missing_character_quad')
            if not char.isspace(): cluster_has_quad=True
            if not result or quad!=result[-1]: result.append(quad)
        if not result and line.text[a:b].strip():
            raise GeometryUnavailable('empty_native_geometry')
        return tuple(result)

    @staticmethod
    def _quad(raw,bounds):
        if raw is None: return None
        try:
            quad=PdfQuad(*(PdfPoint(*p) for p in raw))
        except (TypeError,ValueError) as exc:
            raise GeometryUnavailable('invalid_character_quad') from exc
        if not all(bounds.contains(p) for p in quad.points):
            raise GeometryUnavailable('quad_outside_canonical_page')
        return quad

    def _continuous(self,native: tuple[NativeRange,...]) -> bool:
        for a,b in zip(native,native[1:]):
            if a.page!=b.page or a.end>b.start:
                return False
            gap=self.sources[a.page].text[a.end:b.start]
            if gap.strip():
                return False
        return True

    def _insert(self,left,right,index,length,finish,phase):
        if (index and not left or index<length and not right):
            return finish('unsupported','synthetic_boundary')
        if left and right and (left[0].page,left[0].block,left[0].line,left[0].end)!= (
                right[0].page,right[0].block,right[0].line,right[0].start):
            return finish('unsupported','discontinuous_native_boundary')
        n=(right or left)[0]
        affinity=BoundaryAffinity.BEFORE if right else BoundaryAffinity.AFTER
        position=n.start if right else n.end
        try:
            line,_=self._line(n)
            offset=position-line.native_start
            edges=self._native_boundaries(line)
            if not line.horizontal or offset not in edges:
                raise GeometryUnavailable('unsupported_caret_cluster_or_direction')
            i=edges.index(offset)

            def edge_for(part,before,after,first):
                cluster=replace(part,start=line.native_start+before,end=line.native_start+after)
                quads=self._quads(cluster)
                if not quads:
                    raise GeometryUnavailable('caret_glyph_has_no_quad')
                q=quads[0] if first else quads[-1]
                return (q.upper_left,q.lower_left) if first else (q.upper_right,q.lower_right)

            trailing=edge_for(left[0],edges[i-1],offset,False) if left else None
            leading=edge_for(right[0],offset,edges[i+1],True) if right else None
        except GeometryUnavailable as e:
            phase('geometry')
            return finish('insufficient_geometry',str(e))
        phase('geometry')
        if trailing and leading:
            top,bottom=leading
            height=hypot(top.x-bottom.x,top.y-bottom.y)
            if abs(trailing[1].x-bottom.x)>max(.75,.25*height) or abs(trailing[1].y-bottom.y)>.5*height:
                return finish('unsupported','native_caret_edges_disagree')
        top,bottom=leading or trailing
        caret=CaretGeometry(n.page,position,affinity,top,bottom)
        return finish('applicable','verified_caret',caret=caret,target_key=self._key(('caret',n.page,position)))


def proposal_conflicts(results: tuple[EditorialLocation,...]) -> tuple[tuple[str,str,str],...]:
    """Flag overlaps without deciding which proposal should survive."""
    return tuple(iter_proposal_conflicts(results))


def native_ranges_overlap(left: tuple[NativeRange, ...], right: tuple[NativeRange, ...]) -> bool:
    return any(a.page == b.page and a.start < b.end and b.start < a.end for a in left for b in right)


def iter_proposal_conflicts(results: tuple[EditorialLocation, ...]) -> Iterator[tuple[str, str, str]]:
    for i,a in enumerate(results):
        if a.status!='applicable': continue
        for b in results[i+1:]:
            if b.status!='applicable' or a.binding.document_id!=b.binding.document_id or a.binding.extraction_id!=b.binding.extraction_id:
                continue
            if a.target_key==b.target_key:
                same=(a.proposal.action,a.proposal.replacement,a.proposal.reason)==(b.proposal.action,b.proposal.replacement,b.proposal.reason)
                kind='duplicate' if same else 'concurrent_insertions' if a.caret and b.caret else 'same_target_conflict'
            elif a.caret and b.caret:
                continue
            elif a.caret or b.caret:
                caret=a.caret or b.caret
                if not any(n.page==caret.page and n.start<caret.native_offset<n.end for n in (b.native if a.caret else a.native)):
                    continue
                kind='overlap'
            elif native_ranges_overlap(a.native, b.native):
                kind='overlap'
            else:
                continue
            yield a.proposal_id,b.proposal_id,kind
