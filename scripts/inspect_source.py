"""Inventory every actual PDF page; render candidates without inventing geometry."""
from pathlib import Path
import argparse,subprocess,shutil,json
from pypdf import PdfReader
from PIL import Image
from project_config import ROOT,source,sha,save,need

def inspect(root=ROOT,render=False,dpi=300):
    root=Path(root);pdf=source(root);dest=root/'qa/source_inventory.json'
    need(not dest.exists() and not (root/'config/page_geometry.json').exists(),'Source inventory exists; assess changes instead of overwriting evidence')
    reader=PdfReader(pdf);need(not reader.is_encrypted,'Decrypt the source through an authorized workflow before inspection')
    pages=[];geometry=[];raw=root/'work/pages_raw';raw.mkdir(parents=True,exist_ok=True)
    binary=shutil.which('pdftoppm');need(not render or binary is not None,'pdftoppm is required for complete-page rendering')
    for n,page in enumerate(reader.pages,1):
        box=[float(x) for x in page.cropbox]
        item={'pdf_page':n,'media_box':[float(x) for x in page.mediabox],'crop_box':box,'user_unit':float(page.get('/UserUnit',1)),'rotation':int(page.rotation or 0),'printed_page':None,'scan_layout':'undetermined','image':None,'image_sha256':None,'image_size':None}
        if render:
            prefix=raw/f'page-{n:03}';subprocess.run([binary,'-f',str(n),'-l',str(n),'-r',str(dpi),'-cropbox','-singlefile','-png',str(pdf),str(prefix)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            image=prefix.with_suffix('.png')
            with Image.open(image) as im:size=list(im.size)
            item.update(image=str(image.relative_to(root)),image_sha256=sha(image),image_size=size,render={'tool':binary,'dpi':dpi,'cropbox':True,'page_rotation_applied':item['rotation']})
        pages.append(item)
        geometry.append({'pdf_page':n,'image_size':item['image_size'],'image_sha256':item['image_sha256'],'coordinate_system':'image_pixels_top_left','pdf_to_image_transform':None,'image_skew_degrees':None,'scan_layout':None,'paper_page_bboxes':[],'paper_reading_order':None,'analysis_bbox':None,'review_status':'unreviewed','reviewer':None,'reviewed_at':None,'review_evidence':None})
    inv={'schema_version':'3.0','source':str(pdf.relative_to(root)),'source_sha256':sha(pdf),'task_spec_sha256':sha(root/'TASK_SPEC.md'),'page_count':len(pages),'pages':pages,'status':'metadata_and_render_candidates_only','ocr_performed':False}
    save(dest,inv);save(root/'config/page_geometry.json',{'schema_version':'3.0','source_sha256':sha(pdf),'pages':geometry})
    return {'pages':len(pages),'rendered':render,'geometry_reviewed':False,'source_sha256':sha(pdf),'ocr_performed':False}
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--render',action='store_true');a.add_argument('--dpi',type=int,default=300);v=a.parse_args();need(72<=v.dpi<=1200,'Invalid render DPI');print(json.dumps(inspect(render=v.render,dpi=v.dpi)))
