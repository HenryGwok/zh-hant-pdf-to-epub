"""Validate supplemental QA versions and actual ink masks; no visual approvals inferred."""
import csv
from pathlib import Path
from PIL import Image
import numpy as np
from project_config import ROOT, read, sha, need, local, spec_compatible
from presentation import load_pages


def ink_residual_count(image, regions, threshold=180):
    ink = np.asarray(image.convert('L')) < threshold
    covered = np.zeros(ink.shape, dtype=bool)
    for region in regions:
        box = region['bbox']
        need(len(box) == 4 and all(type(v) is int for v in box), 'Ink region must use integer image pixels')
        x1, y1, x2, y2 = box
        need(0 <= x1 < x2 <= image.width and 0 <= y1 < y2 <= image.height, 'Ink region out of bounds')
        covered[y1:y2, x1:x2] = True
    return int((ink & ~covered).sum())


def validate(root=ROOT):
    c, pages = load_pages(root)
    for name in ('ink_review', 'risk_review', 'term_review'):
        record = read(root / f'qa/{name}.json')
        need(record['source_sha256'] == c['source_sha256'] and
             spec_compatible(record['task_spec_sha256'], root), 'Supplemental review belongs to another source/spec')
        need(record.get('reviewer') and record.get('completed_at') and not record.get('unresolved'),
             'Supplemental visual review missing/unresolved')
        for path, h in record['dependencies'].items():
            need(sha(local(root, path)) == h, 'Supplemental source decision dependency changed: '+path)
        for path, h in record.get('evidence', record.get('actual_source_enlargements_viewed', {})).items():
            need(sha(local(root, path)) == h, 'Supplemental visual evidence changed: '+path)
        if name == 'ink_review':
            for p in pages:
                image = local(root, p['source_image'])
                need(sha(image) == p['image_sha256'], 'Ink source image changed')
                with Image.open(image) as im:
                    need(ink_residual_count(im, record['page_regions'][str(p['pdf_page'])]) == 0,
                         'Unassigned source ink: '+str(p['pdf_page']))
        else:
            for d in record['decisions']:
                need(d['status'] in {'verified-source', 'false-positive'} and d.get('reason') and
                     d.get('resolution_evidence_id'), 'Unresolved glyph/term risk')
    manifest = read(root/'qa/visual_evidence_manifest.json')
    for p in pages:
        for u in p['units']:
            m = manifest['source-'+u['line_id']]
            need(m['image_sha256'] == p['image_sha256'] and m['bbox'] == u['bbox'] and
                 m['source_sha256'] == c['source_sha256'], 'Source evidence manifest mismatch')
    risks = read(root/'qa/risk_review.json')['decisions']
    with (root/'qa/glyph_confusion_audit.tsv').open(encoding='utf-8') as f:
        rows = list(csv.DictReader(f, delimiter='\t'))
    need({r['candidate_id'] for r in rows} == {d['candidate_id'] for d in risks} and
         all(r['status'] in {'verified-source', 'false-positive'} for r in rows), 'Risk export incomplete')
    return dict(result='PASS', ink_pages=len(pages), unassigned_ink_pixels=0,
                glyph_candidates=len(risks), source_sha256=c['source_sha256'],
                reader_validation='pending_apple_books')


if __name__ == '__main__':
    from project_config import save
    result = validate()
    save(ROOT/'qa/supplemental_qa_validation.json', result)
    print(result)
