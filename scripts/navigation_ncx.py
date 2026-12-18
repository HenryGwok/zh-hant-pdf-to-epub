"""Optional EPUB3 compatibility experiment; never evidence of native reader success."""
from lxml import etree as E
from project_config import need

N = '{http://www.daisy.org/z3986/2005/ncx/}'


def create(nodes, uid, title):
    """nodes is the already validated EPUB3 nav tree of (label, href, children)."""
    root = E.Element(N+'ncx', nsmap={None:N[1:-1]}, version='2005-1')
    head = E.SubElement(root, N+'head')
    def depth(items):
        return max((1+depth(children) for _, _, children in items), default=0)
    for name, value in [('dtb:uid', uid), ('dtb:depth', str(depth(nodes))),
                        ('dtb:totalPageCount', '0'), ('dtb:maxPageNumber', '0')]:
        E.SubElement(head, N+'meta', name=name, content=value)
    E.SubElement(E.SubElement(root, N+'docTitle'), N+'text').text = title
    counter = 0
    def walk(items, parent):
        nonlocal counter
        for label, href, children in items:
            counter += 1
            point = E.SubElement(parent, N+'navPoint', id='nav-'+str(counter), playOrder=str(counter))
            E.SubElement(E.SubElement(point, N+'navLabel'), N+'text').text = label
            E.SubElement(point, N+'content', src=href)
            walk(children, point)
    walk(nodes, E.SubElement(root, N+'navMap'))
    return E.tostring(root, encoding='utf-8', xml_declaration=True)


def validate(root, expected, uid):
    need(root.tag == N+'ncx' and root.get('version') == '2005-1', 'Invalid NCX root')
    orders = []
    def walk(parent):
        rows = []
        for point in parent.findall(N+'navPoint'):
            orders.append(point.get('playOrder'))
            label = point.find(N+'navLabel/'+N+'text')
            content = point.find(N+'content')
            need(label is not None and content is not None, 'Incomplete NCX entry')
            rows.append((''.join(label.itertext()), content.get('src'), walk(point)))
        return rows
    navmap = root.find(N+'navMap')
    need(navmap is not None and walk(navmap) == expected, 'NCX hierarchy/labels/targets differ from validated EPUB3 nav')
    need(orders == [str(i) for i in range(1, len(orders)+1)], 'NCX reading order changed')
    metadata = {e.get('name'):e.get('content') for e in root.findall(N+'head/'+N+'meta')}
    need(metadata.get('dtb:uid') == uid, 'NCX identifier differs from package')
    def depth(rows):
        return max((1+depth(children) for _, _, children in rows), default=0)
    need(metadata.get('dtb:depth') == str(depth(expected)), 'NCX declared depth differs from tree')
    return {'entries':len(orders), 'max_depth':depth(expected), 'result':'PASS'}
