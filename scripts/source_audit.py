"""Record immutable observer answers and resolve them independently of builder/GT."""
from pathlib import Path
import datetime,re
from project_config import ROOT,read,save,sha,need,local,scope,require_book_config,page_of

ROLES={'body','blockquote','subtitle','caption','footnote','running_header','page_number','asset_text','excluded'}|{f'heading{i}' for i in range(1,7)}
FIELDS={'text','role','paragraph_id','join_before','quote_id','source_role_subtype','verse_indent','stanza_start','asset_id','note_references'}
def timestamp(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def unit_ok(u,n,size):
    need(page_of(u['line_id'])==n and u.get('role') in ROLES and isinstance(u.get('text'),str),'Invalid source unit')
    b=u.get('bbox');need(isinstance(b,list) and len(b)==4 and 0<=b[0]<b[2]<=size[0] and 0<=b[1]<b[3]<=size[1],'Unit bbox outside examined image')
    need(isinstance(u.get('join_before'),str),'Source joins must be explicit, including empty joins')
    if u['role'] not in {'running_header','page_number','excluded','asset_text'}:need(u.get('paragraph_id'),'Source paragraph ID missing')
    if u.get('paragraph_id'):need(re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*',u['paragraph_id']),'Paragraph fragment ID must use ASCII letters, digits, hyphen or underscore')
    if u['role']=='excluded':need(u.get('exclusion_reason'),'Excluded source ink has no explanation')
    if u.get('source_role_subtype')=='verse':need(type(u.get('verse_indent')) in (int,float) and 0<=u['verse_indent']<=100,'Invalid source verse indentation')
    if 'stanza_start' in u:need(type(u['stanza_start']) is bool and u.get('source_role_subtype')=='verse','Stanza spacing requires an explicit source verse decision')
    offsets=[]
    for ref in u.get('note_references',[]):
        a=ref['offset'];b=a+len(ref['marker']);need(type(a) is int and 0<=a<b<=len(u['text']) and u['text'][a:b]==ref['marker'],'Note reference is not at its recorded source offset')
        need(ref.get('target_id') and re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*',ref['reference_id']),'Note ID must be unique ASCII')
        need(all(b<=x or a>=y for x,y in offsets),'Overlapping source note references');offsets.append((a,b))
def answer_ok(root,c,inv,a,stage):
    n=a['pdf_page'];need(n in scope(c) and a['pass']==stage,'Answer outside authorized stage/scope')
    p=inv['pages'][n-1]
    need(a['source_sha256']==c['source_sha256'] and a['image_sha256']==p['image_sha256'] and a['task_spec_sha256']==c['task_spec_sha256'],'Answer source/spec/image mismatch')
    need(a.get('actual_full_page_view') is True and a.get('ink_accounting') and a.get('reviewer') and a.get('model') and a.get('page_observation'),'Actual source observation fields missing')
    timestamp(a['completed_at']);need(not a.get('unresolved'),'Source answer has unresolved issues')
    ids=[u['line_id'] for u in a['lines']];need(len(ids)==len(set(ids)),'Duplicate source line ID')
    for u in a['lines']:unit_ok(u,n,p['image_size'])
    raw=read(root/f'text/provisional/page-{n:03}.json');missing={u['line_id'] for u in raw['units']}-set(ids)
    need(missing<=set(a.get('excluded_ocr_units',{})),'OCR candidates omitted without source explanation')
    need(all(a['excluded_ocr_units'][x] for x in missing),'Empty exclusion reason')
    need(sha(local(root,p['image']))==a['image_sha256'],'Actual examined source image changed')
def record(input_path,root=ROOT):
    c,inv,_=require_book_config(root);a=read(input_path);stage=a['pass'];need(stage in (1,2),'Only two independent source stages')
    answer_ok(root,c,inv,a,stage);dest=root/f'qa/observations/pass-{stage}/page-{a["pdf_page"]:03}.json'
    need(not dest.exists() and not (root/f'qa/observations/pass-{stage}.json').exists(),'Source answer/stage is immutable; use separate adjudication')
    if stage==2:
        first=read(root/'qa/observations/pass-1.json');need(timestamp(a['completed_at'])>timestamp(first['sealed_at']),'Pass 2 must be a later source-reading stage')
    save(dest,a);return {'recorded':str(dest.relative_to(root)),'state':'source_answer_only_not_verified'}
def seal(stage,root=ROOT):
    c,inv,_=require_book_config(root);dest=root/f'qa/observations/pass-{stage}.json';need(stage in (1,2) and not dest.exists(),'Invalid or already sealed stage')
    expected={f'page-{n:03}.json' for n in scope(c)};files=list((root/f'qa/observations/pass-{stage}').glob('*.json'));need({p.name for p in files}==expected,'Stage does not cover every authorized PDF page')
    for p in files:answer_ok(root,c,inv,read(p),stage)
    result={'stage':stage,'source_sha256':c['source_sha256'],'task_spec_sha256':c['task_spec_sha256'],'scope':list(scope(c)),'answers':{str(p.relative_to(root)):sha(p) for p in files},'sealed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'meaning':'complete observation stage, not release PASS'}
    if stage==2:
        first=root/'qa/observations/pass-1.json';result['sealed_pass_1_sha256']=sha(first)
        need(all(timestamp(read(p)['completed_at'])>timestamp(read(first)['sealed_at']) for p in files),'Pass 2 did not start after Pass 1 seal')
    save(dest,result);return {'stage':stage,'pages':len(files),'sha256':sha(dest),'source_fidelity':'not_yet_verified'}
def evidence(root,c,inv,item,n):
    need(item.get('reason') and item.get('evidence'),'Adjudication requires a reason and actual source evidence')
    for e in item['evidence']:
        page=inv['pages'][e.get('pdf_page',n)-1];need(e['image_sha256']==page['image_sha256'] and sha(local(root,page['image']))==e['image_sha256'],'Adjudication image mismatch')
        b=e['bbox'];w,h=page['image_size'];need(0<=b[0]<b[2]<=w and 0<=b[1]<b[3]<=h,'Adjudication bbox invalid')
def resolve(root=ROOT):
    root=Path(root)
    if (root/"config/source_batches.json").exists():
        from source_batches import resolve_batches
        return resolve_batches(root,resolve)
    c,inv,_=require_book_config(root);stages=[];hashes=[]
    for i in (1,2):
        path=root/f'qa/observations/pass-{i}.json';s=read(path);hashes.append(sha(path));need(s['scope']==list(scope(c)) and s['source_sha256']==c['source_sha256'] and s['task_spec_sha256']==c['task_spec_sha256'],'Stage scope/source/spec changed')
        for f,h in s['answers'].items():need(sha(local(root,f))==h,'Sealed source answer changed')
        stages.append(s)
    need(stages[1]['sealed_pass_1_sha256']==hashes[0],'Pass 1 seal changed after Pass 2')
    review=read(root/'qa/reconciliation/final.json')
    need(review['sealed_pass_sha256']==hashes and review['source_sha256']==c['source_sha256'] and review['task_spec_sha256']==c['task_spec_sha256'],'Adjudication bound to different source stages/spec')
    need(review.get('actual_source_review') is True and review.get('all_readable_ink_accounted_for') is True and review.get('global_heading_and_navigation_reviewed') is True and review.get('reviewer') and review.get('model') and not review.get('unresolved'),'Primary source review is incomplete')
    need(timestamp(review['completed_at'])>timestamp(stages[1]['sealed_at']),'Final adjudication precedes source passes')
    output=[];seams=[];consumed=set()
    for n in scope(c):
        p=inv['pages'][n-1];answers=[]
        for i,s in enumerate(stages,1):
            path=f'qa/observations/pass-{i}/page-{n:03}.json';need(path in s['answers'],'Missing sealed page');a=read(root/path);answer_ok(root,c,inv,a,i);need(timestamp(a['completed_at'])<=timestamp(s['sealed_at']),'Answer completed after its stage seal')
            if i==2:need(timestamp(a['completed_at'])>timestamp(stages[0]['sealed_at']),'Pass 2 is not a later observation')
            answers.append(a)
        need(review['page_reviews'][str(n)]['image_sha256']==p['image_sha256'] and review['page_reviews'][str(n)]['ink_accounting'],'Missing page-specific ink review')
        a,b=answers;left={u['line_id']:u for u in a['lines']};right={u['line_id']:u for u in b['lines']};aligned=review.get('inventory_alignment',{}).get(str(n))
        if aligned is not None:
            evidence(root,c,inv,aligned,n);need(sorted(aligned['covered_pass_1_ids'])==sorted(left) and sorted(aligned['covered_pass_2_ids'])==sorted(right),'Inventory alignment does not account for both complete answers');units=aligned['final_units']
        else:
            need(list(left)==list(right),'Different source inventories require explicit source alignment')
            need(a.get('notes',[])==b.get('notes',[]) and a.get('assets',[])==b.get('assets',[]),'Different note/asset inventories require explicit alignment')
            units=[]
            for lid,u in right.items():
                differing={k for k in set(left[lid])|set(u) if left[lid].get(k)!=u.get(k)};d=review.get('unit_decisions',{}).get(lid)
                if differing or d:
                    need(d is not None,'Unadjudicated source difference: '+lid);evidence(root,c,inv,d,n)
                    need(set(d['final_values'])<=FIELDS|{'bbox','exclusion_reason'},'Unknown source correction field')
                    need(differing<=set(d['final_values']),'Adjudication omits a differing source field');u={**u,**d['final_values']};consumed.add(lid)
                units.append(u)
        for u in units:unit_ok(u,n,p['image_size'])
        notes=aligned.get('final_notes',b.get('notes',[])) if aligned else b.get('notes',[]);assets=aligned.get('final_assets',b.get('assets',[])) if aligned else b.get('assets',[])
        output.append({'schema_version':'3.0','pdf_page':n,'printed_page':p.get('printed_page'),'source_image':p['image'],'image_sha256':p['image_sha256'],'source_sha256':c['source_sha256'],'state':'verified','units':[{**u,'semantic_role':u['role'],'reading_order':i} for i,u in enumerate(units)],'notes':notes,'assets':assets,'source_audits':{'sealed_pass_sha256':hashes,'review_sha256':sha(root/'qa/reconciliation/final.json')}})
    need(consumed==set(review.get('unit_decisions',{})),'Unused source decisions')
    allunits=[u for p in output for u in p['units']];ids=[u['line_id'] for u in allunits];need(len(ids)==len(set(ids)),'Duplicated final source ID')
    notes={};owned=[];refs=[]
    note_inventory=read(root/'config/note_systems.json');need(note_inventory.get('source_sha256')==c['source_sha256'] and note_inventory.get('status')=='reviewed','Note systems were not inventoried for this source')
    systems=note_inventory['systems'];types={s['id'] for s in systems};need(len(types)==len(systems),'Duplicate note types')
    for p in output:
        for q in p['notes']:
            need(re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*',q['id']),'Note target ID must be ASCII')
            need(q['id'] not in notes and q['note_type'] in types and q.get('source_markers') and q.get('unit_ids'),'Unconfigured or duplicate source note')
            need(q['unit_ids'] and all(x in ids for x in q['unit_ids']),'Note has no complete source units');notes[q['id']]=q;owned+=q['unit_ids']
    need(len(owned)==len(set(owned)) and set(owned)=={u['line_id'] for u in allunits if u['role']=='footnote'},'Footnote source units lost, duplicated or mixed with body')
    for u in allunits:
        for ref in u.get('note_references',[]):need(ref['target_id'] in notes,'Reference has no source note');refs.append(ref)
    need({x['target_id'] for x in refs}==set(notes) and len({x['reference_id'] for x in refs})==len(refs),'Orphan source note or duplicate reference ID')
    selected=[u for u in allunits if u['role'] not in {'footnote','running_header','page_number','excluded','asset_text'}]
    ended=set();previous=None
    for u in selected:
        if u['paragraph_id']!=previous:
            need(u['paragraph_id'] not in ended,'Source paragraph resumes after interruption');ended.add(u['paragraph_id']);previous=u['paragraph_id']
    for a,b in zip(selected,selected[1:]):
        same=a['paragraph_id']==b['paragraph_id'];need(not same or a['role']==b['role'],'Role transition splits a source paragraph')
        if same and a['text'] and b['text'] and a['text'][-1].isascii() and a['text'][-1].isalpha() and b['text'][0].isascii() and b['text'][0].isalpha() and not b['join_before']:
            d=review.get('latin_seam_decisions',{}).get(b['line_id']);need(d is not None,'Unreviewed empty Latin-letter seam');evidence(root,c,inv,d,page_of(b['line_id']))
        if not same and a['role']==b['role']=='body' and a['text'] and a['text'][-1] not in '。！？.!?…」』”’）)':
            d=review.get('boundary_exceptions',{}).get(b['line_id']);need(d is not None,'Potential false paragraph boundary');evidence(root,c,inv,d,page_of(b['line_id']))
        seams.append({'left':a['line_id'],'right':b['line_id'],'same_paragraph':same,'join_before':b['join_before'],'kind':'cross_page' if page_of(a['line_id'])!=page_of(b['line_id']) else 'adjacent'})
    return output,{'source_sha256':c['source_sha256'],'task_spec_sha256':c['task_spec_sha256'],'sealed_pass_sha256':hashes,'review_sha256':sha(root/'qa/reconciliation/final.json'),'pages':len(output),'notes':len(notes),'references':len(refs),'seams':seams}
def finalize(root=ROOT):
    pages,report=resolve(root)
    for p in pages:save(root/f'text/ground_truth/page-{p["pdf_page"]:03}.json',p)
    report['page_hashes']={str(p['pdf_page']):sha(root/f'text/ground_truth/page-{p["pdf_page"]:03}.json') for p in pages};save(root/'qa/source_finalization.json',report);return {'pages':len(pages),'status':'source_resolved_pending_independent_validation'}
def validate(root=ROOT):
    pages,report=resolve(root);sealed=read(root/'qa/source_finalization.json')
    for p in pages:need(read(root/f'text/ground_truth/page-{p["pdf_page"]:03}.json')==p and sealed['page_hashes'][str(p['pdf_page'])]==sha(root/f'text/ground_truth/page-{p["pdf_page"]:03}.json'),'GT differs from independent source answers/adjudication')
    for key in report:need(sealed[key]==report[key],'Finalization provenance changed')
    return {'result':'PASS','source_to_ground_truth':'PASS','pages':len(pages),'source_sha256':report['source_sha256'],'task_spec_sha256':report['task_spec_sha256'],'finalization_sha256':sha(root/'qa/source_finalization.json')}
