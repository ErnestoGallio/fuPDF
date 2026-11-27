"""Offline line-level note boundary diagnostic: INPUT.pdf OUTPUT.json [--page N]."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

from experiments.m25_note_detection import read_evidence
from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_projection import project_notes
from pdf_annotator.domain.note_boundary_diagnostics import boundary_payload


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--page',type=int,action='append')
    args=parser.parse_args()
    try:
        source,output=args.input.resolve(strict=True),args.output.resolve()
        if source==output or output.exists() and source.samefile(output):
            raise ValueError('Input and output must be distinct files')
        with source.open('rb') as f: digest=file_digest(f,'sha256').hexdigest()
        pages=read_evidence(source)
        diagnostic=detect_notes(pages)
        payload=boundary_payload(pages,diagnostic,projection=project_notes(pages,diagnostic),
                                 selected_pages=tuple(args.page) if args.page is not None else None)
        with source.open('rb') as f:
            if file_digest(f,'sha256').hexdigest()!=digest: raise ValueError('Source PDF changed')
        payload['source_sha256']=digest
        output.write_text(json.dumps(payload,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({'pages':len(payload['selected_pages']),'lines':len(payload['rows'])}))
    except (OSError,ValueError,RuntimeError) as exc:
        parser.error(str(exc))


if __name__=='__main__': main()
