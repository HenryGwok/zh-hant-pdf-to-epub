"""Synthetic regressions: authorized sidebar spacing and publication-ad removal."""
import copy,unittest
from navigation_policy import label_spacing
from presentation import section_omissions

class PresentationAmendmentTests(unittest.TestCase):
 def test_sidebar_spacing_is_exact_and_does_not_mutate_source(self):
  source=[{'id':'part','title':'輯一主題'}];before=copy.deepcopy(source)
  policy={'label_spacing':{'part':{'before':'輯一主題','offset':2,'separator':'\u3000','review_status':'reviewed','user_instruction':'insert separator'}}}
  self.assertEqual(label_spacing(source,policy)[0]['title'],'輯一\u3000主題');self.assertEqual(source,before)
  for key,value in [('before','wrong'),('separator','改'),('offset',0),('user_instruction','')]:
   bad=copy.deepcopy(policy);bad['label_spacing']['part'][key]=value
   with self.assertRaises(ValueError):label_spacing(source,bad)
 def ad(self):
  c={'sections':[{'id':'ad','role':'backmatter','pdf_start':1,'pdf_end':1}]}
  pages=[{'pdf_page':1,'notes':[],'assets':[{'id':'ad-image'}],'units':[{'line_id':'caption','semantic_role':'caption'},{'line_id':'asset','semantic_role':'asset_text'}]}]
  p={'omitted_sections':[{'section_id':'ad','kind':'publication_advertisement','pdf_pages':[1],'unit_ids':['caption','asset'],'asset_ids':['ad-image'],'review_status':'reviewed','user_instruction':'remove last publication ad'}]}
  return c,pages,p
 def test_ad_omission_covers_caption_image_and_preserves_source(self):
  c,pages,p=self.ad();before=copy.deepcopy(pages)
  self.assertEqual(section_omissions(p,pages,c),({'caption','asset'},{'ad'},{'ad-image'}));self.assertEqual(pages,before)
 def test_ad_omission_cannot_hide_body_or_notes(self):
  for change in ['body','note']:
   c,pages,p=self.ad()
   if change=='body':pages[0]['units'][0]['semantic_role']='body'
   else:pages[0]['notes']=[{'id':'note'}]
   with self.assertRaises(ValueError):section_omissions(p,pages,c)
 def test_ad_omission_rejects_partial_inventory_or_missing_permission(self):
  for key,value in [('asset_ids',[]),('unit_ids',['caption']),('pdf_pages',[]),('user_instruction','')]:
   c,pages,p=self.ad();p['omitted_sections'][0][key]=value
   with self.assertRaises(ValueError):section_omissions(p,pages,c)

if __name__=='__main__':unittest.main()
