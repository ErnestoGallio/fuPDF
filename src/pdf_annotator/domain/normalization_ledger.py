"""Optional interval ledger. Text transformations are performed by M24 callers.

Roots retain input strings by reference; intermediate units retain length/hash
only. Operations compose through named units, never through text alignment.
"""

from collections import Counter
from bisect import bisect_right
from dataclasses import dataclass, replace
from hashlib import sha256
from typing import Literal, TYPE_CHECKING

if TYPE_CHECKING:
    from .normalization_trace import PageNormalizationTrace

from .note_evidence import TEXT_SOURCE
from .editorial_unicode import UnicodeReading


Mode = Literal["copy", "replace", "insert", "delete", "exclude"]


def text_hash(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class TextRange:
    unit: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class NativeLineOrigin:
    block: int
    line: int
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class NativeTextSource:
    page: int
    text: str
    lines: tuple[NativeLineOrigin, ...] = ()
    text_source: str = TEXT_SOURCE
    layout_warning: str | None = None


@dataclass(frozen=True, slots=True)
class NativeRange:
    page: int
    start: int
    end: int
    block: int | None = None
    line: int | None = None
    text_source: str = TEXT_SOURCE


@dataclass(frozen=True, slots=True)
class NativePiece:
    start: int  # offsets in the root unit
    end: int
    native: NativeRange


@dataclass(frozen=True, slots=True)
class LedgerUnit:
    id: str
    kind: str
    length: int
    sha256_utf8: str
    page: int | None = None
    paragraph_id: int | None = None
    root_text: str | None = None
    native: tuple[NativePiece, ...] = ()
    unresolved: str | None = None


@dataclass(frozen=True, slots=True)
class LedgerStage:
    id: str
    phase: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LedgerOperation:
    id: int
    stage: str
    kind: str
    inputs: tuple[TextRange, ...]
    output: TextRange
    mode: Mode
    generated: str | None = None
    context: tuple[TextRange, ...] = ()


@dataclass(frozen=True, slots=True)
class Contribution:
    output: TextRange
    native: tuple[NativeRange, ...]
    synthetic: bool = False
    unresolved: tuple[str, ...] = ()
    context: tuple[TextRange, ...] = ()
    operations: tuple[int, ...] = ()
    partial_replacement: bool = False


class NormalizationLedger:
    """One caller-owned extraction/reconstruction; never attached to public DTOs."""

    def __init__(self) -> None:
        self.units: dict[str, LedgerUnit] = {}
        self.sources: dict[int, NativeTextSource] = {}
        self.stages: dict[str, LedgerStage] = {}
        self.operations: list[LedgerOperation] = []
        self.page_units: dict[int, str] = {}
        self.paragraph_units: dict[int, str] = {}
        self.unicode_readings: dict[int, UnicodeReading] = {}

    def stage(self, identity: str, phase: str, *, inputs: tuple[str, ...] = (),
              outputs: tuple[str, ...] = ()) -> None:
        current = self.stages.get(identity, LedgerStage(identity, phase, (), ()))
        if current.phase != phase:
            raise ValueError("Ledger stage identity reused")
        self.stages[identity] = replace(current,
            inputs=tuple(dict.fromkeys(current.inputs + inputs)),
            outputs=tuple(dict.fromkeys(current.outputs + outputs)))

    def unit(self, identity: str, kind: str, text: str, *, page: int | None = None,
             paragraph_id: int | None = None, root: bool = False,
             native: tuple[NativePiece, ...] = (), unresolved: str | None = None) -> str:
        if identity in self.units:
            raise ValueError("Duplicate ledger unit")
        self.units[identity] = LedgerUnit(identity, kind, len(text), text_hash(text), page,
            paragraph_id, text if root else None, native, unresolved)
        return identity

    def emit(self, stage: str, kind: str, inputs: tuple[TextRange, ...], output: TextRange,
             mode: Mode, *, generated: str | None = None,
             context: tuple[TextRange, ...] = ()) -> None:
        self.operations.append(LedgerOperation(len(self.operations)+1, stage, kind,
                                             inputs, output, mode, generated, context))

    def page_trace(self, page: int, text: str, *, native: NativeTextSource | None = None,
                   unresolved: str = "native_provenance_not_supplied") -> "PageNormalizationTrace":
        from .normalization_trace import PageNormalizationTrace
        if page in self.page_units or f"page:{page}:native" in self.units:
            raise ValueError("Page already recorded")
        pieces = []
        if native is not None:
            if native.page != page or native.text != text or page in self.sources:
                raise ValueError("Native page source differs from normalization input")
            self.sources[page] = native
            cursor = 0
            for line in native.lines:
                if cursor < line.start:
                    pieces.append(NativePiece(cursor,line.start,NativeRange(page,cursor,line.start,text_source=native.text_source)))
                if line.start < line.end:
                    pieces.append(NativePiece(line.start,line.end,
                        NativeRange(page,line.start,line.end,line.block,line.line,native.text_source)))
                cursor = line.end
            if cursor < len(text):
                pieces.append(NativePiece(cursor,len(text),NativeRange(page,cursor,len(text),text_source=native.text_source)))
        identity = self.unit(f"page:{page}:native", "native_page" if native else "unresolved_input", text,
            page=page, root=True, native=tuple(pieces), unresolved=None if native else unresolved)
        return PageNormalizationTrace(self, page, identity)

    def normalized_input(self, page: int, text: str) -> str:
        if page in self.page_units:
            identity = self.page_units[page]
            unit = self.units[identity]
            if unit.length != len(text) or unit.sha256_utf8 != text_hash(text):
                raise ValueError("Normalized page differs from recorded output")
            return identity
        identity = self.unit(f"page:{page}:json", "unresolved_normalized_json", text,
            page=page, root=True, unresolved="normalized_json_has_no_native_ledger")
        self.page_units[page] = identity
        return identity


def _valid_range(span: TextRange, units: dict[str, LedgerUnit], *, empty: bool = True) -> None:
    if (span.unit not in units or type(span.start) is not int or type(span.end) is not int
            or not 0 <= span.start <= span.end <= units[span.unit].length
            or not empty and span.start == span.end):
        raise ValueError("Invalid ledger range")


def _partition(ranges: list[tuple[int, int]], length: int) -> None:
    cursor = 0
    for a,b in sorted(ranges):
        if a != cursor or not a < b <= length:
            raise ValueError("Ledger input/output coverage gap or overlap")
        cursor = b
    if cursor != length:
        raise ValueError("Ledger input/output coverage incomplete")


EDITORIAL_ORDER_PHASE = "m26.editorial_line_order"


def _validate_editorial_order(stage: LedgerStage, operations: list[LedgerOperation],
                              units: dict[str, LedgerUnit]) -> None:
    if (len(stage.inputs) != 1 or len(stage.outputs) != 1 or not 2 <= len(operations) <= 4
            or units[stage.inputs[0]].kind != "selected_residual_page"
            or units[stage.outputs[0]].kind != "editorial_ordered_page"
            or units[stage.inputs[0]].page != units[stage.outputs[0]].page
            or any(op.mode != "copy" or op.kind != "editorial_line_order" or op.context
                   or len(op.inputs) != 1 for op in operations)):
        raise ValueError("Invalid editorial order stage")
    starts = [op.inputs[0].start for op in operations]
    ordered = sorted(starts)
    changed = [i for i, (a,b) in enumerate(zip(starts,ordered)) if a != b]
    if (len(changed) != 2 or changed[1] != changed[0]+1
            or starts[changed[0]] != ordered[changed[1]] or starts[changed[1]] != ordered[changed[0]]):
        raise ValueError("Editorial stage must exchange two adjacent ranges")


def validate_ledger(ledger: NormalizationLedger, *, expected: dict[str, str] | None = None) -> dict:
    """Replay explicit operations, check native bindings and stage-local coverage.

    expected must come from ordinary M24 to also verify unchanged behavior.
    Registered native sources may be larger than the processed input units.
    """
    replay: dict[str, str] = {}
    for page, source in ledger.sources.items():
        if (type(page) is not int or page < 1 or type(source.page) is not int or source.page != page
                or not isinstance(source.text_source,str) or not source.text_source):
            raise ValueError("Invalid native source")
        identities = set()
        previous = 0
        for line in source.lines:
            if ((line.block,line.line) in identities or type(line.start) is not int or type(line.end) is not int
                    or type(line.block) is not int or line.block < 0 or type(line.line) is not int or line.line < 0
                    or not previous <= line.start <= line.end <= len(source.text)):
                raise ValueError("Invalid native line provenance")
            identities.add((line.block,line.line))
            previous = line.end
    for identity, unit in ledger.units.items():
        if (not isinstance(identity,str) or not identity or identity != unit.id
                or type(unit.length) is not int or unit.length < 0
                or unit.page is not None and (type(unit.page) is not int or unit.page < 1)
                or unit.paragraph_id is not None and (type(unit.paragraph_id) is not int or unit.paragraph_id < 1)):
            raise ValueError("Invalid ledger unit")
        if unit.root_text is None:
            if unit.native or unit.unresolved:
                raise ValueError("Only input roots may declare native provenance")
            continue
        if len(unit.root_text) != unit.length or text_hash(unit.root_text) != unit.sha256_utf8:
            raise ValueError("Ledger root text changed")
        if unit.native:
            coverage = []
            for piece in unit.native:
                n = piece.native
                source = ledger.sources.get(n.page)
                if (source is None or type(n.page) is not int or n.text_source != source.text_source
                        or any(type(i) is not int for i in (piece.start,piece.end,n.start,n.end))
                        or not 0 <= n.start < n.end <= len(source.text)
                        or piece.end-piece.start != n.end-n.start
                        or unit.root_text[piece.start:piece.end] != source.text[n.start:n.end]):
                    raise ValueError("Invented or inconsistent native provenance")
                if unit.kind == "native_page" and (n.page != unit.page or (piece.start,piece.end) != (n.start,n.end)):
                    raise ValueError("Native page binding must use exact original offsets")
                if n.block is not None or n.line is not None:
                    if not any(l.block == n.block and l.line == n.line and l.start <= n.start < n.end <= l.end
                               for l in source.lines):
                        raise ValueError("Unknown native block/line")
                coverage.append((piece.start,piece.end))
            _partition(coverage,unit.length)
            if coverage != sorted(coverage):
                raise ValueError("Native input pieces are reordered")
        elif unit.length and not unit.unresolved:
            raise ValueError("Input without native provenance must be explicit")
        replay[identity] = unit.root_text
    by_stage: dict[str, list[LedgerOperation]] = {s:[] for s in ledger.stages}
    for i, op in enumerate(ledger.operations,1):
        if type(op.id) is not int or op.id != i or op.stage not in by_stage:
            raise ValueError("Invalid ledger operation identity/stage")
        by_stage[op.stage].append(op)
    produced_ids = set(replay)
    consumers = Counter(i for s in ledger.stages.values() for i in s.inputs)
    checked = set()
    for unit_id, value in (expected or {}).items():
        if unit_id in replay:
            if replay[unit_id] != value:
                raise ValueError("Ledger differs from ordinary M24")
            checked.add(unit_id)
    for identity, stage in ledger.stages.items():
        if (identity != stage.id or any(i not in replay for i in stage.inputs)
                or any(o in produced_ids or o not in ledger.units for o in stage.outputs)
                or len(set(stage.inputs)) != len(stage.inputs) or len(set(stage.outputs)) != len(stage.outputs)):
            raise ValueError("Invalid ledger composition or cycle")
        consumed = {i:[] for i in stage.inputs}
        produced: dict[str,list[tuple[int,int,str]]] = {o:[] for o in stage.outputs}
        cursors = {o:0 for o in stage.outputs}
        if stage.phase == EDITORIAL_ORDER_PHASE:
            _validate_editorial_order(stage, by_stage[identity], ledger.units)
        for op in by_stage[identity]:
            _valid_range(op.output,ledger.units)
            if op.output.unit not in produced:
                raise ValueError("Operation output outside stage")
            if op.output.start != cursors[op.output.unit]:
                raise ValueError("Operation or removal anchor is out of order")
            cursors[op.output.unit] = op.output.end
            for span in op.inputs:
                _valid_range(span,ledger.units,empty=False)
                if span.unit not in consumed:
                    raise ValueError("Operation input outside stage")
                consumed[span.unit].append((span.start,span.end))
            for span in op.context:
                _valid_range(span,ledger.units)
                if span.unit not in stage.inputs:
                    raise ValueError("Synthetic context is not an input boundary")
            length = op.output.end-op.output.start
            if op.mode == "copy":
                if len(op.inputs) != 1 or op.generated is not None:
                    raise ValueError("Invalid copy operation")
                span = op.inputs[0]
                value = replay[span.unit][span.start:span.end]
            elif op.mode in ("delete","exclude"):
                if not op.inputs or length or op.generated is not None:
                    raise ValueError("Removal must have input and empty output")
                value = ""
            elif op.mode in ("insert","replace"):
                if (not isinstance(op.generated,str) or not length
                        or op.mode == "insert" and (op.inputs or not op.context)
                        or op.mode == "replace" and not op.inputs):
                    raise ValueError("Invalid synthetic/replacement operation")
                value = op.generated
            else:
                raise ValueError("Unknown ledger operation")
            if len(value) != length:
                raise ValueError("Operation output length mismatch")
            if length:
                produced[op.output.unit].append((op.output.start,op.output.end,value))
        for unit_id, spans in consumed.items():
            if stage.phase.startswith("m24.") and spans != sorted(spans):
                raise ValueError("M24 input provenance reordered")
            _partition(spans,ledger.units[unit_id].length)
        for unit_id, fragments in produced.items():
            unit = ledger.units[unit_id]
            _partition([(a,b) for a,b,_ in fragments],unit.length)
            value = "".join(t for _,_,t in sorted(fragments))
            if text_hash(value) != unit.sha256_utf8:
                raise ValueError("Ledger replay differs from recorded M24 output")
            if expected is not None and unit_id in expected:
                if value != expected[unit_id]:
                    raise ValueError("Ledger differs from ordinary M24")
                checked.add(unit_id)
            replay[unit_id] = value
            produced_ids.add(unit_id)
        # Validation replays transient buffers only until their last consumer.
        # The in-memory ledger itself never retains intermediate strings.
        for unit_id in stage.inputs:
            consumers[unit_id] -= 1
            if not consumers[unit_id]:
                replay.pop(unit_id,None)
        for unit_id in stage.outputs:
            if not consumers[unit_id]:
                replay.pop(unit_id,None)
    if produced_ids != set(ledger.units):
        raise ValueError("Unproduced ledger units")
    if checked != set(expected or {}):
        raise ValueError("Expected standard M24 unit unavailable")
    if any(u not in ledger.units or ledger.units[u].page != p for p,u in ledger.page_units.items()):
        raise ValueError("Invalid normalized page identity")
    if any(u not in ledger.units or ledger.units[u].paragraph_id != p for p,u in ledger.paragraph_units.items()):
        raise ValueError("Invalid paragraph identity")
    return {"roots":sum(u.root_text is not None for u in ledger.units.values()),
            "units":len(ledger.units), "operations":len(ledger.operations), "stages":len(ledger.stages),
            "standard_outputs_checked":len(expected or {})}


def native_origins(ledger: NormalizationLedger, span: TextRange) -> tuple[Contribution, ...]:
    """Compose explicit interval relations; opaque replacements are many-to-many."""
    return NativeOriginResolver(ledger).origins(span)


class NativeOriginResolver:
    """Caller-local index for repeated queries on a completed immutable ledger."""
    def __init__(self, ledger: NormalizationLedger) -> None:
        self.ledger = ledger
        self.outputs: dict[str,list[LedgerOperation]] = {}
        for op in ledger.operations:
            if op.output.start < op.output.end:
                self.outputs.setdefault(op.output.unit,[]).append(op)
        for operations in self.outputs.values():
            operations.sort(key=lambda o:o.output.start)
        self.output_starts = {u:[o.output.start for o in operations] for u,operations in self.outputs.items()}
        self.native_starts = {u.id:[p.start for p in u.native] for u in ledger.units.values() if u.native}

    def origins(self, span: TextRange) -> tuple[Contribution, ...]:
        return _compose_origins(self.ledger,span,self.outputs,self.output_starts,self.native_starts)


def _compose_origins(ledger: NormalizationLedger, span: TextRange,
                     outputs: dict[str,list[LedgerOperation]], output_starts: dict[str,list[int]],
                     native_starts: dict[str,list[int]]) -> tuple[Contribution, ...]:
    _valid_range(span,ledger.units)
    def walk(query: TextRange, path: tuple[str, ...]) -> list[Contribution]:
        if query.unit in path:
            raise ValueError("Ledger provenance cycle")
        unit = ledger.units[query.unit]
        if query.start == query.end:
            return [Contribution(query,(),context=(query,),unresolved=("boundary_not_a_character",))]
        if unit.root_text is not None:
            if not unit.native:
                return [Contribution(query,(),unresolved=(unit.unresolved or "native_provenance_unavailable",))]
            result = []
            first = max(0,bisect_right(native_starts[query.unit],query.start)-1)
            for p in unit.native[first:]:
                if p.start >= query.end: break
                a,b = max(query.start,p.start),min(query.end,p.end)
                if a < b:
                    n = p.native
                    result.append(Contribution(TextRange(query.unit,a,b),
                        (replace(n,start=n.start+a-p.start,end=n.start+b-p.start),),
                        unresolved=(ledger.sources[n.page].layout_warning,) if ledger.sources[n.page].layout_warning else ()))
            return result
        result = []
        operations = outputs.get(query.unit,[])
        first = max(0,bisect_right(output_starts.get(query.unit,[]),query.start)-1)
        for op in operations[first:]:
            if op.output.start >= query.end: break
            a,b = max(query.start,op.output.start),min(query.end,op.output.end)
            if a >= b:
                continue
            target = TextRange(query.unit,a,b)
            if op.mode == "copy":
                inp = op.inputs[0]
                begin = inp.start + a-op.output.start
                for part in walk(TextRange(inp.unit,begin,begin+b-a),path+(query.unit,)):
                    start = a + part.output.start-begin
                    result.append(replace(part,output=TextRange(query.unit,start,start+part.output.end-part.output.start),
                                          operations=part.operations+(op.id,)))
            elif op.mode == "insert":
                result.append(Contribution(target,(),True,context=op.context,operations=(op.id,)))
            elif op.mode == "replace":
                parts = [p for inp in op.inputs for p in walk(inp,path+(query.unit,))]
                result.append(Contribution(target,tuple(n for p in parts for n in p.native),
                    any(p.synthetic for p in parts),tuple(sorted({r for p in parts for r in p.unresolved})),
                    op.context,tuple(dict.fromkeys(i for p in parts for i in p.operations))+(op.id,),
                    a != op.output.start or b != op.output.end or any(p.partial_replacement for p in parts)))
        _partition([(p.output.start-query.start,p.output.end-query.start) for p in result],query.end-query.start)
        return result
    return tuple(walk(span,()))


def ledger_diagnostic(ledger: NormalizationLedger) -> dict:
    """Explicit content-free summary; never invoked by ordinary extraction."""
    return {"kind":"m24-normalization-ledger", "schema_version":1,
            "offset_contract":"Unicode code points [start,end), local to named text units",
            "units":len(ledger.units), "stages":len(ledger.stages), "operations":len(ledger.operations),
            "operation_kinds":dict(sorted(Counter(o.kind for o in ledger.operations).items())),
            "native_pages":sorted(ledger.sources), "page_units":ledger.page_units.copy(),
            "layout_warnings":{p:s.layout_warning for p,s in ledger.sources.items() if s.layout_warning},
            "paragraph_units":ledger.paragraph_units.copy(),
            "unresolved_inputs":{u.id:u.unresolved for u in ledger.units.values() if u.unresolved}}
