"""Independent complete artifact comparison to reviewed source/presentation data."""
from pathlib import Path
from collections import defaultdict
from zipfile import ZipFile
import posixpath,urllib.parse
from lxml import etree as E
from project_config import ROOT,read,need,sha,save,scope
from presentation import derive,load_pages
X='{http://www.w3.org/1999/xhtml}';O='{http://www.idpf.org/2007/opf}';EP='{http://www.idpf.org/2007/ops}';DC='{http://purl.org/dc/elements/1.1/}'
def text(e):return ''.join(e.itertext())
def validate(path,root=ROOT,source_gate=True):
    artifact=Path(path)
    if source_gate:
        from source_audit import validate as validate_source
        validate_source(root)
    c,pages=load_pages(root);plan=derive(pages,c,root)
    with ZipFile(path) as z:
        names=z.namelist();need(len(set(names))==len(names) and names[0]=='mimetype' and z.getinfo('mimetype').compress_type==0,'Invalid EPUB ZIP packaging');files={n:z.read(n) for n in names}
    need(files['mimetype']==b'application/epub+zip' and all(not n.startswith('/') and '..' not in Path(n).parts for n in names),'Invalid container path/mimetype')
    trees={n:E.fromstring(data) for n,data in files.items() if n.endswith(('.xml','.xhtml','.opf','.ncx'))};pkg=trees['EPUB/package.opf'];need(pkg.get('version')=='3.0','Preferred production format is EPUB3')
    need(pkg.find(O+'metadata/'+DC+'language').text=='zh-Hant' and pkg.find(O+'metadata/'+DC+'creator').text==c['author'],'Metadata differs from book config')
    manifest={x.get('id'):x for x in pkg.find(O+'manifest')};need(len(manifest)==len(pkg.find(O+'manifest')),'Duplicate manifest IDs')
    resources={'EPUB/'+x.get('href') for x in manifest.values()};need(resources==set(files)-{'mimetype','META-INF/container.xml','EPUB/package.opf'},'Resources absent from manifest or ZIP')
    spine=[x.get('idref') for x in pkg.find(O+'spine')];need(spine==[s['id'] for s in c['sections'] if s['id'] not in plan.get('omitted_sections',[])],'Spine differs from authorized source section order')
    for sid in plan.get('omitted_sections',[]):need('EPUB/text/'+sid+'.xhtml' not in files,'Omitted section still exists in EPUB')
    ids={n:{e.get('id'):e for e in t.iter() if e.get('id')} for n,t in trees.items()}
    for n,t in trees.items():
        need(len(ids[n])==sum(bool(x.get('id')) for x in t.iter()),'Duplicate fragment ID')
        if n.endswith('.xhtml'):need(t.get('lang')=='zh-Hant' and t.get('dir','ltr')=='ltr','Content language/direction mismatch')
        for e in t.iter():
            for attr in ['href','src']:
                h=e.get(attr)
                if not h:continue
                u=urllib.parse.urlsplit(h)
                if u.scheme:continue
                dest=posixpath.normpath(posixpath.join(posixpath.dirname(n),urllib.parse.unquote(u.path))) if u.path else n;need(dest in files,'Missing link resource: '+h)
                if u.fragment:need(urllib.parse.unquote(u.fragment) in ids.get(dest,{}),'Missing link fragment: '+h)
    expected={};expected_paras={};note_paras={};expected_order=[];expected_assets={}
    for p in pages:
        for a in p['assets']:
            if a['id'] in plan.get('omitted_asset_ids',[]):
                need('EPUB/images/'+a['id']+Path(a['path']).suffix.lower() not in files,'Omitted advertisement image still exists in EPUB')
            else:expected_assets[a['id']]=a
        for u in p['units']:
            role=u['semantic_role'];lid=u['line_id']
            if role in {'running_header','page_number','excluded','asset_text'} or lid in plan.get('image_unit_ids',[])+plan.get('omitted_unit_ids',[]):continue
            expected[lid]=plan['units'][lid];expected_order.append(lid)
            target=note_paras if role=='footnote' else expected_paras;target.setdefault(u['paragraph_id'],[]).append(lid)
    actual={};order=[];actual_paras={};actual_note_paras={}
    for stem in spine:
        doc=trees['EPUB/text/'+stem+'.xhtml']
        for e in doc.find(X+'body').iter():
            inside=lambda node:node is not None and (node.get('data-unit') or any(x.get('data-unit') for x in node.iterancestors()))
            if e.text and e.text.strip() and not inside(e):
                generated=e.get('data-generated')
                body_entry=(generated=='body-toc-entry' and e.tag==X+'a' and
                    any(a.get('id')=='book-toc' for a in e.iterancestors()) and
                    e.text in {r['title'] for r in plan.get('body_toc') or [] if r.get('generated')})
                need((generated=='notes-heading' and e.text==plan['notes_heading']) or (generated=='shared-note-return') or body_entry or (not source_gate and generated=='diagnostic' and e.text=='UNVERIFIED · 內部診斷／合成樣例'),'Unauthorized visible text outside source units')
            if e.tail and e.tail.strip():need(inside(e.getparent()),'Unauthorized text tail outside source units')
        body_units=[];note_units=[]
        for u in doc.iter():
            lid=u.get('data-unit')
            if lid:
                need(lid not in actual,'Source unit output more than once');actual[lid]=text(u)
                (note_units if any(x.get(EP+'type')=='endnotes' for x in u.iterancestors()) else body_units).append(lid)
            pid=u.get('data-paragraph')
            if pid:
                need(pid not in actual_paras,'Source paragraph output more than once');actual_paras[pid]=[x.get('data-unit') for x in u.iter() if x.get('data-unit')]
            pid=u.get('data-note-paragraph')
            if pid:actual_note_paras.setdefault(pid,[]).extend(x.get('data-unit') for x in u.iter() if x.get('data-unit'))
        order.extend(body_units+note_units)
    need(actual==expected,'Visible source-unit characters/whitespace differ from presentation GT')
    for sid,layout in plan.get('part_title_layouts',{}).items():
        doc=trees['EPUB/text/'+sid+'.xhtml'];heading=ids['EPUB/text/'+sid+'.xhtml'][layout['paragraph_id']]
        need(doc.find(X+'body').get('class')=='part','Part title page lost centered layout')
        for kind in ['number','title']:
            found=[e.get('data-unit') for e in heading.iter(X+'span') if e.get('class')=='part-'+kind]
            need(found==layout[kind+'_unit_ids'],'Part number/title line grouping changed')
        css=files['EPUB/style.css'].decode()
        need('.part-number,.part-title{display:block;text-align:center;text-indent:0}' in css and '.part h1{text-align:center;' in css,'Part title centering or line separation missing')
    need(actual_paras==expected_paras and actual_note_paras==note_paras,'Paragraph topology differs from source GT')
    # Output moves notes to their source-owned chapter end. Other source order must survive.
    wanted=[]
    for s in c['sections']:
        if s['id'] in plan.get('omitted_sections',[]):continue
        own=[u for p in pages if s['pdf_start']<=p['pdf_page']<=s['pdf_end'] for u in p['units']]
        wanted.extend(u['line_id'] for u in own if u['semantic_role'] not in {'running_header','page_number','excluded','asset_text','footnote'} and u['line_id'] not in plan.get('image_unit_ids',[])+plan.get('omitted_unit_ids',[]))
        wanted.extend(lid for q in plan['notes'].values() if q['section_id']==s['id'] for lid in q['unit_ids'])
    need(order==wanted,'Reading order or note placement changed')
    for p in pages:
        for u in p['units']:
            if u['line_id'] in plan.get('omitted_unit_ids',[]):continue
            if u['semantic_role'].startswith('heading'):
                nodes=[ids[n][u['paragraph_id']] for n in ids if n.endswith('.xhtml') and u['paragraph_id'] in ids[n]];need(len(nodes)==1 and nodes[0].tag==X+'h'+u['semantic_role'][-1],'Heading level changed')
            if u['semantic_role'] in {'blockquote','body'} and u['line_id'] not in plan.get('image_unit_ids',[]):
                paragraph=next(v[u['paragraph_id']] for n,v in ids.items() if n.endswith('.xhtml') and u['paragraph_id'] in v)
                quotes=[x for x in paragraph.iterancestors(X+'blockquote')]
                need((len(quotes)==1 and quotes[0].get('data-quote')==(u.get('quote_id') or u['paragraph_id'])) if u['semantic_role']=='blockquote' else not quotes,'Quotation/ordinary-body role changed')
                classes=set((paragraph.get('class') or '').split())
                if u.get('source_role_subtype')=='verse':
                    need('verse' in classes and paragraph.get('style')==f'margin-inline-start:{u.get("verse_indent",0)}em','Source verse lineation or indentation changed')
                    need(('stanza-start' in classes)==(u.get('stanza_start') is True),'Source stanza boundary changed')
                if u.get('source_role_subtype')=='attribution':need('quote-attribution' in classes,'Source attribution alignment marker missing')
    for rid,r in plan['references'].items():
        node=ids['EPUB/text/'+r['section_id']+'.xhtml'][rid];need(node.get('href')==r['target_section']+'.xhtml#'+r['target_id'] and node.get(EP+'type')=='noteref' and text(node)==r['label'],'Note reference differs from exact source mapping')
    for qid,q in plan['notes'].items():
        node=ids['EPUB/text/'+q['section_id']+'.xhtml'][qid];need(node.get(EP+'type')=='endnote' and [x.get('data-unit') for x in node.iter() if x.get('data-unit')]==q['unit_ids'],'Note text inventory changed')
        backlinks=[a.get('href') for a in node.iter(X+'a') if a.get('class') in {'backlink','extra-backlink'}];expected_back=[plan['references'][rid]['section_id']+'.xhtml#'+rid for rid in q['reference_ids']];need(backlinks==expected_back,'Note returns do not exactly match all source references')
        need([text(a) for a in node.iter(X+'a') if a.get('class')=='extra-backlink']==['↩'+str(i) for i in range(2,len(q['reference_ids'])+1)],'Shared-note return labels changed')
    for a in expected_assets.values():
        path='EPUB/images/'+a['id']+Path(a['path']).suffix.lower();need(files.get(path)==(root/a['path']).read_bytes(),'Source asset changed or omitted')
    for image in plan.get('source_image_pages',[]):
        name=image['section_id']+'-'+Path(image['path']).name
        need(files.get('EPUB/images/'+name)==(root/image['path']).read_bytes(),'Copyright source image changed/omitted')
        doc=trees['EPUB/text/'+image['section_id']+'.xhtml']
        imgs=doc.findall('.//'+X+'img');need(len(imgs)==1 and imgs[0].get('src')=='../images/'+name and imgs[0].get('alt')==image['alt'],'Copyright image displayed more than once or wrong image')
    if plan.get('body_toc'):
        from body_toc import validate as validate_body_toc
        validate_body_toc(trees['EPUB/text/'+plan['body_toc_section']+'.xhtml'],plan['body_toc'])
    def nav_expected(nodes):
        out=[]
        for n in nodes:
            t=n['target'];href='text/'+t['section_id']+'.xhtml'
            if t.get('kind')=='notes':href+='#'+t['section_id']+'-notes'
            elif t.get('paragraph_id'):href+='#'+t['paragraph_id']
            out.append((n['title'],href,nav_expected(n.get('children',[]))))
        return out
    def nav_actual(ol):return [(text(li.find(X+'a')),li.find(X+'a').get('href'),nav_actual(li.find(X+'ol')) if li.find(X+'ol') is not None else []) for li in ol.findall(X+'li')]
    nav=trees['EPUB/nav.xhtml'].find('.//'+X+'nav');need(nav_actual(nav.find(X+'ol'))==nav_expected(c['navigation']),'Navigation labels, parents, siblings or targets changed')
    from navigation_policy import validate as validate_sidebar
    sidebar=validate_sidebar(c,pages,plan['notes'],root,required=source_gate)
    if sidebar:
        def actual_nodes(ol):
            nodes=[]
            for li in ol.findall(X+'li'):
                a=li.find(X+'a');href=a.get('href');target=next((row['target'] for row in sidebar['expected_outline']
                    if href=='text/'+row['target']['section_id']+'.xhtml#'+
                    (row['target'].get('paragraph_id') or row['target']['section_id']+'-notes')),None)
                need(target is not None,'Unexpected native sidebar target')
                nodes.append({'title':text(a),'target':target,'children':actual_nodes(li.find(X+'ol')) if li.find(X+'ol') is not None else []})
            return nodes
        from navigation_policy import check_outline
        check_outline(actual_nodes(nav.find(X+'ol')),sidebar['expected_outline'],sidebar['max_depth'])
    ncx_items=[m for m in manifest.values() if m.get('media-type')=='application/x-dtbncx+xml']
    if c.get('navigation_compatibility_ncx') is True:need(len(ncx_items)==1,'Configured NCX compatibility resource missing')
    if ncx_items:
        need(len(ncx_items)==1 and pkg.find(O+'spine').get('toc')==ncx_items[0].get('id'),'NCX manifest/spine association changed')
        from navigation_ncx import validate as validate_ncx
        validate_ncx(trees['EPUB/'+ncx_items[0].get('href')],nav_actual(nav.find(X+'ol')),pkg.find(O+'metadata/'+DC+'identifier').text)
    for pid,t in plan['toc_links'].items():
        nodes=[v for name,n in ids.items() if name.endswith('.xhtml') for k,v in n.items() if k==pid];need(len(nodes)==1,'TOC paragraph target missing')
        target=''+t['section_id']+'.xhtml'+('#'+t['paragraph_id'] if t.get('paragraph_id') else '');need(all(a.get('href')==target for a in nodes[0].iter(X+'a')) and bool(list(nodes[0].iter(X+'a'))),'Printed TOC links changed')
    return {'result':'PASS','epub_sha256':sha(artifact),'source_to_ground_truth':'PASS' if source_gate else 'not_claimed_synthetic_artifact_test','ground_truth_to_epub':'PASS','notes':len(plan['notes']),'references':len(plan['references']),'navigation_roots':len(c['navigation']),'spine_documents':len(spine),'apple_books':'pending_actual_reader_checks'}
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('epub',nargs='?',type=Path,default=ROOT/'work/release/book.epub');r=validate(p.parse_args().epub);save(ROOT/'qa/artifact_validation.json',r);print(r)
