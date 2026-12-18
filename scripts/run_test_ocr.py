"""Use explicitly configured zh-Hant + English on reviewed, authorized source pages."""
import subprocess,shutil
from project_config import ROOT,require_book_config,scope,save,read,sha,need,local
def run(root=ROOT):
    c,inv,_=require_book_config(root);binary=root/'work/bin/ocr-vision';binary.parent.mkdir(parents=True,exist_ok=True);script=root/'scripts/ocr.swift';stamp=root/'work/bin/ocr-build.json'
    if not binary.exists() or not stamp.exists() or read(stamp).get('source_sha256')!=sha(script):
        compiler=shutil.which('swiftc');need(compiler,'swiftc is required for Apple Vision OCR')
        cache=root/'work/compiler_cache';cache.mkdir(parents=True,exist_ok=True)
        subprocess.run([compiler,str(script),'-module-cache-path',str(cache),'-o',str(binary)],check=True);save(stamp,{'source_sha256':sha(script),'binary_sha256':sha(binary)})
    need(sha(binary)==read(stamp)['binary_sha256'],'OCR executable changed')
    for n in scope(c):
        p=inv['pages'][n-1];out=root/f'work/ocr_raw/page-{n:03}.json';out.parent.mkdir(parents=True,exist_ok=True)
        if out.exists():
            old=read(out);need(old['image_sha256']==p['image_sha256'] and old['languages']==c['ocr_languages'] and old['language_correction'] is False,'OCR cache has different input or policy');continue
        subprocess.run([str(binary),str(local(root,p['image'])),str(out),*c['ocr_languages']],check=True)
        result=read(out);result.update(image_sha256=p['image_sha256'],source_sha256=c['source_sha256'],task_spec_sha256=c['task_spec_sha256'],executable_sha256=sha(binary));save(out,result)
if __name__=='__main__':run()
