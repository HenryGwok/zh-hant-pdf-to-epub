"""Book-neutral paths, provenance and fail-closed prerequisites."""
from pathlib import Path
import hashlib, json, re, math

ROOT=Path(__file__).resolve().parents[1]
def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def read(path):return json.loads(Path(path).read_text())
def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
def need(ok,message):
    if not ok:raise ValueError(message)
def local(root,relative):
    need(isinstance(relative,str) and relative and not Path(relative).is_absolute(),'Expected a workspace-relative path')
    root=Path(root).resolve();p=root/relative
    need(p.resolve().is_relative_to(root),'Path escapes workspace: '+relative)
    return p
def page_of(lid):
    m=re.fullmatch(r'p(\d+)-[A-Za-z0-9_-]+',lid)
    need(m is not None,'Invalid stable line ID: '+str(lid));return int(m[1])
def source(root=ROOT):
    root=Path(root);pdfs=sorted(p for p in (root/'source').iterdir() if p.is_file() and p.suffix.lower()=='.pdf')
    need(len(pdfs)==1,'Source is not set uniquely: place one complete PDF in source/')
    need(not pdfs[0].is_symlink(),'Source PDF must be local, not a previous-workspace symlink')
    return pdfs[0]
def scope(config):
    value=config.get('active_scope_pdf_pages') or config.get('test_pdf_pages')
    need(isinstance(value,list) and len(value)==2 and all(type(x) is int for x in value) and 1<=value[0]<=value[1],'Authorized page range is unset')
    return range(value[0],value[1]+1)
def spec_compatible(record_hash,root=ROOT):
    """Retain source evidence for exact, recorded presentation-only appendices."""
    root=Path(root);current=root/'TASK_SPEC.md';current_hash=sha(current)
    if record_hash==current_hash:return True
    try:
        a=read(root/'config/spec_compatibility.json');baseline=local(root,a['baseline_snapshot'])
        approved=(a.get('change_kind')=='output_visibility_only' and a.get('unchanged_validation_requirements') is True) or (
            a.get('change_kind')=='scoped_presentation_amendments' and a.get('unchanged_source_validation_requirements') is True
            and a.get('required_revalidation')==['navigation_policy','epub_structure','target_reader'])
        if not (approved and bool(a.get('user_instruction'))
                and a['source_sha256']==read(root/'config/book.json')['source_sha256']
                and a['active_spec_sha256']==current_hash):return False
        # Each retained source baseline needs its own exact, approved append-only proof.
        for proof in [a]+a.get('additional_source_baselines',[]):
            baseline=local(root,proof['baseline_snapshot'])
            if (proof['old_spec_sha256']==record_hash==sha(baseline)
                    and current.read_bytes()==baseline.read_bytes()+proof['approved_appendix'].encode('utf-8')):return True
        return False
    except (OSError,KeyError,ValueError,TypeError):return False
def require_book_config(root=ROOT,geometry=True):
    root=Path(root);pdf=source(root);c=read(root/'config/book.json');inv=read(root/'qa/source_inventory.json')
    need(c.get('initialized') is True,'Book configuration is not reviewed/initialized')
    need(c.get('source')==str(pdf.relative_to(root)) and sha(pdf)==c.get('source_sha256')==inv.get('source_sha256'),'Source hash mismatch')
    need(inv['task_spec_sha256']==c.get('task_spec_sha256') and spec_compatible(c.get('task_spec_sha256'),root),'Specification changed: record impact before reusing evidence')
    need(c.get('language')=='zh-Hant' and c.get('ocr_languages',[None])[0]=='zh-Hant' and 'en-US' in c['ocr_languages'],'OCR must explicitly use zh-Hant plus English')
    need(c.get('title') and c.get('author') and c.get('authorization',{}).get('user_instruction'),'Book identity or scope authorization missing')
    pages=scope(c);need(pages.stop-1<=inv['page_count'],'Scope exceeds actual PDF')
    if c.get('scope_kind')!='test':
        need(c.get('scope_kind') in {'batch','whole'},'Unknown scope kind')
        a=read(root/'qa/test_acceptance.json')
        need(a.get('user_instruction') and a.get('accepted') is True and a.get('source_sha256')==c['source_sha256'] and a.get('task_spec_sha256')==c['task_spec_sha256'],'Representative test has not been accepted for this book/spec')
        artifact=local(root,a['epub']);need(sha(artifact)==a['epub_sha256'],'Accepted test artifact changed')
    sections=c.get('sections',[]);ids=[s['id'] for s in sections]
    need(ids and len(set(ids))==len(ids) and all(re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*',s) for s in ids),'Reviewed section IDs missing or duplicated')
    covered=[]
    for s in sections:
        need(type(s.get('pdf_start')) is int and type(s.get('pdf_end')) is int and s['pdf_start']<=s['pdf_end'] and s.get('title'),'Invalid source section')
        covered.extend(range(s['pdf_start'],s['pdf_end']+1))
    need(covered==list(pages),'Sections must cover the authorized scope once, in reading order')
    geo=read(root/'config/page_geometry.json') if geometry else {'pages':[]}
    if geometry:
        need(geo.get('source_sha256')==c['source_sha256'],'Geometry belongs to a different PDF')
        by={p['pdf_page']:p for p in geo['pages']};need(len(by)==inv['page_count'],'Full-PDF geometry inventory is incomplete')
        from PIL import Image
        for n in pages:
            g=by[n];p=inv['pages'][n-1];image=local(root,p['image'])
            need(g.get('review_status')=='reviewed' and g.get('reviewer') and g.get('reviewed_at') and g.get('review_evidence'),'Page geometry has no actual review: '+str(n))
            need(sha(image)==p['image_sha256']==g['image_sha256'],'Reviewed image changed')
            with Image.open(image) as im:need(list(im.size)==g['image_size'],'Image dimensions changed')
            need(g.get('scan_layout') in {'single','spread','other'} and g.get('paper_page_bboxes'),'Single/spread layout is unset')
            need(g.get('coordinate_system')=='image_pixels_top_left' and len(g.get('pdf_to_image_transform',{}).get('matrix',[]))==6,'Coordinate mapping missing')
            matrix=g['pdf_to_image_transform']['matrix'];need(all(type(x) in (int,float) and math.isfinite(x) for x in matrix) and matrix[0]*matrix[3]-matrix[1]*matrix[2]!=0,'Degenerate/nonfinite coordinate transform')
            for b in [g.get('analysis_bbox')]+g['paper_page_bboxes']:
                need(isinstance(b,list) and len(b)==4 and 0<=b[0]<b[2]<=g['image_size'][0] and 0<=b[1]<b[3]<=g['image_size'][1],'Invalid geometry box')
            if g['scan_layout']=='spread':need(len(g['paper_page_bboxes'])>=2 and g.get('paper_reading_order'),'Spread order is unreviewed')
    return c,inv,geo

def status(root=ROOT):
    root=Path(root);pdfs=[p for p in (root/'source').iterdir() if p.suffix.lower()=='.pdf']
    result={'state':'workspace_ready_no_source' if not pdfs else 'source_pending_analysis','source_pdf_count':len(pdfs),'source_sha256':None,'ocr_started':False,'source_quality':'not_evaluated','apple_books':'not_evaluated','preferred_format':'EPUB3'}
    if (root/'config/book.json').exists():
        try:c,_,_=require_book_config(root);result.update(state='configured_scope_ready',source_sha256=c['source_sha256'],ocr_started=bool(list((root/'work/ocr_raw').glob('*.json'))))
        except (OSError,ValueError,KeyError,TypeError) as e:result['blocker']=str(e)
    if result['state']=='configured_scope_ready' and (root/'qa/source_finalization.json').exists():
        try:
            from source_audit import validate as validate_source
            validate_source(root);result.update(source_quality='source_observations_and_ground_truth_PASS')
            if (root/'qa/supplemental_qa_validation.json').exists():
                from validate_qa import validate as validate_supplemental
                validate_supplemental(root);result['supplemental_qa']='PASS'
            from reader_validation import apple_books_status
            result['apple_books']=apple_books_status(root/'work/release/book.epub',root)
            result['state']='scope_verified' if result['apple_books']=='PASS' else 'source_verified_pending_apple_books'
        except (OSError,ValueError,KeyError,TypeError) as e:
            result.update(state='quality_checks_blocked',source_quality='requires_revalidation',blocker=str(e))
    return result
