"""PDF object helpers for derivation on the worker-owned snapshot."""

from typing import TYPE_CHECKING, Any

from .save_validation import Ref, _parse

if TYPE_CHECKING:
    import pymupdf


class UnsupportedStructure(ValueError):
    pass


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


def _resolved(doc: "pymupdf.Document", value: Any) -> Any:
    return _parse(doc.xref_object(value.number)) if isinstance(value, Ref) else value


def _replace(doc: "pymupdf.Document", xref: int, obj: dict, key: str, value: Any = "null") -> None:
    if value == "null" and "#" in key:
        import pymupdf

        # xref_set_key accepts path strings. It cannot address arbitrary
        # escaped PDF names, including a literal slash in a vendor key.
        pdf = pymupdf.mupdf.pdf_document_from_fz_document(doc.this)
        dictionary = pymupdf.mupdf.pdf_load_object(pdf, xref)
        probe = pymupdf.JM_pdf_obj_from_str(pdf, f"<< {key} null >>")
        pymupdf.mupdf.pdf_dict_del(dictionary, pymupdf.mupdf.pdf_dict_get_key(probe, 0))
    else:
        doc.xref_set_key(xref, key[1:], _serialize(value))
    if value == "null":
        obj.pop(key, None)
    else:
        obj[key] = value


def _set_annotations(doc: "pymupdf.Document", page: int, obj: dict, refs: list[Ref]) -> None:
    if obj.get("/Annots") != (refs or None):
        _replace(doc, page, obj, "/Annots", refs or "null")
