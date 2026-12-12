import tempfile
import unittest
from pathlib import Path
from literature_records import read_wos,write_wos
from literature_records.cli import main
from test_wos import rec

class CLITests(unittest.TestCase):
    def test_filter_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"savedrecs.txt"
            write_wos([rec(),rec(),rec("WOS:2","10.1234/b",title="Cancer diagnosis")],source)
            original=source.read_bytes()
            data=Path(__file__).resolve().parents[1]/"data"
            out=root/"output"
            args=["filter",str(root/"savedrecs*.txt"),"--deduplicate","--config",str(data),"-o",str(out)]
            for _ in range(2):
                self.assertEqual(main(args),0)
                self.assertEqual(len(read_wos(out/"selected.txt")),1)
                self.assertEqual(len(read_wos(out/"review.txt")),1)
                self.assertEqual(len(read_wos(out/"duplicates.txt")),1)
                self.assertEqual(read_wos(out/"excluded.txt"),[])
            self.assertEqual(original,source.read_bytes())
    def test_input_protection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.txt"
            write_wos([rec()],p)
            with self.assertRaises(SystemExit):
                main(["merge",str(p),"-o",str(p)])

    def test_default_and_explicit_output_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"input"/"savedrecs.txt"
            write_wos([rec()],source)
            data=Path(__file__).resolve().parents[1]/"data"
            self.assertEqual(main(["filter",str(source),"--config",str(data)]),0)
            self.assertEqual(len(read_wos(source.parent/"output"/"selected.txt")),1)
            self.assertEqual(main(["filter",str(source),"--config",str(data),"-o",str(root/"custom")]),0)
            self.assertEqual(len(read_wos(root/"custom"/"selected.txt")),1)
            self.assertEqual(main(["merge",str(source)]),0)
            self.assertTrue((source.parent/"output"/"total.txt").is_file())
            self.assertEqual(main(["deduplicate",str(source)]),0)
            self.assertTrue((source.parent/"output"/"unique.txt").is_file())
            self.assertEqual(main(["strip-fields",str(source),"--tags","AB"]),0)
            self.assertTrue((source.parent/"output"/"stripped.txt").is_file())

    def test_multiple_directories_require_explicit_output(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p,q=root/"a"/"a.txt",root/"b"/"b.txt"
            write_wos([rec()],p)
            write_wos([rec()],q)
            with self.assertRaises(SystemExit):
                main(["merge",str(p),str(q)])
            self.assertEqual(main(["merge",str(p),str(q),"-o",str(root/"total.txt")]),0)

    def test_shorten_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"selected.txt"
            write_wos([rec()],p)
            data=Path(__file__).resolve().parents[1]/"data"
            self.assertEqual(main(["shorten",str(p),"--config",str(data)]),0)
            self.assertTrue(p.with_name("selected-shorts.txt").is_file())
            q=p.with_name("custom.txt")
            self.assertEqual(main(["shorten",str(p),"--config",str(data),"-o",str(q)]),0)
            self.assertEqual(q.read_bytes(),p.with_name("selected-shorts.txt").read_bytes())

    def test_output_preflight_does_not_partially_replace(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"input.txt"
            write_wos([rec()],p)
            out=root/"output"
            out.mkdir()
            selected=out/"selected.txt"
            selected.write_bytes(b"previous output")
            (out/"review.txt").mkdir()
            data=Path(__file__).resolve().parents[1]/"data"
            with self.assertRaises(SystemExit):
                main(["filter",str(p),"--config",str(data),"-o",str(out)])
            self.assertEqual(selected.read_bytes(),b"previous output")

    def test_literal_bracket_filename(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"savedrecs[1].txt"
            write_wos([rec()],p)
            self.assertEqual(main(["info",str(p)]),0)

    def test_overlapping_output_paths(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"input.txt"
            write_wos([rec()],p)
            q=Path(d)/"unique.txt"
            with self.assertRaises(SystemExit):
                main(["deduplicate",str(p),"-o",str(q),"--report",str(q/"report.txt")])
            self.assertFalse(q.exists())
