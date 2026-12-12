import unittest

from literature_records import Record, EndNoteRecord, WosRecord, deduplicate


def enw(ut="WOS:1", doi="10.1234/a", title="Example", extra=(), kind="Article"):
    lines = ["%0 Journal Article", "%T " + title, "%B Automatica",
             "%D 2020", "%9 " + kind]
    if ut:
        lines.append("%M " + ut)
    if doi:
        lines.append("%R " + doi)
    return EndNoteRecord(tuple(lines + list(extra)))


def wos(ut="WOS:1", doi="10.1234/a", title="Example", extra=()):
    lines = ["PT J", "TI " + title, "SO Automatica", "PY 2020", "DT Article"]
    if ut:
        lines.append("UT " + ut)
    if doi:
        lines.append("DI " + doi)
    return WosRecord(tuple(lines + list(extra) + ["ER"]))


class SemanticTests(unittest.TestCase):
    def test_equivalent_core_fields(self):
        a = wos(extra=("AF Smith, John", "   Zhang, Wei", "AU Smith J",
                       "AB Abstract", "TC 0", "DE Control; Learning",
                       "VL 1", "IS 2", "BP 3", "EP 5", "AR 12"))
        b = enw(extra=("%A Smith, John", "%A Zhang, Wei", "%X Abstract",
                       "%= 0", "%K Control", "Learning", "%V 1", "%N 2",
                       "%P 3-5", "%] 12"))
        for record in (a, b):
            self.assertIsInstance(record, Record)
            self.assertEqual(record.authors, ("Smith, John", "Zhang, Wei"))
            self.assertEqual(record.keywords, ("Control", "Learning"))
        for attr in ("title", "journal", "year", "doi", "ut", "abstract",
                     "citations", "document_types", "volume", "issue",
                     "pages", "article_number", "attachments", "cited_references"):
            self.assertEqual(getattr(a, attr), getattr(b, attr), attr)

    def test_missing_zero_and_old_labels(self):
        for record in (wos(), enw(extra=("%[60", "%^ 8", "%Z 42"))):
            self.assertIsNone(record.citations)
            self.assertEqual(record.abstract, "")
            self.assertEqual(record.authors, ())
        self.assertEqual(enw(extra=("%= 0",)).citations, 0)

    def test_wos_author_fallback_and_references(self):
        record = wos(extra=("AU Smith J", "CR Ref 1", "   Ref 2"))
        self.assertEqual(record.authors, ("Smith J",))
        self.assertEqual(record.cited_references, ("Ref 1", "Ref 2"))

    def test_endnote_type_and_journal(self):
        book = EndNoteRecord(("%0 Book", "%B Series title", "%T Book"))
        self.assertEqual(book.journal, "")
        self.assertEqual(book.document_types, ("Book",))
        r = enw(extra=("%9; Early Access",))
        self.assertEqual(r.document_types, ("Article", "Early Access"))


class SharedDedupTests(unittest.TestCase):
    def test_same_doi_case_and_ut(self):
        a = enw()
        b = enw(ut="WOS:2", doi="https://doi.org/10.1234/A", extra=("%X Abstract",))
        result = deduplicate([a, b])
        self.assertEqual(result.unique, [b])
        self.assertEqual(result.duplicates, [a])
        self.assertEqual(len(result.notes), 1)

    def test_conflicts_transitive(self):
        a, b, c = enw(), enw(doi="10.1234/b"), enw(ut="WOS:2", doi="10.1234/b")
        result = deduplicate([a, b, c])
        self.assertEqual(result.unique, [a, b, c])
        self.assertEqual(result.conflicts, [a, b, c])
        self.assertEqual(result.duplicates, [])

    def test_title_conflict(self):
        a, b = enw(), enw(title="Different")
        self.assertEqual(deduplicate([a,b]).conflicts, [a,b])

    def test_missing_ids_and_ut_only(self):
        a, b = enw("", ""), enw("", "")
        self.assertEqual(deduplicate([a,b]).unique, [a,b])
        a, b = enw(doi=""), enw()
        self.assertEqual(deduplicate([a,b]).unique, [b])

    def test_notes_and_attachment_conflict(self):
        a = enw(extra=("%Z My notes",))
        b = enw(extra=("%> C:\\Papers\\a.pdf",))
        result = deduplicate([a,b])
        self.assertEqual(result.unique, [a,b])
        self.assertEqual(result.conflicts, [a,b])
        self.assertIn("Protected data conflict", result.notes[0])

    def test_complete_record_can_be_retained(self):
        a = enw(extra=("%Z My notes",))
        b = enw(extra=("%> C:\\Papers\\a.pdf",))
        c = enw(extra=("%Z My notes", "%> C:\\Papers\\a.pdf", "%X Abstract"))
        result = deduplicate([a,b,c])
        self.assertEqual(result.unique, [c])
        self.assertEqual(result.duplicates, [a,b])

    def test_custom_and_unknown_data_protected(self):
        for tag in ("%3", "%4", "%#", "%=", "%1", "%q", "%<", "%F", "%!", "%^"):
            with self.subTest(tag=tag):
                a = enw(extra=(tag + " one",))
                b = enw(extra=(tag + " two",))
                self.assertEqual(deduplicate([a,b]).conflicts, [a,b])

    def test_exact_note_values_not_substring(self):
        a = enw(extra=("%Z Note",))
        b = enw(extra=("%Z Note with more",))
        self.assertEqual(deduplicate([a,b]).conflicts, [a,b])

    def test_repeated_attachment_subset(self):
        a = enw(extra=("%> C:\\a.pdf",))
        b = enw(extra=("%> C:\\a.pdf", "%> C:\\b.pdf"))
        self.assertEqual(deduplicate([a,b]).unique, [b])

    def test_retraction_conflicting_protected_data(self):
        a = enw(extra=("%Z My notes",))
        b = enw(kind="Retracted Publication")
        result = deduplicate([a,b])
        self.assertEqual(result.conflicts, [a,b])
        self.assertEqual(result.unique, [a,b])
        c = enw(kind="Retracted Publication", extra=("%Z My notes",))
        self.assertEqual(deduplicate([a,c]).unique, [c])

    def test_stable_order_and_no_mutation(self):
        a, b, c = enw(), enw("WOS:2", "10.1234/b"), enw(extra=("%X Abstract",))
        original = [r.raw_lines for r in (a,b,c)]
        result = deduplicate(iter([a,b,c]))
        self.assertEqual(result.unique, [b,c])
        self.assertEqual([r.raw_lines for r in (a,b,c)], original)

    def test_mixed_formats_rejected(self):
        with self.assertRaises(ValueError):
            deduplicate([wos(), enw()])
        self.assertEqual(deduplicate([]).unique, [])
