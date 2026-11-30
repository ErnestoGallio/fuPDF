"""Render small opaque previews of the current annotated page."""

from bisect import bisect_right
from io import BytesIO

from .derived_structure import _label_rules, _object
from .protocol import THUMBNAIL_BYTES, positive_number
from .render import render_page
from .save_validation import Ref


class PageLabels:
    def __init__(self, doc) -> None:
        from pypdf.generic import TextStringObject, read_object
        from pypdf.errors import PdfReadError

        self.rules = {}
        try:
            tree = _object(doc, doc.pdf_catalog()).get("/PageLabels")
            rules = _label_rules(doc, tree)
        except (ValueError, RuntimeError, IndexError):
            rules = {}  # Malformed optional numbering does not block physical-page previews.
        for index, rule in rules.items():
            prefix = rule.get("/P", "()")
            if isinstance(prefix, Ref):
                prefix = doc.xref_object(prefix.number).strip()
            try:
                prefix = read_object(BytesIO(prefix.encode("ascii")), None) if isinstance(prefix, str) else ""
            except (PdfReadError, ValueError):
                prefix = ""
            self.rules[index] = (str(prefix)[:128] if isinstance(prefix, TextStringObject) else "",
                                 rule.get("/S"), int(rule.get("/St", "1")))
        self.starts = sorted(self.rules)

    def label(self, page: int) -> str:
        if not self.starts:
            return ""
        start = self.starts[bisect_right(self.starts, page) - 1]
        prefix, style, number = self.rules[start]
        number += page - start
        if style == "/D":
            suffix = str(number)
        elif style in ("/R", "/r"):
            from pymupdf.utils import integerToRoman

            suffix = ("M" * min(number // 1000, 128) + integerToRoman(number % 1000))[:128]
        elif style in ("/A", "/a"):
            repeat, char = divmod(number - 1, 26)
            suffix = chr(ord("A") + char) * min(repeat + 1, 128)
        else:
            suffix = ""
        return prefix + (suffix.lower() if style in ("/r", "/a") else suffix)


def render_thumbnail(doc, payload: dict, labels: PageLabels) -> tuple[dict, bytes]:
    page = payload.get("page_index")
    if type(page) is not int or not 0 <= page < doc.page_count:
        raise ValueError("Invalid thumbnail page")
    width = min(positive_number(payload, "width", 150.0), 450.0)
    height = min(positive_number(payload, "height", 170.0), 510.0)
    rect = doc[page].rect
    render_scale = min(width / rect.width, height / rect.height)
    meta, pixels = render_page(doc, {"page_index": page, "render_scale": render_scale,
                                    "max_bytes": THUMBNAIL_BYTES},
                               raster_limit=THUMBNAIL_BYTES, include_annotations=True)
    meta.update(label=labels.label(page), revision=payload["revision"])
    return meta, pixels
