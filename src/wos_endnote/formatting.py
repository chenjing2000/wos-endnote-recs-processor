"""Explicit title/journal normalization and local journal metric enrichment."""
from dataclasses import dataclass
from datetime import date

from .config import journal_display, journal_key, normalize_title
from .records import RecordFormat, format_of_records, replace_fields
from .wos import atomic_text, check_outputs, legacy_citation_score


def _single_value(record, tag):
    # Repeated WOS entries and continuation lines share the same list; use
    # native record text for WOS. EndNote repeated scalar occurrences may
    # contain distinct user values: leave those untouched.
    if tag.startswith("%"):
        if len(record.fields.get(tag, ())) > 1:
            return None
    elif sum(line[:2] == tag and not line.startswith("   ")
             for line in record.raw_lines) > 1:
        return None
    return record.text(tag)


def format_records(records, config, *, title=True, journal=True):
    """Normalize names explicitly, without changing other fields."""
    records = list(records)
    fmt = format_of_records(records)
    endnote = fmt == RecordFormat.ENDNOTE
    title_tag, journal_tag = ("%T", "%B") if endnote else ("TI", "SO")
    result = []
    for record in records:
        changes = {}
        original_title = _single_value(record, title_tag)
        if title and original_title:
            value = normalize_title(original_title, config)
            if value != original_title:
                changes[title_tag] = value
            if endnote:
                short = _single_value(record, "%!")
                if short is not None and (not short or short == original_title):
                    if short != value:
                        changes["%!"] = value
        original_journal = _single_value(record, journal_tag)
        if journal and record.journal and original_journal:
            value = journal_display(original_journal)
            if value != original_journal:
                changes[journal_tag] = value
        result.append(replace_fields(record, changes))
    return result


@dataclass
class EnrichmentResult:
    records: list
    decisions: list
    jcr_year: int
    reference_date: date
    config_paths: tuple

    @property
    def matched(self):
        return sum(jcr == "matched" for _, jcr, _ in self.decisions)

    @property
    def missing(self):
        return sum(jcr == "unmatched" for _, jcr, _ in self.decisions)

    @property
    def not_applicable(self):
        return sum(jcr == "not applicable" for _, jcr, _ in self.decisions)

    @property
    def aac_calculated(self):
        return sum(aac == "calculated" for _, _, aac in self.decisions)

    @property
    def aac_missing(self):
        return sum(aac == "unrefreshed" for _, _, aac in self.decisions)


def enrich_records(records, config, reference_date=None):
    """Refresh JCR values from the supplied current config and EndNote AAC.

    WOS writes IF/JQ only. The caller loads config afresh for each run.
    Never infer old indicator meanings or overwrite an unmatched stored value.
    """
    if not config.jcr_loaded or not config.metrics:
        raise ValueError("JCRZKY.txt is missing or has no journal metrics")
    records = list(records)
    fmt = format_of_records(records)
    reference_date = reference_date or date.today()
    result = EnrichmentResult([], [], config.jcr_year, reference_date,
                              config.source_paths)
    endnote = fmt == RecordFormat.ENDNOTE
    for record in records:
        changes = {}
        if endnote and record.text("%0").casefold() != "journal article":
            # Other EndNote reference types assign different meanings to Custom
            # fields. Never overwrite those fields with journal indicators.
            jcr, aac = "not applicable", "not applicable"
        else:
            metric = config.metrics.get(journal_key(record.journal))
            jcr = "matched" if metric is not None else "unmatched"
            if metric is not None:
                impact, quartile = metric
                tags = ("%3", "%4") if endnote else ("IF", "JQ")
                changes.update(zip(tags, (str(impact), str(quartile))))
            aac = "not applicable"
            if endnote:
                score = legacy_citation_score(record.citations, record.year,
                                              reference_date)
                aac = "calculated" if score is not None else "unrefreshed"
                if score is not None:
                    changes["%#"] = str(score)
        output = replace_fields(record, changes)
        result.records.append(output)
        result.decisions.append((output, jcr, aac))
    return result


def write_enrichment_report(result, path, *, inputs=()):
    """Write a separate report without modifying source or config files."""
    check_outputs([path], [*inputs, *result.config_paths,
                           *(r.source for r in result.records)])
    lines = [
        "Records enrichment report",
        f"JCR data year: {result.jcr_year}",
        f"Reference date: {result.reference_date.isoformat()}",
        f"Input: {len(result.records)}",
        f"JCR matched: {result.matched}",
        f"JCR unmatched (stored values unrefreshed): {result.missing}",
        f"JCR not applicable: {result.not_applicable}",
        f"AAC calculated: {result.aac_calculated}",
        f"AAC unrefreshed: {result.aac_missing}",
        "",
    ]
    for record, jcr, aac in result.decisions:
        lines.append(f"{record.source}:{record.line} | {record.doi} | {record.title}"
                     f" | JCR={jcr}; AAC={aac}")
    atomic_text(path, "\n".join(lines) + "\n")
