import tempfile
import unittest
from datetime import date
from pathlib import Path

from literature_records import (Config, extract_reference_dois, format_short_record,
                         shorten_wos_records, write_shorts, write_wos, WosRecord)

def fixture():
    return WosRecord(("PT J","AU Wang, D","AF Wang, Ding","   Chen, John",
                      "TI Model Predictive Control With PPO","SO AUTOMATICA",
                      "PY 2023","TC 40","DI 10.1234/article",
                      "CR Author, 2022, DOI 10.1234/a",
                      "   Author, 2023, DOI 10.1016/S0005-1098(98)00178-2",
                      "   Author, 2024, no identifier","ER"))

def config():
    return Config({}, {g:() for g in "abc"}, {"automatica":(6.2,1)},
                  ("PPO",), ())

class ShortsTests(unittest.TestCase):
    def test_legacy_exact(self):
        expected = ("[x] Wang, Ding. Model predictive control with PPO. Automatica. "
                    "[2023 6.2 1 8.0]. doi 10.1234/article\r\n"
                    "10.1234/a; 10.1016/S0005-1098(98)00178-2\r\n\r\n\r\n")
        self.assertEqual(format_short_record(fixture(),config(),date(2026,12,9)),expected)
    def test_reference_doi(self):
        self.assertEqual(extract_reference_dois(fixture()),
                         ["10.1234/a","10.1016/S0005-1098(98)00178-2"])
    def test_missing_fields(self):
        r=WosRecord(("PT J","AU Wang, D","TI test","SO UNKNOWN","ER"))
        self.assertEqual(format_short_record(r,config()),"[x] Wang, D. Test. Unknown. [   ]. doi \r\n\r\n\r\n\r\n")
    def test_output_and_repeat(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"selected.txt"
            write_wos([fixture(),WosRecord(("PT J","TI Test","ER"))],p)
            original=p.read_bytes()
            r=shorten_wos_records(p,config=config(),reference_date=date(2026,12,9))
            self.assertTrue(r.path.samefile(p.with_name("selected-shorts.txt")))
            self.assertEqual((r.records,r.missing_cr,r.missing_jcr),(2,1,1))
            b=r.path.read_bytes()
            self.assertFalse(b.startswith(b"\xef\xbb\xbf"))
            self.assertEqual(len(b.splitlines()),8)
            shorten_wos_records(p,config=config(),reference_date=date(2026,12,9))
            self.assertEqual(r.path.read_bytes(),b)
            self.assertEqual(p.read_bytes(),original)
            with self.assertRaises(ValueError):
                shorten_wos_records(p,p,config())
    def test_empty(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"empty.txt"
            self.assertEqual(write_shorts([],p,config()).records,0)
            self.assertEqual(p.read_bytes(),b"")

    def test_journal_hyphen_case(self):
        from literature_records.shorts import journal_display
        self.assertEqual(journal_display("IEEE TRANSACTIONS ON SYSTEMS MAN CYBERNETICS-SYSTEMS"),
                         "IEEE Transactions on Systems Man Cybernetics-Systems")
        self.assertEqual(journal_display("IEEE-CAA JOURNAL OF AUTOMATICA SINICA"),
                         "IEEE-CAA Journal of Automatica Sinica")

    def test_reference_line_boundaries(self):
        r=WosRecord(("PT J","CR Author A, 2022, DOI",
                     "   10.1234/not-a-marked-doi, OTHER TEXT",
                     "   Author B, 2023, DOI: https://doi.org/10.1002/abc.123",
                     "   Author C, 2024, DOI 10.1016/S0005-1098(98)00178-2",
                     "   Author D, 2025, DOI 10.1002/abc.123",
                     "   Author E, 2026, V1, P2","ER"))
        self.assertEqual(extract_reference_dois(r),
            ["10.1002/abc.123","10.1016/S0005-1098(98)00178-2","10.1002/abc.123"])

    def test_loaded_config_protection(self):
        import shutil
        from literature_records import load_config
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            source=Path(__file__).resolve().parents[1]/"data"
            for name in ("group_refs.txt","properwords.txt"):
                shutil.copyfile(source/name,folder/name)
            jcr=folder/"JCRZKY.txt"
            jcr.write_text("AUTOMATICA\t6.2\t1\n",encoding="utf-8")
            original=jcr.read_bytes()
            loaded=load_config(folder)
            with self.assertRaises(ValueError):
                write_shorts([fixture()],jcr,loaded)
            self.assertEqual(jcr.read_bytes(),original)
