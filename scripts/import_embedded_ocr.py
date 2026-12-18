"""Reuse an existing PDF text layer as an unverified coordinate-bearing OCR draft.
No character normalization, conversion, correction or source PASS is performed.
"""
import json
import pdfplumber
from project_config import ROOT,require_book_config,scope,sha,save,need,local,read

def run(root=ROOT,resume=False):
 c,inv,_=require_book_config(root)
 need(not list((root/'qa/observations').glob('pass-*')),'Source observations already exist; assess impact before reimport')
 with pdfplumber.open(local(root,c['source'])) as doc:
  for n in scope(c):
   p=doc.pages[n-1];meta=inv['pages'][n-1];lines=p.extract_text_lines(return_chars=True);out=root/f'work/ocr_raw/page-{n:03}.json'
   if out.exists():
    need(resume,'Refusing to overwrite raw OCR observation')
    old=read(out);need(old.get('state')=='ocr_draft' and old['source_sha256']==c['source_sha256'] and old['image_sha256']==meta['image_sha256'],'Cannot resume changed raw OCR')
    continue
   raw=[]
   for j,line in enumerate(lines,1):
    box=[line['x0']/p.width,1-line['bottom']/p.height,line['x1']/p.width,1-line['top']/p.height]
    clipped=[max(0,box[0]),max(0,box[1]),min(1,box[2]),min(1,box[3])]
    need(0<=clipped[0]<clipped[2]<=1 and 0<=clipped[1]<clipped[3]<=1,'OCR box is wholly outside source; requires separate analysis')
    warning={'coordinate_warning':'OCR box extends outside the page; only draft candidate clipped. Original coordinates retained; must be explicitly resolved by source review.','bbox_normalized_bottom_left_unclipped':box} if clipped!=box else {}
    raw.append({'line_id':f'p{n}-l{j:03}','text':line['text'],'bbox_normalized_bottom_left':clipped,'confidence':None,'bbox_pdf_top_left':[line['x0'],line['top'],line['x1'],line['bottom']],'chars':[{k:ch[k] for k in ['text','x0','x1','top','bottom','size']} for ch in line['chars']],**warning})
   save(out,{'engine':'embedded ABBYY text layer','extractor':'pdfplumber '+pdfplumber.__version__,'pdf_page':n,'source_sha256':c['source_sha256'],'task_spec_sha256':c['task_spec_sha256'],'image_sha256':meta['image_sha256'],'source_pdf_size':[p.width,p.height],'languages':None,'language_correction':None,'original_recognition_settings':'unknown; no new recognition performed','configured_fallback_languages':c['ocr_languages'],'state':'ocr_draft','lines':raw})
 return {'pages':len(scope(c)),'new_ocr_performed':False,'source_fidelity':'unverified'}
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--resume',action='store_true');a=p.parse_args();print(run(resume=a.resume))
