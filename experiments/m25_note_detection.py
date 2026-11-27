"""Offline notes diagnostic: python -m experiments.m25_note_detection INPUT.pdf OUTPUT.json.

Run separately from the desktop app. This process owns one read-only PDF,
extracts on its main thread, and never opens a writable app session.
"""

import argparse
from collections.abc import Iterator
from contextlib import contextmanager
import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pymupdf
    from pdf_annotator.domain.projected_boundaries import NativeM24Context
    from pdf_annotator.domain.structured_text import PageText

from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_evidence import PageEvidence


@contextmanager
def open_note_source(source: Path) -> "Iterator[pymupdf.Document]":
    """Open one validated PDF for offline, read-only use on its owner thread."""
    import pymupdf

    with pymupdf.open(source) as document:
        if (not document.is_pdf or document.is_encrypted or document.needs_pass
                or (document.metadata or {}).get("encryption")):
            raise ValueError("Only unprotected PDF documents are supported")
        if document.is_repaired or not document.page_count:
            raise ValueError("Invalid PDF document")
        yield document


def read_evidence(source: Path, *, contexts: "list[NativeM24Context] | None" = None,
                  ordinary: "list[PageText] | None" = None) -> tuple[PageEvidence, ...]:
    """One standalone read-only PDF owner; shared by offline diagnostics."""
    from pdf_annotator.worker.note_evidence import extract_note_evidence

    with open_note_source(source) as document:
        pages = tuple(extract_note_evidence(document, index) for index in range(document.page_count))
        if contexts is not None:
            from pdf_annotator.worker.structured_text import extract_page
            for index in range(document.page_count):
                page = extract_page(document,index,capture=contexts)
                if ordinary is not None: ordinary.append(page)
        return pages


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--schema-version", type=int, choices=(1, 2), default=2,
                        help="2 includes segments/integrity; 1 projects the legacy diagnostic fields")
    args = parser.parse_args()
    try:
        source, output = args.input.resolve(strict=True), args.output.resolve()
        if source == output or (output.exists() and source.samefile(output)):
            raise ValueError("Input and output must be distinct files")
        pages = read_evidence(source)
        diagnostic = detect_notes(pages)
        output.write_text(diagnostic.json(pages, schema_version=args.schema_version), encoding="utf-8")
        print(json.dumps({"pages": len(pages), "notes": len(diagnostic.notes),
                          "references": len(diagnostic.references), "sections": len(diagnostic.sections),
                          "inexact_pages": [p.page for p in pages if not p.mapping_exact]}))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
