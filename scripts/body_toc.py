"""Source-owned printed TOC plus independently reviewed section navigation."""
from project_config import need

X='{http://www.w3.org/1999/xhtml}'

def omitted_units(policy, c, pages):
    """Omit explicitly authorized printed rows, retaining the full source inventory."""
    if not policy:return set()
    section=next(s for s in c['sections'] if s['id']==policy['section_id'])
    need(section.get('role')=='toc','TOC omissions cannot hide body text')
    units=[u for p in pages if section['pdf_start']<=p['pdf_page']<=section['pdf_end'] for u in p['units']]
    rows={r['id']:r for r in policy['source_entries']};hidden=set();lids=set()
    for item in policy.get('omitted_source_entries',[]):
        pid=item['id'];own=[u for u in units if u.get('paragraph_id')==pid]
        need(item.get('review_status')=='reviewed' and item.get('user_instruction') and item.get('source_evidence'),'TOC omission requires reviewed user authorization and source evidence')
        need(pid in rows and pid not in hidden and own and all(u['semantic_role']=='body' for u in own),'Invalid or duplicate printed TOC omission')
        need(item['unit_ids']==[u['line_id'] for u in own],'TOC omission must cover exactly one complete source row')
        hidden.add(pid);lids.update(item['unit_ids'])
    need(all(r['id'] in hidden or r['parent'] not in hidden for r in rows.values()),'Visible TOC child has an omitted parent')
    need(not hidden.intersection(policy.get('expansion_parents',{})) and not hidden.intersection(policy.get('source_links',{})),'Omitted TOC rows cannot have navigation targets')
    return lids

def expected(policy, c, pages, sidebar):
    if not policy:return None
    need(policy.get('review_status')=='reviewed' and policy.get('user_instruction'), 'Body TOC policy needs review')
    section=next(s for s in c['sections'] if s['id']==policy['section_id'])
    need(section.get('role')=='toc', 'Body TOC must belong to the printed contents')
    units=[u for p in pages if section['pdf_start']<=p['pdf_page']<=section['pdf_end'] for u in p['units']]
    paragraphs=list(dict.fromkeys(u.get('paragraph_id') for u in units if u['semantic_role']=='body'))
    rows=policy['source_entries'];need([r['id'] for r in rows]==paragraphs, 'Printed TOC coverage/order differs from source')
    omitted_units(policy,c,pages)
    hidden={r['id'] for r in policy.get('omitted_source_entries',[])}
    # Parent choices are reviewed against the actual printed parts, never sidebar omissions.
    seen={};out=[]
    for row in rows:
        parent=row['parent'];depth=1 if parent is None else seen[parent]+1
        need(depth<=2, 'Original printed TOC depth exceeds reviewed layout')
        seen[row['id']]=depth
        if row['id'] in hidden:continue
        out.append({**row,'depth':depth,'generated':False})
        target=policy['expansion_parents'].get(row['id'])
        if target:
            need(sidebar and sidebar.get('body_outline'), 'Expanded body TOC needs independent heading policy')
            parent_row=next(r for r in sidebar['body_outline'] if r['id']==target)
            need(parent_row['depth']==depth and policy['source_links'][row['id']]==parent_row['target'], 'Expanded TOC attached to wrong chapter')
            for h in sidebar['body_outline']:
                if h['parent']==target:
                    need(h['depth']==3,'Body TOC section must stay third level')
                    title=h['title']
                    if h['target'].get('paragraph_id') and policy.get('display_units') is not None:
                        own=[u for p in pages for u in p['units'] if u.get('paragraph_id')==h['target']['paragraph_id']]
                        need(own,'Expanded body TOC heading is missing from source')
                        title=''.join(policy['display_units'][u['line_id']] for u in own)
                    out.append({**h,'title':title,'id':'body-toc-'+h['id'],'parent':row['id'],'generated':True})
    need(set(policy['expansion_parents'])<=set(paragraphs), 'Missing body TOC expansion parent')
    return out

def render(body, rows, make):
    if rows is None:return
    original={p.get('id'):p for p in body if p.get('data-paragraph')}
    root=make('ol',body,**{'class':'book-toc','id':'book-toc'});children={None:root}
    for row in rows:
        parent=row['parent'];li=make('li',children[parent],**{'data-toc-id':row['id'],'data-toc-depth':row['depth']})
        if row['generated']:
            t=row['target'];fragment=t.get('paragraph_id') or t['section_id']+'-notes'
            make('a',li,row['title'],href=t['section_id']+'.xhtml#'+fragment,**{'data-generated':'body-toc-entry'})
        else:
            p=original[row['id']];body.remove(p);li.append(p)
        if any(r['parent']==row['id'] for r in rows):children[row['id']]=make('ol',li)

def validate(doc,rows):
    if rows is None:return
    roots=doc.findall('.//'+X+'ol[@id="book-toc"]');need(len(roots)==1, 'Book TOC list missing/duplicated')
    actual=[]
    def walk(ol,parent=None,depth=1):
        for li in ol.findall(X+'li'):
            ident=li.get('data-toc-id');need(li.get('data-toc-depth')==str(depth),'Incorrect body TOC depth')
            p=li.find(X+'p');a=li.find(X+'a');generated=a is not None
            actual.append((ident,parent,depth,generated))
            row=next((r for r in rows if r['id']==ident),None);need(row is not None,'Unexpected body TOC entry')
            if generated:
                t=row['target'];href=t['section_id']+'.xhtml#'+(t.get('paragraph_id') or t['section_id']+'-notes')
                need(''.join(a.itertext())==row['title'] and a.get('href')==href and a.get('data-generated')=='body-toc-entry','Book TOC section label/target differs from source heading policy')
            else:need(p is not None and p.get('data-paragraph')==ident,'Printed TOC entry moved to wrong parent')
            nested=li.find(X+'ol')
            if nested is not None:walk(nested,ident,depth+1)
    walk(roots[0]);need(actual==[(r['id'],r['parent'],r['depth'],r['generated']) for r in rows],'Body TOC coverage/parents/siblings differ')
