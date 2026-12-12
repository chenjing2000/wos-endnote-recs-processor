import tempfile
import unittest
from datetime import date
from pathlib import Path
from literature_records import *
from test_wos import rec

def config():
    return Config({"example journal":"A"},{"a":("cancer diagnosis",),"b":("robot",),"c":("game",)},
                  {"example journal":(3.5,2)},(),("C1",))

class FilteringTests(unittest.TestCase):
    def test_actions(self):
        records=[rec(title="Cancer diagnosis"),rec(title="Robot control game"),rec(title="Aerodynamics")]
        r=filter_wos(records,FilterOptions(),config())
        self.assertEqual(r.review,[records[0]])
        self.assertEqual(r.selected,records[1:])
        self.assertIn("ignore.b: robot",r.decisions[1][2])
    def test_boundaries(self):
        records=[rec(title="Repair controller"),rec(title="Air-control")]
        r=filter_wos(records,FilterOptions(exclude_words=("air",)),config())
        self.assertEqual(r.selected,records[:1])
        self.assertEqual(r.excluded,records[1:])
    def test_prefix(self):
        r=filter_wos([rec(title="Diagnostics")],FilterOptions(exclude_words=("diagnos*",)),config())
        self.assertEqual(len(r.excluded),1)
    def test_missing_jcr(self):
        c=config()
        c.metrics.clear()
        r=filter_wos([rec()],FilterOptions(quartiles=(1,)),c)
        self.assertEqual(len(r.selected),1)
        self.assertIn("JCR journal missing",r.decisions[0][2])
        r=filter_wos([rec()],FilterOptions(quartiles=(1,),min_year=2024),c)
        self.assertEqual(len(r.excluded),1)
    def test_exclusion_wins(self):
        r=filter_wos([rec(title="Cancer diagnosis")],FilterOptions(quartiles=(1,)),config())
        self.assertEqual(len(r.excluded),1)
    def test_and_or(self):
        r=filter_wos([rec()],FilterOptions(journal_groups=("A","B"),quartiles=(1,2),
            include_words=("control","learning"),min_year=2020),config())
        self.assertEqual(len(r.selected),1)
    def test_legacy_score(self):
        self.assertEqual(legacy_citation_score(40,2023,date(2026,12,1)),8.0)
        self.assertEqual(legacy_citation_score(40,2025,date(2026,10,1)),40)
        self.assertEqual(legacy_citation_score(40,2025,date(2026,11,1)),13.3)
        self.assertIsNone(legacy_citation_score(None,2023))
    def test_retracted(self):
        r=rec()
        lines=tuple("DT Article; Retracted Publication" if x.startswith("DT ") else x for x in r.raw_lines)
        r=filter_wos([WosRecord(lines)],FilterOptions(),config())
        self.assertEqual(len(r.excluded),1)
    def test_config(self):
        c=load_config(Path(__file__).resolve().parents[1]/"data")
        self.assertEqual(len(c.journals),110)
        self.assertEqual(len(c.properwords),1780)
        self.assertEqual([len(c.words[g]) for g in "abc"],[31,70,53])
    def test_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.txt"
            r=filter_wos([rec()],FilterOptions(),config())
            write_report(r,p)
            self.assertIn("Selected: 1",p.read_text())

    def test_list_options(self):
        self.assertEqual(len(filter_wos([rec()],FilterOptions(journal_groups=["A"]),config()).selected),1)

    def test_jcr_report_includes_unflagged_records(self):
        from dataclasses import replace
        r=rec(title="Control",extra=("AB Abstract",))
        result=filter_wos([r],FilterOptions(),config())
        self.assertFalse(result.decisions[0][2])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.txt"
            write_report(result,p)
            report=p.read_text(encoding="utf-8")
            self.assertIn("JCR matched: 1",report)
            self.assertIn("JCR missing: 0",report)
            self.assertIn("SELECTED |",report)
            self.assertIn("JCR=(3.5, 2)",report)

    def test_invalid_jcr_and_config_report_protection(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            source=Path(__file__).resolve().parents[1]/"data"
            for name in ("group_refs.txt","properwords.txt"):
                shutil.copyfile(source/name,folder/name)
            p=folder/"JCRZKY.txt"
            for content in ("", "Example Journal\tNaN\t2\n",
                            "Example Journal\t3.5\t5\n",
                            "Example Journal\t3.5\t2\nEXAMPLE JOURNAL\t4.0\t2\n"):
                p.write_text(content,encoding="utf-8")
                with self.subTest(content=content), self.assertRaises(ValueError):
                    load_config(folder)
            p.write_text("Example Journal\t3.5\t2\n",encoding="utf-8")
            c=load_config(folder)
            r=filter_wos([rec()],FilterOptions(),c)
            before=p.read_bytes()
            with self.assertRaises(ValueError):
                write_report(r,p)
            self.assertEqual(p.read_bytes(),before)
