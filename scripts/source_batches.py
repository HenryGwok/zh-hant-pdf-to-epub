"""Compose independently sealed source batches without inventing a combined pass."""
from project_config import read,sha,need,local,scope,require_book_config,spec_compatible

def batch_roots(root,c):
    manifest=read(root/'config/source_batches.json')
    need(manifest['source_sha256']==c['source_sha256'] and spec_compatible(manifest['task_spec_sha256'],root),'Source batch identity/spec changed')
    covered=[];roots=[]
    for entry in manifest['batches']:
        br=local(root,entry['root']);need(br.resolve()!=root.resolve() and not (br/'config/source_batches.json').exists(),'Recursive source batch')
        bc=read(br/'config/book.json');need(bc['source_sha256']==c['source_sha256'],'Batch belongs to a different source')
        need(list(scope(bc))==list(range(entry['pdf_pages'][0],entry['pdf_pages'][1]+1)),'Batch scope changed')
        need(spec_compatible(bc['task_spec_sha256'],root),'Batch source requirements differ from active specification')
        for path,h in entry['dependencies'].items():need(sha(local(br,path))==h,'Batch dependency changed: '+path)
        covered.extend(scope(bc));roots.append((entry,br))
    need(covered==list(scope(c)),'Source batches must cover the complete active scope once and in order')
    return roots

def resolve_batches(root,resolver):
    c,_,_=require_book_config(root);pages=[];reports=[];seams=[]
    for entry,br in batch_roots(root,c):
        out,report=resolver(br)
        sealed=read(br/'qa/source_finalization.json')
        for p in out:need(read(br/f'text/ground_truth/page-{p["pdf_page"]:03}.json')==p and sealed['page_hashes'][str(p['pdf_page'])]==sha(br/f'text/ground_truth/page-{p["pdf_page"]:03}.json'),'Batch final GT changed')
        for key in report:need(sealed[key]==report[key],'Batch finalization changed')
        pages.extend(out);seams.extend(report['seams']);reports.append(dict(root=entry['root'],pdf_pages=entry['pdf_pages'],finalization_sha256=sha(br/'qa/source_finalization.json'),sealed_pass_sha256=report['sealed_pass_sha256'],review_sha256=report['review_sha256']))
    units=[u for p in pages for u in p['units']];ids=[u['line_id'] for u in units];need(len(ids)==len(set(ids)),'Duplicate source unit between batches')
    qs=[q for p in pages for q in p['notes']];need(len(qs)==len({q['id'] for q in qs}),'Duplicate note between batches')
    selected=[u for u in units if u['role'] not in {'footnote','running_header','page_number','excluded','asset_text'}]
    seen=set();prev=None
    for u in selected:
        if u['paragraph_id']!=prev:need(u['paragraph_id'] not in seen,'Paragraph ID collides between source batches');seen.add(u['paragraph_id']);prev=u['paragraph_id']
    # A batch boundary is an explicit chapter boundary, never an inferred continuation.
    for (_,left),(_,right) in zip(batch_roots(root,c),batch_roots(root,c)[1:]):
        lc=read(left/'config/book.json');rc=read(right/'config/book.json')
        need(lc['sections'][-1]['pdf_end']+1==rc['sections'][0]['pdf_start'],'Batch boundary is not a reviewed section boundary')
    return pages,dict(source_sha256=c['source_sha256'],task_spec_sha256=c['task_spec_sha256'],source_batch_manifest_sha256=sha(root/'config/source_batches.json'),batches=reports,pages=len(pages),notes=len(qs),references=sum(len(u.get('note_references',[])) for u in units),seams=seams)
