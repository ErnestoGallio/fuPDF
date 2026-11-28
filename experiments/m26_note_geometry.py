"""Measure offline note acquisition and B1/B2b with one PDF on the main thread."""

import argparse
from collections import Counter
from dataclasses import asdict, is_dataclass
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any

from experiments.m25_note_detection import open_note_source
from pdf_annotator.domain.note_projection import EDITORIAL_POLICY, POLICY_VERSION, project_notes
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected
from pdf_annotator.worker.selective_note_evidence import _requested_lines, scan_note_geometry
from pdf_annotator.worker.structured_text import extract_page


def _peak_bytes() -> int:
    if sys.platform != "win32":
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak if sys.platform == "darwin" else peak * 1024
    import ctypes

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [
            ("size", ctypes.c_uint32), ("faults", ctypes.c_uint32),
            *[(name, ctypes.c_size_t) for name in (
                "peak", "rss", "peak_paged_pool", "paged_pool", "peak_non_paged_pool",
                "non_paged_pool", "pagefile", "peak_pagefile",
            )],
        ]

    counters = ProcessMemoryCounters(size=ctypes.sizeof(ProcessMemoryCounters))
    if not ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(-1), ctypes.byref(counters), counters.size,
    ):
        raise OSError("Could not read process memory counters")
    return counters.peak


def _digest(*groups: Any) -> str:
    def data(value: Any) -> dict:
        if is_dataclass(value):
            return asdict(value)
        raise TypeError(type(value))

    digest = sha256()
    for group in groups:
        for row in group:
            digest.update(json.dumps(row, default=data, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8") + b"\n")
        digest.update(b"\n")
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--mode", choices=("full", "selective"), default="selective")
    parser.add_argument("--policy", choices=("m25", "m26"), default="m25")
    parser.add_argument("--layout", action="store_true", help="Use the M26.2b editorial layout")
    parser.add_argument("--classify", action="store_true", help="Measure the M26.3 role views")
    parser.add_argument("--batch-output", type=Path, help="New directory for minimal M26.4 payloads")
    parser.add_argument("--batch-manifest", type=Path, help="Separate new local M26.4 manifest file")
    parser.add_argument("--batch-characters", type=int, help="M26.4 text character target")
    parser.add_argument("--max-payload-bytes", type=int, help="Hard M26.4 UTF-8 JSON limit per batch")
    parser.add_argument("--include-accessories", action="store_true", help="Include running headers and page numbers")
    args = parser.parse_args()
    packing = any(x is not None for x in (args.batch_output, args.batch_manifest, args.batch_characters,
                                          args.max_payload_bytes)) or args.include_accessories
    if packing and not args.classify:
        parser.error("M26.4 options require --classify")
    if packing:
        from pdf_annotator.domain.editorial_batches import BatchPolicy, build_editorial_batches
        defaults = BatchPolicy()
        try:
            batch_policy = BatchPolicy(
                defaults.characters if args.batch_characters is None else args.batch_characters,
                defaults.max_bytes if args.max_payload_bytes is None else args.max_payload_bytes,
                args.include_accessories,
            )
        except ValueError as exc:
            parser.error(str(exc))
        if args.batch_manifest and args.batch_manifest.exists():
            parser.error("The local manifest file must be new")
        if args.batch_output and args.batch_output.exists():
            parser.error("The payload directory must be new")
        if args.batch_manifest and args.batch_output and args.batch_output.resolve() in (
            args.batch_manifest.resolve(), *args.batch_manifest.resolve().parents,
        ):
            parser.error("Keep the local manifest outside the payload directory")
    if args.layout and args.policy != "m26":
        parser.error("--layout requires --policy m26")
    if args.classify and not args.layout:
        parser.error("--classify requires --layout")
    if args.classify:
        from pdf_annotator.domain.editorial_classification import classify_editorial
    with args.pdf.open("rb") as stream:
        source_hash = file_digest(stream, "sha256").hexdigest()
    start = perf_counter()
    with open_note_source(args.pdf) as document:
        scan = scan_note_geometry(document, mode=args.mode)
        recognition_seconds = perf_counter() - start
        recognition_peak = _peak_bytes()
        contexts = []
        tick = perf_counter()
        for index in range(document.page_count):
            extract_page(document, index, capture=contexts)
        context_seconds = perf_counter() - tick
    tick = perf_counter()
    policy = EDITORIAL_POLICY if args.policy == "m26" else POLICY_VERSION
    projection = project_notes(scan.pages, scan.diagnostics, policy=policy)
    projection_seconds = perf_counter() - tick
    tick = perf_counter()
    reconstruction = reconstruct_projected(projection, tuple(contexts), layout=args.layout)
    reconstruction_seconds = perf_counter() - tick
    classified = None
    if args.classify:
        tick = perf_counter()
        classified = classify_editorial(reconstruction)
        classification_seconds = perf_counter() - tick
    if packing:
        tick = perf_counter()
        generated = build_editorial_batches(classified, source_hash, batch_policy)
        packing_seconds = perf_counter() - tick
    end_to_end_seconds = perf_counter() - start
    peak = _peak_bytes()

    # Hash after timing and peak sampling. The full mode has extra geometry on
    # unrelated lines, so compare the shared layout and every requested line.
    diag = scan.diagnostics
    wanted = _requested_lines(diag)
    ledger = reconstruction.ledger
    result = {
        "mode": scan.mode, "fallback": scan.fallback, "source_sha256": source_hash,
        "recognition_seconds": recognition_seconds, "recognition_peak_bytes": recognition_peak,
        "end_to_end_seconds": end_to_end_seconds, "end_to_end_peak_bytes": peak,
        "phases": dict(scan.phases) | {"m24_context": context_seconds, "b1": projection_seconds,
                                      "b2b_ledger": reconstruction_seconds},
        "pages": len(scan.pages), "raw_pages": scan.raw_pages,
        "requested_offsets": scan.requested_offsets, "total_offsets": scan.total_offsets,
        "counts": {"notes": len(diag.notes), "references": len(diag.references),
                   "sections": len(diag.sections), "continuations": len(diag.continuations),
                   "admitted": len(reconstruction.admitted), "excluded": len(reconstruction.excluded),
                   "multipage": sum(len(n.segments) > 1 for n in diag.notes),
                   "paragraphs": len(reconstruction.body.paragraphs)},
        "digests": {
            "diagnostics": _digest(diag.notes, diag.references, diag.sections, diag.continuations),
            "layout": _digest(
                ((p.page, p.width, p.height, p.native_text, p.separators, p.mapping_exact) for p in scan.pages),
                ((l.page, l.block, l.line, l.text, l.bbox, l.size, l.spans, l.native_start, l.horizontal)
                 for p in scan.pages for l in p.lines),
            ),
            "candidate_line_geometry": _digest(
                ((l.page, l.block, l.line, l.geometry_acquired, l.quads)
                 for p in scan.pages for l in p.lines if (l.block, l.line) in wanted.get(p.page, ())),
            ),
            "projection": _digest(projection.intervals, projection.decisions,
                                  projection.references, projection.conflicts),
            "reconstruction": _digest(
                reconstruction.pages, (reconstruction.body,), reconstruction.batches,
                reconstruction.boundaries, reconstruction.references, reconstruction.provenance,
                reconstruction.coverage,
            ),
            "ledger": _digest(ledger.units.values(), ledger.stages.values(), ledger.operations),
        },
    }
    if policy == EDITORIAL_POLICY:
        result["policy"] = policy
        result["counts"].update(partial_notes=len(projection.partial),
                                uncertain_intervals=len(projection.uncertain),
                                usable_references=sum(r.usable for r in reconstruction.references))
        result["digests"]["editorial_ownership"] = _digest(projection.partial, projection.uncertain)
    if args.layout:
        result["editorial_layout"] = True
    if classified is not None:
        result["phases"]["classification"] = classification_seconds
        result["editorial_roles"] = dict(Counter(element.role for element in classified.elements))
        result["digests"]["editorial_roles"] = _digest(
            ((e.id,e.role,e.evidence,e.output_range,e.note_intervals,e.incomplete) for e in classified.elements),
        )
    if packing:
        result["phases"]["packing_and_serialization"] = packing_seconds
        result["minimal_batches"] = {"batches": len(generated.batches),
                                     "characters": sum(b.characters for b in generated.batches),
                                     "utf8_bytes": sum(len(b.payload) for b in generated.batches)}
        if args.batch_output:
            target = args.batch_output
            target.parent.mkdir(parents=True, exist_ok=True)
            # Publish only after every payload has been written successfully.
            with TemporaryDirectory(dir=target.parent) as work:
                complete = Path(work) / "payloads"
                complete.mkdir()
                for batch in generated.batches:
                    (complete / f"batch-{batch.id:04d}.json").write_bytes(batch.payload)
                if target.exists():
                    raise FileExistsError(target)
                complete.rename(target)
        if args.batch_manifest:
            from pdf_annotator.domain.structured_text import canonical_json
            manifest = canonical_json(generated.manifest())
            stream = args.batch_manifest.open("x", encoding="utf-8", newline="")
            try:
                with stream:
                    stream.write(manifest)
            except OSError:
                args.batch_manifest.unlink()
                raise
    print(json.dumps(result))


if __name__ == "__main__":
    main()
