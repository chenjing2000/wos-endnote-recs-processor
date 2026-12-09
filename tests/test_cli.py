import tempfile
import unittest
from pathlib import Path
from wos_endnote import read_wos,write_wos
from wos_endnote.cli import main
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
