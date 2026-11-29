"""Worker-owned M26 review state and conversion to the ordinary annotation commands."""

from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import pymupdf

from ..domain.annotation_commands import (
    CommandContext, CommandSource, CreateDeleteText, CreateInsertText, CreateReplaceText, CreateStickyNote,
)
from ..domain.annotation_models import AnnotationModel
from ..domain.editorial_batches import BatchPolicy, build_editorial_batches
from ..domain.editorial_classification import classify_editorial
from ..domain.editorial_localization import (
    EditorialLocation, EditorialLocalizer, iter_proposal_conflicts, native_ranges_overlap,
)
from ..domain.editorial_metadata import EditorialMetadata
from ..domain.errors import DomainValidationError, MutationErrorCode
from ..domain.identifiers import AnnotationId, new_command_id
from ..domain.note_projection import EDITORIAL_POLICY, project_notes
from ..domain.projected_reconstruction import reconstruct_projected
from ..domain.serialization import command_to_payload
from ..domain.targets import TextInsertionTarget, TextRangeTarget
from ..domain.textual_review_limits import MAX_BATCH_PROPOSALS, MAX_SESSION_PROPOSALS
from ..services.review_application import proposal_identity
from .editorial_geometry import EditorialGeometry
from .review_application import _quad_rect, _signature, _unchanged
from .review_snapshot import ReviewError, fingerprint
from .save_validation import Ref, _parse
from .selective_note_evidence import scan_note_geometry
from .sticky_note_adapter import NOTE_AUTHOR, note_target
from .structured_text import extract_page
from .unicode_resolver import UnicodeResolver


def _invalid():
    return ReviewError("REVIEW_INVALID_REQUEST", "Richiesta di revisione testuale non valida.")


def _changed():
    return ReviewError("REVIEW_SOURCE_CHANGED", "Il documento della revisione è cambiato.")


def _manifest_hash(manifest):
    return sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def _textual_range_conflict(left: EditorialLocation, right: EditorialLocation) -> bool:
    if native_ranges_overlap(left.native, right.native):
        return True
    for a in left.geometry:
        for b in right.geometry:
            same_row = (a.source.block, a.source.line) == (b.source.block, b.source.line)
            for x in map(_quad_rect, a.quads):
                for y in map(_quad_rect, b.quads):
                    # Separate, proven rows can share ascender/descent space.
                    # Preserve the guard when either quad reaches the other's midline.
                    if x.intersects(y) and (same_row or x.y0 <= (y.y0+y.y1)/2 <= x.y1
                                            or y.y0 <= (x.y0+x.y1)/2 <= y.y1):
                        return True
    return False


def prepare_textual_document(frozen, extraction_id: str, policy: BatchPolicy, *, session_id: str | None = None,
                             pages: range | None = None, geometry_mode="selective"):
    """Prepare bound readings inside the snapshot owner's synchronous request."""
    started = perf_counter()
    resolver = UnicodeResolver()
    try:
        scan = scan_note_geometry(frozen, mode=geometry_mode, unicode_resolver=resolver)
        recovery_metrics = resolver.metrics()
    finally:
        resolver.clear()
    contexts = []
    for i in range(frozen.page_count):
        extract_page(frozen, i, capture=contexts)
    source = reconstruct_projected(project_notes(scan.pages, scan.diagnostics, policy=EDITORIAL_POLICY),
                                   tuple(contexts), layout=True)
    classified = classify_editorial(source)
    prepared = perf_counter()
    batches = build_editorial_batches(classified, extraction_id, policy, session_id=session_id,
                                      unicode_readings=resolver.readings,
                                      unicode_timing=recovery_metrics["milliseconds"],
                                      pages=pages if pages is not None and len(pages) < frozen.page_count else None)
    packed = perf_counter()
    return scan, batches, recovery_metrics, {"preparation": (prepared-started)*1000,
                                              "packing": (packed-prepared)*1000}


def _base_signature(page):
    """M20 content/geometry guard plus the page's effective resource graph."""
    doc = page.parent
    current = page.xref
    parents = set()
    while current not in parents:
        parents.add(current)
        kind, value = doc.xref_get_key(current, "Resources")
        if kind != "null":
            break
        kind, parent = doc.xref_get_key(current, "Parent")
        if kind != "xref":
            value = "null"
            break
        current = int(parent.split()[0])
    else:
        raise _changed()
    digest = sha256(_signature(page).encode("ascii"))
    seen = set()

    def stable(obj):
        if isinstance(obj, Ref):
            return {"ref": obj.number}
        if isinstance(obj, dict):
            return {k: stable(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [stable(v) for v in obj]
        return obj

    def feed(obj):
        digest.update(json.dumps(stable(obj), sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode())
        digest.update(b"\n")

    root = _parse(value)
    feed(root)
    pending = [root]
    while pending:
        item = pending.pop()
        if isinstance(item, Ref) and item.number not in seen:
            seen.add(item.number)
            if len(seen) > 8192:
                raise _changed()
            definition = _parse(doc.xref_object(item.number))
            if doc.xref_is_stream(item.number):
                definition = {k: v for k, v in definition.items() if k not in ("/Length", "/Filter", "/DecodeParms")}
                digest.update(sha256(doc.xref_stream(item.number)).digest())
            feed(definition)
            pending.append(definition)
        elif isinstance(item, dict):
            pending.extend(item[key] for key in sorted(item))
        elif isinstance(item, list):
            pending.extend(item)
    return digest.digest()


@dataclass(slots=True)
class _Outcome:
    slot: int
    label: str
    batch: int
    annotation_id: str
    location: EditorialLocation
    status: str
    diagnostic: str


class TextualReviewWorker:
    def __init__(self, snapshots, application, geometry_factory=None):
        self.snapshots = snapshots
        self.application = application
        self.geometry_factory = geometry_factory
        self.clear()

    def clear(self):
        self.session = self.geometry = self.snapshot = self.job_id = None
        self.outcomes = []
        self.proofs = {}
        self.sent = {}
        self.order = ()
        self.planned = False
        self.claimed = set()
        self.planned_by_annotation = {}
        self.collected = set()
        self.selected_pages = None

    @contextmanager
    def _frozen(self):
        snapshot = self.snapshots.checked_snapshot(self.snapshot.snapshot_id)
        with pymupdf.open(snapshot.path) as pdf:
            if pdf.is_repaired or pdf.page_count != snapshot.page_count:
                raise ReviewError("REVIEW_SNAPSHOT_CHANGED", "Snapshot non valido.")
            yield pdf
            self.snapshots.checked_snapshot(snapshot.snapshot_id)

    def request(self, data: dict, text_service, identity) -> dict:
        action = data.get("action")
        if action == "prepare" and set(data) <= {
                "action", "snapshot_id", "job_id", "characters", "max_bytes", "first", "last"}:
            return self.prepare(data, text_service, identity)
        if (self.session is None or data.get("snapshot_id") != self.snapshot.snapshot_id
                or data.get("job_id") != self.job_id):
            raise _invalid()
        self.check_live(text_service, identity)
        common = {"action", "snapshot_id", "job_id"}
        if action == "batch" and set(data) == common | {"batch"} and not self.planned:
            batch = data["batch"]
            if type(batch) is not int or batch not in self.session.batches:
                raise _invalid()
            payload = self.session.batches[batch]
            self.sent[batch] = sha256(payload).hexdigest()
            return {"batch": batch, "sha256": self.sent[batch], "json": payload.decode("utf-8")}
        if action == "add" and set(data) == common | {"batch", "sha256", "proposals"} and not self.planned:
            return self.add(data)
        if action == "plan" and set(data) == common and not self.planned:
            return self.plan()
        if action == "confirm" and set(data) == common | {"slot", "command_id"} and self.planned:
            return self.confirm(data, text_service, identity)
        raise _invalid()

    def prepare(self, data, service, identity):
        if self.session is not None or not isinstance(data.get("snapshot_id"), str):
            raise _invalid()
        self.snapshot = self.snapshots.checked_snapshot(data["snapshot_id"])
        self.job_id = AnnotationId(data.get("job_id")).value
        if (self.snapshot.document_generation != service.generation or self.snapshot.document_id != service.document_id
                or not _unchanged(identity) or self.snapshot.page_count != service.document.page_count):
            raise _changed()
        if fingerprint(Path(self.snapshot.path)) != self.snapshot.sha256:
            raise ReviewError("REVIEW_SNAPSHOT_CHANGED", "Il file dello snapshot è cambiato.")
        defaults = BatchPolicy()
        policy = BatchPolicy(data.get("characters", defaults.characters), data.get("max_bytes", defaults.max_bytes))
        if policy.max_bytes > defaults.max_bytes:
            raise _invalid()
        if "first" in data or "last" in data:
            first, last = data.get("first"), data.get("last")
            if type(first) is not int or type(last) is not int or not 0 <= first <= last < self.snapshot.page_count:
                raise _invalid()
            self.selected_pages = range(first + 1, last + 2)
        with self._frozen() as frozen:
            self.order = tuple(frozen.page_xref(i) for i in range(frozen.page_count))
            scan, batches, recovery_metrics, timing = prepare_textual_document(
                frozen, self.snapshot.sha256, policy, session_id=self.snapshot.snapshot_id, pages=self.selected_pages)
            packed = perf_counter()
            self.geometry = EditorialGeometry(frozen, scan.pages)
            manifest = batches.manifest()
            try:
                provider = self.geometry_factory(self.geometry) if self.geometry_factory else self.geometry
                self.session = EditorialLocalizer(self.snapshot.document_id, self.snapshot.sha256, batches,
                                                  manifest, provider)
            finally:
                self.geometry.document = None
        self.check_live(service, identity)
        manifest_hash = _manifest_hash(manifest)
        # The archived offline run and this live session have different identities.
        content_hash = _manifest_hash({key: value for key, value in manifest.items()
                                      if key not in ("session_id", "extraction_id")})
        return {"batches": len(batches.batches), "extraction": self.snapshot.sha256,
                **({"payload_bytes": [len(batch.payload) for batch in batches.batches]}
                   if self.selected_pages is not None else {}),
                "timing_ms": {**timing, "binding": (perf_counter()-packed)*1000}, "scan_raw_pages": scan.raw_pages,
                "unicode": recovery_metrics,
                "manifest_sha256": manifest_hash, "manifest_content_sha256": content_hash}

    def add(self, data):
        batch, sha, proposals = data["batch"], data["sha256"], data["proposals"]
        if (type(batch) is not int or batch not in self.sent or sha != self.sent[batch]
                or (self.selected_pages is not None and batch in self.collected)
                or not isinstance(proposals, list)
                or any(not isinstance(p, dict) or set(p) != {"proposal_id", "proposal"}
                       or not isinstance(p["proposal_id"], str) or not 0 < len(p["proposal_id"]) <= 128 for p in proposals)):
            raise _invalid()
        if len(proposals) > MAX_BATCH_PROPOSALS or len(self.outcomes) + len(proposals) > MAX_SESSION_PROPOSALS:
            raise ReviewError("REVIEW_PROPOSAL_LIMIT", "Limite tecnico di proposte raggiunto.")
        results = []
        try:
            with self._frozen() as frozen:
                self.geometry.document = frozen
                for item in proposals:
                    slot = len(self.outcomes) + len(results)
                    location = self.session.resolve(self.session.binding(batch), self.session.batches[batch],
                                                    str(slot), item["proposal"])
                    status, diagnostic = location.status, location.diagnostic
                    if status == "applicable" and not self.in_selection(self.page_for(location)):
                        status, diagnostic = "outside_selection", "target_page_not_selected"
                    results.append(_Outcome(slot, item["proposal_id"], batch,
                                            proposal_identity(self.job_id, str(batch), slot), location,
                                            status, diagnostic))
                    if status == "applicable":
                        page = self.page_for(location)
                        if page not in self.proofs:
                            self.proofs[page] = _base_signature(frozen[page-1])
        finally:
            self.geometry.document = None
        self.outcomes.extend(results)
        self.collected.add(batch)
        return {"collected": len(results)}

    def plan(self):
        locations = tuple(row.location for row in self.outcomes)
        applicable = tuple(row.location for row in self.outcomes if row.status == "applicable")
        blocked, repeats = set(), set()
        for first, second, kind in iter_proposal_conflicts(applicable):
            a, b = int(first), int(second)
            if kind == "duplicate":
                repeats.add(b)
            elif locations[a].proposal.action != "comment" and locations[b].proposal.action != "comment":
                blocked.update((a, b))
        for row in self.outcomes:
            if row.slot in blocked:
                row.status, row.diagnostic = "conflict", "incompatible_session_proposals"
            elif row.slot in repeats:
                row.status, row.diagnostic = "duplicate", "equivalent_native_target"
        self.planned = True
        self.planned_by_annotation = {row.annotation_id: row for row in self.outcomes
                                      if row.status == "applicable"}
        return {"outcomes": [dict(slot=r.slot, proposal_id=r.label, batch=r.batch, annotation_id=r.annotation_id,
                                  status=r.status, diagnostic=r.diagnostic,
                                  pages=tuple(dict.fromkeys(n.page for n in r.location.native)) or (
                                      (r.location.comment_anchor[0],) if r.location.comment_anchor else ()),
                                  timing_ms={phase: value*1000 for phase, value in r.location.timings})
                             for r in self.outcomes],
                "raw_pages": self.geometry.raw_pages, "hydrated_rows": self.geometry.hydrated_rows}

    @staticmethod
    def page_for(location):
        if location.comment_anchor is not None:
            return location.comment_anchor[0]
        if location.caret is not None:
            return location.caret.page
        return location.native[0].page

    def in_selection(self, page: int) -> bool:
        return self.selected_pages is None or page in self.selected_pages

    def check_live(self, service, identity, page=None):
        self.snapshots.checked_snapshot(self.snapshot.snapshot_id)
        pdf = service.document
        if (self.snapshot.document_id != service.document_id or self.snapshot.document_generation != service.generation
                or not _unchanged(identity) or pdf.page_count != len(self.order)
                or any(pdf.page_xref(i) != xref for i, xref in enumerate(self.order))):
            raise _changed()
        if page is not None and _base_signature(pdf[page-1]) != self.proofs[page]:
            raise _changed()

    def confirm(self, data, service, identity):
        slot = data["slot"]
        if (type(slot) is not int or not 0 <= slot < len(self.outcomes) or slot in self.claimed
                or self.outcomes[slot].status != "applicable"):
            raise _invalid()
        row = self.outcomes[slot]
        page = self.page_for(row.location)
        if not self.in_selection(page):
            raise _invalid()
        started = perf_counter()
        self.check_live(service, identity, page)
        context = CommandContext(data["command_id"], service.document_id, service.generation,
                                 CommandSource.AI, review_snapshot_id=self.snapshot.snapshot_id)
        command = self.command(service, context, row, page-1)

        def guard():
            try:
                self.check_live(service, identity, page)
            except ReviewError:
                raise DomainValidationError(MutationErrorCode.REVIEW_DOCUMENT_CHANGED) from None
            self.claimed.add(slot)

        def compare(other: AnnotationModel) -> bool | None:
            prior = self.planned_by_annotation.get(other.annotation_id.value)
            if (prior is None or prior.slot not in self.claimed
                    or not isinstance(other.target, TextRangeTarget)
                    or other.target.snapshot_id != self.snapshot.snapshot_id
                    or other.document_generation != context.document_generation
                    or other.target.quads != tuple(q for line in prior.location.geometry for q in line.quads)):
                return None
            return _textual_range_conflict(row.location, prior.location)

        self.application.permit(command, guard, compare if isinstance(command.target, TextRangeTarget) else None)
        return {"command": command_to_payload(command), "conversion_ms": (perf_counter()-started)*1000}

    def command(self, service, context, row, page):
        result = row.location
        p = result.proposal
        annotation_id = AnnotationId(row.annotation_id)
        if p.action == "comment":
            target = note_target(service.document[page], result.comment_anchor[1])
            return CreateStickyNote(context, target, p.reason, annotation_id)
        metadata = EditorialMetadata(p.reason, NOTE_AUTHOR)
        if p.action == "insert":
            caret = result.caret
            target = TextInsertionTarget(new_command_id(), page, caret.bottom, caret.affinity, p.before, p.after,
                                         self.snapshot.snapshot_id, caret.native_offset, caret.top)
            service.remember_confirmed(target)
            return CreateInsertText(context, target, p.replacement, annotation_id, metadata)
        body = json.loads(self.session.batches[row.batch])
        item = next(i for i in (*body["blocks"], *body.get("notes", ())) if i["id"] == p.id)
        a, b = result.transmitted
        target = TextRangeTarget.create(page, tuple(q for line in result.geometry for q in line.quads),
                                       item["text"][a:b], snapshot_id=self.snapshot.snapshot_id,
                                       start_char_index=result.native[0].start, end_char_index=result.native[-1].end-1)
        service.remember_confirmed(target)
        if p.action == "delete":
            return CreateDeleteText(context, target, annotation_id, metadata)
        return CreateReplaceText(context, target, p.replacement, annotation_id, metadata)
