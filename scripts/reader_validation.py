"""A new source/spec/artifact starts without reader PASS or inherited waivers."""
from project_config import ROOT,read,sha,local,need
def apple_books_status(artifact,root=ROOT):
    try:
        c=read(root/'config/book.json');a=read(root/'qa/apple_books_validation.json');rules=read(root/'config/reader_checks.json')
        need(a['source_sha256']==c['source_sha256'] and a['epub_sha256']==sha(artifact) and a['task_spec_sha256']==sha(root/'TASK_SPEC.md'),'Reader record version mismatch')
        required=set(read(root/'config/reader_checks.template.json')['checks']);need(required<=set(rules['checks']) and rules['source_sha256']==c['source_sha256'] and a.get('reader_checklist_sha256')==sha(root/'config/reader_checks.json'),'Reader checklist is incomplete or bound to another version')
        need(a.get('system_version') and a.get('reader_version') and a.get('reviewer') and a.get('completed_at'),'Reader environment/observer missing')
        for key,definition in rules['checks'].items():
            check=a['checks'][key]
            if definition['applicable'] is False:
                need(definition.get('source_inventory_basis') and check.get('result')=='not_applicable','Unsupported reader exemption');continue
            need(definition['applicable'] is True and check['result']=='PASS' and check.get('actual_observation') and check.get('evidence'),'Required reader check incomplete')
            for image in check['evidence']:
                need(sha(local(root,image['path']))==image['sha256'],'Reader screenshot changed')
                from PIL import Image,ImageStat
                with Image.open(local(root,image['path'])) as im:need(max(ImageStat.Stat(im.convert('RGB')).stddev)>1,'Blank screenshot cannot prove reader presentation')
        need(rules['checks'] and not a.get('unresolved'),'Reader checklist or unresolved issue missing')
        return 'PASS'
    except (OSError,KeyError,ValueError,TypeError):return 'pending_apple_books'
