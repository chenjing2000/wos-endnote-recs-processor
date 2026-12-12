"""Smoke-test the optional real-data acceptance harness with local fixtures."""
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from literature_records import write_records
from test_shared_records import enw, wos
from real_data_regression import main


class RealDataHarnessTests(unittest.TestCase):
    def test_local_fixture_both_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"group_refs.txt").write_text(
                "journals.a|Automatica\njournals.b|B\njournals.c|C\n"
                "words.ignore.a|cancer\nwords.ignore.b|robot\nwords.ignore.c|game\n"
                "tags.ignore|C1\n",encoding="utf-8")
            (root/"properwords.txt").write_text("MPC\n",encoding="utf-8")
            (root/"JCRZKY.txt").write_text("Automatica\t6.5\t1\n",encoding="utf-8")
            a,b=root/"wos.txt",root/"endnote.txt"
            write_records([wos(extra=("AF Author","AB Abstract","TC 60"))],a)
            write_records([enw(extra=("%A Author","%X Abstract","%= 60"))],b)
            pdf=root/"PDFs"
            pdf.mkdir()
            (pdf/"Example.pdf").write_bytes(b"%PDF-1.7")
            buffer=StringIO()
            with redirect_stdout(buffer):
                self.assertEqual(main(["--wos",str(a),"--endnote",str(b),
                                       "--config",str(root),"--pdf-dir",str(pdf)]),0)
            self.assertEqual(buffer.getvalue().count("PASS: real-data regression"),2)
            self.assertEqual((pdf/"Example.pdf").read_bytes(),b"%PDF-1.7")
