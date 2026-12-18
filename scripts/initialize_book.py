"""Create an uninitialized draft; identity, scope and source decisions stay unset."""
from project_config import ROOT,source,read,save,sha,need
def initialize(root=ROOT):
    pdf=source(root);inv=read(root/'qa/source_inventory.json');need(inv['source_sha256']==sha(pdf),'Source inventory mismatch')
    dest=root/'config/book.json';need(not dest.exists(),'Refusing to overwrite book configuration')
    c=read(root/'config/book.template.json');c.update(source=str(pdf.relative_to(root)),source_sha256=sha(pdf),task_spec_sha256=sha(root/'TASK_SPEC.md'));save(dest,c)
    print('Draft created; identity, authorized scope, sections, navigation and geometry require review. No OCR or source PASS.')
if __name__=='__main__':initialize()
