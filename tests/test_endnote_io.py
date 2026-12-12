import tempfile
import unittest
from pathlib import Path

from literature_records import (
    EndNoteRecord, RecordFormat, detect_format, read_endnote, read_records,
    write_endnote,
)
from literature_records.wos import WosRecord


FULL = (
    "%0 Journal Article", "%A Smith, John", "%A Zhang, Wei", "%T Example",
    "%B Automatica", "%D 2020", "%R 10.0000/test", "%M WOS:1",
    "%3 6.5", "%4 1", "%# 7.5", "%= 60",
    "%K Reinforcement learning", "Optimal control", "%X Abstract",
    "%Z Notes", "", "More notes", "%9; Early Access",
    "%> file://C:\\Papers\\a.pdf", "file://C:\\Papers\\b.pdf",
    "%> C:\\Papers\\c.pdf", "%[17", "%^ 99", "%q unknown", "continued",
)
WOS = (
    "FN Clarivate Analytics Web of Science", "VR 1.0", "PT J",
    "AU Smith, J", "TI Example", "SO AUTOMATICA", "PY 2020",
    "DI 10.0000/test", "AB Abstract", "ER", "", "EF",
)
SPARSE = ("%0 Journal Article", "%A Smith", "%T Example", "%B Automatica")


class EndNoteIOTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def put(self, lines, name="input.txt", encoding="utf-8-sig", sep="\r\n"):
        path = self.root / name
        path.write_bytes(sep.join(lines).encode(encoding))
        return path

    def test_read_and_roundtrip(self):
        path = self.put(("", "", *FULL, "", "", *FULL))
        items = read_endnote(path)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].line, 3)
        self.assertEqual(items[0].raw_lines, FULL)
        self.assertEqual(items[0].fields["%A"], ["Smith, John", "Zhang, Wei"])
        self.assertEqual(items[0].fields["%K"], ["Reinforcement learning\nOptimal control"])
        self.assertEqual(items[0].fields["%Z"], ["Notes\n\nMore notes"])
        self.assertEqual(items[0].fields["%q"], ["unknown\ncontinued"])
        self.assertEqual(items[0].text("%9"), "Early Access")
        self.assertEqual(items[0].integer("%["), 17)
        self.assertEqual(items[0].integer("%="), 60)
        self.assertEqual(len(items[0].attachments), 3)
        out = self.root / "out.txt"
        write_endnote(items, out)
        self.assertTrue(out.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual([r.raw_lines for r in read_endnote(out)], [FULL, FULL])

    def test_lf_no_bom_no_final_newline(self):
        path = self.put(FULL, encoding="utf-8", sep="\n")
        self.assertEqual(read_endnote(path)[0].raw_lines, FULL)

    def test_source_protection_even_empty_output(self):
        path = self.put(FULL)
        original = path.read_bytes()
        with self.assertRaises(ValueError):
            write_endnote(read_endnote(path), path)
        with self.assertRaises(ValueError):
            write_endnote([], path, inputs=[path])
        self.assertEqual(path.read_bytes(), original)

    def test_malformed_records(self):
        for lines in (("orphan", *FULL), ("%0", "%T X"),
                      ("%0 Journal Article",), ("%0 Journal Article", "%T X\x00")):
            with self.subTest(lines=lines):
                with self.assertRaises(ValueError):
                    read_endnote(self.put(lines))

    def test_empty_output(self):
        path = self.root / "empty.txt"
        write_endnote([], path)
        self.assertEqual(read_endnote(path), [])
        with self.assertRaises(ValueError):
            detect_format(path)

    def test_exactly_four_fields(self):
        path = self.put((*SPARSE, "%D 2020"))
        self.assertEqual(detect_format(path), RecordFormat.ENDNOTE)
        self.assertIsInstance(read_records(path)[0], EndNoteRecord)

    def test_wos_and_extension_independence(self):
        path = self.put(WOS, "input.enw")
        self.assertEqual(detect_format(path), RecordFormat.WOS)
        self.assertIsInstance(read_records(path)[0], WosRecord)

    def test_no_structure_evidence(self):
        for lines in (("FN X", "VR 1.0", "PT J", "ER", "EF"),
                      (*SPARSE, "%M WOS:1", "%A Zhang", "%D bad"),
                      ("PT J", "AU A", "AF B", "TI X", "SO J", "UT WOS:1", "ER")):
            with self.subTest(lines=lines):
                with self.assertRaises(ValueError):
                    detect_format(self.put(lines))
        # Recognition and full validation are independent.
        path = self.put(("TI X", "AU A", "SO J", "PY 2020"))
        self.assertEqual(detect_format(path), RecordFormat.WOS)
        with self.assertRaises(ValueError):
            read_records(path)

    def test_scan_first_ten_only(self):
        for sparse_count in (1, 9):
            path = self.put((*(SPARSE + ("",)) * sparse_count, *FULL))
            self.assertEqual(detect_format(path), RecordFormat.ENDNOTE)
            self.assertEqual(len(read_records(path)), sparse_count + 1)
        path = self.put((*(SPARSE + ("",)) * 10, *FULL))
        with self.assertRaises(ValueError):
            detect_format(path)

    def test_no_accumulation_between_records(self):
        path = self.put((*SPARSE, "", "%0 Journal Article", "%D 2020", "%X Abstract"))
        with self.assertRaises(ValueError):
            detect_format(path)

    def test_mixed_files(self):
        wos = self.put(WOS, "wos.txt")
        enw = self.put(FULL, "endnote.txt")
        with self.assertRaises(ValueError):
            read_records([wos, enw])
        for lines in ((*FULL, "", *WOS), (*WOS, "", *FULL)):
            with self.subTest(first=lines[0]):
                with self.assertRaises(ValueError):
                    read_records(self.put(lines))

    def test_ambiguous_record(self):
        path = self.put((*FULL, "AU Smith", "TI X", "SO J", "PY 2020"))
        with self.assertRaises(ValueError):
            detect_format(path)

    def test_later_sparse_record_allowed(self):
        path = self.put((*FULL, "", "%0 Journal Article", "%T Only title"))
        self.assertEqual(len(read_records(path)), 2)

    def test_same_format_multiple_files(self):
        first = self.put(FULL, "first.txt")
        second = self.put(FULL, "second.txt")
        self.assertEqual([r.source for r in read_records([first, second])],
                         [first.resolve(), second.resolve()])
