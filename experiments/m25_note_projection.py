"""Offline only: python -m experiments.m25_note_projection INPUT.pdf OUTPUT.json."""

import argparse
import json
from pathlib import Path

from experiments.m25_note_detection import read_evidence
from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_projection import project_notes
from pdf_annotator.domain.note_projection_json import projection_payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        source, output = args.input.resolve(strict=True), args.output.resolve()
        if source == output or output.exists() and source.samefile(output):
            raise ValueError("Input and output must be distinct files")
        pages = read_evidence(source)
        projection = project_notes(pages, detect_notes(pages))
        payload = projection_payload(projection)
        # Stream encoding: no second full diagnostic string retained in memory.
        with output.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps(payload["statistics"]))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
