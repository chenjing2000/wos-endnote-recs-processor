"""E6 end-to-end regression of the installed records interface."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from importlib.metadata import distribution

from literature_records import (EndNoteRecord, WosRecord, read_endnote, read_wos,
                         write_records, shorten_records, format_short_record, Config)
from literature_records.cli import main
from test_shared_records import enw, wos
from datetime import date


class RecordsCLITests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.config = self.root/"data"
        self.config.mkdir()
        (self.config/"group_refs.txt").write_text(
            "journals.a|Automatica\njournals.b|Other\njournals.c|Third\n"
            "words.ignore.a|cancer diagnosis\nwords.ignore.b|robot\nwords.ignore.c|game\n"
            "tags.ignore|C1\n tags.ignore.endnote|%Z\n",encoding="utf-8")
        (self.config/"properwords.txt").write_text("PPO\nMPC\n",encoding="utf-8")
        (self.config/"JCRZKY.txt").write_text("Automatica\t6.5\t1\n",encoding="utf-8")
        self.a = self.root/"endnote.txt"
        self.b = self.root/"wos.txt"
        self.record = enw(title="ROBOT CONTROL WITH PPO",
            extra=("%A Smith, John","%= 60","%X Abstract","%Z My notes","continued"))
        self.wos = wos(title="ROBOT CONTROL WITH PPO",
            extra=("AF Smith, John","TC 60","AB Abstract","C1 Address","CR Ref DOI 10.1234/ref"))
        write_records([self.record],self.a)
        write_records([self.wos],self.b)
        self.out = self.root/"output"

    def invoke(self,*args):
        stdout,stderr=StringIO(),StringIO()
        with redirect_stdout(stdout),redirect_stderr(stderr):
            self.assertEqual(main(list(map(str,args))),0)
        return stdout.getvalue(),stderr.getvalue()

    def fail(self,*args):
        with redirect_stdout(StringIO()),redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit) as exc:
                main(list(map(str,args)))
            self.assertEqual(exc.exception.code,2)

    def test_installed_entrypoint(self):
        entries = {e.name:e.value for e in distribution("literature-records").entry_points
                   if e.group=="console_scripts"}
        self.assertEqual(entries,{"records":"literature_records.cli:main"})
        from shutil import which
        exe = which("records")
        self.assertIsNotNone(exe)
        run=subprocess.run([exe,"info",str(self.a)],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertIn("Format: endnote",run.stdout)

    def test_info_both(self):
        for p,fmt in ((self.a,"endnote"),(self.b,"wos")):
            stdout,_=self.invoke("info",p)
            self.assertIn("Format: "+fmt,stdout)
            self.assertIn("Records: 1",stdout)
            self.assertIn("Missing citations: 0",stdout)

    def test_merge_endnote_and_mixed_error(self):
        other=self.root/"other.txt"
        write_records([self.record],other)
        self.invoke("merge",self.a,other)
        self.assertEqual(len(read_endnote(self.out/"total.txt")),2)
        self.fail("merge",self.a,self.b)

    def test_deduplicate_endnote_empty_outputs(self):
        self.invoke("deduplicate",self.a)
        self.assertEqual(read_endnote(self.out/"unique.duplicates.txt"),[])
        self.assertEqual(len(read_endnote(self.out/"unique.txt")),1)
        self.assertIn("Duplicates: 0",(self.out/"unique.report.txt").read_text())

    def test_filter_endnote_count_and_empty_outputs(self):
        write_records([self.record,self.record,enw("WOS:2","10.1234/b",title="Cancer diagnosis"),
                       enw("WOS:3","10.1234/c",kind="Retracted Publication")],self.a)
        self.invoke("filter",self.a,"--deduplicate","--config",self.config)
        self.assertEqual([len(read_endnote(self.out/(n+".txt")))
                          for n in ("selected","review","excluded","duplicates")],[1,1,1,1])
        self.assertIn("EndNote processing report",(self.out/"report.txt").read_text())
        self.invoke("filter",self.a,"--include-words","absent","--include-fields","title",
                    "--config",self.config)
        self.assertEqual(read_endnote(self.out/"selected.txt"),[])

    def test_strip_defaults_and_override(self):
        self.invoke("strip-fields",self.a,"--config",self.config)
        self.assertNotIn("%Z",read_endnote(self.out/"stripped.txt")[0].fields)
        self.invoke("strip-fields",self.b,"--config",self.config)
        self.assertNotIn("C1",read_wos(self.out/"stripped.txt")[0].fields)
        self.invoke("strip-fields",self.a,"--tags","%X")
        record=read_endnote(self.out/"stripped.txt")[0]
        self.assertIn("%Z",record.fields)
        self.assertNotIn("%X",record.fields)
        self.fail("strip-fields",self.a,"--tags","C1")
        self.fail("strip-fields",self.b,"--tags","%Z")

    def test_strip_without_endnote_default(self):
        p=self.config/"group_refs.txt"
        p.write_text(p.read_text().replace(" tags.ignore.endnote|%Z\n",""),encoding="utf-8")
        self.invoke("strip-fields",self.a,"--config",self.config)
        self.assertEqual(read_endnote(self.out/"stripped.txt")[0].raw_lines,self.record.raw_lines)

    def test_format_both_and_individual_switch(self):
        for p,reader in ((self.a,read_endnote),(self.b,read_wos)):
            self.invoke("format",p,"--config",self.config)
            self.assertEqual(reader(self.out/"formatted.txt")[0].title,"Robot control with PPO")
        self.invoke("format",self.a,"--journal","--config",self.config)
        self.assertEqual(read_endnote(self.out/"formatted.txt")[0].title,self.record.title)

    def test_enrich_both_and_report(self):
        for p,reader,tags in ((self.a,read_endnote,("%3","%4","%#")),
                              (self.b,read_wos,("IF","JQ"))):
            self.invoke("enrich",p,"--config",self.config,"--reference-date","2026-12-09")
            record=reader(self.out/"enriched.txt")[0]
            self.assertEqual([record.text(t) for t in tags],
                             ["6.5","1","7.5"] if p==self.a else ["6.5","1"])
            self.assertIn("JCR matched: 1",(self.out/"enrichment-report.txt").read_text())

    def test_enrich_collision_before_writes(self):
        self.out.mkdir()
        output=self.out/"enriched.txt"
        output.write_bytes(b"old output")
        (self.out/"enrichment-report.txt").mkdir()
        self.fail("enrich",self.a,"--config",self.config)
        self.assertEqual(output.read_bytes(),b"old output")

    def test_missing_jcr_enrich_fails(self):
        (self.config/"JCRZKY.txt").unlink()
        self.fail("enrich",self.a,"--config",self.config)
        self.assertFalse((self.out/"enriched.txt").exists())

    def test_shorten_endnote_four_lines(self):
        self.invoke("shorten",self.a,"--config",self.config,"--reference-date","2026-12-09")
        data=self.a.with_name("endnote-shorts.txt").read_bytes()
        self.assertEqual(data,b"[x] Smith, John. Robot control with PPO. Automatica. [2020 6.5 1 7.5]. doi 10.1234/a\r\n\r\n\r\n\r\n")
        self.fail("shorten",self.a,self.a.with_name("endnote-shorts.txt"),"--config",self.config)

    def test_attach_and_report(self):
        pdf=self.root/"papers"
        pdf.mkdir()
        (pdf/"2025").mkdir()
        path=pdf/"2025"/"Robot_control_with_PPO.pdf"
        path.write_bytes(b"%PDF-test")
        self.invoke("attach",self.a,"--pdf-dir",pdf)
        self.assertEqual(read_endnote(self.out/"attached.txt")[0].attachments,())
        self.invoke("attach",self.a,"--pdf-dir",pdf,"--recursive")
        self.assertEqual(read_endnote(self.out/"attached.txt")[0].attachments,(str(path),))
        self.assertIn("Matched: 1",(self.out/"attachment-report.txt").read_text())
        self.assertEqual(path.read_bytes(),b"%PDF-test")
        self.fail("attach",self.b,"--pdf-dir",pdf)

    def test_auto_detection_failure_and_input_protection(self):
        p=self.root/"empty.txt"
        p.write_text("")
        self.fail("info",p)
        before=self.a.read_bytes()
        self.fail("format",self.a,"--config",self.config,"-o",self.a)
        self.assertEqual(self.a.read_bytes(),before)

    def test_shorten_uses_current_metrics_not_stored_values(self):
        c=Config({}, {g:() for g in "abc"}, {}, ("PPO",), ())
        r=enw(extra=("%A Smith, John","%= 60","%3 99","%4 1","%# 99","%> x.pdf"))
        p=self.root/"short.txt"
        write_records([r],p)
        result=shorten_records(p,config=c,reference_date=date(2026,12,9))
        text=result.path.read_text()
        self.assertIn("[2020   7.5]",text)
        self.assertNotIn("99",text)
        self.assertNotIn("x.pdf",text)
        self.assertEqual((result.records,result.missing_cr,result.missing_jcr),(1,1,1))
