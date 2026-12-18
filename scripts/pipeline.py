"""Book-neutral entry point; source absence and missing evidence fail closed."""
from pathlib import Path
import argparse,json,subprocess,sys,shutil
from project_config import ROOT,read,save,sha,need,status,require_book_config,local
def epubcheck(path,root=ROOT):
    tools=read(root/'config/tools.json');java=local(root,tools['java']);jar=local(root,tools['epubcheck_jar']);need(java.is_file() and jar.is_file(),'Configured EPUBCheck/Java missing')
    report=root/'qa/epubcheck.json';report.parent.mkdir(exist_ok=True);subprocess.run([str(java),'-jar',str(jar),str(path),'--json',str(report)],check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    result=read(report)['checker'];need(result['nError']==0 and result['nFatal']==0 and result['nWarning']==0,'EPUBCheck errors/warnings require disposition');return result
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',nargs='?',default='status',choices=['status','inspect','init','ocr','prepare','finalize','source-check','qa-check','build','validate','epubcheck','release']);p.add_argument('--render',action='store_true');a=p.parse_args(argv)
    if a.command=='status':print(json.dumps(status(),ensure_ascii=False));return
    if a.command=='inspect':
        from inspect_source import inspect
        print(inspect(render=a.render));return
    if a.command=='init':
        from initialize_book import initialize
        initialize();return
    require_book_config(ROOT)
    if a.command=='ocr':
        from run_test_ocr import run
        run();return
    if a.command=='prepare':
        from prepare_candidates import prepare
        print(prepare());return
    if a.command=='finalize':
        from source_audit import finalize
        print(finalize());return
    if a.command=='source-check':
        from source_audit import validate
        r=validate();save(ROOT/'qa/source_gate.json',r);print(r);return
    if a.command=='qa-check':
        from validate_qa import validate
        r=validate();save(ROOT/'qa/supplemental_qa_validation.json',r);print(r);return
    path=ROOT/'work/release/book.epub'
    if a.command=='build':
        from build_epub import build
        print(build());return
    from validate_epub import validate
    report=validate(path);save(ROOT/'qa/artifact_validation.json',report)
    if a.command=='validate':print(report);return
    epubcheck(path)
    if a.command=='release':
        from validate_qa import validate as validate_supplemental_qa
        save(ROOT/'qa/supplemental_qa_validation.json',validate_supplemental_qa())
        from reader_validation import apple_books_status
        need(apple_books_status(path)=='PASS','Apple Books checks are pending for this exact book/spec/artifact')
        c=read(ROOT/'config/book.json')
        if c.get('scope_kind')=='whole':
            a=read(ROOT/'qa/final_text_review.json');need(a['epub_sha256']==sha(path) and a['source_sha256']==c['source_sha256'] and a['full_visible_text_read'] is True and a.get('reviewer') and a.get('completed_at') and not a.get('unresolved'),'Full-book final text review missing or unresolved')
        name=c.get('output_filename');need(isinstance(name,str) and Path(name).name==name and name.endswith('.epub'),'Output filename is unset or unsafe');out=ROOT/'output'/name;need(not out.exists(),'Do not overwrite a delivered artifact');shutil.copyfile(path,out);print(json.dumps({'output':str(out),'sha256':sha(out),'user_acceptance':'pending'}))
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError) as e:raise SystemExit(str(e))
