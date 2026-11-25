"""Offline diagnostic IR: python -m experiments.m25_document_ir INPUT OUTPUT."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from pdf_annotator.domain.document_ir import diagnostic_json
from pdf_annotator.domain.document_ir_m24 import from_m24, review_batches
from pdf_annotator.domain.structured_text import canonical_json
from pdf_annotator.domain.text_batching import batches_payload, read_pages


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--document-id")
    parser.add_argument("--batches", type=Path)
    args = parser.parse_args()
    paths = [args.input.resolve(), args.output.resolve()]
    if args.batches:
        paths.append(args.batches.resolve())
    try:
        if len(set(paths)) != len(paths) or any(
            a.exists() and b.exists() and a.samefile(b)
            for i, a in enumerate(paths) for b in paths[i + 1:]
        ):
            raise ValueError("Input and outputs must be distinct files")
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        pages = read_pages(payload)
        # Fallback identifies this normalized extraction, not the original PDF.
        identity = args.document_id if args.document_id is not None else (
            "m24:" + sha256(canonical_json({"pages": [p.to_payload() for p in pages]}).encode("utf-8")).hexdigest())
        document = from_m24(identity, pages)
        batches = review_batches(document)
        args.output.write_text(diagnostic_json(document), encoding="utf-8")
        if args.batches:
            args.batches.write_text(json.dumps(batches_payload(batches), ensure_ascii=False, indent=2) + "\n",
                                    encoding="utf-8")
        print(json.dumps({"pages": len(document.pages), "paragraphs": len(document.blocks),
                          "multipage_paragraphs": sum(len(b.content.pages) > 1 for b in document.blocks),
                          "batch_paragraphs": [len(b.paragraphs) for b in batches],
                          "batch_characters": [b.characters for b in batches]}))
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
