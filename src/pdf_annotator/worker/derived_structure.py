"""Native PDF page selection and preservation checks for derived files."""

from bisect import bisect_right
from dataclasses import dataclass
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .derived_forms import prepare_forms, visual_digest
from .derived_objects import (
    UnsupportedStructure, _object, _replace, _resolved, _serialize, _set_annotations, _without,
)
from .review_snapshot import write_snapshot
from .save_validation import Ref, _parse, inspect_pages, semantic_digest

if TYPE_CHECKING:
    import pymupdf


class DerivativeValidationError(ValueError):
    pass


_NAVIGATION = {"/Pages", "/Names", "/Dests", "/Outlines", "/PageLabels"}
_STATIC_CATALOG = {
    "/Type", "/Version", "/Extensions", "/Lang", "/Metadata", "/Info",
    "/ViewerPreferences", "/PageLayout", "/PageMode", "/OutputIntents",
    "/OCProperties", "/URI", "/MarkInfo", "/AcroForm",
    "/StructTreeRoot", "/AF",
}
_PRESENTATION_CATALOG = {"/Version", "/Extensions", "/OutputIntents", "/OCProperties"}
_PAGE_ACCESSORY = {"/AA", "/PresSteps", "/PieceInfo", "/AF", "/Metadata", "/Thumb"}
_INHERITED = ("/Resources", "/MediaBox", "/CropBox", "/Rotate")
_OUTLINE_TREE = {"/Parent", "/Prev", "/Next", "/First", "/Last", "/Count"}
_EXTERNAL_ACTIONS = {"/URI", "/GoToR", "/Launch"}
_ACTION_KEYS = {
    "/GoTo": {"/D"}, "/URI": {"/URI", "/IsMap"},
    "/GoToR": {"/D", "/F", "/NewWindow"}, "/Launch": {"/F", "/Win", "/Mac", "/Unix", "/NewWindow"},
}


def _outline_content(obj: dict) -> dict:
    return {key: value for key, value in obj.items()
            if key not in _OUTLINE_TREE and not (key in ("/A", "/Dest") and value == "null")}


class ProjectionLog:
    def __init__(self) -> None:
        self.changes: dict[tuple[str, str], int] = {}

    def record(self, action: str, structure: str) -> None:
        key = action, structure
        self.changes[key] = self.changes.get(key, 0) + 1

    def emit(self) -> None:
        for (action, structure), count in sorted(self.changes.items()):
            # Structure names come from fixed categories, never PDF values or
            # arbitrary proprietary names which can contain user identifiers.
            logging.getLogger("pdf_annotator").info(
                "derive structure=%s action=%s count=%d", structure, action, count)


def _reachable(doc: "pymupdf.Document", roots: list, stop: set[int],
               cache: dict[int, Any], *, forbid_signatures: bool = False) -> set[int]:
    reached = set()
    pending = list(roots)
    while pending:
        obj = pending.pop()
        if isinstance(obj, Ref):
            xref = obj.number
            if xref in reached:
                continue
            reached.add(xref)
            if xref not in stop:
                if xref not in cache:
                    cache[xref] = _parse(doc.xref_object(xref))
                pending.append(cache[xref])
        elif isinstance(obj, list):
            pending.extend(obj)
        elif isinstance(obj, dict):
            if forbid_signatures and (obj.get("/Type") in ("/Sig", "/DocTimeStamp")
                                      or "/ByteRange" in obj):
                raise UnsupportedStructure("Una firma digitale è collegata a contenuti o annotazioni da conservare.")
            pending.extend(obj.values())
    return reached


def _safe_optional(doc: "pymupdf.Document", value: Any, forbidden: set[int],
                   boundary: set[int], cache: dict[int, Any]) -> bool:
    try:
        return not (_reachable(doc, [value], forbidden | boundary, cache,
                               forbid_signatures=True) & forbidden)
    except (ValueError, RuntimeError):
        return False


def _catalog_policy(doc: "pymupdf.Document", catalog: dict, *, subset: bool,
                    log: ProjectionLog) -> None:
    xref = doc.pdf_catalog()
    for key in list(catalog):
        if (key in _NAVIGATION
                or key in _STATIC_CATALOG and not (subset and key in {"/StructTreeRoot", "/MarkInfo", "/AF"})):
            continue
        _replace(doc, xref, catalog, key)
        category = key if key in {"/StructTreeRoot", "/MarkInfo", "/AF", "/AA", "/OpenAction", "/Perms",
                                  "/DSS", "/Legal", "/PieceInfo", "/FICL:Enfocus"} else "catalogo proprietario o accessorio"
        log.record("rimosso", category)
    names = _resolved(doc, catalog.get("/Names", {}))
    if not isinstance(names, dict):
        names = {}
    keep = {"/Dests"} if subset else {"/Dests", "/EmbeddedFiles"}
    if (removed := names.keys() - keep):
        for key in removed:
            log.record("rimosso", "/Names/EmbeddedFiles" if key == "/EmbeddedFiles" else "alberi /Names accessori")
    if removed or ("/Names" in catalog and not names):
        filtered = {key: value for key, value in names.items() if key in keep}
        _replace(doc, xref, catalog, "/Names", filtered or "null")
    if subset and catalog.get("/PageMode") == "/UseAttachments":
        _replace(doc, xref, catalog, "/PageMode")
        log.record("adattato", "modalità di apertura sugli allegati")


def _navigation_action(doc: "pymupdf.Document", xref: int, obj: dict, indices: dict[int, int],
                       names: dict, log: ProjectionLog) -> tuple[int | None, bool]:
    had_destination = any(obj.get(key, "null") != "null" for key in ("/A", "/Dest"))
    if "/AA" in obj:
        _replace(doc, xref, obj, "/AA")
        log.record("rimosso", "azioni aggiuntive")
    try:
        action = _resolved(doc, obj.get("/A"))
        if isinstance(action, dict) and action.get("/S") in _ACTION_KEYS:
            extra = action.keys() - (_ACTION_KEYS[action["/S"]] | {"/Type", "/S"})
            if extra:
                _replace(doc, xref, obj, "/A", _without(action, extra))
                log.record("adattato", "azioni concatenate o estese")
        return _destination_page(doc, xref, obj, indices, names), True
    except (ValueError, RuntimeError, TypeError):
        for key in ("/A", "/Dest"):
            if key in obj:
                _replace(doc, xref, obj, key)
        if had_destination:
            log.record("rimosso", "destinazione o azione non valida")
        return None, not had_destination


def _link_has_appearance(doc: "pymupdf.Document", obj: dict) -> bool:
    if obj.get("/AP", "null") != "null":
        return True
    style = _resolved(doc, obj.get("/BS"))
    border = _resolved(doc, obj.get("/Border"))
    width = style.get("/W", "1") if isinstance(style, dict) else (
        border[2] if isinstance(border, list) and len(border) >= 3 else "1")
    try:
        return float(width) != 0
    except (ValueError, TypeError):
        return True


def _page_object(doc: "pymupdf.Document", xref: int, cache: dict[int, dict]) -> dict:
    # A new page tree can promote inherited values into the leaf dictionary.
    # Compare the effective page dictionary without depending on tree shape.
    if xref not in cache:
        cache[xref] = _object(doc, xref)
    obj = {key: value for key, value in cache[xref].items() if value != "null"}
    parent = obj.pop("/Parent", None)
    visited = {xref}
    while isinstance(parent, Ref) and any(key not in obj for key in _INHERITED):
        if parent.number in visited:
            raise ValueError("Cyclic PDF page tree")
        visited.add(parent.number)
        if parent.number not in cache:
            cache[parent.number] = _object(doc, parent.number)
        ancestor = cache[parent.number]
        for key in _INHERITED:
            if ancestor.get(key, "null") != "null":
                obj.setdefault(key, ancestor[key])
        parent = ancestor.get("/Parent")
    if obj.get("/Rotate") == "0":
        obj.pop("/Rotate")
    return obj


def _destination_page(doc: "pymupdf.Document", xref: int, obj: dict,
                      indices: dict[int, int], names: dict) -> int | None:
    action = obj.get("/A", "null")
    destination = obj.get("/Dest", "null")
    key = "Dest"
    if obj.get("/AA", "null") != "null" or (action != "null" and destination != "null"):
        raise UnsupportedStructure("Il PDF contiene azioni di navigazione multiple.")
    if action != "null":
        if isinstance(action, Ref):
            xref, key = action.number, "D"
            action = _object(doc, xref)
        else:
            key = "A/D"
        if not isinstance(action, dict) or "/Next" in action:
            raise UnsupportedStructure("Il PDF contiene azioni di navigazione concatenate.")
        if action.get("/S") in _EXTERNAL_ACTIONS:
            return None
        if action.get("/S") != "/GoTo":
            raise UnsupportedStructure("Il PDF contiene un'azione di navigazione non supportata.")
        destination = action.get("/D")
        if destination in (None, "null"):
            raise UnsupportedStructure("Un collegamento interno è privo di destinazione.")
    if destination == "null":
        return None
    if isinstance(destination, Ref):
        destination = _parse(doc.xref_object(destination.number))
    if isinstance(destination, list) and destination and isinstance(destination[0], Ref):
        if destination[0].number in indices:
            return indices[destination[0].number]
    kind, name = doc.xref_get_key(xref, key)
    if kind in ("name", "string"):
        named = names.get(name.removeprefix("/") if kind == "name" else name)
        if named is not None and 0 <= named.get("page", -1) < len(indices):
            return named["page"]
    raise UnsupportedStructure("Il PDF contiene una destinazione interna non risolta.")


def _label_rules(doc: "pymupdf.Document", tree: Any) -> dict[int, dict]:
    # Keep raw /P strings. PyMuPDF's label helpers split on '/' in the
    # prefix and interpolate an unescaped Python string on write.
    if tree is None:
        return {}
    pending = [tree]
    visited = set()
    rules = {}
    while pending:
        node = pending.pop()
        if isinstance(node, Ref):
            if node.number in visited:
                raise ValueError("Cyclic page label tree")
            visited.add(node.number)
            node = _object(doc, node.number)
        if not isinstance(node, dict):
            raise ValueError("Invalid page label tree")
        kids = node.get("/Kids")
        if isinstance(kids, Ref):
            kids = _parse(doc.xref_object(kids.number))
        if isinstance(kids, list) and "/Nums" not in node:
            pending.extend(kids)
            continue
        numbers = node.get("/Nums")
        if isinstance(numbers, Ref):
            numbers = _parse(doc.xref_object(numbers.number))
        if not isinstance(numbers, list) or len(numbers) % 2 or "/Kids" in node:
            raise ValueError("Invalid page label numbers")
        for index, value in zip(numbers[::2], numbers[1::2], strict=True):
            if isinstance(value, Ref):
                value = _object(doc, value.number)
            if not isinstance(index, str) or not index.isdecimal() or not isinstance(value, dict):
                raise ValueError("Invalid page label rule")
            number = int(index)
            first = value.get("/St", "1")
            if (number in rules or number >= doc.page_count
                    or not isinstance(first, str) or not first.isdecimal() or int(first) < 1
                    or value.get("/S") not in (None, "/D", "/r", "/R", "/a", "/A")):
                raise ValueError("Invalid page label rule")
            rules[number] = value
    if 0 not in rules:
        raise ValueError("Missing first page label rule")
    return rules


def _project_labels(rules: dict[int, dict], pages: tuple[int, ...]) -> dict[int, dict]:
    if not rules:
        return {}
    starts = sorted(rules)
    selected = {}
    previous_rule = previous_source = None
    for index, source in enumerate(pages):
        start = starts[bisect_right(starts, source) - 1]
        rule = rules[start]
        if start != previous_rule or ("/S" in rule and source != previous_source + 1):
            selected[index] = rule.copy()
            if "/S" in rule and source != start:
                selected[index]["/St"] = str(int(rule.get("/St", "1")) + source - start)
        previous_rule, previous_source = start, source
    return selected


def _outlines(doc: "pymupdf.Document", indices: dict[int, int], names: dict,
              kept: set[int], log: ProjectionLog) -> list[tuple[int, int, dict]]:
    path: list[int] = []
    rows = []
    keep = set()
    for level, _, _, details in doc.get_toc(simple=False):
        xref = details["xref"]
        obj = _object(doc, xref)
        target, _ = _navigation_action(doc, xref, obj, indices, names, log)
        for key in obj.keys() - (_OUTLINE_TREE | {"/Title", "/C", "/F", "/A", "/Dest"}):
            _replace(doc, xref, obj, key)
            log.record("rimosso", "voce accessoria del segnalibro")
        del path[level - 1:]
        path.append(xref)
        if target is None or target in kept:
            keep.update(path)
        rows.append((level, xref, obj, target))
    result = []
    for level, xref, obj, target in rows:
        if xref in keep:
            if target is not None and target not in kept:
                for key in ("/A", "/Dest"):
                    if key in obj:
                        doc.xref_set_key(xref, key[1:], "null")
                        del obj[key]
            result.append((level, xref, _outline_content(obj)))
    if len(result) != len(rows):
        log.record("adattato", "segnalibri")
    return result


def _project_outlines(doc: "pymupdf.Document", catalog: dict, indices: dict[int, int],
                      names: dict, kept: set[int], log: ProjectionLog) -> list[tuple[int, int, dict]]:
    try:
        return _outlines(doc, indices, names, kept, log)
    except (ValueError, RuntimeError, KeyError, TypeError):
        _replace(doc, doc.pdf_catalog(), catalog, "/Outlines")
        log.record("rimosso", "segnalibri non validi")
        return []


@dataclass(frozen=True)
class SelectionProof:
    xrefs: tuple[int, ...]
    forbidden: frozenset[int]
    graph: str
    page_digest: str
    appearances: dict[int, bytes]
    outlines: list[tuple[int, int, dict]]
    names: dict
    labels: dict[int, dict]


def _page_graph(doc: "pymupdf.Document", xrefs: tuple[int, ...],
                objects: dict[int, dict], forbidden: frozenset[int]) -> str:
    return semantic_digest(doc, roots={
        "catalog": {key: value for key, value in _object(doc, doc.pdf_catalog()).items()
                    if key not in _NAVIGATION and value != "null"},
        "info": _parse(doc.pdf_trailer()).get("/Info"),
        "pages": [Ref(xref) for xref in xrefs],
    }, replacements=objects, forbidden=forbidden)


def _annotations(doc: "pymupdf.Document", pages: dict[int, dict]) -> dict[int, tuple[int, dict]]:
    owners = {}
    for page, obj in pages.items():
        annotations = _resolved(doc, obj.get("/Annots", []))
        if annotations in ("null", None):
            continue
        if not isinstance(annotations, list):
            raise UnsupportedStructure("L’elenco delle annotazioni di una pagina non è valido.")
        for item in annotations:
            if not isinstance(item, Ref) or item.number in owners:
                raise UnsupportedStructure("Non è possibile attribuire un’annotazione a una sola pagina.")
            owners[item.number] = page, _object(doc, item.number)
    return owners


def _adjust_relations(doc: "pymupdf.Document", owners: dict[int, tuple[int, dict]],
                      keep: set[int], log: ProjectionLog) -> None:
    for xref, (page, obj) in owners.items():
        for key in ("/IRT", "/Parent", "/Popup"):
            if key == "/Parent" and obj.get("/Subtype") != "/Popup":
                continue
            relation = obj.get(key, "null")
            if relation == "null":
                continue
            related = owners.get(relation.number) if isinstance(relation, Ref) else None
            if related is None:
                if page in keep:
                    raise UnsupportedStructure("Un’annotazione rimanda a un commento o a un popup non valido.")
                continue
            if (page in keep) == (related[0] in keep):
                continue
            reply = key == "/IRT" and obj.get("/RT", "/R") == "/R"
            editorial = (related[1].get("/Subtype") in ("/Caret", "/StrikeOut")
                         or doc.xref_get_key(xref, "Subj") == ("string", "Motivazione"))
            if not reply or editorial:
                raise UnsupportedStructure(
                    "La selezione separerebbe un’annotazione dalla sua correzione, motivazione o finestra associata.")
            if page in keep:
                _replace(doc, xref, obj, "/IRT")
                if "/RT" in obj:
                    _replace(doc, xref, obj, "/RT")
                log.record("adattato", "risposte tra pagine")


def _excluded_dependencies(doc: "pymupdf.Document", discarded_pages: list[dict],
                           kept_pages: dict[int, dict], owners: dict[int, tuple[int, dict]],
                           discarded_annotations: set[int], presentation: list, boundary: set[int],
                           cache: dict[int, Any]) -> set[int]:
    def page_roots(objects, keys):
        return [obj[key] for obj in objects for key in keys & obj.keys()]

    def annot_roots(objects):
        return page_roots(objects, {"/AP", "/FS", "/OC", "/Sound", "/3DD", "/RichMediaContent"})

    page_keys = {"/Contents", "/Resources", "/Group", "/Thumb"}
    discarded = page_roots(discarded_pages, page_keys) + annot_roots(
        owners[xref][1] for xref in discarded_annotations)
    if not discarded:
        return set()
    retained = page_roots(kept_pages.values(), page_keys) + presentation + annot_roots(
        obj for xref, (page, obj) in owners.items() if page in kept_pages and xref not in discarded_annotations)
    excluded = _reachable(doc, discarded, boundary, cache) - _reachable(doc, retained, boundary, cache)
    # A private reference from another resource does not make an excluded
    # page's content stream into a shared page content stream.
    dropped_contents = page_roots(discarded_pages, {"/Contents"})
    retained_contents = page_roots(kept_pages.values(), {"/Contents"})
    excluded |= (_reachable(doc, dropped_contents, boundary, cache)
                 - _reachable(doc, retained_contents, boundary, cache))
    return excluded - boundary


def _select(doc: "pymupdf.Document", pages: tuple[int, ...], catalog: dict,
            cancelled) -> SelectionProof:
    log = ProjectionLog()
    kept = set(pages)
    indices = {doc.page_xref(index): index for index in range(doc.page_count)}
    selected = {doc.page_xref(index): index for index in pages}
    selected_xrefs = tuple(selected)
    subset = len(pages) != doc.page_count
    _catalog_policy(doc, catalog, subset=subset, log=log)
    page_cache = {}
    original = {}
    for xref in indices:
        cancelled()
        original[xref] = _page_object(doc, xref, page_cache)
    owners = _annotations(doc, original)
    _adjust_relations(doc, owners, selected.keys(), log)
    appearances = prepare_forms(doc, catalog, original, selected, owners, cancelled, log.record)
    page_cache.clear()
    try:
        names = doc.resolve_names()
        names_valid = all(0 <= value.get("page", -1) < doc.page_count for value in names.values())
    except (ValueError, RuntimeError):
        names_valid = False
    if not names_valid:
        names = {}
        _replace(doc, doc.pdf_catalog(), catalog, "/Dests")
        name_tree = _resolved(doc, catalog.get("/Names", {}))
        _replace(doc, doc.pdf_catalog(), catalog, "/Names",
                 _without(name_tree, {"/Dests"}) or "null")
        log.record("rimosso", "destinazioni con nome non risolte")
    remap = {source: dest for dest, source in enumerate(pages)}
    projected_names = {name: {**value, "page": remap[value["page"]]}
                       for name, value in names.items() if value.get("page") in kept}
    if projected_names.keys() != names.keys():
        log.record("adattato", "destinazioni con nome")
    try:
        labels = _project_labels(_label_rules(doc, catalog.get("/PageLabels")), pages)
    except (ValueError, RuntimeError):
        labels = {}
        _replace(doc, doc.pdf_catalog(), catalog, "/PageLabels")
        log.record("rimosso", "etichette di pagina non valide")
    outlines = _project_outlines(doc, catalog, indices, names, kept, log)
    forbidden = indices.keys() - selected.keys()
    forbidden |= {xref for xref, (page, obj) in owners.items()
                  if page not in selected or obj.get("/Subtype") == "/Widget"}

    selected_objects = {}
    for xref in selected:
        cancelled()
        obj = _page_object(doc, xref, page_cache)
        removal = {"/AA", "/PresSteps"}
        if subset:
            removal |= {"/StructParents", "/StructParent"}
        for key in removal & obj.keys():
            _replace(doc, xref, obj, key)
            log.record("rimosso", key)
        annotations = []
        refs = _resolved(doc, obj.get("/Annots", []))
        for ref in ([] if refs == "null" else refs):
            annot = owners[ref.number][1]
            if annot.get("/Subtype") == "/Link":
                target, valid = _navigation_action(doc, ref.number, annot, indices, names, log)
                if not valid or (target is not None and target not in kept):
                    log.record("rimosso", "destinazioni di link")
                    if not _link_has_appearance(doc, annot):
                        forbidden.add(ref.number)
                        continue
                    for key in ("/A", "/Dest"):
                        if key in annot:
                            _replace(doc, ref.number, annot, key)
            else:
                for key in ("/A", "/AA", "/Dest"):
                    if key in annot:
                        _replace(doc, ref.number, annot, key)
                        log.record("rimosso", "azioni di annotazione")
            if subset and "/StructParent" in annot:
                _replace(doc, ref.number, annot, "/StructParent")
                log.record("rimosso", "riferimenti ai tag")
            annotations.append(ref)
        _set_annotations(doc, xref, obj, annotations)
        selected_objects[xref] = obj

    cache = {}
    boundary = set(indices) | owners.keys() | set(page_cache)
    boundary.add(doc.pdf_catalog())
    presentation = [catalog[key] for key in _PRESENTATION_CATALOG & catalog.keys()]
    # A baked widget's appearance is now among the selected page resources.
    # Its field and unselected appearances must not survive the projection.
    discarded_pages = [obj for xref, obj in original.items() if xref not in selected]
    forbidden |= _excluded_dependencies(doc, discarded_pages, selected_objects, owners,
                                        forbidden & owners.keys(), presentation, boundary, cache)
    # The catalog and old page tree must not be used as back doors from retained
    # page data. /Parent is already projected out of each selected page.
    page_boundary = set(page_cache) - set(selected)
    page_boundary.add(doc.pdf_catalog())
    for xref, obj in selected_objects.items():
        for key in _PAGE_ACCESSORY & obj.keys():
            if not _safe_optional(doc, obj[key], forbidden | page_boundary, set(selected) | owners.keys(), cache):
                _replace(doc, xref, obj, key)
                log.record("rimosso", key)
    for key in (catalog.keys() - _NAVIGATION - _PRESENTATION_CATALOG):
        if not _safe_optional(doc, catalog[key], forbidden, set(selected), cache):
            _replace(doc, doc.pdf_catalog(), catalog, key)
            log.record("rimosso", key)
    name_tree = _resolved(doc, catalog.get("/Names", {}))
    if "/EmbeddedFiles" in name_tree and not _safe_optional(
            doc, name_tree["/EmbeddedFiles"], forbidden | page_boundary, set(selected), cache):
        _replace(doc, doc.pdf_catalog(), catalog, "/Names",
                 _without(name_tree, {"/EmbeddedFiles"}) or "null")
        log.record("rimosso", "/Names/EmbeddedFiles")
    info = _parse(doc.pdf_trailer()).get("/Info")
    if not _safe_optional(doc, info, forbidden | page_boundary, set(selected), cache):
        doc.xref_set_key(-1, "Info", "null")
        log.record("rimosso", "metadati Info")
    try:
        _reachable(doc, list(selected_objects.values()) + presentation,
                   forbidden | set(selected), cache, forbid_signatures=True)
        graph = _page_graph(doc, selected_xrefs, selected_objects, frozenset(forbidden | page_boundary))
    except (ValueError, RuntimeError) as exc:
        if isinstance(exc, UnsupportedStructure):
            raise
        raise UnsupportedStructure(
            "Una risorsa, un’annotazione o una struttura di stampa o dei livelli rimanda a oggetti esclusi o non validi.") from exc

    page_digest = inspect_pages(doc, pages)
    cancelled()
    if subset:
        doc.select(pages)
        for key, value in _without(catalog, _NAVIGATION).items():
            doc.xref_set_key(doc.pdf_catalog(), key[1:], _serialize(value))
        for xref, obj in selected_objects.items():
            doc.xref_set_key(xref, "Annots", _serialize(obj.get("/Annots", "null")))
        if labels:
            numbers = [value for index, rule in labels.items() for value in (str(index), rule)]
            doc.xref_set_key(doc.pdf_catalog(), "PageLabels", _serialize({"/Nums": numbers}))
    log.emit()
    return SelectionProof(selected_xrefs, frozenset(forbidden), graph, page_digest, appearances,
                          outlines, projected_names, labels)


def _verify(doc: "pymupdf.Document", proof: SelectionProof) -> None:
    xrefs = tuple(doc.page_xref(index) for index in range(doc.page_count))
    cache: dict[int, dict] = {}
    objects = {xref: _page_object(doc, xref, cache) for xref in xrefs}
    for obj in objects.values():
        if _resolved(doc, obj.get("/Annots")) in (None, [], "null"):
            obj.pop("/Annots", None)
    outlines = [(level, dest["xref"], _outline_content(_object(doc, dest["xref"])))
                for level, _, _, dest in doc.get_toc(simple=False)]
    if (xrefs != proof.xrefs or _page_graph(doc, xrefs, objects, proof.forbidden) != proof.graph
            or inspect_pages(doc) != proof.page_digest or outlines != proof.outlines
            or any(visual_digest(doc[index]) != proof.appearances[xref]
                   for index, xref in enumerate(xrefs) if xref in proof.appearances)
            or doc.resolve_names() != proof.names
            or _label_rules(doc, _object(doc, doc.pdf_catalog()).get("/PageLabels")) != proof.labels):
        raise DerivativeValidationError("Il PDF generato non coincide con le pagine e le annotazioni selezionate.")
    # Include navigation trees in the final graph scan, rejecting references
    # to excluded objects even if a high-level API ignored the destination.
    semantic_digest(doc, forbidden=proof.forbidden)
    for xref in proof.forbidden:
        if xref >= doc.xref_length():
            continue
        try:
            obj = doc.xref_object(xref)
        except RuntimeError as exc:
            if "cannot find object in xref" not in str(exc):
                raise
        else:
            if obj not in ("", "null"):
                raise DerivativeValidationError("Il PDF generato contiene ancora dati di una pagina esclusa.")


def write_validated_derivative(snapshot: Path, candidate: Path, pages: tuple[int, ...],
                               source_digest: str, cancelled, *, verify_snapshot: bool) -> None:
    import pymupdf

    with pymupdf.open(snapshot) as doc:
        if (doc.needs_pass or doc.is_encrypted or (doc.metadata or {}).get("encryption")
                or _parse(doc.pdf_trailer()).get("/Encrypt", "null") != "null"):
            raise UnsupportedStructure("Il PDF è cifrato o protetto.")
        if verify_snapshot and semantic_digest(doc) != source_digest:
            raise ValueError("Snapshot differs from the live source")
        proof = _select(doc, pages, _object(doc, doc.pdf_catalog()), cancelled)
        cancelled()
        write_snapshot(doc, candidate, garbage=1)
    cancelled()
    try:
        with pymupdf.open(candidate) as doc:
            _verify(doc, proof)
    except DerivativeValidationError:
        raise
    except (ValueError, RuntimeError) as exc:
        raise DerivativeValidationError("Il PDF generato non si riapre correttamente o contiene riferimenti non validi.") from exc
