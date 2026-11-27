"""Explicit offline separation: python -m experiments.m25_projected_reconstruction INPUT.pdf OUTPUT.json."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

from experiments.m25_note_detection import read_evidence
from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_projection import project_notes
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected
from pdf_annotator.domain.projected_reconstruction_json import projected_payload


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    try:
        source,output=args.input.resolve(strict=True),args.output.resolve()
        if source == output or output.exists() and source.samefile(output):
            raise ValueError("Input and output must be distinct files")
        with source.open("rb") as stream: before=file_digest(stream,"sha256").hexdigest()
        contexts=[]
        pages=read_evidence(source,contexts=contexts)
        projection=project_notes(pages,detect_notes(pages))
        result=reconstruct_projected(projection,tuple(contexts))
        payload=projected_payload(result)
        with source.open("rb") as stream:
            if file_digest(stream,"sha256").hexdigest() != before:
                raise ValueError("Source PDF changed during reconstruction")
        payload["source_sha256"]=before
        with output.open("w",encoding="utf-8",newline="\n") as stream:
            json.dump(payload,stream,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":"))
            stream.write("\n")
        print(json.dumps({"pages":len(pages),"admitted":len(result.admitted),"excluded":len(result.excluded),
            "paragraphs":len(result.body.paragraphs),"batches":len(result.batches),"integrity_failures":0}))
    except (OSError,ValueError,RuntimeError) as exc:
        parser.error(str(exc))


if __name__=="__main__": main()
