"""Synthetic-only regressions. No real-book source or Apple Books PASS is produced."""
import unittest,tempfile,shutil,json,copy,datetime,subprocess
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from PIL import Image
from pypdf import PdfWriter
from lxml import etree as E
from project_config import ROOT,read,save,sha,status,require_book_config,need
from inspect_source import inspect
from initialize_book import initialize
from source_audit import record,seal,finalize,validate as source_validate
from presentation import derive
from build_epub import assemble,build
from validate_epub import validate
from reader_validation import apple_books_status

class GenericTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.r=Path(self.temp.name)
        for d in ['source','config','qa','work','text','scripts']:(self.r/d).mkdir()
        shutil.copy(ROOT/'TASK_SPEC.md',self.r/'TASK_SPEC.md')
        for p in (ROOT/'config').glob('*.template.json'):shutil.copy(p,self.r/'config'/p.name)
    def tearDown(self):self.temp.cleanup()
    def source(self):
        w=PdfWriter();w.add_blank_page(width=250,height=400);w.add_blank_page(width=430,height=280).rotate(90)
        with (self.r/'source/sample.pdf').open('wb') as f:w.write(f)
        inspect(self.r,render=True,dpi=72);initialize(self.r)
    def configured(self):
        self.source();r=self.r;c=read(r/'config/book.json');c.update(initialized=True,title='UNVERIFIED 合成測試',author='合成作者',test_pdf_pages=[1,2],authorization={'user_instruction':'synthetic test scope only'},sections=[{'id':'alpha','title':'合成篇甲','pdf_start':1,'pdf_end':2}],navigation=[{'title':'合成篇甲','target':{'section_id':'alpha','paragraph_id':'head'},'children':[{'title':'合成節','target':{'section_id':'alpha','paragraph_id':'sec'},'children':[]},{'title':'本章註釋','target':{'section_id':'alpha','kind':'notes'},'children':[]}]}],build_modified_utc='2026-01-01T00:00:00Z',archive_timestamp=[2026,1,1,0,0,0],output_filename='synthetic.epub');save(r/'config/book.json',c)
        geo=read(r/'config/page_geometry.json')
        for g in geo['pages']:
            w,h=g['image_size'];g.update(scan_layout='single',analysis_bbox=[0,0,w,h],paper_page_bboxes=[[0,0,w,h]],review_status='reviewed',reviewer='SYNTHETIC_TEST',reviewed_at='2026-01-01T00:00:00Z',review_evidence='generated blank test page',pdf_to_image_transform={'matrix':[1,0,0,1,0,0]})
        save(r/'config/page_geometry.json',geo);save(r/'config/presentation.json',{'source_sha256':c['source_sha256'],'notes_heading':'本章註釋','toc_page_suffixes':{},'toc_links':{}});save(r/'config/note_systems.json',{'source_sha256':c['source_sha256'],'status':'reviewed','systems':[{'id':'author','numbering':'chapter_continuous','label_template':'[{n}]'},{'id':'translator','numbering':'preserve','label_template':'{n}'}]})
        def u(n,lid,text,role,pid,join='',**kw):return dict(line_id=f'p{n:03}-'+lid,text=text,role=role,paragraph_id=pid,join_before=join,bbox=[10,10,100,40],note_references=[],**kw)
        a=[u(1,'a','合成篇甲','heading1','head'),u(1,'b','Paul','body','body'),u(1,'c','G. 合成正文①','body','body',' '),u(1,'d','①合成作者註。','footnote','note'),u(1,'e','合成節','heading2','sec')]
        b=[u(2,'a','這是引文。','blockquote','quote',quote_id='quotation'),u(2,'b','這是普通正文*。','body','after'),u(2,'c','*合成譯者註。','footnote','translator-note')]
        a[2]['note_references']=[{'offset':len(a[2]['text'])-1,'marker':'①','reference_id':'reference-one','target_id':'note-one'}];b[1]['note_references']=[{'offset':len(b[1]['text'])-2,'marker':'*','reference_id':'reference-two','target_id':'note-two'}]
        self.lines={1:a,2:b};self.notes={1:[{'id':'note-one','note_type':'author','source_markers':'①','unit_ids':['p001-d'],'label_range':{'line_id':'p001-d','start':0,'end':1}}],2:[{'id':'note-two','note_type':'translator','source_markers':'*','unit_ids':['p002-c'],'label_range':{'line_id':'p002-c','start':0,'end':1}}]}
        inv=read(r/'qa/source_inventory.json')
        for n,lines in self.lines.items():save(r/f'text/provisional/page-{n:03}.json',{'units':lines})
        self.c=c;self.inv=inv
    def source_passes(self):
        for stage in [1,2]:
            for n,lines in self.lines.items():
                p=self.inv['pages'][n-1];a={'pass':stage,'pdf_page':n,'source_sha256':self.c['source_sha256'],'task_spec_sha256':self.c['task_spec_sha256'],'image_sha256':p['image_sha256'],'actual_full_page_view':True,'reviewer':'SYNTHETIC_TEST_NOT_REAL_REVIEW','model':'synthetic fixture','completed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'page_observation':'Synthetic-only blank image test, no book source claim','ink_accounting':'synthetic fixture coverage','lines':copy.deepcopy(lines),'notes':self.notes[n],'assets':[]};f=self.r/'input.json';save(f,a);record(f,self.r)
            seal(stage,self.r)
        review={'sealed_pass_sha256':[sha(self.r/f'qa/observations/pass-{i}.json') for i in [1,2]],'source_sha256':self.c['source_sha256'],'task_spec_sha256':self.c['task_spec_sha256'],'actual_source_review':True,'all_readable_ink_accounted_for':True,'global_heading_and_navigation_reviewed':True,'reviewer':'SYNTHETIC_TEST','model':'synthetic','completed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'unresolved':[],'page_reviews':{str(n):{'image_sha256':p['image_sha256'],'ink_accounting':'synthetic fixture'} for n,p in enumerate(self.inv['pages'],1)}};save(self.r/'qa/reconciliation/final.json',review);finalize(self.r)
    def artifact(self):
        self.configured();self.source_passes();pages=[read(self.r/f'text/ground_truth/page-{n:03}.json') for n in [1,2]];plan=derive(pages,self.c,self.r);self.pages=pages;self.plan=plan
        return assemble(self.c,pages,plan,self.r,diagnostic=True)
    def mutate(self,path,fn):
        with ZipFile(path) as z:files={n:z.read(n) for n in z.namelist()}
        fn(files)
        with ZipFile(path,'w') as z:
            for n,b in files.items():z.writestr(n,b,compress_type=0 if n=='mimetype' else ZIP_DEFLATED)
    def test_01_no_source_and_no_quality_claim(self):
        self.assertEqual(status(self.r)['state'],'workspace_ready_no_source');self.assertEqual(status(self.r)['source_quality'],'not_evaluated')
        with self.assertRaises((ValueError,FileNotFoundError)):require_book_config(self.r)
        with self.assertRaises((ValueError,FileNotFoundError)):build(self.r)
    def test_02_full_pdf_sizes_rotation_unreviewed(self):
        self.source();inv=read(self.r/'qa/source_inventory.json');self.assertEqual(inv['page_count'],2);self.assertEqual(inv['pages'][1]['rotation'],90);self.assertNotEqual(inv['pages'][0]['image_size'],inv['pages'][1]['image_size']);self.assertIsNone(read(self.r/'config/book.json')['title']);self.assertFalse(read(self.r/'config/book.json')['initialized'])
    def test_03_valid_config(self):self.configured();self.assertEqual(require_book_config(self.r)[0]['title'],'UNVERIFIED 合成測試')
    def test_04_changed_source_rejected(self):
        self.configured();(self.r/'source/sample.pdf').write_bytes(b'changed')
        with self.assertRaises(ValueError):require_book_config(self.r)
    def test_05_changed_spec_rejected(self):
        self.configured();(self.r/'TASK_SPEC.md').write_text('changed')
        with self.assertRaises(ValueError):require_book_config(self.r)
    def test_06_invalid_geometry_rejected(self):
        self.configured();g=read(self.r/'config/page_geometry.json');g['pages'][0]['analysis_bbox']=[0,0,99999,99999];save(self.r/'config/page_geometry.json',g)
        with self.assertRaises(ValueError):require_book_config(self.r)
    def test_07_unreviewed_geometry_rejected(self):
        self.configured();g=read(self.r/'config/page_geometry.json');g['pages'][0]['review_status']='unreviewed';save(self.r/'config/page_geometry.json',g)
        with self.assertRaises(ValueError):require_book_config(self.r)
    def test_08_batch_without_test_acceptance_rejected(self):
        self.configured();c=read(self.r/'config/book.json');c['scope_kind']='batch';save(self.r/'config/book.json',c)
        with self.assertRaises(FileNotFoundError):require_book_config(self.r)
    def test_09_source_two_stages_and_artifact(self):
        path=self.artifact();self.assertEqual(source_validate(self.r)['result'],'PASS');r=validate(path,self.r,source_gate=False);self.assertEqual(r['notes'],2);self.assertEqual(r['references'],2);self.assertEqual(apple_books_status(path,self.r),'pending_apple_books')
    def test_10_build_without_actual_source_passes_rejected(self):
        self.configured()
        with self.assertRaises(FileNotFoundError):build(self.r)
    def test_11_sealed_answer_tampering_rejected(self):
        self.artifact();p=self.r/'qa/observations/pass-1/page-001.json';a=read(p);a['lines'][0]['text']='wrong';save(p,a)
        with self.assertRaises(ValueError):source_validate(self.r)
    def test_12_english_space_fault_rejected(self):
        p=self.artifact();self.mutate(p,lambda f:f.update({'EPUB/text/alpha.xhtml':f['EPUB/text/alpha.xhtml'].replace(b'> G.',b'>G.')}))
        with self.assertRaises(ValueError):validate(p,self.r,False)
    def test_13_missing_reference_rejected(self):
        p=self.artifact();self.mutate(p,lambda f:f.update({'EPUB/text/alpha.xhtml':f['EPUB/text/alpha.xhtml'].replace(b'id="reference-one"',b'id="bad-reference"')}))
        with self.assertRaises((ValueError,KeyError)):validate(p,self.r,False)
    def test_14_navigation_hierarchy_fault_rejected(self):
        p=self.artifact();self.mutate(p,lambda f:f.update({'EPUB/nav.xhtml':f['EPUB/nav.xhtml'].replace('合成節'.encode(),'錯誤節名'.encode())}))
        with self.assertRaises(ValueError):validate(p,self.r,False)
    def test_15_unauthorized_extra_text_rejected(self):
        p=self.artifact();self.mutate(p,lambda f:f.update({'EPUB/text/alpha.xhtml':f['EPUB/text/alpha.xhtml'].replace(b'</body>',b'<p>INJECTED</p></body>')}))
        with self.assertRaises(ValueError):validate(p,self.r,False)
    def test_16_heading_role_fault_rejected(self):
        p=self.artifact();self.mutate(p,lambda f:f.update({'EPUB/text/alpha.xhtml':f['EPUB/text/alpha.xhtml'].replace(b'<h2 ',b'<h3 ').replace(b'</h2>',b'</h3>')}))
        with self.assertRaises(ValueError):validate(p,self.r,False)
    def test_17_quotation_role_fault_rejected(self):
        p=self.artifact();self.mutate(p,lambda f:f.update({'EPUB/text/alpha.xhtml':f['EPUB/text/alpha.xhtml'].replace(b'<blockquote ',b'<div ').replace(b'</blockquote>',b'</div>')}))
        with self.assertRaises(ValueError):validate(p,self.r,False)
    def test_18_reproducible_epub(self):
        p=self.artifact();before=sha(p);p=assemble(self.c,self.pages,self.plan,self.r,True);self.assertEqual(before,sha(p))
    def test_19_no_implicit_note_type_or_number(self):
        self.configured();save(self.r/'config/note_systems.json',{'source_sha256':self.c['source_sha256'],'status':'reviewed','systems':[]})
        with self.assertRaises(ValueError):self.source_passes()
    def test_20_explicit_no_latin_space_must_be_reviewed(self):
        self.configured();self.lines[1][2]['join_before']=''
        with self.assertRaises(ValueError):self.source_passes()
    def test_21_wrong_note_offset_rejected(self):
        self.configured();self.lines[1][2]['note_references'][0]['offset']=0
        with self.assertRaises(ValueError):self.source_passes()
    def test_22_missing_source_page_rejected(self):
        self.configured()
        with self.assertRaises(ValueError):seal(1,self.r)
    def test_23_false_paragraph_rejected(self):
        self.configured();self.lines[1][2]['paragraph_id']='false-new-paragraph'
        with self.assertRaises(ValueError):self.source_passes()
    def test_24_paragraph_output_fault_rejected(self):
        p=self.artifact();self.mutate(p,lambda f:f.update({'EPUB/text/alpha.xhtml':f['EPUB/text/alpha.xhtml'].replace(b'data-paragraph="body"',b'data-paragraph="wrong"')}))
        with self.assertRaises(ValueError):validate(p,self.r,False)
    def test_25_asset_order_and_verse_indent(self):
        self.configured();image=self.r/'assets/table.png';image.parent.mkdir();Image.new('RGB',(20,30),'white').save(image)
        self.asset={'id':'diagram','path':'assets/table.png','sha256':sha(image),'media_type':'image/png','alt':'合成圖'}
        self.lines[1].insert(4,dict(line_id='p001-f',text='合成圖內文字',role='asset_text',paragraph_id=None,join_before='',bbox=[10,10,100,40],note_references=[],asset_id='diagram'))
        self.lines[2][0].update(source_role_subtype='verse',verse_indent=10)
        # Preserve explicit assets in both independent synthetic answer records.
        original=record
        def with_asset(path,root):
            a=read(path)
            if a['pdf_page']==1:a['assets']=[self.asset];save(path,a)
            return original(path,root)
        import unittest.mock
        with unittest.mock.patch(__name__+'.record',with_asset):self.source_passes()
        pages=[read(self.r/f'text/ground_truth/page-{n:03}.json') for n in [1,2]];plan=derive(pages,self.c,self.r);p=assemble(self.c,pages,plan,self.r,True);self.assertEqual(validate(p,self.r,False)['result'],'PASS')
        with ZipFile(p) as z:
            body=z.read('EPUB/text/alpha.xhtml');self.assertLess(body.index(b'id="body"'),body.index(b'id="diagram"'));self.assertLess(body.index(b'id="diagram"'),body.index(b'id="sec"'));self.assertIn(b'margin-inline-start:10em',body)
    def test_26_same_paragraph_across_pdf_pages(self):
        self.configured();heading=self.lines[1].pop();self.lines[2].insert(0,dict(line_id='p002-d',text='仍是同一段。',role='body',paragraph_id='body',join_before='',bbox=[10,10,100,40],note_references=[]));heading['line_id']='p002-e';self.lines[2].insert(1,heading)
        for n,lines in self.lines.items():save(self.r/f'text/provisional/page-{n:03}.json',{'units':lines})
        self.source_passes()
        pages=[read(self.r/f'text/ground_truth/page-{n:03}.json') for n in [1,2]];plan=derive(pages,self.c,self.r);p=assemble(self.c,pages,plan,self.r,True);self.assertEqual(validate(p,self.r,False)['result'],'PASS')
        with ZipFile(p) as z:
            doc=E.fromstring(z.read('EPUB/text/alpha.xhtml'));node=doc.xpath('//*[@id="body"]')[0];self.assertEqual(len(node.xpath('.//*[@data-unit]')),3)
    def test_27_shared_source_note_has_all_exact_returns(self):
        self.configured();u=self.lines[2][1];u['text']+='①';u['note_references'].append({'offset':len(u['text'])-1,'marker':'①','reference_id':'reference-three','target_id':'note-one'});self.source_passes()
        pages=[read(self.r/f'text/ground_truth/page-{n:03}.json') for n in [1,2]];plan=derive(pages,self.c,self.r);p=assemble(self.c,pages,plan,self.r,True);r=validate(p,self.r,False);self.assertEqual((r['notes'],r['references']),(2,3))
    def test_28_note_counts_are_source_driven(self):
        self.configured();u=self.lines[2][1];u['text']+='②';u['note_references'].append({'offset':len(u['text'])-1,'marker':'②','reference_id':'reference-three','target_id':'note-three'});self.lines[2].append(dict(line_id='p002-d',text='②第三條合成註。',role='footnote',paragraph_id='third-note',join_before='',bbox=[10,10,100,40],note_references=[]));self.notes[2].append({'id':'note-three','note_type':'author','source_markers':'②','unit_ids':['p002-d'],'label_range':{'line_id':'p002-d','start':0,'end':1}});self.source_passes()
        pages=[read(self.r/f'text/ground_truth/page-{n:03}.json') for n in [1,2]];plan=derive(pages,self.c,self.r);p=assemble(self.c,pages,plan,self.r,True);r=validate(p,self.r,False);self.assertEqual((r['notes'],r['references']),(3,3));self.assertEqual(plan['notes']['note-three']['label'],'[2]')
    def test_29_chapter_notes_cannot_disappear_from_navigation(self):
        self.artifact();self.c['navigation'][0]['children'].pop()
        with self.assertRaises(ValueError):assemble(self.c,self.pages,self.plan,self.r,True)

    def test_30_cross_page_verse_stanzas_and_attribution(self):
        self.configured()
        def line(lid,value,pid,**extra):
            return dict(line_id=lid,text=value,role='blockquote',paragraph_id=pid,quote_id='quotation',join_before='',bbox=[10,10,100,40],note_references=[],**extra)
        self.lines[1].append(line('p001-f','首句上半','verse-one',source_role_subtype='verse',verse_indent=0,stanza_start=False))
        self.lines[2][0]=line('p002-a','首句下半。','verse-one',source_role_subtype='verse',verse_indent=0,stanza_start=False)
        self.lines[2][1:1]=[line('p002-f','第二節首句。','verse-two',source_role_subtype='verse',verse_indent=0,stanza_start=True),line('p002-g','合成落款','attribution',source_role_subtype='attribution')]
        for n,lines in self.lines.items():save(self.r/f'text/provisional/page-{n:03}.json',{'units':lines})
        self.source_passes()
        pages=[read(self.r/f'text/ground_truth/page-{n:03}.json') for n in [1,2]];plan=derive(pages,self.c,self.r)
        path=assemble(self.c,pages,plan,self.r,True);self.assertEqual(validate(path,self.r,False)['result'],'PASS')
        with ZipFile(path) as z:
            doc=E.fromstring(z.read('EPUB/text/alpha.xhtml'));quotes=doc.xpath('//*[local-name()="blockquote"]');self.assertEqual(len(quotes),1)
            self.assertEqual(len(quotes[0]),3);self.assertEqual(len(doc.xpath('//*[@id="verse-one"]/*[@data-unit]')),2)
            self.assertFalse(doc.xpath('//*[@id="after"]')[0].xpath('ancestor::*[local-name()="blockquote"]'))
        self.mutate(path,lambda f:f.update({'EPUB/text/alpha.xhtml':f['EPUB/text/alpha.xhtml'].replace(b'verse stanza-start',b'verse')}))
        with self.assertRaisesRegex(ValueError,'stanza boundary'):validate(path,self.r,False)
        path=assemble(self.c,pages,plan,self.r,True)
        self.mutate(path,lambda f:f.update({'EPUB/text/alpha.xhtml':f['EPUB/text/alpha.xhtml'].replace(b'class="quote-attribution"',b'class="lost"')}))
        with self.assertRaisesRegex(ValueError,'attribution alignment'):validate(path,self.r,False)

if __name__=='__main__':
    unittest.main(verbosity=2)
