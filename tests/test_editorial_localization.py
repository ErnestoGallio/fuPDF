from dataclasses import replace
import json

import pytest

from pdf_annotator.domain.editorial_batches import build_editorial_batches
from pdf_annotator.domain.editorial_classification import classify_editorial
from pdf_annotator.domain.editorial_localization import EditorialLocalizer, proposal_conflicts
from pdf_annotator.domain.geometry import PageBounds, PdfPoint
from tests.test_editorial_batches import batches
from tests.test_editorial_layout import WRAP, body_row, flow_pages, page, rebuild


class BoxRows:
    def __init__(self,pages,missing=''):
        self.pages=pages
        self.missing=missing
        self.queries=0

    def line(self,native):
        self.queries+=1
        page=self.pages[native.page-1]
        row,=[l for l in page.lines if (l.block,l.line)==(native.block,native.line)]
        x,y=20,row.bbox[1]
        quads=tuple(None if c==self.missing else ((x+i*3,y),(x+i*3+3,y),(x+i*3,y+9),(x+i*3+3,y+9))
                    for i,c in enumerate(row.text))
        return replace(row,quads=quads,geometry_acquired=True),PageBounds(600,800)

    def comment(self,page):
        return PdfPoint(20,20)


def bind(view,missing='',packed=None):
    provider=BoxRows(view.source.projection.original,missing)
    packed=packed or build_editorial_batches(view,'digest',session_id='session')
    return EditorialLocalizer('document',packed.extraction_id,packed,packed.manifest(),provider),provider


def one(text,*,missing=''):
    view=classify_editorial(rebuild(page(1,[body_row(text,100)])))
    return bind(view,missing)


def p(action,original=None,replacement=None,**other):
    ans=dict(id='b1',action=action,reason='motivo')|other
    if original is not None: ans['original']=original
    if replacement is not None: ans['replacement']=replacement
    return ans


def resolve(session,proposal,identity='p',batch=1):
    return session.resolve(session.binding(batch),session.batches[batch],identity,proposal)


def test_exact_ambiguous_and_context_even_on_unique_match():
    session,provider=one('Prima voce; seconda voce. ultimum.')
    assert resolve(session,p('delete','voce')).status=='ambiguous'
    assert resolve(session,p('replace','ultimum','ultima',before='errato')).status=='not_found'
    assert provider.queries==0
    match=resolve(session,p('replace','voce','parola',before='seconda ',after='. ultimum.'))
    assert match.status=='applicable' and match.transmitted==(20,24)
    assert len(match.geometry[0].quads)==4


def test_canonical_grapheme_and_replacement_character_scope():
    session,provider=one('Caffe\u0300 � simbolo; ﬃ.')
    match=resolve(session,p('delete','Caffè'))
    assert match.status=='applicable' and match.match_method=='canonical' and match.transmitted==(0,6)
    assert resolve(session,p('delete','\u0300')).status=='not_found'
    assert resolve(session,p('replace','�','e')).status=='extraction_artifact'
    assert resolve(session,p('replace','ffi','ffl')).status=='not_found'
    assert resolve(session,p('delete','ﬃ')).status=='applicable'


def test_identity_batch_and_schema_fail_closed():
    s,provider=one('Una parola sola.')
    binding=s.binding(1)
    assert s.resolve(replace(binding,document_id='different'),s.batches[1],'p',p('delete','parola')).status=='stale_snapshot'
    assert s.resolve(replace(binding,extraction_id='different'),s.batches[1],'p',p('delete','parola')).status=='stale_snapshot'
    assert s.resolve(binding,s.batches[1]+b' ','p',p('delete','parola')).status=='stale_snapshot'
    assert resolve(s,p('delete','parola',offset=4)).status=='invalid_proposal'
    assert resolve(s,p('delete','parola',id='n1')).status=='invalid_proposal'
    assert provider.queries==0
    v=classify_editorial(rebuild(page(1,[body_row('Una.',100)])))
    packed=build_editorial_batches(v,'digest')
    manifest=packed.manifest()
    manifest['batches'][0]['sha256_utf8']='0'*64
    with pytest.raises(ValueError,match='snapshot_manifest_mismatch'):
        EditorialLocalizer('document','digest',packed,manifest,provider)


def test_insert_at_native_boundaries_and_competing_proposals():
    s,_=one('Io scrivo qui.')
    a=resolve(s,p('insert',replacement='ben ',before='Io ',after='scrivo'),'a')
    b=resolve(s,p('insert',replacement='ora ',before='Io ',after='scrivo'),'b')
    c=resolve(s,p('insert',replacement='ben ',before='Io ',after='scrivo'),'c')
    assert a.status=='applicable' and a.caret.native_offset==3 and a.caret.bottom.x==29
    assert resolve(s,p('insert',replacement='Adesso ',after='Io scrivo')).caret.native_offset==0
    assert resolve(s,p('insert',replacement=' Fine.',before='scrivo qui.')).caret.native_offset==14
    assert ('a','b','concurrent_insertions') in proposal_conflicts((a,b,c))
    assert ('a','c','duplicate') in proposal_conflicts((a,b,c))


def test_insufficient_geometry_and_comment_page_fallback():
    s,_=one('Una parola.',missing='p')
    assert resolve(s,p('delete','parola')).status=='insufficient_geometry'
    assert resolve(s,p('comment')).comment_anchor==(1,PdfPoint(20,20))


def test_multipage_word_is_located_with_separate_geometries_but_not_applicable():
    a,b=flow_pages(WRAP+' Vienna Vienna Vien-','na e il resto del discorso continua qui')
    s,_=bind(classify_editorial(rebuild(a,b)))
    rows=json.loads(s.batches[1])['blocks']
    item=next(r for r in rows if 'Vienna Vienna Vienna' in r['text'])
    result=resolve(s,p('replace','Vienna','la città',id=item['id'],before='Vienna Vienna ',after=' e il'))
    assert result.status=='unsupported' and [n.page for n in result.native]==[1,2]
    assert [len(g.quads) for g in result.geometry]==[4,2]
    located=resolve(s,p('insert',replacement=' ',id=item['id'],before='Vienna Vienna Vien',after='na e il'))
    assert located.status=='unsupported' and located.caret is None


def test_note_repeated_in_batches_has_same_native_target_identity():
    from tests.test_editorial_batches import view_fixture
    view=view_fixture('repeated_references')
    block,other,note=view.elements
    cut=block.paragraph.text.index('Un altro')
    view=replace(view,elements=(replace(block,output_range=(0,cut)),replace(block,id='other-ref',output_range=(cut,len(block.paragraph.text))),other,note))
    packed=batches(view,characters=80)
    s,_=bind(view,packed=packed)
    containing=[i for i,b in s.batches.items() if json.loads(b).get('notes')]
    a,b=[resolve(s,p('replace','nota','glossa',id='n1'),str(i),i) for i in containing]
    assert a.target_key==b.target_key and a.native==b.native
    assert proposal_conflicts((a,b))==((a.proposal_id,b.proposal_id,'duplicate'),)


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


def test_comment_and_range_proposals_report_overlaps_without_choosing():
    s,_=one('La buona prosa.')
    r=resolve(s,p('delete','buona'),'r')
    comment=resolve(s,p('comment','buona prosa'),'comment')
    alternative=resolve(s,p('replace','buona','eccellente'),'alternative')
    assert proposal_conflicts((r,comment,alternative))==(
        ('r','comment','overlap'),('r','alternative','same_target_conflict'),('comment','alternative','overlap'))


def test_same_line_caret_with_two_distinct_edges_is_not_applicable():
    session,provider=one('Io scrivo.')

    class Gap:
        def line(self,native):
            row,bounds=provider.line(native)
            quads=tuple(q if i<3 else tuple((x+30,y) for x,y in q) for i,q in enumerate(row.quads))
            return replace(row,quads=quads),bounds

    session.geometry=Gap()
    result=resolve(session,p('insert',replacement='ben ',before='Io ',after='scrivo'))
    assert result.status=='unsupported' and result.diagnostic=='native_caret_edges_disagree'
