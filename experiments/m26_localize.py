"""Reproduce and resolve sent M26.4b batches on an immutable offline PDF."""

import argparse
from contextlib import contextmanager
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

import pymupdf

from pdf_annotator.domain.editorial_batches import BatchPolicy, build_editorial_batches
from pdf_annotator.domain.editorial_classification import classify_editorial
from pdf_annotator.domain.editorial_localization import EditorialLocalizer, proposal_conflicts
from pdf_annotator.domain.note_projection import EDITORIAL_POLICY, project_notes
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected
from pdf_annotator.worker.editorial_geometry import EditorialGeometry
from pdf_annotator.worker.selective_note_evidence import scan_note_geometry
from pdf_annotator.worker.structured_text import extract_page


@contextmanager
def open_localizer(pdf: Path, manifest: dict, *, mode='selective'):
    snapshot=pdf.read_bytes()
    digest=sha256(snapshot).hexdigest()
    if digest!=manifest.get('extraction_id'):
        raise ValueError('pdf_snapshot_hash_mismatch')
    with pymupdf.open(stream=snapshot,filetype='pdf') as document:
        if (document.is_repaired or document.is_encrypted or document.needs_pass or not document.page_count
                or (document.metadata or {}).get('encryption')):
            raise ValueError('unsupported_pdf_snapshot')
        scan=scan_note_geometry(document,mode=mode)
        contexts=[]
        for i in range(document.page_count):
            extract_page(document,i,capture=contexts)
        projection=project_notes(scan.pages,scan.diagnostics,policy=EDITORIAL_POLICY)
        source=reconstruct_projected(projection,tuple(contexts),layout=True)
        batches=build_editorial_batches(classify_editorial(source),digest,BatchPolicy(**manifest['policy']),
                                         session_id=manifest['session_id'])
        geometry=EditorialGeometry(document,scan.pages)
        yield EditorialLocalizer(digest,digest,batches,manifest,geometry),geometry,document


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ('pdf','manifest','payloads','proposals','output'):
        parser.add_argument(field,type=Path)
    args=parser.parse_args()
    manifest=json.loads(args.manifest.read_bytes())
    proposals=json.loads(args.proposals.read_bytes())
    if not isinstance(proposals,list) or any(not isinstance(p,dict) or set(p)!={'proposal_id','batch','proposal'}
            or type(p['batch']) is not int or p['batch']<1 for p in proposals):
        parser.error('Expected local envelopes with proposal_id, batch and proposal')
    payloads={i:(args.payloads/f'batch-{i:04d}.json').read_bytes() for i in {p['batch'] for p in proposals}}
    with open_localizer(args.pdf,manifest) as (session,geometry,_):
        rows=tuple(session.resolve(session.binding(p['batch']),payloads[p['batch']],p['proposal_id'],p['proposal'])
                   for p in proposals)
        result={'results':[asdict(r) for r in rows],'conflicts':proposal_conflicts(rows),
                'geometry':{'raw_pages':geometry.raw_pages,'hydrated_rows':geometry.hydrated_rows,'cache_hits':geometry.cache_hits}}
    with args.output.open('x',encoding='utf-8') as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2)


if __name__=='__main__':
    main()
