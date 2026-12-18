"""Reject the actual sidebar failure classes; synthetic content, no reader PASS."""
import copy, unittest
from navigation_policy import expected_outline, check_outline


class SidebarTests(unittest.TestCase):
    def setUp(self):
        hs=[]
        for identity, parent, section in [('part',None,'part'),('a','part','a'),('a1','a','a'),
                ('fine','a1','a'),('a2','a','a'),('b','part','b'),('b1','b','b')]:
            hs.append(dict(id=identity,parent=parent,title=identity,section_id=section))
        self.policy=dict(max_depth=3,excluded_frontmatter_ids=[],note_parent_ids={'a':'a','b':'b'},notes_heading='本章註釋')
        self.expected=expected_outline({'headings':hs},self.policy,{'a','b'})
        self.nodes={};self.tree=[]
        for row in self.expected:
            n=dict(title=row['title'],target=row['target']);self.nodes[row['id']]=n
            (self.tree if row['parent'] is None else self.nodes[row['parent']].setdefault('children',[])).append(n)

    def test_three_level_subset_keeps_later_sibling_and_second_chapter(self):
        self.assertEqual(check_outline(self.tree,self.expected,3)['max_depth'],3)
        self.assertNotIn('fine',self.nodes)
        self.assertEqual(next(x for x in self.expected if x['id']=='a2')['parent'],'a')
        self.assertEqual(next(x for x in self.expected if x['id']=='b')['parent'],'part')

    def test_fourth_level_is_rejected(self):
        self.nodes['a1']['children']=[dict(title='fine',target=dict(section_id='a',paragraph_id='fine'))]
        with self.assertRaises(ValueError):check_outline(self.tree,self.expected,3)

    def test_later_section_promoted_to_root_is_rejected(self):
        self.nodes['a']['children'].remove(self.nodes['a2']);self.tree.append(self.nodes['a2'])
        with self.assertRaises(ValueError):check_outline(self.tree,self.expected,3)

    def test_second_chapter_reparented_is_rejected(self):
        self.nodes['part']['children'].remove(self.nodes['b']);self.nodes['a']['children'].append(self.nodes['b'])
        with self.assertRaises(ValueError):check_outline(self.tree,self.expected,3)

    def test_duplicate_book_roots_are_rejected(self):
        self.tree.insert(0,copy.deepcopy(self.nodes['part']))
        with self.assertRaises(ValueError):check_outline(self.tree,self.expected,3)

    def test_second_notes_missing_is_rejected(self):
        self.nodes['b']['children'].remove(self.nodes['b-notes'])
        with self.assertRaises(ValueError):check_outline(self.tree,self.expected,3)


if __name__=='__main__':unittest.main(verbosity=2)
