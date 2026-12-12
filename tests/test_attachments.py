"""E5 regression: exact filename association and non-destructive outputs."""
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

from literature_records import (
    EndNoteRecord, attach_records, build_pdf_index, pdf_title_key,
    read_endnote, write_attachment_outputs, write_records,
)
from test_shared_records import enw, wos


class AttachmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.pdf = self.root / "Papers"
        self.pdf.mkdir()

    def make(self, filename, content=b"%PDF-test"):
        path = self.pdf / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_normalized_exact_keys(self):
        self.assertEqual(pdf_title_key("Deep—Reinforcement_learning"),
                         pdf_title_key("ＤＥＥＰ reinforcement learning"))
        self.assertNotEqual(pdf_title_key("H2 control"), pdf_title_key("H∞ control"))
        self.assertNotEqual(pdf_title_key("a+b control"), pdf_title_key("a b control"))
        self.assertNotEqual(pdf_title_key("a−b control"), pdf_title_key("a-b control"))
        self.assertNotEqual(pdf_title_key("control 2025"), pdf_title_key("control"))

    def test_nonrecursive_default(self):
        p = self.make("Robot control.PDF")
        self.make("2025/Robot control.pdf")
        self.make("Robot control.txt")
        result = attach_records([enw(title="Robot control")], self.pdf)
        self.assertEqual(result.records[0].attachments, (str(p),))
        self.assertEqual(len(result.index.files), 1)

    def test_recursive_all_matches_order_and_no_changes(self):
        paths = [self.make("2026/ROBOT CONTROL.PDF"),
                 self.make("2025/Robot_control.pdf"),
                 self.make("Robot-control.pdf")]
        self.make("2025/Robot control (1).pdf")
        record = enw(title="Robot control", extra=("%Z Notes", "more"))
        original = record.raw_lines
        result = attach_records([record], self.pdf, recursive=True)
        expected = tuple(str(p) for p in sorted(paths, key=lambda p: (str(p).casefold(), str(p))))
        self.assertEqual(result.records[0].attachments, expected)
        self.assertEqual(result.records[0].raw_lines[-3:], tuple("%> "+p for p in expected))
        self.assertEqual(result.added_attachments, 3)
        self.assertEqual(result.matched, 1)
        self.assertEqual(record.raw_lines, original)
        self.assertTrue(all(p.read_bytes() == b"%PDF-test" for p in paths))

    def test_no_fuzzy_or_short_title_fallback(self):
        self.make("Robot control 2025.pdf")
        self.make("Robot control (1).pdf")
        self.make("Short.pdf")
        result = attach_records([enw(title="Robot control", extra=("%! Short",))],self.pdf)
        self.assertEqual(result.counts["unmatched"],1)
        self.assertEqual(result.records[0].attachments,())

    def test_existing_attachments_preserved_even_if_invalid(self):
        self.make("Example.pdf")
        for fields in (("%> nonexistent.pdf",),
                       ("%> file://C:\\a.pdf", "file://C:\\b.pdf"),
                       ("%> C:\\a.pdf", "%> C:\\b.pdf")):
            record = enw(extra=fields)
            result = attach_records([record],self.pdf)
            self.assertIs(result.records[0],record)
            self.assertEqual(result.counts["existing"],1)

    def test_empty_attachments_and_repeat(self):
        p = self.make("Example.pdf")
        record = enw(extra=("%> ", "%>"))
        result = attach_records([record],self.pdf)
        output = result.records[0]
        self.assertEqual(output.fields["%>"],[str(p)])
        second = attach_records(result.records,self.pdf)
        self.assertEqual(second.records[0].raw_lines,output.raw_lines)
        self.assertEqual(second.added_attachments,0)

    def test_distinct_identities_conflict(self):
        self.make("Example.pdf")
        a,b = enw(),enw("WOS:2","10.1234/b")
        result = attach_records([a,b],self.pdf)
        self.assertEqual(result.counts["conflict"],2)
        self.assertEqual(result.records,[a,b])

    def test_existing_record_participates_in_conflict_check(self):
        self.make("Example.pdf")
        a = enw(extra=("%> old.pdf",))
        b = enw("WOS:2","10.1234/b")
        result = attach_records([a,b],self.pdf)
        self.assertEqual((result.counts["existing"],result.counts["conflict"]),(1,1))
        self.assertEqual(result.records,[a,b])

    def test_missing_identity_not_assumed_equal(self):
        self.make("Example.pdf")
        a,b = enw("",""),enw("","")
        result = attach_records([a,b],self.pdf)
        self.assertEqual(result.counts["conflict"],2)

    def test_same_identity_allows_match(self):
        p = self.make("Example.pdf")
        a,b = enw(),enw("WOS:2","https://doi.org/10.1234/A")
        result = attach_records([a,b],self.pdf)
        self.assertEqual(result.matched,2)
        self.assertEqual([r.attachments for r in result.records],[(str(p),)]*2)

    def test_same_key_different_title_ambiguous(self):
        self.make("Robot-control.pdf")
        a,b = enw(title="Robot-control"),enw(title="Robot control")
        result = attach_records([a,b],self.pdf)
        self.assertEqual(result.counts["conflict"],2)

    def test_missing_and_repeated_titles(self):
        self.make("Example.pdf")
        a = EndNoteRecord(("%0 Journal Article","%B Automatica"))
        b = enw(extra=("%T Another",))
        result = attach_records([a,b],self.pdf)
        self.assertEqual((result.counts["unmatched"],result.counts["conflict"]),(1,1))

    def test_unicode_and_spaces(self):
        p=self.make("研究 机器人.pdf")
        result=attach_records([enw(title="研究_机器人")],self.pdf)
        self.assertEqual(result.records[0].attachments,(str(p),))

    def test_bad_directory_and_wos_rejected(self):
        with self.assertRaises(OSError):
            build_pdf_index(self.pdf/"missing")
        p=self.make("Example.pdf")
        with self.assertRaises(ValueError):
            build_pdf_index(p)
        with self.assertRaises(ValueError):
            attach_records([wos()],self.pdf)
        with self.assertRaises(ValueError):
            attach_records([enw(),wos()],self.pdf)

    def test_symlink_loop_and_file_link_skipped(self):
        p=self.make("Example.pdf")
        try:
            (self.pdf/"loop").symlink_to(self.pdf,target_is_directory=True)
            (self.pdf/"Other.pdf").symlink_to(p)
        except (OSError,NotImplementedError) as exc:
            self.skipTest(str(exc))
        result=build_pdf_index(self.pdf,recursive=True)
        self.assertEqual(result.files,(p,))
        self.assertEqual(len(result.issues),2)

    def test_scan_failure_reported(self):
        self.make("blocked/Example.pdf")
        real=os.scandir
        def scan(path):
            if Path(path).name=="blocked":
                raise PermissionError("test failure")
            return real(path)
        with patch("literature_records.attachments.os.scandir",side_effect=scan):
            result=attach_records([enw()],self.pdf,recursive=True)
        self.assertEqual(result.counts["unmatched"],1)
        self.assertEqual(len(result.index.issues),1)
        self.assertIn("cannot scan directory",result.index.issues[0][1])

    def test_scandir_each_directory_once(self):
        self.make("nested/Example.pdf")
        self.make("Example.pdf")
        real=os.scandir
        with patch("literature_records.attachments.os.scandir",wraps=real) as scan:
            attach_records([enw() for _ in range(100)],self.pdf,recursive=True)
        self.assertEqual(scan.call_count,2)

    def test_report_and_native_output(self):
        p=self.make("Example.pdf")
        a,b,c=enw(),enw("WOS:2","10.1234/b",title="Other"),enw(
            "WOS:3","10.1234/c",title="Third",extra=("%> old.pdf",))
        result=attach_records([a,b,c],self.pdf)
        output,report=self.root/"attached.txt",self.root/"report.txt"
        write_attachment_outputs(result,output,report)
        self.assertEqual(read_endnote(output)[0].attachments,(str(p),))
        for text in ("Input: 3","Matched: 1","Added attachments: 1",
                     "Unmatched: 1","Existing attachments skipped: 1"):
            self.assertIn(text,report.read_text(encoding="utf-8"))
        self.assertEqual(sum(result.counts.values()),3)

    def test_output_collision_preflight(self):
        p=self.make("Example.pdf")
        source=self.root/"source.txt"
        write_records([enw()],source)
        result=attach_records(read_endnote(source),self.pdf)
        output=self.root/"attached.txt"
        before=source.read_bytes()
        for target in (source,p,output,self.root/"new.PDF"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                write_attachment_outputs(result,output,target)
            self.assertFalse(output.exists())
        self.assertEqual(source.read_bytes(),before)
        self.assertEqual(p.read_bytes(),b"%PDF-test")

    def test_hardlink_to_pdf_is_protected(self):
        p=self.make("Example.pdf")
        alias=self.root/"alias.txt"
        try:
            os.link(p,alias)
        except OSError as exc:
            self.skipTest(str(exc))
        result=attach_records([enw()],self.pdf)
        with self.assertRaises(ValueError):
            write_attachment_outputs(result,alias,self.root/"report.txt")
        self.assertEqual(p.read_bytes(),b"%PDF-test")

    def test_empty_records(self):
        result=attach_records([],self.pdf)
        output,report=self.root/"empty.txt",self.root/"report.txt"
        write_attachment_outputs(result,output,report)
        self.assertEqual(read_endnote(output),[])
        self.assertIn("Input: 0",report.read_text(encoding="utf-8"))
