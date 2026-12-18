"""Synthetic regressions for bracketed note labels and reviewed part-page line groups."""
import unittest
import test_generic as generic
from project_config import read,save
from presentation import derive
from build_epub import assemble
from validate_epub import validate

class NotePartStyleTests(unittest.TestCase):
    def setUp(self):
        self.f=generic.GenericTests('test_01_no_source_and_no_quality_claim');self.f.setUp();self.addCleanup(self.f.tearDown)
    def part(self):
        f=self.f;f.configured();c=f.c;c['sections'][0]['role']='part';c['navigation']=[{'title':'輯一合成主題','target':{'section_id':'alpha','paragraph_id':'head'},'children':[]}]
        a=f.lines[1][0];a['text']='輯一';b={**a,'line_id':'p001-title','text':'合成主題'};f.lines={1:[a,b],2:[]};f.notes={1:[],2:[]};save(f.r/'config/book.json',c)
        p=read(f.r/'config/presentation.json');p['part_title_layouts']={'alpha':{'paragraph_id':'head','number_unit_ids':[a['line_id']],'title_unit_ids':[b['line_id']],'review_status':'reviewed','source_evidence':'SYNTHETIC fixture, not real book evidence'}};save(f.r/'config/presentation.json',p)
        for n,lines in f.lines.items():save(f.r/f'text/provisional/page-{n:03}.json',{'units':lines})
        f.source_passes();pages=[read(f.r/f'text/ground_truth/page-{n:03}.json') for n in [1,2]];plan=derive(pages,c,f.r);return assemble(c,pages,plan,f.r,diagnostic=True),pages
    def test_part_preserves_one_heading_and_source_text(self):
        path,_=self.part();self.assertEqual(validate(path,self.f.r,source_gate=False)['result'],'PASS')
    def test_part_missing_line_group_rejected(self):
        path,_=self.part();self.f.mutate(path,lambda files:files.__setitem__('EPUB/text/alpha.xhtml',files['EPUB/text/alpha.xhtml'].replace(b'class="part-title"',b'class="lost"')))
        with self.assertRaisesRegex(ValueError,'line grouping'):validate(path,self.f.r,source_gate=False)
    def test_part_css_line_break_loss_rejected(self):
        path,_=self.part();self.f.mutate(path,lambda files:files.__setitem__('EPUB/style.css',files['EPUB/style.css'].replace(b'display:block;text-align:center;text-indent:0',b'display:inline;text-align:center;text-indent:0')))
        with self.assertRaisesRegex(ValueError,'line separation'):validate(path,self.f.r,source_gate=False)
    def test_part_source_group_omission_rejected(self):
        _,pages=self.part();p=read(self.f.r/'config/presentation.json');p['part_title_layouts']['alpha']['title_unit_ids']=[];save(self.f.r/'config/presentation.json',p)
        with self.assertRaisesRegex(ValueError,'complete source inventory'):derive(pages,self.f.c,self.f.r)
    def test_numeric_label_policy_rejects_bare_number(self):
        self.f.artifact();p=read(self.f.r/'config/presentation.json');p['numeric_note_label_template']='[{n}]';save(self.f.r/'config/presentation.json',p)
        n=read(self.f.r/'config/note_systems.json');n['systems'][0]['label_template']='{n}';save(self.f.r/'config/note_systems.json',n)
        with self.assertRaisesRegex(ValueError,'bracketed style'):derive(self.f.pages,self.f.c,self.f.r)
    def test_missing_visible_bracket_rejected(self):
        path=self.f.artifact();self.f.mutate(path,lambda files:files.__setitem__('EPUB/text/alpha.xhtml',files['EPUB/text/alpha.xhtml'].replace(b'>[1]</a>',b'>1</a>',1)))
        with self.assertRaises(ValueError):validate(path,self.f.r,source_gate=False)

if __name__=='__main__':unittest.main(verbosity=2)
