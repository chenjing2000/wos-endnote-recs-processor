"""E7 safety and ambiguity regressions."""
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import os
import subprocess
import tempfile
import unittest
from literature_records import (EndNoteRecord, WosRecord, write_records, write_wos,
    deduplicate, attach_records, format_records, Config, filter_records, FilterOptions)
from literature_records.cli import main
from literature_records.wos import atomic_text, check_outputs
from test_shared_records import enw, wos


class SafetyReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root/"input.txt"
        write_records([enw(extra=("%A Author", "%X Abstract"))],self.source)

    def fail_cli(self, *args):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit) as e:
                main(list(map(str,args)))
        self.assertEqual(e.exception.code,2)

    def test_protected_filenames_every_writer(self):
        for name in ("paper.PDF", "group_refs.txt", "properwords.txt",
                     "JCRZKY.txt", "JCRZKY.example.txt"):
            p = self.root/name
            p.write_bytes(b"untouched")
            with self.subTest(name=name):
                self.fail_cli("merge", self.source, "-o", p)
                with self.assertRaises(ValueError):
                    atomic_text(p,"replacement")
                self.assertEqual(p.read_bytes(),b"untouched")

    def test_renamed_pdf_signature(self):
        p = self.root/"not-a-pdf-name.txt"
        p.write_bytes(b"%PDF-1.7\noriginal")
        self.fail_cli("merge",self.source,"-o",p)
        self.assertEqual(p.read_bytes(),b"%PDF-1.7\noriginal")

    def test_native_writer_wrong_format_rejected(self):
        p = self.root/"result.txt"
        with self.assertRaises(ValueError):
            write_wos([enw()],p)
        self.assertFalse(p.exists())

    def test_symlink_destination_rejected(self):
        target = self.root/"target.txt"
        target.write_bytes(b"original")
        link = self.root/"alias.txt"
        try:
            link.symlink_to(target)
        except (OSError,NotImplementedError) as e:
            self.skipTest(str(e))
        self.fail_cli("merge",self.source,"-o",link)
        self.assertTrue(link.is_symlink())
        self.assertEqual(target.read_bytes(),b"original")

    def test_protected_report_preflight(self):
        out=self.root/"unique.txt"
        out.write_bytes(b"previous")
        report=self.root/"report.pdf"
        report.write_bytes(b"%PDF-1.7")
        self.fail_cli("deduplicate",self.source,"-o",out,"--report",report)
        self.assertEqual(out.read_bytes(),b"previous")
        self.assertEqual(report.read_bytes(),b"%PDF-1.7")

    def test_repeated_doi_links_entire_conflicting_group(self):
        for factory,tag in ((enw,"%R"),(wos,"DI")):
            a=factory("","10.1234/a",extra=(tag+" 10.1234/b",))
            b=factory("","10.1234/b")
            result=deduplicate([a,b])
            self.assertEqual(result.unique,[a,b])
            self.assertEqual(result.conflicts,[a,b])

    def test_repeated_ut_single_record_conflict(self):
        a=enw(extra=("%M WOS:2",))
        result=deduplicate([a])
        self.assertEqual(result.conflicts,[a])
        self.assertEqual(result.duplicates,[])

    def test_repeated_equivalent_identifier(self):
        a=enw(extra=("%R https://doi.org/10.1234/A",))
        b=enw()
        self.assertEqual(len(deduplicate([a,b]).duplicates),1)

    def test_placeholder_ids_not_identity(self):
        for factory in (enw,wos):
            a,b=factory("N/A","unknown"),factory("N/A","unknown")
            self.assertEqual(deduplicate([a,b]).unique,[a,b])
            a,b=factory("","not-a-doi"),factory("","not-a-doi")
            self.assertEqual(deduplicate([a,b]).unique,[a,b])

    def test_different_reference_types_protected(self):
        a=enw()
        b=EndNoteRecord(tuple("%0 Book" if x.startswith("%0 ") else x
                               for x in a.raw_lines))
        self.assertEqual(deduplicate([a,b]).conflicts,[a,b])

    def test_nonjournal_citations_not_inferred(self):
        r=EndNoteRecord(("%0 Book","%T Example","%= 60","%D 2020"))
        self.assertIsNone(r.citations)

    def test_repeated_wos_title_preserved(self):
        a=wos(title="ROBOT CONTROL",extra=("TI OTHER TITLE",))
        config=Config({}, {g:() for g in "abc"}, {}, (), ())
        self.assertEqual(format_records([a],config)[0].raw_lines,a.raw_lines)

    def test_attachment_conflicting_ids_and_title(self):
        (self.root/"Example.pdf").write_bytes(b"%PDF-1.7")
        a=enw(extra=("%R 10.1234/b",))
        result=attach_records([a],self.root)
        self.assertEqual(result.counts["conflict"],1)
        a=enw(extra=("%T Another",))
        b=enw()
        result=attach_records([a,b],self.root)
        self.assertEqual(result.counts["conflict"],2)

    @unittest.skipUnless(os.name=="nt","Windows junction test")
    def test_windows_junction_is_not_followed(self):
        real=self.root/"real"
        real.mkdir()
        (real/"Example.pdf").write_bytes(b"%PDF-1.7")
        scan=self.root/"scan"
        scan.mkdir()
        junction=scan/"junction"
        run=subprocess.run(["cmd.exe","/d","/c","mklink","/J",
                            str(junction),str(real)],capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr)
        try:
            result=attach_records([enw()],scan,recursive=True)
            self.assertEqual(result.counts["unmatched"],1)
            self.assertEqual(len(result.index.issues),1)
        finally:
            os.rmdir(junction)


class BoundaryReviewTests(unittest.TestCase):
    def test_mixed_case_term_in_uppercase_title(self):
        from literature_records import normalize_title
        config=Config({}, {g:() for g in "abc"}, {}, ("MPC",), ())
        title="ROBOT CONTROL USING dSPACE AND MPC"
        expected="Robot control using dSPACE and MPC"
        self.assertEqual(normalize_title(title,config),expected)
        self.assertEqual(normalize_title(expected,config),expected)

    def test_protected_compact_math_and_html(self):
        from literature_records import normalize_title
        config=Config({}, {g:() for g in "abc"}, {}, (), ())
        for title,expected in (
            ("x+y MODEL CONTROL","x+y model control"),
            ("h∞ CONTROL","h∞ control"),
            ("H<sub>2</sub> CONTROL","H<sub>2</sub> control"),
            ("x^2+y^2 MODEL CONTROL","x^2+y^2 model control"),
            ("MODEL-BASED CONTROL","Model-based control"),
        ):
            with self.subTest(title=title):
                self.assertEqual(normalize_title(title,config),expected)
                self.assertEqual(normalize_title(expected,config),expected)

    def test_known_journal_acronyms(self):
        from literature_records import journal_display
        self.assertEqual(journal_display("IFAC JOURNAL OF SYSTEMS AND CONTROL"),
                         "IFAC Journal of Systems and Control")
        self.assertEqual(journal_display("FRONTIERS IN ROBOTICS AND AI"),
                         "Frontiers in Robotics and AI")

    def test_truncated_wos_header_in_endnote_rejected(self):
        with self.assertRaises(ValueError):
            enw(extra=("%Z Notes","FN Clarivate Analytics Web of Science",
                       "VR 1.0","PT J","TI Incomplete"))

    def test_invalid_jcr_path_rejected(self):
        from literature_records import load_config
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"group_refs.txt").write_text(
                "journals.a|A\njournals.b|B\njournals.c|C\n"
                "words.ignore.a|a\nwords.ignore.b|b\nwords.ignore.c|c\n"
                "tags.ignore|C1\n",encoding="utf-8")
            (root/"properwords.txt").write_text("MPC\n",encoding="utf-8")
            (root/"JCRZKY.txt").mkdir()
            with self.assertRaises(ValueError):
                load_config(root)

    def test_pdf_string_in_text_is_not_pdf_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"report.txt"
            path.write_text("Title includes %PDF-1.7 in text",encoding="utf-8")
            atomic_text(path,"new report")
            self.assertEqual(path.read_text(encoding="utf-8"),"new report")
