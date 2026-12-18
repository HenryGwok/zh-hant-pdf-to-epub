"""Turn OCR into unreviewed units only; no fixed header or note-region bands."""
from PIL import Image,ImageDraw
from project_config import ROOT,require_book_config,scope,read,save,need,sha,local
def prepare(root=ROOT):
    c,inv,_=require_book_config(root)
    need(not list((root/'qa/observations').glob('pass-*')),'Observations exist; do not regenerate candidate text')
    targets=[root/f'text/ground_truth/page-{n:03}.json' for n in scope(c)]
    need(not any(p.exists() for p in targets),'Ground truth exists; no overwrite permitted')
    for n,path in zip(scope(c),targets):
        page=inv['pages'][n-1];raw=read(root/f'work/ocr_raw/page-{n:03}.json');need(raw['image_sha256']==page['image_sha256'],'OCR image binding changed')
        w,h=page['image_size'];units=[]
        for index,line in enumerate(raw['lines']):
            x0,y0,x1,y1=line['bbox_normalized_bottom_left'];box=[max(0,round(x0*w)),max(0,round((1-y1)*h)),min(w,round(x1*w)),min(h,round((1-y0)*h))]
            units.append({'line_id':line.get('line_id',f'p{n:03}-o{index:03}'),'text':line['text'],'bbox':box,'confidence':line.get('confidence'),'role_candidate':None,'semantic_role':None,'paragraph_id':None,'join_before':None,'reading_order_candidate':index,'note_reference_candidates':[]})
        data={'schema_version':'3.0','pdf_page':n,'source_sha256':c['source_sha256'],'image_sha256':page['image_sha256'],'source_image':page['image'],'printed_page':page.get('printed_page'),'state':'ocr_draft','units':units,'notes':[],'assets':[],'release_blockers':['two_actual_source_passes_missing','ink_roles_seams_and_notes_unreviewed']}
        save(root/f'text/provisional/page-{n:03}.json',data);save(path,data)
        with Image.open(local(root,page['image'])) as im:
            im=im.convert('RGB');draw=ImageDraw.Draw(im)
            for u in units:draw.rectangle(u['bbox'],outline='blue',width=2)
            target=root/f'qa/layout_overlays/page-{n:03}.png';target.parent.mkdir(parents=True,exist_ok=True);im.save(target)
    return {'pages':len(targets),'status':'ocr_draft_only','source_passes_completed':0}
if __name__=='__main__':print(prepare())
