"""Convert WOS and EndNote records to the legacy four-line display format, without screening."""
from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re

from .config import journal_key, load_config, normalize_title, journal_display
from .records import read_records, format_of_records
from .wos import atomic_text, check_outputs, legacy_citation_score, read_wos

# Match the legacy explicit DOI marker; do not infer identifiers from other text.
REFERENCE_DOI = re.compile(r"\bDOI\s*:?\s*(?:https?://(?:dx\.)?doi\.org/)?(10\.\d{4,9}/\S+)", re.I)



def extract_reference_dois(record):
    """Preserve DOI spelling and order, including repeated references."""
    return [doi for reference in record.cited_references
            for doi in REFERENCE_DOI.findall(reference)]


def first_author(record):
    return next(iter(record.authors), "")


def display_text(value):
    return " ".join(value.split())


def format_short_record(record, config, reference_date=None):
    """Return exactly four CRLF-terminated lines, even for missing fields."""
    author = display_text(first_author(record))
    title = normalize_title(display_text(record.title), config)
    journal = journal_display(record.journal)
    year = str(record.year) if record.year is not None else ""
    metric = config.metrics.get(journal_key(record.journal))
    impact, quartile = ("", "") if metric is None else (str(metric[0]), str(metric[1]))
    score = legacy_citation_score(record.citations, record.year, reference_date)
    citations = "" if score is None else str(score)
    doi = display_text(record.doi)
    head = f"[x] {author}. {title}. {journal}. [{year} {impact} {quartile} {citations}]. doi {doi}"
    return head + "\r\n" + "; ".join(extract_reference_dois(record)) + "\r\n\r\n\r\n"


@dataclass(frozen=True)
class ShortsResult:
    path: Path
    records: int
    missing_cr: int
    missing_jcr: int


def write_shorts(records, output_path, config, reference_date=None, *, inputs=()):
    records = list(records)
    format_of_records(records)
    output_path = Path(output_path)
    check_outputs([output_path], [*inputs, *config.source_paths, *(r.source for r in records)])
    reference_date = reference_date or date.today()
    atomic_text(output_path, "".join(format_short_record(r, config, reference_date)
                                     for r in records))
    return ShortsResult(output_path, len(records),
                        sum(not r.cited_references for r in records),
                        sum(journal_key(r.journal) not in config.metrics for r in records))


def shorten_wos_records(input_path, output_path=None, config=None, reference_date=None):
    """Convert a single WOS file; default output is beside that file."""
    input_path = Path(input_path).resolve()
    if output_path is None:
        output_path = input_path.with_name(input_path.stem + "-shorts.txt")
    if config is None:
        config = load_config("data")
    return write_shorts(read_wos(input_path), output_path, config, reference_date,
                        inputs=[input_path])


def shorten_records(input_path, output_path=None, config=None, reference_date=None):
    """Convert one automatically identified native records file."""
    input_path = Path(input_path).resolve()
    if output_path is None:
        output_path = input_path.with_name(input_path.stem + "-shorts.txt")
    if config is None:
        config = load_config("data")
    return write_shorts(read_records(input_path), output_path, config, reference_date,
                        inputs=[input_path])
