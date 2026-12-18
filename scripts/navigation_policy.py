"""Check sidebar depth/parents against the source heading inventory, not builder output."""
from project_config import ROOT, read, sha, need, local


def node_id(target):
    return target.get('paragraph_id') or target['section_id'] + '-notes'


def flatten(nodes, parent=None, depth=1):
    rows=[]
    for n in nodes:
        identity=node_id(n['target'])
        rows.append(dict(id=identity, parent=parent, depth=depth, title=n['title'], target=n['target']))
        rows.extend(flatten(n.get('children', []), identity, depth+1))
    return rows


def expected_outline(hierarchy, policy, note_sections):
    """Project an independently stored source hierarchy using the reviewed display policy."""
    cap=policy['max_depth'];need(type(cap) is int and 1<=cap<=6, 'Invalid sidebar maximum depth')
    excluded=set(policy['excluded_frontmatter_ids']);source=hierarchy['headings']
    ids=[h['id'] for h in source];need(len(ids)==len(set(ids)), 'Duplicate source heading ID')
    source_by={h['id']:h for h in source};depths={};selected=[]
    for h in source:
        parent=h['parent'];need(parent is None or parent in depths, 'Source parent is missing or out of order')
        depth=1 if parent is None else depths[parent]+1;depths[h['id']]=depth
        if h['id'] in excluded or depth>cap:continue
        need(parent is None or parent not in excluded, 'Do not promote children of an excluded heading')
        selected.append(dict(id=h['id'],parent=parent,depth=depth,title=h['title'],
                             target=dict(section_id=h['section_id'],paragraph_id=h['id'])))
    need(set(policy['note_parent_ids'])==set(note_sections), 'Source-owned chapter notes policy incomplete')
    # Notes follow their own chapter's selected headings, never the first chapter's nested list.
    for section, parent in policy['note_parent_ids'].items():
        need(parent in source_by and source_by[parent]['section_id']==section, 'Notes parent belongs to another chapter')
        if depths[parent]+1>cap:
            need(policy.get('notes_beyond_depth')=='retain_in_body_toc', 'Notes omitted by depth need an explicit body-TOC policy')
            continue
        need(any(h['id']==parent for h in selected), 'Notes need an explicit depth-compatible parent')
        positions=[i for i,h in enumerate(selected) if h['target']['section_id']==section]
        need(bool(positions), 'Notes chapter absent from sidebar')
        selected.insert(max(positions)+1,dict(id=section+'-notes',parent=parent,depth=depths[parent]+1,
                        title=policy['notes_heading'],target=dict(section_id=section,kind='notes')))
    return selected


def check_outline(nodes, expected, cap):
    rows=flatten(nodes)
    need(all(r['depth']<=cap for r in rows), 'Sidebar exceeds approved maximum depth')
    need(rows==expected, 'Sidebar coverage, parents, sibling order or labels differ from source/depth policy')
    return dict(max_depth=max((r['depth'] for r in rows),default=0),entries=len(rows))


def label_spacing(rows, policy):
    """Apply reviewed sidebar-only separator insertions without rewriting source titles."""
    result=[dict(row) for row in rows]
    by={row['id']:row for row in result}
    for identity, edit in policy.get('label_spacing',{}).items():
        need(identity in by and edit.get('review_status')=='reviewed' and edit.get('user_instruction'),
             'Sidebar spacing needs an existing heading and explicit review')
        row=by[identity];before=edit['before'];offset=edit['offset'];separator=edit['separator']
        need(row['title']==before and type(offset) is int and 0<offset<len(before) and
             separator in {' ', '\u3000'} and not before[offset-1].isspace() and not before[offset].isspace(),
             'Sidebar spacing must insert exactly one approved separator into the exact source label')
        row['title']=before[:offset]+separator+before[offset:]
    return result


def validate(c, pages, notes, root=ROOT, required=True):
    path=c.get('navigation_policy')
    if not path:
        need(not required, 'A reviewed sidebar depth policy is required before production build')
        return None
    policy=read(local(root,path))
    need(policy.get('review_status')=='reviewed' and policy.get('user_instruction') and
         policy['source_sha256']==c['source_sha256'] and
         policy['active_spec_sha256']==sha(root/'TASK_SPEC.md'), 'Sidebar policy is unreviewed or stale')
    source_path=local(root,policy['source_hierarchy']);need(sha(source_path)==policy['source_hierarchy_sha256'], 'Source heading hierarchy changed')
    hierarchy=read(source_path)
    need(hierarchy['source_sha256']==c['source_sha256'], 'Source heading hierarchy belongs to another book')
    need(set(hierarchy['ground_truth_hashes'])=={str(p['pdf_page']) for p in pages}, 'Source hierarchy scope differs')
    for p in pages:
        need(hierarchy['ground_truth_hashes'][str(p['pdf_page'])]==sha(root/f'text/ground_truth/page-{p["pdf_page"]:03}.json'), 'Source heading evidence changed')
    by={u['line_id']:u for p in pages for u in p['units']};actual_ids=set();source_stack=[]
    for h in hierarchy['headings']:
        us=[by[lid] for lid in h['unit_ids']]
        need(all(u['paragraph_id']==h['id'] and u['semantic_role']=='heading'+str(h['source_rank']) for u in us), 'Heading inventory role differs from source')
        need(''.join(u['join_before']+u['text'] for u in us)==h['title'], 'Heading inventory label differs from source')
        while source_stack and source_stack[-1]['source_rank']>=h['source_rank']:source_stack.pop()
        need(h['parent']==(source_stack[-1]['id'] if source_stack else None),'Source heading parent differs from reviewed source ranks/order')
        source_stack.append(h)
        actual_ids.add(h['id'])
    need(actual_ids=={u['paragraph_id'] for u in by.values() if u['semantic_role'].startswith('heading')}, 'Source heading inventory incomplete')
    expected=label_spacing(expected_outline(hierarchy,policy,{q['section_id'] for q in notes.values()}),policy)
    result=check_outline(c['navigation'],expected,policy['max_depth'])
    need(set(c['navigation_required_paragraph_ids'])=={r['id'] for r in expected if r['target'].get('paragraph_id')}, 'Required sidebar headings disagree with display depth')
    body_cap=policy.get('body_toc_max_depth')
    body_expected=expected_outline(hierarchy,{**policy,'max_depth':body_cap},
        {q['section_id'] for q in notes.values()}) if body_cap else None
    return {**result,'policy_sha256':sha(local(root,path)),'expected_outline':expected,'body_outline':body_expected}
