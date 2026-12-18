"""Synthetic navigation only; no source or Apple Books quality claim."""
import unittest
from lxml import etree as E
from navigation_ncx import create, validate, N


class NcxTests(unittest.TestCase):
    def setUp(self):
        self.rows=[('Part','text/part.xhtml#p',[
            ('A','text/a.xhtml#a',[('A1','text/a.xhtml#a1',[])]),
            ('B','text/b.xhtml#b',[('B1','text/b.xhtml#b1',[]),('Notes','text/b.xhtml#notes',[])])])]
        self.root=E.fromstring(create(self.rows,'urn:uuid:synthetic','Test'))

    def test_identical_three_level_branches(self):
        self.assertEqual(validate(self.root,self.rows,'urn:uuid:synthetic'),dict(entries=6,max_depth=3,result='PASS'))

    def test_second_article_promoted_rejected(self):
        nav=self.root.find(N+'navMap');part=nav.find(N+'navPoint');second=part.findall(N+'navPoint')[1]
        part.remove(second);nav.append(second)
        with self.assertRaises(ValueError):validate(self.root,self.rows,'urn:uuid:synthetic')

    def test_missing_second_notes_rejected(self):
        part=self.root.find(N+'navMap/'+N+'navPoint');second=part.findall(N+'navPoint')[1]
        second.remove(second.findall(N+'navPoint')[1])
        with self.assertRaises(ValueError):validate(self.root,self.rows,'urn:uuid:synthetic')

    def test_target_changed_rejected(self):
        self.root.find('.//'+N+'content').set('src','text/a.xhtml#a')
        with self.assertRaises(ValueError):validate(self.root,self.rows,'urn:uuid:synthetic')

    def test_order_changed_rejected(self):
        self.root.find('.//'+N+'navPoint').set('playOrder','2')
        with self.assertRaises(ValueError):validate(self.root,self.rows,'urn:uuid:synthetic')


if __name__=='__main__':unittest.main(verbosity=2)
