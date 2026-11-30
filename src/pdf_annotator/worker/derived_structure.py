"""Native PDF page selection and preservation checks for derived files."""

from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .review_snapshot import write_snapshot
from .save_validation import Ref, _parse, inspect_pages, semantic_digest

if TYPE_CHECKING:
    import pymupdf


class UnsupportedStructure(ValueError):
    pass


_NAVIGATION = {"/Pages", "/Names", "/Dests", "/Outlines", "/PageLabels"}
_STATIC_CATALOG = {
    "/Type", "/Version", "/Extensions", "/Lang", "/Metadata", "/Info",
    "/ViewerPreferences", "/PageLayout", "/PageMode", "/OutputIntents",
    "/OCProperties", "/URI", "/MarkInfo", "/PieceInfo", "/AcroForm",
}
_EMPTY_FORM_KEYS = {"/Fields", "/DA", "/DR"}
_INHERITED = ("/Resources", "/MediaBox", "/CropBox", "/Rotate")
_OUTLINE_TREE = {"/Parent", "/Prev", "/Next", "/First", "/Last", "/Count"}
_EXTERNAL_ACTIONS = {"/URI", "/GoToR", "/Launch"}


def _object(doc: "pymupdf.Document", xref: int) -> dict[str, Any]:
    value = _parse(doc.xref_object(xref))
    if not isinstance(value, dict):
        raise ValueError("Expected PDF dictionary")
    return value


def _serialize(value: Any) -> str:
    # Values come from the safe-save tokenizer, including the original
    # quoting of PDF names, Unicode strings, and numbers.
    if isinstance(value, Ref):
        return f"{value.number} 0 R"
    if isinstance(value, dict):
        return "<< " + " ".join(f"{key} {_serialize(item)}" for key, item in value.items()) + " >>"
    if isinstance(value, list):
        return "[ " + " ".join(map(_serialize, value)) + " ]"
    return value


def _without(obj: dict, keys: set[str]) -> dict:
    return {key: value for key, value in obj.items() if key not in keys}


def _outline_content(obj: dict) -> dict:
    return {key: value for key, value in obj.items()
            if key not in _OUTLINE_TREE and not (key in ("/A", "/Dest") and value == "null")}


def _guard_structures(doc: "pymupdf.Document", catalog: dict, *, subset: bool) -> None:
    if doc.get_sigflags() > 0 or "/Perms" in catalog:
        raise UnsupportedStructure("Il PDF contiene firme digitali o permessi di certificazione.")
    if "/AcroForm" in catalog:
        form = catalog["/AcroForm"]
        if isinstance(form, Ref):
            form = _parse(doc.xref_object(form.number))
        if not isinstance(form, dict):
            raise UnsupportedStructure("Il dizionario dei moduli PDF (/AcroForm) non è valido.")
        fields = form.get("/Fields")
        if isinstance(fields, Ref):
            fields = _parse(doc.xref_object(fields.number))
        if fields != []:
            raise UnsupportedStructure("Il PDF contiene un modulo interattivo (/AcroForm con campi).")
        extra = form.keys() - _EMPTY_FORM_KEYS
        if extra:
            raise UnsupportedStructure(f"Il dizionario /AcroForm contiene voci non supportate ({', '.join(sorted(extra))}).")
        appearance, resources = (
            _parse(doc.xref_object(value.number)) if isinstance(value, Ref) else value
            for value in (form.get("/DA", "()"), form.get("/DR", {}))
        )
        if not (isinstance(appearance, str) and appearance.startswith(("(", "<")) and isinstance(resources, dict)):
            raise UnsupportedStructure("I valori predefiniti /DA o /DR del dizionario /AcroForm non sono validi.")
        # Subsets check every page for widgets during projection. The full
        # document path must also reject widget annotations outside /Fields.
        if not subset and any(doc.xref_get_key(xref, "Subtype")[1] == "/Widget"
                              for page in doc for xref, _, _ in page.annot_xrefs()):
            raise UnsupportedStructure("Il PDF contiene widget di modulo (/Widget) fuori da /AcroForm/Fields.")
    if not subset:
        return
    names = catalog.get("/Names", {})
    if isinstance(names, Ref):
        names = _object(doc, names.number)
    if doc.embfile_count() or "/AF" in catalog or (isinstance(names, dict) and "/EmbeddedFiles" in names):
        raise UnsupportedStructure("Il PDF contiene allegati a livello di documento.")
    if "/StructTreeRoot" in catalog:
        raise UnsupportedStructure(
            "Il PDF contiene una struttura di accessibilità. È disponibile solo l’estrazione integrale.")
    if not isinstance(names, dict):
        raise UnsupportedStructure("Il dizionario dei nomi del PDF (/Names) non è valido.")
    extra = (catalog.keys() - _NAVIGATION - _STATIC_CATALOG) | {
        f"/Names{key}" for key in names.keys() - {"/Dests"}
    }
    if extra:
        raise UnsupportedStructure(f"La selezione parziale non supporta le strutture PDF {', '.join(sorted(extra))}.")


def _page_object(doc: "pymupdf.Document", xref: int, cache: dict[int, dict]) -> dict:
    # A new page tree can promote inherited values into the leaf dictionary.
    # Compare the effective page dictionary without depending on tree shape.
    if xref not in cache:
        cache[xref] = _object(doc, xref)
    obj = cache[xref].copy()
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
            if key in ancestor:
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
              kept: set[int]) -> list[tuple[int, int, dict]]:
    path: list[int] = []
    rows = []
    keep = set()
    for level, _, _, details in doc.get_toc(simple=False):
        xref = details["xref"]
        obj = _object(doc, xref)
        target = _destination_page(doc, xref, obj, indices, names)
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
    return result


@dataclass(frozen=True)
class SelectionProof:
    xrefs: tuple[int, ...]
    forbidden: frozenset[int]
    graph: str
    page_digest: str
    outlines: list[tuple[int, int, dict]]
    names: dict
    labels: dict[int, dict]


def _page_graph(doc: "pymupdf.Document", xrefs: tuple[int, ...],
                objects: dict[int, dict], forbidden: frozenset[int]) -> str:
    return semantic_digest(doc, roots={
        "catalog": _without(_object(doc, doc.pdf_catalog()), _NAVIGATION),
        "info": _parse(doc.pdf_trailer()).get("/Info"),
        "pages": [Ref(xref) for xref in xrefs],
    }, replacements=objects, forbidden=forbidden)


def _select(doc: "pymupdf.Document", pages: tuple[int, ...], catalog: dict,
            cancelled) -> SelectionProof:
    kept = set(pages)
    indices = {doc.page_xref(index): index for index in range(doc.page_count)}
    selected_xrefs = tuple(doc.page_xref(index) for index in pages)
    names = doc.resolve_names()
    remap = {source: dest for dest, source in enumerate(pages)}
    projected_names = {name: {**value, "page": remap[value["page"]]}
                       for name, value in names.items() if value.get("page") in kept}
    if any(not 0 <= value.get("page", -1) < doc.page_count for value in names.values()):
        raise UnsupportedStructure("Il PDF contiene destinazioni con nome non risolte.")
    labels = _project_labels(_label_rules(doc, catalog.get("/PageLabels")), pages)
    outlines = _outlines(doc, indices, names, kept)
    forbidden = {xref for xref, index in indices.items() if index not in kept}
    selected_objects = {}
    page_cache = {}
    annotation_owners = {}
    relationships = []
    for index in range(doc.page_count):
        cancelled()
        page = doc[index]
        annotations = []
        for xref, _, _ in page.annot_xrefs():
            annotation_owners[xref] = index
            annot = _object(doc, xref)
            subtype = annot.get("/Subtype")
            if subtype == "/Widget":
                raise UnsupportedStructure("Il PDF contiene widget di modulo (/Widget).")
            if index not in kept:
                forbidden.add(xref)
            elif subtype == "/Link":
                target = _destination_page(doc, xref, annot, indices, names)
                if target is not None and target not in kept:
                    forbidden.add(xref)
                else:
                    annotations.append(Ref(xref))
            else:
                if any(key in annot for key in ("/A", "/AA", "/Dest")):
                    raise UnsupportedStructure("Il PDF contiene azioni associate a un'annotazione.")
                annotations.append(Ref(xref))
            relationships.extend((index, annot[key].number)
                                 for key in ("/IRT", "/Parent", "/Popup")
                                 if isinstance(annot.get(key), Ref))
        if index in kept:
            obj = _page_object(doc, page.xref, page_cache)
            if "/AA" in obj or "/PresSteps" in obj:
                raise UnsupportedStructure("Il PDF contiene azioni a livello di pagina.")
            if annotations:
                obj["/Annots"] = annotations
            else:
                obj.pop("/Annots", None)
            selected_objects[page.xref] = obj
    if any((owner in kept) != (annotation_owners.get(parent) in kept)
           for owner, parent in relationships if parent in annotation_owners):
        raise UnsupportedStructure("Una relazione fra annotazioni attraversa il confine della selezione.")
    forbidden = frozenset(forbidden)
    graph = _page_graph(doc, selected_xrefs, selected_objects, forbidden)
    page_digest = inspect_pages(doc, pages)
    cancelled()
    doc.select(pages)
    for key, value in _without(catalog, _NAVIGATION).items():
        doc.xref_set_key(doc.pdf_catalog(), key[1:], _serialize(value))
    for xref, obj in selected_objects.items():
        doc.xref_set_key(xref, "Annots", _serialize(obj.get("/Annots", "null")))
    if labels:
        numbers = [value for index, rule in labels.items() for value in (str(index), rule)]
        doc.xref_set_key(doc.pdf_catalog(), "PageLabels", _serialize({"/Nums": numbers}))
    return SelectionProof(selected_xrefs, forbidden, graph, page_digest, outlines, projected_names, labels)


def _verify(doc: "pymupdf.Document", proof: SelectionProof) -> None:
    xrefs = tuple(doc.page_xref(index) for index in range(doc.page_count))
    cache: dict[int, dict] = {}
    objects = {xref: _page_object(doc, xref, cache) for xref in xrefs}
    for obj in objects.values():
        if obj.get("/Annots") in (None, [], "null"):
            obj.pop("/Annots", None)
    outlines = [(level, dest["xref"], _outline_content(_object(doc, dest["xref"])))
                for level, _, _, dest in doc.get_toc(simple=False)]
    if (xrefs != proof.xrefs or _page_graph(doc, xrefs, objects, proof.forbidden) != proof.graph
            or inspect_pages(doc) != proof.page_digest or outlines != proof.outlines
            or doc.resolve_names() != proof.names
            or _label_rules(doc, _object(doc, doc.pdf_catalog()).get("/PageLabels")) != proof.labels):
        raise ValueError("Derived PDF failed source equivalence")
    # Include navigation trees in the final graph scan, rejecting references
    # to excluded objects even if a high-level API ignored the destination.
    semantic_digest(doc, forbidden=proof.forbidden)


def write_validated_derivative(snapshot: Path, candidate: Path, pages: tuple[int, ...],
                               source_digest: str, cancelled, *, verify_snapshot: bool) -> None:
    import pymupdf

    with pymupdf.open(snapshot) as doc:
        subset = len(pages) != doc.page_count
        catalog = _object(doc, doc.pdf_catalog())
        _guard_structures(doc, catalog, subset=subset)
        if verify_snapshot and semantic_digest(doc) != source_digest:
            raise ValueError("Snapshot differs from the live source")
        proof = _select(doc, pages, catalog, cancelled) if subset else None
        page_digest = proof.page_digest if proof else inspect_pages(doc)
        cancelled()
        write_snapshot(doc, candidate, garbage=1)
    cancelled()
    with pymupdf.open(candidate) as doc:
        if proof is not None:
            _verify(doc, proof)
        elif inspect_pages(doc) != page_digest or semantic_digest(doc) != source_digest:
            raise ValueError("Full-page derivative failed source equivalence")
