import tempfile
import unittest
from pathlib import Path
from literature_records import *

def rec(ut="WOS:1", doi="10.1234/a", title="Control of robots", extra=()):
    lines = ["PT J","TI "+title,"SO Example Journal","DT Article","PY 2023","TC 40"]
    if ut: lines.append("UT "+ut)
    if doi: lines.append("DI "+doi)
    return WosRecord(tuple(lines+list(extra)+["ER"]))

class WosTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"a.txt"
            r = rec(extra=("AB First line","   continuation","CR First DOI","   Second DOI","XX unknown"))
            write_wos([r],p)
            self.assertTrue(p.read_bytes().startswith(b"\xef\xbb\xbf"))
            self.assertIn(b"\r\n",p.read_bytes())
            result = read_wos(p)
            self.assertEqual(result[0].raw_lines,r.raw_lines)
            self.assertEqual(result[0].fields["CR"],["First DOI","Second DOI"])
            with self.assertRaises(ValueError): write_wos(result,p)
    def test_empty(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"a.txt"
            write_wos([],p)
            self.assertEqual(read_wos(p),[])
    def test_merge_and_malformed(self):
        with tempfile.TemporaryDirectory() as d:
            p,q = Path(d)/"a.txt",Path(d)/"b.txt"
            write_wos([rec()],p)
            write_wos([rec("WOS:2","10.1/b")],q)
            self.assertEqual(len(read_wos([p,q])),2)
            q.write_text("FN X\nVR 1.0\nPT J\nTI Missing ER\nEF\n")
            with self.assertRaises(ValueError): read_wos(q)
    def test_deduplicate(self):
        a,b = rec(),rec(doi="https://doi.org/10.1234/A",extra=("CR Reference","AB Abstract"))
        r=deduplicate([a,b])
        self.assertEqual(r.unique,[b])
        self.assertEqual(r.duplicates,[a])
    def test_different_ut_same_doi(self):
        a,b=rec(),rec("WOS:2")
        r=deduplicate([a,b])
        self.assertEqual(len(r.unique),1)
        self.assertEqual(len(r.notes),1)
    def test_conflicting_identity(self):
        a,b,c=rec(),rec("WOS:1","10.1234/b"),rec("WOS:2","10.1234/b")
        r=deduplicate([a,b,c])
        self.assertEqual(len(r.conflicts),3)
        self.assertEqual(len(r.unique),3)
    def test_different_titles_same_doi(self):
        r=deduplicate([rec(),rec("WOS:2",title="Different title")])
        self.assertEqual(len(r.conflicts),2)
    def test_missing_doi(self):
        self.assertEqual(len(deduplicate([rec(doi=""),rec()]).unique),1)
        self.assertEqual(len(deduplicate([rec("",""),rec("","")]).unique),2)
    def test_strip(self):
        r=rec(extra=("C1 Address","   continued","XX unknown"))
        s=remove_fields([r],["C1"])[0]
        self.assertNotIn("continued",s.raw_lines)
        self.assertNotIn("C1",s.fields)
        self.assertEqual(s.text("XX"),"unknown")
        with self.assertRaises(ValueError): remove_fields([r],["PT"])

    def test_same_ut_title_conflict(self):
        result = deduplicate([rec(),rec(title="Different title")])
        self.assertEqual(len(result.conflicts),2)
    def test_retracted_duplicate_retained(self):
        original=rec(extra=("CR reference",))
        newer=rec()
        newer=WosRecord(tuple("DT Article; Retracted Publication" if x.startswith("DT ") else x for x in newer.raw_lines))
        self.assertEqual(deduplicate([original,newer]).unique,[newer])

    def test_structural_continuation_and_embedded_line_break(self):
        for lines in (("PT J","   invalid","ER"),("PT J","TI line\nER","ER"),
                      ("PT J","TI nul\x00","ER")):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                WosRecord(lines)

    def test_strip_single_tag(self):
        r=rec(extra=("C1 Address","   continued"))
        self.assertNotIn("C1",remove_fields([r],"C1")[0].fields)

    def test_hardlink_protection(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            p,q=Path(d)/"input.txt",Path(d)/"alias.txt"
            write_wos([rec()],p)
            try:
                os.link(p,q)
            except OSError as e:
                self.skipTest(f"Hard links unavailable: {e}")
            with self.assertRaises(ValueError):
                write_wos(read_wos(p),q)
