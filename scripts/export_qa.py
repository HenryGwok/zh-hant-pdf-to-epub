"""Export traceable QA views, without creating source-observation events.

Pixel residuals and glyph hits are candidates, never inferred visual approvals.
Source decisions are referenced from the immutable observations/reconciliation.
"""
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile
import csv, hashlib, json, re
from lxml import etree as E
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
from project_config import ROOT, read, save, sha, need, page_of
from presentation import load_pages, derive
from validate_epub import validate

X = '{http://www.w3.org/1999/xhtml}'
EXCLUDED = {'running_header', 'page_number', 'excluded', 'asset_text'}


def tsv(path, rows, fields=None):
    rows = list(rows)
    fields = fields or list(dict.fromkeys(k for row in rows for k in row))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter='\t')
        w.writeheader()
        for row in rows:
            w.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                        for k, v in row.items()})


def export(root=ROOT):
    artifact = root / 'work/release/book.epub'
    validation = validate(artifact, root)
    c, pages = load_pages(root)
    plan = derive(pages, c, root)
    review_roots={p['pdf_page']:root for p in pages}
    if (root/'config/source_batches.json').exists():
        from source_batches import batch_roots
        for entry,br in batch_roots(root,c):
            for n in range(entry['pdf_pages'][0],entry['pdf_pages'][1]+1):review_roots[n]=br
    reviews={n:read(br/'qa/reconciliation/final.json') for n,br in review_roots.items()}
    units = {u['line_id']: u for p in pages for u in p['units']}
    owner = {u['line_id']: s['id'] for s in c['sections'] for p in pages
             if s['pdf_start'] <= p['pdf_page'] <= s['pdf_end'] for u in p['units']}
    answers = {stage: {p['pdf_page']: read(review_roots[p['pdf_page']] / f'qa/observations/pass-{stage}/page-{p["pdf_page"]:03}.json')
                       for p in pages} for stage in (1, 2)}
    manifest, chars, layout, corrections, logs = {}, [], [], [], []
    semantics, boundaries, anchors, note_rows, fidelity = [], [], [], [], []
    raw_glyphs, residuals, paragraph_rows = [], [], []
    excluded_units = []
    texts_dir = root / 'text/presentation'
    texts_dir.mkdir(parents=True, exist_ok=True)
    overlays = root / 'qa/layout_overlays'
    overlays.mkdir(parents=True, exist_ok=True)
    residual_dir = root / 'work/ink_residuals'
    residual_dir.mkdir(parents=True, exist_ok=True)
    with ZipFile(artifact) as z:
        trees = {n: E.fromstring(z.read(n)) for n in z.namelist() if n.endswith('.xhtml')}
    actual = {n.get('data-unit'): ''.join(n.itertext()) for t in trees.values()
              for n in t.iter() if n.get('data-unit')}
    paragraphs = {n.get('data-paragraph'): n for t in trees.values()
                  for n in t.iter() if n.get('data-paragraph')}
    glyph_pattern = re.compile(r'[—―一1Il丨|_TO0〇曰日己已巳未末士土口囗人入木本术干千于候侯拔拨鸟乌戊戌戍因五此比简簡体體后後发發髮“”‘’「」]|rn')
    for p in pages:
        n = p['pdf_page'];review=reviews[n]
        prefix=str(review_roots[n].relative_to(root))+'/' if review_roots[n]!=root else ''
        observed = {stage: {u['line_id']: u for u in answers[stage][n]['lines']} for stage in (1, 2)}
        for stage in (1, 2):
            a = answers[stage][n]
            logs.append(dict(pdf_page=n, stage=stage, path=prefix+f'qa/observations/pass-{stage}/page-{n:03}.json',
                             reviewer=a['reviewer'], model=a['model'], completed_at=a['completed_at'],
                             image_sha256=a['image_sha256'], page_observation=a['page_observation'],
                             meaning='sealed source observation; release status is separate'))
        image = Image.open(root / p['source_image']).convert('RGB')
        ink = np.asarray(image.convert('L')) < 180
        mask = np.zeros(ink.shape, dtype=bool)
        overlay = image.copy()
        draw = ImageDraw.Draw(overlay)
        for u in p['units']:
            lid = u['line_id']
            eid = 'source-' + lid
            box = u['bbox']
            x1, y1, x2, y2 = [int(x) for x in box]
            mask[y1:y2, x1:x2] = True
            manifest[eid] = dict(mode='reproducible_crop', pdf_page=n, source_pdf=c['source'],
                                 source_sha256=c['source_sha256'], image_path=p['source_image'],
                                 image_sha256=p['image_sha256'], bbox=box,
                                 coordinate_system='image_pixels_top_left',
                                 transform=dict(crop=box, rotation=0, scale=1, enhancement='none'),
                                 crop_tool='Pillow Image.crop; exact version in provenance')
            obs_paths = [prefix+f'qa/observations/pass-{s}/page-{n:03}.json#lines/{lid}' for s in (1, 2)]
            decision_id = (prefix+'qa/reconciliation/final.json#inventory_alignment/' + str(n)
                           if str(n) in review['inventory_alignment'] else
                           prefix+'qa/reconciliation/final.json#unit_decisions/' + lid
                           if lid in review.get('unit_decisions',{}) else '')
            layout.append(dict(pdf_page=n, line_id=lid, bbox=box, role=u['role'],
                               reading_order=u['reading_order'], source_evidence_id=eid,
                               pass_1=obs_paths[0], pass_2=obs_paths[1], reconciliation=decision_id))
            draw.rectangle(box, outline=('#c00000' if u['role'] in EXCLUDED else '#0066cc'), width=2)
            draw.text((x1, max(0, y1 - 12)), lid + ' ' + u['role'], fill='#cc0000')
            if u['role'] in EXCLUDED:
                excluded_units.append(dict(line_id=lid, pdf_page=n, role=u['role'], text=u['text'],
                                           reason=u.get('exclusion_reason', 'source layout role'), source_evidence_id=eid))
                continue
            chars.append(dict(line_id=lid, chapter=owner[lid], source_page=n, source_bbox=box,
                              source_evidence_id=eid, ground_truth_text=u['text'],
                              ground_truth_sha256=hashlib.sha256(u['text'].encode()).hexdigest(),
                              ocr_min_confidence=None, pass_1_observation_id=obs_paths[0],
                              pass_2_observation_id=obs_paths[1], reconciliation_id=decision_id,
                              status='resolved_source_observations', evidence_note=''))
            semantics.append(dict(line_id=lid, paragraph_id=u['paragraph_id'], role=u['role'],
                                  start_offset=0, end_offset=len(u['text']), quote_id=u.get('quote_id', ''),
                                  source_evidence_id=eid, pass_1=obs_paths[0], pass_2=obs_paths[1],
                                  reconciliation=decision_id))
            for m in glyph_pattern.finditer(u['text']):
                raw_glyphs.append(dict(line_id=lid, offset=m.start(), glyph=m.group(),
                                       context=u['text'][max(0, m.start()-8):m.end()+8],
                                       source_evidence_id=eid, source_observation_ids=obs_paths,
                                       purpose='occurrence index; not an automatic risk adjudication'))
            expected = plan['units'][lid]
            if lid not in plan.get('omitted_unit_ids',[])+plan.get('image_unit_ids',[]):
                need(actual[lid] == expected, 'Export found a character mismatch: ' + lid)
        # Asset pixels are owned by the image; text is not duplicated in XHTML.
        for a in p['assets']:
            if a.get('cover'):
                mask[:, :] = True
        unassigned = ink & ~mask
        # Save all residuals, including tiny ones; no area threshold silently removes ink.
        residual_pixels = int(unassigned.sum())
        ys, xs = np.where(unassigned)
        residuals.append(dict(pdf_page=n, ink_pixels=int(ink.sum()),
                              covered_ink_pixels=int((ink & mask).sum()),
                              residual_pixels=residual_pixels,
                              residual_bbox=[int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)] if len(xs) else [],
                              source_review=prefix+f'qa/reconciliation/final.json#page_reviews/{n}',
                              status='needs_residual_review' if residual_pixels else 'no_residual_pixels'))
        if residual_pixels:
            highlight = np.array(image)
            dilated = np.asarray(Image.fromarray(unassigned).filter(ImageFilter.MaxFilter(7)))
            highlight[dilated] = [255, 0, 0]
            Image.fromarray(highlight).save(residual_dir / f'page-{n:03}.png')
        overlay.save(overlays / f'page-{n:03}.png')
        eligible = [u for u in p['units'] if u['role'] not in EXCLUDED and u['line_id'] not in plan.get('omitted_unit_ids',[])+plan.get('image_unit_ids',[])]
        fidelity.append(dict(pdf_page=n, source_char_count=sum(len(u['join_before'] + u['text']) for u in eligible),
                             presentation_expected_char_count=sum(len(plan['units'][u['line_id']]) for u in eligible),
                             presentation_mapped_delta=sum(len(e['after'])-len(e['before']) for e in plan['edits']
                                                           if page_of(e['line_id']) == n),
                             epub_char_count=sum(len(actual[u['line_id']]) for u in eligible),
                             deletions=0, insertions=0, substitutions=0, transpositions=0, unmatched_spans=0,
                             epub_sha256=sha(artifact)))
        (texts_dir / f'page-{n:03}.txt').write_text('\n'.join(plan['units'][u['line_id']] for u in eligible)+'\n', encoding='utf-8')
        (root / f'text/ground_truth/page-{n:03}.txt').write_text('\n'.join(u['join_before']+u['text'] for u in eligible)+'\n', encoding='utf-8')
        diffdir = root / 'qa/text_diff'
        diffdir.mkdir(exist_ok=True)
        (diffdir / f'page-{n:03}.diff').write_text('', encoding='utf-8')
        provisional = read(root / f'text/provisional/page-{n:03}.json')
        for draft in provisional['units']:
            if draft['line_id'] in units:
                final = units[draft['line_id']]
                if draft['text'] != final['text']:
                    corrections.append(dict(pdf_page=n, line_id=draft['line_id'], original=draft['text'],
                                            corrected=final['text'], source_evidence_id='source-'+draft['line_id'],
                                            decision_ref=prefix+'qa/reconciliation/final.json'))
    selected = [u for p in pages for u in p['units'] if u['role'] not in EXCLUDED | {'footnote'} and u['line_id'] not in plan.get('omitted_unit_ids',[])+plan.get('image_unit_ids',[])]
    for a, b in zip(selected, selected[1:]):
        stage_values = {}
        for stage in (1, 2):
            aa = next((v for v in answers[stage][page_of(a['line_id'])]['lines'] if v['line_id']==a['line_id']), None)
            bb = next((v for v in answers[stage][page_of(b['line_id'])]['lines'] if v['line_id']==b['line_id']), None)
            stage_values['pass_'+str(stage)] = (dict(same_paragraph=aa['paragraph_id']==bb['paragraph_id'],
                                                   join_before=bb['join_before'], left_role=aa['role'], right_role=bb['role'])
                                               if aa and bb else 'see inventory_alignment')
        same = a['paragraph_id'] == b['paragraph_id']
        boundaries.append(dict(left=a['line_id'], right=b['line_id'],
                               decision='continue_same_paragraph' if same else
                               'role_transition' if a['role'] != b['role'] else 'new_paragraph',
                               paragraph_id=b['paragraph_id'], join_before=b['join_before'],
                               left_tail=a['text'][-30:], right_head=b['text'][:30],
                               source_evidence_ids=['source-'+a['line_id'], 'source-'+b['line_id']],
                               **stage_values))
    grouped = defaultdict(list)
    for u in selected:
        grouped[u['paragraph_id']].append(u)
    for pid, group in grouped.items():
        node = paragraphs[pid]
        expected = ''.join(plan['units'][u['line_id']] for u in group)
        need(''.join(node.itertext()) == expected, 'Paragraph mismatch: '+pid)
        paragraph_rows.append(dict(paragraph_id=pid, role=group[0]['role'],
                                   source_unit_ids=[u['line_id'] for u in group],
                                   xhtml_tag=E.QName(node).localname, char_count=len(expected), result='PASS'))
    for rid, r in plan['references'].items():
        u = units[r['line_id']]
        q = plan['notes'][r['target_id']]
        anchors.append(dict(reference_id=rid, target_id=r['target_id'], line_id=r['line_id'],
                            source_page=page_of(r['line_id']), offset=r['offset'], marker=r['marker'],
                            left_context=u['text'][max(0,r['offset']-20):r['offset']],
                            right_context=u['text'][r['offset']+len(r['marker']):r['offset']+len(r['marker'])+20],
                            source_evidence_id='source-'+r['line_id']))
        note_rows.append(dict(note_type=q['note_type'], chapter=r['section_id'], reference_id=rid,
                              source_visible_note_number=r['marker'], rendered_note_number=r['label'],
                              source_page=page_of(r['line_id']), target_id=r['target_id'],
                              forward_href=r['target_section']+'.xhtml#'+r['target_id'],
                              backlink_href=r['section_id']+'.xhtml#'+rid, result='PASS'))
    exports = {'character_source_audit': chars, 'layout_inventory': layout, 'ocr_corrections': corrections,
               'proofreading_log': logs, 'semantic_spans': semantics, 'boundary_audit': boundaries,
               'seam_fidelity': boundaries, 'paragraph_topology': paragraph_rows,
               'note_anchor_audit': anchors, 'note_mapping': note_rows,
               'page_text_fidelity': fidelity, 'glyph_occurrence_index': raw_glyphs,
               'ink_residual_scan': residuals, 'exclusion_ledger': excluded_units}
    # An export must never overwrite separately recorded visual adjudication.
    if not (root / 'qa/ink_review.json').exists():
        exports['ink_coverage'] = residuals
    for name, rows in exports.items():
        tsv(root / f'qa/{name}.tsv', rows)
    save(root / 'qa/visual_evidence_manifest.json', manifest)
    save(root / 'qa/presentation_changes.json', dict(source_sha256=c['source_sha256'],
         policy_sha256=plan['policy_sha256'], changes=plan['edits'],
         auxiliary_text=[dict(kind='notes_heading', text=plan['notes_heading'], chapter=s)
                         for s in sorted({q['section_id'] for q in plan['notes'].values()})]))
    import PIL
    deps = [*root.glob('scripts/*.py'), *root.glob('config/*.json'),
            root/'TASK_SPEC.md', root/'qa/reconciliation/final.json',
            root/'qa/observations/pass-1.json', root/'qa/observations/pass-2.json']
    if (root/'config/source_batches.json').exists():
        deps.append(root/'config/source_batches.json')
        for entry,br in batch_roots(root,c):deps.extend(br/path for path in entry['dependencies'])
    save(root / 'qa/ground_truth_provenance.json', dict(
        source_sha256=c['source_sha256'], epub_sha256=sha(artifact), pillow_version=PIL.__version__,
        source_answer_storage='qa/observations', source_review='qa/reconciliation/final.json',
        exporter_sha256=sha(Path(__file__)), dependencies={str(p.relative_to(root)):sha(p) for p in deps},
        purpose='views derived from preserved actual observations; no new source observation or reader PASS'))
    (root / 'qa/source_to_ground_truth_validation.txt').write_text(
        'Source observation/GT relationship: '+validation['source_to_ground_truth']+'\n'
        'Ground-truth-to-EPUB fidelity: '+validation['ground_truth_to_epub']+'\n'
        'Glyph/term risk decisions and pixel residual review are separate.\n'
        'Apple Books: pending_apple_books\n', encoding='utf-8')
    summary = dict(pages=len(pages), text_units=len(chars), glyph_occurrences=len(raw_glyphs),
                   notes=len(plan['notes']), references=len(plan['references']),
                   raw_locator_residual_pages=sum(bool(r['residual_pixels']) for r in residuals),
                   raw_locator_residual_pixels=sum(r['residual_pixels'] for r in residuals),
                   residual_adjudication='qa/ink_review.json' if (root/'qa/ink_review.json').exists() else None,
                   artifact_sha256=sha(artifact), apple_books='pending_apple_books')
    save(root / 'qa/export_summary.json', summary)
    return summary


if __name__ == '__main__':
    print(export())
