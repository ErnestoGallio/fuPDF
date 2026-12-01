"""Preserve static widget appearances on the disposable derivation copy."""

from hashlib import sha256
from math import isfinite
from typing import TYPE_CHECKING, Callable

from .derived_objects import UnsupportedStructure, _object, _replace, _resolved, _set_annotations

if TYPE_CHECKING:
    import pymupdf


_EMPTY_FORM_KEYS = {"/Fields", "/DA", "/DR"}


def visual_digest(page: "pymupdf.Page") -> bytes:
    # Keep one RGB comparison raster at a time, capped below 8 MiB.
    size = max(page.rect.width, page.rect.height)
    if not isfinite(size) or size <= 0:
        raise ValueError("Invalid page size")
    scale = min(2, 1536 / size)
    pixmap = page.get_pixmap(matrix=(scale, 0, 0, scale, 0, 0))
    digest = sha256(pixmap.samples_mv)
    digest.update(f"{pixmap.width}x{pixmap.height}".encode())
    return digest.digest()


def _normal_appearance(doc: "pymupdf.Document", xref: int) -> int | None:
    kind, value = doc.xref_get_key(xref, "AP/N")
    # A button's normal appearance is a state dictionary, possibly indirect.
    if kind == "xref" and doc.xref_is_stream(int(value.split()[0])):
        return int(value.split()[0])
    state_kind, state = doc.xref_get_key(xref, "AS")
    if kind in ("dict", "xref") and state_kind == "name":
        kind, value = doc.xref_get_key(xref, f"AP/N/{state[1:]}")
        if kind == "xref" and doc.xref_is_stream(int(value.split()[0])):
            return int(value.split()[0])
    return None


def _widget_field(doc: "pymupdf.Document", xref: int, key: str) -> str:
    visited = set()
    while xref not in visited:
        visited.add(xref)
        kind, value = doc.xref_get_key(xref, key)
        if kind != "null":
            return value
        kind, parent = doc.xref_get_key(xref, "Parent")
        if kind != "xref":
            return "null"
        xref = int(parent.split()[0])
    raise ValueError("Cyclic widget field tree")


def prepare_forms(doc: "pymupdf.Document", catalog: dict, pages: dict[int, dict],
                   selected: dict[int, int], owners: dict[int, tuple[int, dict]], cancelled,
                   record: Callable[[str, str], None]) -> dict[int, bytes]:
    form = _resolved(doc, catalog.get("/AcroForm", {}))
    xfa = _resolved(doc, form.get("/XFA", "null")) if isinstance(form, dict) else "null"
    if xfa not in ("null", []):
        raise UnsupportedStructure("Il PDF contiene un modulo /XFA. La sua rappresentazione non può essere verificata.")
    widgets = {xref for xref, (_, obj) in owners.items() if obj.get("/Subtype") == "/Widget"}
    if not widgets:
        if "/AcroForm" not in catalog:
            return {}
        if (isinstance(form, dict) and form.keys() <= _EMPTY_FORM_KEYS
                and _resolved(doc, form.get("/Fields")) == []
                and isinstance(appearance := _resolved(doc, form.get("/DA", "()")), str)
                and appearance.startswith(("(", "<"))
                and isinstance(_resolved(doc, form.get("/DR", {})), dict)):
            return {}
        _replace(doc, doc.pdf_catalog(), catalog, "/AcroForm")
        record("rimosso", "/AcroForm senza widget")
        return {}

    widget_pages = {owners[xref][0] for xref in widgets}
    render_checks = {}
    content_checks = {}
    annotation_checks = {}
    appendable_widgets = set()
    for xref in sorted(widgets):
        cancelled()
        page, obj = owners[xref]
        if page not in selected:
            continue
        flag = _resolved(doc, obj.get("/F", "0"))
        if not isinstance(flag, str) or not flag.isdecimal():
            raise UnsupportedStructure("I flag di visibilità di un campo del modulo non sono validi.")
        flags = int(flag)
        rect = _resolved(doc, obj.get("/Rect"))
        empty_signature = (_widget_field(doc, xref, "FT") == "/Sig"
                           and isinstance(rect, list) and len(rect) == 4
                           and (float(rect[0]) == float(rect[2]) or float(rect[1]) == float(rect[3])))
        if flags & 2 or (flags & 32 and not flags & 4) or empty_signature:
            record("rimosso", "widget invisibili")
            continue
        kind = _widget_field(doc, xref, "FT")
        appearance = _normal_appearance(doc, xref)
        if kind == "/Sig":
            if appearance is not None or _widget_field(doc, xref, "V") != "null":
                raise UnsupportedStructure(
                    "Un campo di firma visibile non può essere trasferito senza simulare una firma nel derivato.")
            record("rimosso", "campi firma vuoti")
            continue
        if (appearance is None or obj.get("/OC", "null") != "null"
                or flags & (1 | 2 | 4 | 8 | 16 | 32 | 256) != 4
                or (isinstance(form, dict) and form.get("/NeedAppearances") == "true")):
            raise UnsupportedStructure(
                "La rappresentazione a schermo e in stampa di un campo /Widget non può essere mantenuta.")
        appendable_widgets.add(xref)

    for page in widget_pages & selected.keys():
        cancelled()
        source = doc[selected[page]]
        render_checks[page] = visual_digest(source)
        content_checks[page] = [(xref, sha256(doc.xref_stream(xref)).digest())
                                for xref in source.get_contents()]
        annotation_checks[page] = [(xref, _object(doc, xref)) for xref, _, _ in source.annot_xrefs()
                                   if xref not in widgets]
        del source

    # Keep excluded fields out of the bake operation. The original annotation
    # inventory still supplies their owners for the exclusion proof.
    removed_widgets = widgets - appendable_widgets
    for page in widget_pages:
        refs = _resolved(doc, pages[page]["/Annots"])
        _set_annotations(doc, page, pages[page],
                         [ref for ref in refs if ref.number not in removed_widgets])
    if appendable_widgets:
        doc.bake(annots=False, widgets=True)
        record("adattato", "appearance statiche dei widget")
    _replace(doc, doc.pdf_catalog(), catalog, "/AcroForm")
    record("rimosso", "/AcroForm interattivo")

    for page, expected in render_checks.items():
        cancelled()
        result = doc[selected[page]]
        original_contents = content_checks[page]
        original_xrefs = {xref for xref, _ in original_contents}
        contents = [xref for xref in result.get_contents() if xref in original_xrefs]
        editorial = [(xref, _object(doc, xref)) for xref, _, _ in result.annot_xrefs()]
        if (contents != [xref for xref, _ in original_contents]
                or any(sha256(doc.xref_stream(xref)).digest() != digest
                       for xref, digest in original_contents)
                or editorial != annotation_checks[page]
                or visual_digest(result) != expected):
            raise UnsupportedStructure("La conversione del modulo cambierebbe l’aspetto o il contenuto della pagina.")
    return render_checks
