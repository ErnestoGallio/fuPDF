"""Selective native glyph recovery for a bound offline review snapshot."""

from collections import OrderedDict
from dataclasses import replace

import pymupdf

from ..domain.editorial_localization import GeometryUnavailable
from ..domain.geometry import PageBounds, PdfPoint
from ..domain.normalization_ledger import NativeRange
from ..domain.note_evidence import NativeLine, PageEvidence
from .review_localization import page_comment_positions
from .review_localization_text import page_bounds
from .selective_note_evidence import _ExtractionMismatch, _bound_raw_layouts, _line_quads


class EditorialGeometry:
    def __init__(self, document: pymupdf.Document, pages: tuple[PageEvidence,...]) -> None:
        if document.page_count!=len(pages) or any(p.page!=i for i,p in enumerate(pages,1)):
            raise ValueError('page_inventory_mismatch')
        self.document=document
        self.pages=pages
        self.layouts=OrderedDict()
        self.rows=OrderedDict()
        self.raw_pages=0
        self.hydrated_rows=0
        self.cache_hits=0

    def _page(self,page_number: int):
        if self.document is None or not 1<=page_number<=len(self.pages):
            raise GeometryUnavailable('page_out_of_range')
        return self.document[page_number-1]

    def line(self,native: NativeRange) -> tuple[NativeLine,PageBounds]:
        key=(native.page,native.block,native.line)
        if key in self.rows:
            self.cache_hits+=1
            self.rows.move_to_end(key)
            return self.rows[key]
        page=self._page(native.page)
        evidence=self.pages[native.page-1]
        bounds=page_bounds(page)
        if (bounds.width,bounds.height)!=(evidence.width,evidence.height):
            raise GeometryUnavailable('canonical_page_bounds_changed')
        row=next((l for l in evidence.lines if (l.block,l.line)==key[1:]),None)
        if row is None:
            raise GeometryUnavailable('native_row_not_found')
        if not row.geometry_acquired:
            if native.page not in self.layouts:
                try:
                    self.layouts[native.page]=_bound_raw_layouts(page,evidence)
                except _ExtractionMismatch as exc:
                    raise GeometryUnavailable('native_rawdict_binding_changed') from exc
                self.raw_pages+=1
                if len(self.layouts)>4: self.layouts.popitem(last=False)
            else:
                self.layouts.move_to_end(native.page)
            row=replace(row,quads=_line_quads(self.layouts[native.page][key[1:]],bounds),geometry_acquired=True)
            self.hydrated_rows+=1
        self.rows[key]=(row,bounds)
        if len(self.rows)>256: self.rows.popitem(last=False)
        return row,bounds

    def comment(self,page: int) -> PdfPoint:
        target=self._page(page)
        [anchor]=page_comment_positions(target,1,avoid_notes=True)
        point=PdfPoint(*anchor)
        if not page_bounds(target).contains(point):
            raise GeometryUnavailable('comment_anchor_outside_page')
        return point
