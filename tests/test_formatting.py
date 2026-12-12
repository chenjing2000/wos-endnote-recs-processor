"""Explicit normalization and enrichment across both native formats."""
from dataclasses import replace
from datetime import date
from pathlib import Path
import tempfile
import unittest

from literature_records import (
    Config, EndNoteRecord, WosRecord, enrich_records, format_records,
    journal_display, normalize_title, replace_fields, write_enrichment_report,
    write_records,
)
from test_shared_records import enw, wos


def config():
    return Config({}, {g: () for g in "abc"}, {"automatica": (6.5, 1)},
                  ("PPO", "MPC", "DDPG", "RL", "H2", "IN", "OF", "Lyapunov"), ())


DAY = date(2026, 12, 9)


class NameTests(unittest.TestCase):
    def test_all_caps(self):
        expected = "Reinforcement learning for MPC with PPO"
        self.assertEqual(normalize_title("REINFORCEMENT LEARNING FOR MPC WITH PPO",
                                         config()), expected)
        self.assertEqual(normalize_title(expected, config()), expected)

    def test_known_terms_and_math(self):
        title = r"LYAPUNOV CONTROL WITH H2, H∞, TD3 AND $X_t$ USING \(\alpha\)"
        expected = r"Lyapunov control with H2, H∞, TD3 and $X_t$ using \(\alpha\)"
        self.assertEqual(normalize_title(title, config()), expected)
        self.assertEqual(normalize_title(expected, config()), expected)

    def test_mixed_case(self):
        self.assertEqual(normalize_title("Control Using dSPACE and PPO", config()),
                         "Control using dSPACE and PPO")

    def test_journal(self):
        self.assertEqual(journal_display("IEEE-ASME TRANSACTIONS ON MECHATRONICS"),
                         "IEEE-ASME Transactions on Mechatronics")
        self.assertEqual(journal_display("Isa Transactions"), "ISA Transactions")

    def test_both_formats(self):
        for record in (wos(title="ROBOT CONTROL WITH PPO"),
                       enw(title="ROBOT CONTROL WITH PPO")):
            record = replace_fields(record, {"SO" if isinstance(record, WosRecord)
                                            else "%B": "AUTOMATICA"})
            before = record.raw_lines
            result = format_records([record], config())[0]
            self.assertEqual(result.title, "Robot control with PPO")
            self.assertEqual(result.journal, "Automatica")
            self.assertEqual(record.raw_lines, before)
            self.assertEqual(format_records([result], config())[0].raw_lines,
                             result.raw_lines)

    def test_short_title_rules(self):
        for extra, expected in (((), "Robot control"), (("%! ",), "Robot control"),
                                (("%! ROBOT CONTROL",), "Robot control"),
                                (("%! My notes",), "My notes")):
            record = enw(title="ROBOT CONTROL", extra=extra)
            result = format_records([record], config())[0]
            self.assertEqual(result.short_title, expected)

    def test_title_journal_switches(self):
        record = replace_fields(enw(title="ROBOT CONTROL"), {"%B": "AUTOMATICA"})
        a = format_records([record], config(), title=False)[0]
        b = format_records([record], config(), journal=False)[0]
        self.assertEqual((a.title, a.journal, a.short_title),
                         ("ROBOT CONTROL", "Automatica", ""))
        self.assertEqual((b.title, b.journal, b.short_title),
                         ("Robot control", "AUTOMATICA", "Robot control"))

    def test_non_journal_and_repeated_scalar_protection(self):
        book = EndNoteRecord(("%0 Book", "%T ROBOT CONTROL", "%B SERIES NAME",
                              "%# Publisher data"))
        result = format_records([book], config())[0]
        self.assertEqual(result.text("%B"), "SERIES NAME")
        record = enw(title="ROBOT CONTROL", extra=("%! One", "%! Two"))
        self.assertEqual(format_records([record], config())[0].fields["%!"],
                         ["One", "Two"])
        repeated = enw(title="ROBOT CONTROL", extra=("%T Other",))
        self.assertEqual(format_records([repeated], config())[0].fields["%T"],
                         ["ROBOT CONTROL", "Other"])


class ReplacementTests(unittest.TestCase):
    def test_endnote_target_only(self):
        record = enw(extra=("%3 1", "old continuation", "%3 2", "%Z Note",
                            "more", "%q unknown", "%> C:\\a.pdf"))
        output = replace_fields(record, {"%3":"6.5", "%4":"1"})
        self.assertEqual(output.fields["%3"], ["6.5"])
        self.assertEqual(output.fields["%Z"], record.fields["%Z"])
        self.assertEqual(output.attachments, record.attachments)
        self.assertEqual(output.fields["%q"], record.fields["%q"])
        self.assertEqual(output.raw_lines[-1], "%4 1")

    def test_wos_target_only(self):
        record = wos(extra=("IF 1", "   old", "IF 2", "XX Unknown"))
        output = replace_fields(record, {"IF":"6.5", "JQ":"1"})
        self.assertEqual(output.fields["IF"], ["6.5"])
        self.assertEqual(output.raw_lines[-2:], ("JQ 1", "ER"))
        self.assertEqual(output.text("XX"), "Unknown")

    def test_invalid_changes(self):
        for record, tags in ((wos(), ("PT", "ER", "%T")),
                             (enw(), ("%0", "TI", "%ZZ"))):
            for tag in tags:
                with self.subTest(tag=tag), self.assertRaises(ValueError):
                    replace_fields(record, {tag:"X"})
        with self.assertRaises(ValueError):
            replace_fields(enw(), {"%T":"title\n%0 Book"})

    def test_repeated_new_values(self):
        record = enw()
        result = replace_fields(record, {"%>":("C:\\a.pdf", "C:\\b.pdf")})
        self.assertEqual(result.raw_lines[-2:], ("%> C:\\a.pdf", "%> C:\\b.pdf"))
        self.assertIs(replace_fields(result, {"%>":result.attachments}), result)


class EnrichmentTests(unittest.TestCase):
    def test_wos_new_indicators_only(self):
        record = wos(extra=("TC 60",))
        result = enrich_records([record], config(), DAY)
        output = result.records[0]
        self.assertEqual((output.text("IF"),output.text("JQ")), ("6.5","1"))
        self.assertEqual(output.citations,60)
        self.assertNotIn("AAC",output.fields)
        self.assertEqual((result.matched,result.aac_calculated), (1,0))

    def test_endnote_all_indicators(self):
        record = enw(extra=("%= 60", "%^ 99", "%[90", "%3 2", "%4 4", "%# 5"))
        result = enrich_records([record], config(), DAY)
        output = result.records[0]
        self.assertEqual((output.text("%3"),output.text("%4"),output.text("%#")),
                         ("6.5","1","7.5"))
        self.assertEqual(output.citations,60)
        self.assertEqual((output.text("%^"),output.text("%[")), ("99","90"))
        self.assertEqual((result.matched,result.aac_calculated),(1,1))
        self.assertEqual(enrich_records([output],config(),DAY).records[0].raw_lines,
                         output.raw_lines)

    def test_unmatched_retains_current_values(self):
        c = replace(config(), metrics={"another":(1.0,2)})
        for record, tags in ((wos(extra=("IF 8", "JQ 2")), ("IF","JQ")),
                             (enw(extra=("%3 8", "%4 2", "%# 9")), ("%3","%4"))):
            result = enrich_records([record],c,DAY)
            output = result.records[0]
            self.assertEqual([output.text(t) for t in tags],["8","2"])
            self.assertEqual(result.missing,1)
            self.assertEqual(output.raw_lines,record.raw_lines)

    def test_unmatched_journal_aac_independent(self):
        record = enw(extra=("%= 60",))
        c = replace(config(),metrics={"another":(1.0,2)})
        result = enrich_records([record],c,DAY)
        self.assertEqual(result.records[0].text("%#"),"7.5")
        self.assertNotIn("%3",result.records[0].fields)

    def test_missing_citations_no_old_fallback(self):
        record = enw(extra=("%[60","%^ 7.5","%# 9"))
        result = enrich_records([record],config(),DAY)
        self.assertEqual(result.records[0].text("%#"),"9")
        self.assertEqual(result.aac_missing,1)
        zero = enrich_records([enw(extra=("%= 0",))],config(),DAY)
        self.assertEqual(float(zero.records[0].text("%#")),0)

    def test_missing_year(self):
        record = EndNoteRecord(("%0 Journal Article","%T Test","%B Automatica",
                                "%= 60","%# 12"))
        result = enrich_records([record],config(),DAY)
        self.assertEqual(result.records[0].text("%#"),"12")
        self.assertEqual(result.aac_missing,1)

    def test_non_journal_preserves_native_custom_fields(self):
        book = EndNoteRecord(("%0 Book","%T Book","%B Automatica",
                              "%3 Prefix","%4 Reviewer","%# Other","%= 60","%D 2020"))
        result = enrich_records([book],config(),DAY)
        self.assertIs(result.records[0],book)
        self.assertEqual(result.not_applicable,1)

    def test_missing_configuration_and_mixed_formats(self):
        for c in (replace(config(),jcr_loaded=False),replace(config(),metrics={})):
            with self.assertRaises(ValueError):
                enrich_records([enw()],c,DAY)
        with self.assertRaises(ValueError):
            enrich_records([enw(),wos()],config(),DAY)

    def test_report_and_source_protection(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            src = root/"source.txt"
            jcr = root/"JCRZKY.txt"
            jcr.write_text("test", encoding="utf-8")
            record = enw()
            write_records([record],src)
            record = EndNoteRecord(record.raw_lines,src,1)
            c = replace(config(),source_paths=(jcr,))
            result = enrich_records([record],c,DAY)
            report = root/"report.txt"
            write_enrichment_report(result,report)
            self.assertIn("JCR matched: 1",report.read_text(encoding="utf-8"))
            self.assertIn("AAC unrefreshed: 1",report.read_text(encoding="utf-8"))
            for path in (src,jcr):
                before = path.read_bytes()
                with self.assertRaises(ValueError):
                    write_enrichment_report(result,path)
                self.assertEqual(path.read_bytes(),before)
