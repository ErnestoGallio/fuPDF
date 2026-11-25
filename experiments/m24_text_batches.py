"""Offline preview: python -m experiments.m24_text_batches INPUT OUTPUT [--threshold N]."""

import argparse
import json
from pathlib import Path

from pdf_annotator.domain.text_batching import (
    DEFAULT_BATCH_CHARACTERS, audit_reconstruction, batches_payload, build_batches,
    read_pages, reconstruct_paragraphs,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--threshold", type=int, default=DEFAULT_BATCH_CHARACTERS)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    paths = [args.input.resolve(), args.output.resolve()]
    if args.report:
        paths.append(args.report.resolve())
    if len(set(paths)) != len(paths) or any(
        left.exists() and right.exists() and left.samefile(right)
        for index, left in enumerate(paths) for right in paths[index + 1:]
    ):
        parser.error("Input, output and report must be different files")
    try:
        pages = read_pages(json.loads(args.input.read_text(encoding="utf-8")))
        result = reconstruct_paragraphs(pages)
        batches = build_batches(result.paragraphs, args.threshold)
        anomalies = audit_reconstruction(pages, result)
        if anomalies:
            raise ValueError("; ".join(anomalies))
        report = {
            "paragraphs": len(result.paragraphs),
            "batches": len(batches),
            "threshold": args.threshold,
            "batch_characters": [{"id": batch.id, "characters": batch.characters} for batch in batches],
            "multipage_paragraphs": sum(len(p.pages) > 1 for p in result.paragraphs),
            "oversized_paragraphs": [{"id": p.id, "characters": len(p.text)}
                                     for p in result.paragraphs if len(p.text) > args.threshold],
            "source_characters": sum(len(p.text) for p in pages),
            "paragraph_delimiters": sum(p.text.count("\n") for p in pages),
            "omitted_whitespace_characters": sum(s.end - s.start for s in result.omitted_whitespace),
            "synthetic_spaces": sum(len(p.separators) for p in result.paragraphs),
            "mapped_characters": sum(s.source.end - s.source.start for p in result.paragraphs for s in p.portions),
            "anomalies": list(anomalies),
        }
        args.output.write_text(json.dumps(batches_payload(batches), ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
        summary = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.report:
            args.report.write_text(summary, encoding="utf-8")
        print(summary, end="")
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
