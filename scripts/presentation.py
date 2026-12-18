"""Explicit source-to-presentation mappings; no book names, pages or fixed counts."""
from collections import defaultdict
from project_config import ROOT,read,need,sha,scope

def section_omissions(policy,pages,c):
    omitted_units=set();omitted_sections=set();omitted_assets=set()
    for item in policy.get('omitted_sections',[]):
        need(item.get('review_status')=='reviewed' and item.get('user_instruction'), 'Section omission requires explicit user instruction')
        section=next(s for s in c['sections'] if s['id']==item['section_id'])
        own=[p for p in pages if section['pdf_start']<=p['pdf_page']<=section['pdf_end']]
        assets=[a for p in own for a in p['assets']]
        need(not any(p['notes'] for p in own), 'Omitted front/back matter cannot contain notes')
        if section.get('role')=='titlepage':
            need(not assets, 'Omitted title page cannot contain image assets')
        else:
            need(section.get('role')=='backmatter' and item.get('kind')=='publication_advertisement' and
                 all(u['semantic_role'] in {'caption','asset_text','running_header','page_number','excluded'} for p in own for u in p['units']),
                 'Only reviewed title pages or explicitly identified publication advertisements may be omitted')
            need(item.get('asset_ids')==[a['id'] for a in assets], 'Omitted advertisement asset inventory differs from source')
        lids=[u['line_id'] for p in own for u in p['units']]
        need(item['unit_ids']==lids and item['pdf_pages']==[p['pdf_page'] for p in own], 'Omitted section inventory differs from source')
        need(not omitted_units.intersection(lids) and section['id'] not in omitted_sections,'Duplicate section omission')
        omitted_units.update(lids);omitted_sections.add(section['id']);omitted_assets.update(a['id'] for a in assets)
    return omitted_units,omitted_sections,omitted_assets

def derive(pages,c,root=ROOT):
    policy=read(root/'config/presentation.json');need(policy['source_sha256']==c['source_sha256'],'Presentation policy belongs to a different source')
    units={u['line_id']:u for p in pages for u in p['units']};systems={s['id']:s for s in read(root/'config/note_systems.json')['systems']};notes={q['id']:q for p in pages for q in p['notes']}
    owner={u['line_id']:s['id'] for s in c['sections'] for p in pages if s['pdf_start']<=p['pdf_page']<=s['pdf_end'] for u in p['units']};edits=[];mapped={};refs={};order=defaultdict(list)
    for u in units.values():
        for r in u.get('note_references',[]):
            q=notes[r['target_id']];stem=owner[q['unit_ids'][0]];key=(stem,q['note_type'])
            need(r['marker'] in q.get('reference_markers',[q['source_markers']]),'Reference marker differs from source note markers')
            if q['id'] not in order[key]:order[key].append(q['id'])
    for key,ids in order.items():
        stem,typ=key;sys=systems[typ];numbering=sys['numbering'];need(numbering in {'preserve','chapter_continuous'},'Choose source-preserving or reviewed chapter numbering per note type')
        for i,qid in enumerate(ids,1):
            q=notes[qid];label=q['source_markers'] if numbering=='preserve' else str(i)
            template=sys.get('label_template','{n}');need(template in {'{n}','[{n}]'},'Unsupported label template; record an explicit reviewed extension')
            rendered=template.format(n=label)
            if policy.get('numeric_note_label_template')=='[{n}]' and label.isascii() and label.isdigit():
                need(rendered=='['+label+']','Numeric note labels must use the approved bracketed style')
            mapped[qid]={'section_id':stem,'note_type':typ,'label':rendered,'reference_ids':[],'unit_ids':q['unit_ids']}
            spot=q['label_range'];u=units[spot['line_id']];a,b=spot['start'],spot['end']
            need(spot['line_id'] in q['unit_ids'] and u['text'][a:b]==q['source_markers'],'Source note leading label range mismatch')
            edits.append({'line_id':spot['line_id'],'start':a,'end':b,'before':q['source_markers'],'after':rendered,'reason':'note_label','target_id':qid})
    need(set(mapped)==set(notes),'Orphan note is not presentable')
    for u in units.values():
        for r in u.get('note_references',[]):
            m=mapped[r['target_id']];m['reference_ids'].append(r['reference_id']);refs[r['reference_id']]={**r,'line_id':u['line_id'],'section_id':owner[u['line_id']],'target_section':m['section_id'],'label':m['label']}
            edits.append({'line_id':u['line_id'],'start':r['offset'],'end':r['offset']+len(r['marker']),'before':r['marker'],'after':m['label'],'reason':'note_reference','reference_id':r['reference_id']})
        for cross in u.get('internal_note_cross_references',[]):
            target=mapped[cross['target_id']];a=cross['offset'];before=cross['source_marker'];need(u['text'][a:a+len(before)]==before and cross.get('source_evidence'),'Unverified note-internal cross-reference')
            edits.append({'line_id':u['line_id'],'start':a,'end':a+len(before),'before':before,'after':target['label'],'reason':'internal_note_link','target_id':cross['target_id']})
    toc_units={u['line_id'] for s in c['sections'] if s.get('role')=='toc' for p in pages if s['pdf_start']<=p['pdf_page']<=s['pdf_end'] for u in p['units']}
    for lid,spot in policy.get('toc_page_suffixes',{}).items():
        need(lid in toc_units and spot.get('source_evidence'),'TOC page removal must be source-mapped to an actual TOC unit')
        edits.append({'line_id':lid,'start':spot['start'],'end':spot['end'],'before':spot['before'],'after':'','reason':'toc_page_suffix'})
    display={}
    for lid,u in units.items():
        out=[u['join_before']];cursor=0
        for e in sorted([x for x in edits if x['line_id']==lid],key=lambda x:x['start']):
            need(0<=cursor<=e['start']<e['end']<=len(u['text']) and u['text'][e['start']:e['end']]==e['before'],'Overlapping or inexact presentation edit')
            out.extend([u['text'][cursor:e['start']],e['after']]);cursor=e['end']
        display[lid]=''.join(out)+u['text'][cursor:]
    omitted_units,omitted_sections,omitted_assets=section_omissions(policy,pages,c)
    replacements=policy.get('source_image_pages',[]);image_units=set()
    for image in replacements:
        need(image.get('review_status')=='reviewed' and image.get('user_instruction'), 'Image-page replacement is unreviewed')
        page=next(p for p in pages if p['pdf_page']==image['pdf_page'])
        section=next(s for s in c['sections'] if s['id']==image['section_id'])
        need(section.get('role')=='copyright' and section['pdf_start']==section['pdf_end']==page['pdf_page'], 'Image-page presentation is restricted to the reviewed copyright section')
        need(image['unit_ids']==[u['line_id'] for u in page['units']] and not page['notes'] and not page['assets'], 'Image page must account for every source unit exactly once')
        need(sha(root/image['path'])==image['sha256']==page['image_sha256'] and (root/image['path']).read_bytes()==(root/page['source_image']).read_bytes(), 'Copyright image differs from reviewed source page')
        need(not image_units.intersection(image['unit_ids']), 'Image source units duplicated');image_units.update(image['unit_ids'])
    from navigation_policy import validate as validate_navigation
    sidebar=validate_navigation(c,pages,mapped,root,required=False)
    from body_toc import expected,omitted_units as omitted_toc_units
    toc_policy=policy.get('body_toc')
    body_rows=expected({**toc_policy,'source_links':policy.get('toc_links',{}),'display_units':display} if toc_policy else None,c,pages,sidebar)
    omitted_units.update(omitted_toc_units({**toc_policy,'source_links':policy.get('toc_links',{})} if toc_policy else None,c,pages))
    need(not image_units.intersection(omitted_units),'A source unit cannot be omitted and displayed as an image')
    part_layouts=policy.get('part_title_layouts',{})
    for sid,layout in part_layouts.items():
        section=next(s for s in c['sections'] if s['id']==sid)
        own=[u for p in pages if section['pdf_start']<=p['pdf_page']<=section['pdf_end'] for u in p['units'] if u['semantic_role'] not in {'running_header','page_number','excluded'}]
        need(section.get('role')=='part' and layout.get('review_status')=='reviewed' and layout.get('source_evidence'),'Part title layout lacks reviewed source evidence')
        need(layout['number_unit_ids'] and layout['title_unit_ids'] and layout['number_unit_ids']+layout['title_unit_ids']==[u['line_id'] for u in own],'Part title line groups differ from complete source inventory')
        need(all(u['semantic_role'].startswith('heading') and u['paragraph_id']==layout['paragraph_id'] for u in own),'Part title must remain one source heading')
    return {'source_sha256':c['source_sha256'],'policy_sha256':sha(root/'config/presentation.json'),'units':display,'edits':edits,'notes':mapped,'references':refs,'toc_links':policy.get('toc_links',{}),'notes_heading':policy.get('notes_heading','本章註釋'),'source_image_pages':replacements,'image_unit_ids':sorted(image_units),'omitted_sections':sorted(omitted_sections),'omitted_asset_ids':sorted(omitted_assets),'omitted_unit_ids':sorted(omitted_units),'body_toc':body_rows,'body_toc_section':toc_policy['section_id'] if toc_policy else None,'part_title_layouts':part_layouts}

def load_pages(root=ROOT):
    c=read(root/'config/book.json');return c,[read(root/f'text/ground_truth/page-{n:03}.json') for n in scope(c)]
