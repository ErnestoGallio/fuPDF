"""Explicit offline editorial DocumentIR: INPUT.pdf OUTPUT.json; no app activation."""

import argparse
from hashlib import file_digest
from pathlib import Path

from experiments.m25_note_detection import read_evidence
from pdf_annotator.domain.document_ir_projected import from_projected
from pdf_annotator.domain.document_ir_projected_identity import bind_projected
from pdf_annotator.domain.document_ir_projected_json import editorial_json
from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_projection import project_notes
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected
from pdf_annotator.domain.structured_text import ExtractionIdentity


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--document-id",default="offline")
    args=parser.parse_args()
    try:
        source,output=args.input.resolve(strict=True),args.output.resolve()
        if source==output or output.exists() and source.samefile(output):
            raise ValueError("Input and output must be distinct files")
        with source.open('rb') as f: digest=file_digest(f,'sha256').hexdigest()
        contexts=[]
        native=read_evidence(source,contexts=contexts)
        projected=reconstruct_projected(project_notes(native,detect_notes(native)),tuple(contexts))
        binding=bind_projected(projected,ExtractionIdentity(args.document_id,1,0),source_pdf_sha256=digest)
        result=from_projected(projected,binding)
        diagnostic=editorial_json(result)
        with source.open('rb') as f:
            if file_digest(f,'sha256').hexdigest()!=digest:
                raise ValueError("Source PDF changed during offline preparation")
        output.write_text(diagnostic,encoding='utf-8')
        print(f"body={len(result.body)} notes={len(result.notes)} excluded={len(result.excluded)} links={sum(r.usable for r in result.references)}")
    except (OSError,ValueError,RuntimeError) as exc:
        parser.error(str(exc))


if __name__=='__main__': main()
