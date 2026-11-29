from pdf_annotator.domain.editorial_batches import build_editorial_batches
from pdf_annotator.domain.editorial_classification import classify_editorial
from pdf_annotator.domain.editorial_localization import EditorialLocalizer
from tests.test_editorial_localization import p, resolve


def test_pdf_owner_rotation_and_selective_page_cache():
    import pymupdf
    from pdf_annotator.domain.note_projection import EDITORIAL_POLICY, project_notes
    from pdf_annotator.domain.projected_reconstruction import reconstruct_projected
    from pdf_annotator.worker.editorial_geometry import EditorialGeometry
    from pdf_annotator.worker.selective_note_evidence import scan_note_geometry
    from pdf_annotator.worker.structured_text import extract_page

    with pymupdf.open() as doc:
        physical=doc.new_page(width=250,height=350)
        physical.insert_text((34,50),'Prima parola e seconda frase.')
        physical.set_rotation(90)
        scan=scan_note_geometry(doc)
        assert scan.raw_pages==0
        contexts=[]
        extract_page(doc,0,capture=contexts)
        source=reconstruct_projected(project_notes(scan.pages,scan.diagnostics,policy=EDITORIAL_POLICY),tuple(contexts),layout=True)
        packed=build_editorial_batches(classify_editorial(source),'digest')
        provider=EditorialGeometry(doc,scan.pages)
        session=EditorialLocalizer('doc','digest',packed,packed.manifest(),provider)
        result=resolve(session,p('delete','parola'))
        next_result=resolve(session,p('delete','seconda'))
        assert result.status==next_result.status=='applicable'
        assert 34 < result.geometry[0].quads[0].upper_left.x < 100
        assert provider.raw_pages==provider.hydrated_rows==provider.cache_hits==1
