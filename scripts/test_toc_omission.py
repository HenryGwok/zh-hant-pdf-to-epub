"""Authorized volume filtering must retain exact printed source coverage."""
import copy,unittest
from body_toc import expected,omitted_units

class TocOmissionTests(unittest.TestCase):
 def setUp(self):
  self.c={'sections':[{'id':'toc','role':'toc','pdf_start':1,'pdf_end':1}]}
  self.pages=[{'pdf_page':1,'units':[{'line_id':i,'paragraph_id':i,'semantic_role':'body'} for i in ['upper','lower','child']]}]
  self.p={'section_id':'toc','review_status':'reviewed','user_instruction':'separate volumes','source_entries':[{'id':'upper','parent':None},{'id':'lower','parent':None},{'id':'child','parent':'lower'}],'expansion_parents':{},'source_links':{},'omitted_source_entries':[{'id':i,'unit_ids':[i],'review_status':'reviewed','user_instruction':'upper only','source_evidence':'source crop'} for i in ['lower','child']]}
 def test_exact_filter_preserves_source(self):
  before=copy.deepcopy(self.pages)
  self.assertEqual([r['id'] for r in expected(self.p,self.c,self.pages,None)],['upper'])
  self.assertEqual(omitted_units(self.p,self.c,self.pages),{'lower','child'});self.assertEqual(self.pages,before)
 def test_missing_authorization_rejected(self):
  self.p['omitted_source_entries'][0].pop('user_instruction')
  with self.assertRaises(ValueError):expected(self.p,self.c,self.pages,None)
 def test_partial_or_unrelated_inventory_rejected(self):
  self.p['omitted_source_entries'][0]['unit_ids']=['upper']
  with self.assertRaises(ValueError):expected(self.p,self.c,self.pages,None)
 def test_orphan_visible_child_rejected(self):
  self.p['omitted_source_entries'].pop()
  with self.assertRaises(ValueError):expected(self.p,self.c,self.pages,None)
 def test_source_coverage_still_required(self):
  self.p['source_entries'].pop()
  with self.assertRaises(ValueError):expected(self.p,self.c,self.pages,None)
 def test_body_omission_rejected(self):
  self.c['sections'][0]['role']='body'
  with self.assertRaises(ValueError):omitted_units(self.p,self.c,self.pages)
 def test_hidden_link_rejected(self):
  self.p['source_links']['lower']={'section_id':'other'}
  with self.assertRaises(ValueError):expected(self.p,self.c,self.pages,None)
 def test_expanded_heading_uses_presented_note_label(self):
  self.p['expansion_parents']={'upper':'chapter'};self.p['source_links']={'upper':{'section_id':'essay','paragraph_id':'chapter'}}
  self.pages.append({'pdf_page':2,'units':[{'line_id':'h','paragraph_id':'section','semantic_role':'heading3','text':'Section3'}]})
  self.p['display_units']={'h':'Section[3]'}
  sidebar={'body_outline':[{'id':'chapter','parent':None,'depth':1,'target':self.p['source_links']['upper']},{'id':'section','depth':3,'parent':'chapter','title':'Section3','target':{'section_id':'essay','paragraph_id':'section'}}]}
  rows=expected(self.p,self.c,self.pages,sidebar)
  self.assertEqual(rows[1]['title'],'Section[3]')

if __name__=='__main__':unittest.main()
