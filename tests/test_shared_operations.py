"""Cross-format E3 regression tests."""
from dataclasses import replace
from datetime import date
from pathlib import Path
import tempfile
import unittest

from literature_records import (
    Config, EndNoteRecord, FilterOptions, RecordFormat, WosRecord,
    deduplicate, filter_records, load_config, read_endnote, read_wos,
    record_stats, remove_fields, write_records, write_report,
)
from test_filtering import config
from test_shared_records import enw, wos


def pair(title="Robot control", *, kind="Article", citations="40",
         abstract="Optimal control", keywords="Deep reinforcement learning"):
    common = ("AF Smith, John", "AB " + abstract, "DE " + keywords,
              "TC " + citations)
    a = wos(title=title, extra=common)
    a = WosRecord(tuple("DT " + kind if x.startswith("DT ") else
                        "SO Example Journal" if x.startswith("SO ") else x
                        for x in a.raw_lines))
    b = enw(title=title, kind=kind, extra=("%A Smith, John", "%X " + abstract,
            "%K " + keywords, "%= " + citations))
    b = EndNoteRecord(tuple("%B Example Journal" if x.startswith("%B ") else x
                            for x in b.raw_lines))
    return a, b


class SharedFilteringTests(unittest.TestCase):
    def test_equivalence_for_all_options(self):
        a, b = pair()
        options = [
            FilterOptions(), FilterOptions(journal_groups=("A",)),
            FilterOptions(exclude_groups=("A",)),
            FilterOptions(journals=("Example Journal",)),
            FilterOptions(exclude_journals=("Example Journal",)),
            FilterOptions(quartiles=(1,)), FilterOptions(quartiles=(2,)),
            FilterOptions(min_impact_factor=4), FilterOptions(max_impact_factor=3),
            FilterOptions(min_year=2021), FilterOptions(max_year=2019),
            FilterOptions(min_citations=41), FilterOptions(min_citations=40),
            FilterOptions(min_legacy_citation_score=6, reference_date=date(2026, 12, 9)),
            FilterOptions(include_words=("optimal control",)),
            FilterOptions(include_words=("reinforcement learning",)),
            FilterOptions(include_words=("nonexistent",)),
            FilterOptions(exclude_words=("robot",)),
            FilterOptions(document_types=("Review",)),
            FilterOptions(ignore_b="review"), FilterOptions(ignore_b="exclude"),
        ]
        for o in options:
            with self.subTest(options=o):
                first = filter_records([a], o, config()).decisions[0][1:]
                second = filter_records([b], o, config()).decisions[0][1:]
                self.assertEqual(first, second)

    def test_keyword_fields_aliases(self):
        a, b = pair()
        for names in (("title",), ("TI",), ("%T",)):
            for r in (a,b):
                self.assertEqual(filter_records([r], FilterOptions(
                    include_words=("robot",), include_fields=names), config()).selected,[r])
        for names in (("keywords",), ("DE",), ("%K",)):
            for r in (a,b):
                self.assertEqual(filter_records([r], FilterOptions(
                    include_words=("reinforcement learning",), include_fields=names),
                    config()).selected,[r])
        for names in (("abstract",), ("AB",), ("%X",)):
            for r in (a,b):
                self.assertEqual(filter_records([r], FilterOptions(
                    include_words=("optimal control",), include_fields=names), config()).selected,[r])

    def test_wos_de_id_still_distinct(self):
        a = wos(extra=("DE Control", "ID Robotics"))
        for fields, expected in ((("DE",), "excluded"), (("ID",), "selected"),
                                 (("keywords",), "selected")):
            result = filter_records([a], FilterOptions(include_fields=fields,
                         include_words=("robotics",)), config())
            self.assertEqual(result.decisions[0][1], expected)

    def test_missing_keyword_fields_review(self):
        a,b = pair(keywords="")
        for r in (a,b):
            result = filter_records([r], FilterOptions(include_words=("robot",),
                                      include_fields=("keywords",)), config())
            self.assertEqual(result.review, [r])
            self.assertIn("missing inclusion fields", result.decisions[0][2])

    def test_missing_citations_and_zero(self):
        for citations in ("", "0"):
            a,b = pair(citations=citations)
            for r in (a,b):
                result = filter_records([r], FilterOptions(min_citations=1), config())
                self.assertEqual(result.decisions[0][1], "review" if not citations else "excluded")

    def test_jcr_lookup_not_stored_indicators(self):
        b = enw(extra=("%3 99", "%4 1", "%= 60", "%# 99"))
        missing = config()
        for mode in ("keep", "review", "exclude"):
            result = filter_records([b], FilterOptions(quartiles=(1,),missing_jcr=mode),missing)
            expected = {"keep":"selected","review":"review","exclude":"excluded"}[mode]
            self.assertEqual(result.decisions[0][1],expected)
        result = filter_records([b], FilterOptions(min_legacy_citation_score=99,
                                reference_date=date(2026,12,9)),missing)
        self.assertEqual(result.excluded,[b])

    def test_retracted_and_conflict_priority(self):
        a,b = pair(kind="Article; Retracted Publication")
        for r in (a,b):
            result = filter_records([r], FilterOptions(),config(),conflicts=[r])
            self.assertEqual(result.excluded,[r])
            self.assertIn("DOI/UT identity conflict",result.decisions[0][2])
            result = filter_records([r],FilterOptions(exclude_retracted=False),
                                    config(),conflicts=[r])
            self.assertEqual(result.review,[r])

    def test_input_unchanged_and_invalid_field(self):
        b = enw(extra=("%Z Note", "continued", "%> C:\\a.pdf"))
        raw = b.raw_lines
        filter_records([b],FilterOptions(),config())
        self.assertEqual(b.raw_lines,raw)
        with self.assertRaises(ValueError):
            filter_records([b],FilterOptions(include_fields=("Notes",)),config())

    def test_mixed_formats_rejected(self):
        with self.assertRaises(ValueError):
            filter_records(pair(),FilterOptions(),config())

    def test_endnote_report_and_protection(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"input.txt"
            q = Path(d)/"report.txt"
            b = pair()[1]
            write_records([b],p)
            b = read_endnote(p)[0]
            result = filter_records([b],FilterOptions(),config())
            write_report(result,q)
            report = q.read_text(encoding="utf-8")
            self.assertIn("EndNote processing report",report)
            self.assertIn("WOS:1 | 10.1234/a | Robot control",report)
            self.assertIn("JCR matched: 1",report)
            with self.assertRaises(ValueError):
                write_report(result,p)

    def test_count_conservation_with_deduplication(self):
        a = pair()[1]
        b = EndNoteRecord(a.raw_lines)
        c = enw("WOS:2","10.1234/b",title="Cancer diagnosis")
        d = enw("WOS:3","10.1234/c",kind="Retracted Publication")
        unique = deduplicate([a,b,c,d])
        result = filter_records(unique.unique,FilterOptions(),config(),conflicts=unique.conflicts)
        self.assertEqual((len(result.selected),len(result.review),len(result.excluded),
                          len(unique.duplicates)), (1,1,1,1))


class RecordOperationsTests(unittest.TestCase):
    def test_strip_complete_occurrences(self):
        a = enw(extra=("%K First", "Second", "%Z Notes", "", "continued",
                       "%K Third", "Fourth", "%q Keep", "Other", "%> C:\\a.pdf"))
        b = remove_fields([a],["%K","%Z"])[0]
        self.assertEqual(b.raw_lines, tuple(x for x in a.raw_lines if x not in (
            "%K First","Second","%K Third","Fourth","%Z Notes","","continued")))
        self.assertEqual(b.fields["%q"],["Keep\nOther"])
        self.assertIn("%K",a.fields)
        self.assertEqual(b.attachments,a.attachments)

    def test_strip_case_sensitive_and_invalid(self):
        a = enw(extra=("%F label","%f figure"))
        self.assertEqual(remove_fields([a],"%f")[0].text("%F"),"label")
        for tag in ("%0","PT","%ZZ","%"):
            with self.subTest(tag=tag),self.assertRaises(ValueError):
                remove_fields([a],tag)
        with self.assertRaises(ValueError):
            remove_fields([wos()],"%Z")
        with self.assertRaises(ValueError):
            remove_fields([wos(),a],"%Z")

    def test_optional_configured_endnote_tags(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"properwords.txt").write_text("MPC\n",encoding="utf-8")
            p=root/"group_refs.txt"
            common=("journals.a|A\njournals.b|B\njournals.c|C\n"
                    "words.ignore.a|a\nwords.ignore.b|b\nwords.ignore.c|c\n"
                    "tags.ignore|C1\n")
            p.write_text(common,encoding="utf-8")
            self.assertEqual(load_config(root).endnote_tags,())
            p.write_text(common+"tags.ignore.endnote|%Z|%f\n",encoding="utf-8")
            cfg=load_config(root)
            self.assertEqual(cfg.endnote_tags,("%Z","%f"))
            self.assertEqual(cfg.tags,("C1",))
            p.write_text(common+"tags.ignore.endnote|%0\n",encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(root)

    def test_stats(self):
        a = enw("", "", extra=("%= 0","%> C:\\a.pdf"))
        b = enw("WOS:2","10.1234/b", extra=("%K Test",))
        stats = record_stats([a,b])
        self.assertEqual((stats.records,stats.missing_doi,stats.missing_ut,
                          stats.missing_citations,stats.with_attachments,
                          stats.with_cr,stats.missing_keywords),(2,1,1,1,1,0,1))
        self.assertEqual(stats.format,RecordFormat.ENDNOTE)
        self.assertEqual(record_stats([wos(extra=("CR Ref",))]).with_cr,1)
        self.assertEqual(record_stats([]).records,0)

    def test_write_native_and_empty(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"result.txt"
            for r,fmt,reader in ((wos(),RecordFormat.WOS,read_wos),
                                  (enw(),RecordFormat.ENDNOTE,read_endnote)):
                write_records([r],p)
                self.assertEqual(reader(p)[0].raw_lines,r.raw_lines)
                write_records([],p,record_format=fmt)
                self.assertEqual(reader(p),[])
                with self.assertRaises(ValueError):
                    write_records([],p)
            with self.assertRaises(ValueError):
                write_records([enw()],p,record_format=RecordFormat.WOS)
            with self.assertRaises(ValueError):
                write_records([enw(),wos()],p)

    def test_empty_output_protects_original(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"input.txt"
            write_records([enw()],p)
            before=p.read_bytes()
            with self.assertRaises(ValueError):
                write_records([],p,record_format=RecordFormat.ENDNOTE,inputs=[p])
            self.assertEqual(p.read_bytes(),before)
