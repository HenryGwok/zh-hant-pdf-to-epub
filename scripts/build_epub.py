"""Configuration-driven EPUB3 assembly. The public build always requires source gates."""
from pathlib import Path
from collections import defaultdict
from xml.sax.saxutils import escape
import datetime,json,re,shutil,uuid,zipfile
from lxml import etree as E
from project_config import ROOT,need,read,save,sha,local,require_book_config
from presentation import derive,load_pages

X='http://www.w3.org/1999/xhtml';O='http://www.idpf.org/2007/opf';N='http://www.daisy.org/z3986/2005/ncx/';EP='http://www.idpf.org/2007/ops';DC='http://purl.org/dc/elements/1.1/'
CSS='''html{writing-mode:horizontal-tb}body{margin:4%;line-height:1.7}p{margin:0 0 .7em;text-indent:2em}h1{font-size:2em}h2{font-size:1.6em}h3{font-size:1.25em}h4{font-size:1.1em}h5,h6{font-size:1em}h1,h2,h3,h4,h5,h6{break-after:avoid}blockquote{margin:1.3em 1.5em;font-size:.92em;line-height:1.8}blockquote p.verse{text-indent:0;margin-block:0}.subtitle,.caption{text-indent:0}a,a:visited{color:#0000EE}.noteref{vertical-align:super;font-size:.75em;line-height:1}.notes{border-top:1px solid currentColor;margin-top:1.5em;padding-top:.5em}.notes h2{font-size:1.15em}.notes p{text-indent:0;font-size:.9em}.notes h2{break-after:avoid}.asset{break-inside:avoid}img{max-width:100%;height:auto}.extra-backlink{margin-left:.5em}.toc p{text-indent:0}.titlepage,.part{text-align:center}.titlepage p,.part p,.copyright p{text-indent:0}.copyright{font-size:.85em}.cover figure{margin:0}.cover img{display:block;margin:auto}h1,h2,h3,h4,h5,h6{line-height:1.4}@media(prefers-color-scheme:dark){a,a:visited{color:#66B3FF}}'''
CSS+='''.book-toc,.book-toc ol{list-style:none;padding:0;margin:0}.book-toc ol{margin-inline-start:1.25em}.book-toc li{margin:.6em 0}.book-toc p{margin:0;text-indent:0}.book-toc>li{margin:1.4em 0}.book-toc>li>p{font-weight:bold;font-size:1.1em}.book-toc li[data-toc-depth="3"]{font-size:.92em;line-height:1.6}.book-toc a{text-decoration:none}.toc>h1{font-size:1.55em;margin:1.4em 0 1.3em}.copyright{margin:0;padding:0}.copyright .source-image-page{display:block;max-width:100%;width:auto;height:auto;max-height:94vh;object-fit:contain;margin:auto}'''
CSS+='blockquote p{margin:0;text-indent:0;line-height:inherit}'
CSS+='blockquote p.verse.stanza-start{margin-top:.8em}'
CSS+='p.quote-attribution{text-align:end;text-indent:0}'
CSS+='.part h1{text-align:center;margin:3em 0 2em;break-inside:avoid;page-break-inside:avoid}.part-number,.part-title{display:block;text-align:center;text-indent:0}.part-number{font-size:.8em}.part-title{margin-top:1em}'
def elem(tag,parent=None,text=None,**attrs):
    e=E.Element('{'+X+'}'+tag) if parent is None else E.SubElement(parent,'{'+X+'}'+tag)
    for k,v in attrs.items():e.set(k,str(v))
    if text is not None:e.text=text
    return e
def append_text(e,text):
    if len(e):e[-1].tail=(e[-1].tail or '')+text
    else:e.text=(e.text or '')+text
def serialize(tree):return E.tostring(tree,encoding='utf-8',xml_declaration=True,doctype='<!DOCTYPE html>')
def assemble(c,pages,plan,root=ROOT,diagnostic=False):
    """Shared assembler; isolated synthetic tests call this without claiming source PASS."""
    need(c.get('preferred_format','EPUB3')=='EPUB3','This builder targets EPUB3; EPUB2 requires the separate specification-N decision')
    files={'mimetype':b'application/epub+zip','META-INF/container.xml':b'<?xml version="1.0"?><container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0"><rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>','EPUB/style.css':CSS.encode()};docs={};units={u['line_id']:u for p in pages for u in p['units']};paras={};headings={};assets={};doc_sections={};figure_seen=set()
    def document(title):
        doc=E.Element('{'+X+'}html',nsmap={None:X,'epub':EP},attrib={'lang':'zh-Hant','{http://www.w3.org/XML/1998/namespace}lang':'zh-Hant','dir':'ltr'});h=elem('head',doc);elem('title',h,title);elem('link',h,rel='stylesheet',type='text/css',href='../style.css');return doc,elem('body',doc)
    def target_file(stem):need(stem in {s['id'] for s in c['sections']},'Unknown target section');return stem+'.xhtml'
    def target_href(target):
        stem=target['section_id'];href=target_file(stem)
        if target.get('kind')=='notes':return href+'#'+stem+'-notes'
        if target.get('paragraph_id'):return href+'#'+target['paragraph_id']
        return href
    def inline(parent,u):
        append_text(parent,u['join_before']);cursor=0
        for edit in sorted([x for x in plan['edits'] if x['line_id']==u['line_id']],key=lambda x:x['start']):
            append_text(parent,u['text'][cursor:edit['start']]);reason=edit['reason'];a=None
            if reason=='note_reference':
                r=plan['references'][edit['reference_id']];a=elem('a',parent,edit['after'],id=r['reference_id'],href=r['target_section']+'.xhtml#'+r['target_id'],**{'class':'noteref','{'+EP+'}type':'noteref'})
            elif reason=='note_label':
                q=plan['notes'][edit['target_id']];rid=q['reference_ids'][0];r=plan['references'][rid];a=elem('a',parent,edit['after'],href=r['section_id']+'.xhtml#'+rid,**{'class':'backlink'})
            elif reason=='internal_note_link':
                q=plan['notes'][edit['target_id']];a=elem('a',parent,edit['after'],href=q['section_id']+'.xhtml#'+edit['target_id'])
            else:append_text(parent,edit['after'])
            cursor=edit['end']
        append_text(parent,u['text'][cursor:])
    for sec in c['sections']:
        if sec['id'] in plan.get('omitted_sections',[]):continue
        stem=sec['id'];doc,body=document(sec['title']);doc_sections[stem]=sec;docs[stem]=doc;body.set('class',sec.get('role','body'));subset=[p for p in pages if sec['pdf_start']<=p['pdf_page']<=sec['pdf_end']]
        if diagnostic:elem('p',body,'UNVERIFIED · 內部診斷／合成樣例',**{'data-generated':'diagnostic'})
        groups=[];seen=set()
        for p in subset:
            # Source-page markers stay inside the active paragraph whenever a source paragraph continues.
            for u in p['units']:
                role=u['semantic_role'];pid=u.get('paragraph_id')
                if role in {'footnote','running_header','page_number','excluded'} or u['line_id'] in plan.get('image_unit_ids',[])+plan.get('omitted_unit_ids',[]):continue
                if role=='asset_text':
                    a=next((a for pg in pages for a in pg['assets'] if a['id']==u['asset_id']),None);need(a,'Asset text has no owning image')
                    if a['id'] not in figure_seen:groups.append({'asset':a});figure_seen.add(a['id'])
                    continue
                need(role in {'body','blockquote','subtitle','caption'} or re.fullmatch('heading[1-6]',role),'Unknown source role')
                if groups and 'pid' in groups[-1] and groups[-1]['pid']==pid:
                    g=groups[-1];need(g['role']==role,'Source paragraph changes role')
                else:
                    need(pid not in seen,'Source paragraph is split or repeated in a section');seen.add(pid);g={'pid':pid,'role':role,'units':[],'pages':[]};groups.append(g)
                g['units'].append(u);g['pages'].append(p)
        quote_parent=None;quote_id=None;seen_quotes=set()
        for g in groups:
            if 'asset' in g:
                a=g['asset'];data=local(root,a['path']).read_bytes();need(sha(local(root,a['path']))==a['sha256'],'Asset content changed');name=a['id']+Path(a['path']).suffix.lower();assets[name]=(data,a.get('media_type','image/png'),a.get('cover',False));fig=elem('figure',body,id=a['id']);elem('img',fig,src='../images/'+name,alt=a.get('alt','原書圖像'));quote_parent=None;quote_id=None;continue
            role=g['role'];first=g['units'][0];parent=body
            if role=='blockquote':
                qid=first.get('quote_id') or g['pid']
                if qid!=quote_id:
                    need(qid not in seen_quotes,'Quote resumes after interruption');seen_quotes.add(qid);quote_parent=elem('blockquote',body,**{'data-quote':qid});quote_id=qid
                parent=quote_parent
            else:quote_parent=None;quote_id=None
            tag='h'+role[-1] if role.startswith('heading') else 'p';p=elem(tag,parent,id=g['pid'],**{'data-paragraph':g['pid']})
            if role in {'subtitle','caption'}:p.set('class',role)
            if first.get('source_role_subtype')=='verse':p.set('class','verse');p.set('style',f'margin-inline-start:{first.get("verse_indent",0)}em')
            if first.get('stanza_start') is True:p.set('class','verse stanza-start')
            if first.get('source_role_subtype')=='attribution':p.set('class','quote-attribution')
            seen_pages=set()
            for u,page in zip(g['units'],g['pages']):
                if page['pdf_page'] not in seen_pages:
                    seen_pages.add(page['pdf_page']);elem('span',p,id=f'page-{page["pdf_page"]}-{u["line_id"]}',title=str(page.get('printed_page') or page['pdf_page']))
                span=elem('span',p,**{'data-unit':u['line_id']});link=plan['toc_links'].get(g['pid'])
                layout=plan.get('part_title_layouts',{}).get(stem)
                if layout and g['pid']==layout['paragraph_id']:
                    span.set('class','part-number' if u['line_id'] in layout['number_unit_ids'] else 'part-title')
                inline(elem('a',span,href=target_href(link)) if link else span,u)
            paras[g['pid']]=(stem,tag,''.join(p.itertext()))
            if tag.startswith('h'):headings[g['pid']]=int(tag[1:])
        for image in sec.get('image_pages',[])+[i for i in plan.get('source_image_pages',[]) if i['section_id']==stem]:
            path=local(root,image['path']);need(sha(path)==image['sha256'],'Image-only page changed');name=stem+'-'+Path(image['path']).name;assets[name]=(path.read_bytes(),image['media_type'],image.get('cover',False));elem('img',body,src='../images/'+name,alt=image['alt'],**{'class':'source-image-page'})
        if stem==plan.get('body_toc_section'):
            from body_toc import render
            render(body,plan['body_toc'],elem)
        qs=[(qid,q) for qid,q in plan['notes'].items() if q['section_id']==stem]
        if qs:
            notes_el=elem('section',body,id=stem+'-notes',**{'class':'notes','{'+EP+'}type':'endnotes'});elem('h2',notes_el,plan['notes_heading'],**{'data-generated':'notes-heading'})
            for qid,q in qs:
                note=elem('div',notes_el,id=qid,**{'{'+EP+'}type':'endnote'});pid=None;para=None
                for lid in q['unit_ids']:
                    u=units[lid]
                    if u['paragraph_id']!=pid:para=elem('p',note,**{'data-note-paragraph':u['paragraph_id']});pid=u['paragraph_id']
                    inline(elem('span',para,**{'data-unit':lid}),u)
                for i,rid in enumerate(q['reference_ids'][1:],2):
                    ref=plan['references'][rid];elem('a',note,'↩'+str(i),href=ref['section_id']+'.xhtml#'+rid,**{'class':'extra-backlink','data-generated':'shared-note-return'})
    nav=c.get('navigation');need(isinstance(nav,list) and nav,'Source-reviewed navigation tree is required, not inferred from OCR ranks')
    from navigation_policy import validate as validate_sidebar
    sidebar=validate_sidebar(c,pages,plan['notes'],root,required=not diagnostic)
    sidebar_labels={r['id']:r['title'] for r in sidebar['expected_outline']} if sidebar else {}
    nav_doc,nav_body=document('目錄');nav_doc.find('{'+X+'}head/{'+X+'}link').set('href','style.css');toc=elem('nav',nav_body,id='toc',**{'{'+EP+'}type':'toc'});elem('h1',toc,'目錄');actual_nav=[]
    def nav_nodes(nodes,parent,parent_level=0,parent_section=None):
        ol=elem('ol',parent)
        for n in nodes:
            target=n['target'];href=target_href(target);pid=target.get('paragraph_id')
            if target.get('kind')=='notes':need(parent_section==target['section_id'] and n['title']==plan['notes_heading'],'Chapter notes navigation must be a child of its source-owned chapter')
            if pid:
                need(pid in paras and paras[pid][0]==target['section_id'],'Navigation target is not in its source section')
                need(pid in headings and n['title']==sidebar_labels.get(pid,paras[pid][2]),'Navigation label/role differs from the reviewed source/presentation heading')
                level=headings[pid];need(level>parent_level,'Navigation parent/child heading levels are inverted')
            else:level=parent_level
            li=elem('li',ol);elem('a',li,n['title'],href='text/'+href);actual_nav.append((n['title'],href))
            if n.get('children'):nav_nodes(n['children'],li,level,target['section_id'])
    nav_nodes(nav,toc)
    configured_required=c.get('navigation_required_paragraph_ids');required=set(headings if configured_required is None else configured_required);need(required<=set(headings),'Configured required heading does not exist')
    omitted=set(headings)-required
    for pid in omitted:need(c.get('navigation_omissions',{}).get(pid,{}).get('reason') and c['navigation_omissions'][pid].get('source_evidence'),'Navigation omissions require an approved depth/coverage decision')
    need(required<={n['target'].get('paragraph_id') for n in flatten(nav)},'Required source heading omitted from navigation')
    note_sections={q['section_id'] for q in plan['notes'].values()};note_nav=[n['target']['section_id'] for n in flatten(nav) if n['target'].get('kind')=='notes']
    body_notes={r['target']['section_id'] for r in plan.get('body_toc') or [] if r.get('generated') and r['target'].get('kind')=='notes'}
    need(len(note_nav)==len(set(note_nav)) and set(note_nav)|body_notes==note_sections,'Every source-owned chapter notes section needs an accessible navigation entry')
    uid='urn:uuid:'+str(uuid.uuid5(uuid.NAMESPACE_URL,c['source_sha256']+sha(root/'config/presentation.json')+json.dumps(c,sort_keys=True)+('-diagnostic' if diagnostic else '')))
    pkg=E.Element('{'+O+'}package',nsmap={None:O,'dc':DC},attrib={'version':'3.0','unique-identifier':'book-id'});meta=E.SubElement(pkg,'{'+O+'}metadata')
    for name,value in [('identifier',uid),('title',('UNVERIFIED · ' if diagnostic else '')+c['title']),('creator',c['author']),('language','zh-Hant')]:
        e=E.SubElement(meta,'{'+DC+'}'+name);e.text=value
        if name=='identifier':e.set('id','book-id')
    if c.get('publisher'):E.SubElement(meta,'{'+DC+'}publisher').text=c['publisher']
    modified=c['build_modified_utc'];need(re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z',modified),'Stable build modification time required');E.SubElement(meta,'{'+O+'}meta',property='dcterms:modified').text=modified
    manifest=E.SubElement(pkg,'{'+O+'}manifest');spine=E.SubElement(pkg,'{'+O+'}spine',attrib={'page-progression-direction':'ltr'})
    for stem,doc in docs.items():files['EPUB/text/'+stem+'.xhtml']=serialize(doc);E.SubElement(manifest,'{'+O+'}item',id=stem,href='text/'+stem+'.xhtml',attrib={'media-type':'application/xhtml+xml'});E.SubElement(spine,'{'+O+'}itemref',idref=stem)
    for i,(name,(data,mime,cover)) in enumerate(assets.items()):
        files['EPUB/images/'+name]=data;e=E.SubElement(manifest,'{'+O+'}item',id='image-'+str(i),href='images/'+name,attrib={'media-type':mime})
        if cover:e.set('properties','cover-image')
    files['EPUB/nav.xhtml']=serialize(nav_doc);E.SubElement(manifest,'{'+O+'}item',id='epub-nav',href='nav.xhtml',properties='nav',attrib={'media-type':'application/xhtml+xml'});E.SubElement(manifest,'{'+O+'}item',id='epub-style',href='style.css',attrib={'media-type':'text/css'})
    if c.get('navigation_compatibility_ncx') is True:
        from navigation_ncx import create
        def outline(ol):
            return [(''.join(li.find('{'+X+'}a').itertext()),li.find('{'+X+'}a').get('href'),
                     outline(li.find('{'+X+'}ol')) if li.find('{'+X+'}ol') is not None else [])
                    for li in ol.findall('{'+X+'}li')]
        files['EPUB/toc.ncx']=create(outline(toc.find('{'+X+'}ol')),uid,c['title'])
        E.SubElement(manifest,'{'+O+'}item',id='epub-ncx',href='toc.ncx',attrib={'media-type':'application/x-dtbncx+xml'})
        spine.set('toc','epub-ncx')
    files['EPUB/package.opf']=E.tostring(pkg,encoding='utf-8',xml_declaration=True)
    out=root/('work/diagnostic/UNVERIFIED.epub' if diagnostic else 'work/release/book.epub');out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,'w') as z:
        for name in ['mimetype']+sorted(x for x in files if x!='mimetype'):
            info=zipfile.ZipInfo(name,tuple(c['archive_timestamp']));info.create_system=3;info.external_attr=0o100644<<16;z.writestr(info,files[name],compress_type=0 if name=='mimetype' else zipfile.ZIP_DEFLATED)
    save(out.parent/'presentation.json',plan);return out
def flatten(nodes):
    return [item for n in nodes for item in [n]+flatten(n.get('children',[]))]
def build(root=ROOT,diagnostic=False):
    require_book_config(root)
    if not diagnostic:
        from source_audit import validate
        validate(root)
    c,pages=load_pages(root);plan=derive(pages,c,root);return assemble(c,pages,plan,root,diagnostic)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--diagnostic',action='store_true');a=p.parse_args();print(build(diagnostic=a.diagnostic))
