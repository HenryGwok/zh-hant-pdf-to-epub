"""Batch provenance must reject missing/overlapping scope and changed evidence."""
import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from project_config import save,sha
from source_batches import batch_roots
class SourceBatchTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.c={'source_sha256':'same-book','active_scope_pdf_pages':[1,4]};self.entries=[]
  for name,rg in [('first',[1,2]),('next',[3,4])]:
   br=self.root/name;save(br/'config/book.json',{'source_sha256':'same-book','task_spec_sha256':'spec','active_scope_pdf_pages':rg});save(br/'qa/evidence.json',{'sealed':'untouched'})
   self.entries.append({'root':name,'pdf_pages':rg,'dependencies':{'qa/evidence.json':sha(br/'qa/evidence.json')}})
  self.manifest={'source_sha256':'same-book','task_spec_sha256':'spec','batches':self.entries}
  self.mock=patch('source_batches.spec_compatible',return_value=True);self.mock.start();self.addCleanup(self.mock.stop)
 def run_manifest(self):
  save(self.root/'config/source_batches.json',self.manifest);return batch_roots(self.root,self.c)
 def test_valid_independent_batches(self):self.assertEqual(len(self.run_manifest()),2)
 def test_missing_pages_rejected(self):
  self.manifest['batches']=self.entries[:1]
  with self.assertRaisesRegex(ValueError,'complete active scope'):self.run_manifest()
 def test_overlap_rejected(self):
  self.entries[1]['pdf_pages']=[2,4];save(self.root/'next/config/book.json',{'source_sha256':'same-book','task_spec_sha256':'spec','active_scope_pdf_pages':[2,4]})
  with self.assertRaisesRegex(ValueError,'complete active scope'):self.run_manifest()
 def test_other_book_rejected(self):
  save(self.root/'next/config/book.json',{'source_sha256':'other-book','task_spec_sha256':'spec','active_scope_pdf_pages':[3,4]})
  with self.assertRaisesRegex(ValueError,'different source'):self.run_manifest()
 def test_changed_evidence_rejected(self):
  save(self.root/'next/qa/evidence.json',{'sealed':'tampered'})
  with self.assertRaisesRegex(ValueError,'dependency changed'):self.run_manifest()
if __name__=='__main__':unittest.main()
