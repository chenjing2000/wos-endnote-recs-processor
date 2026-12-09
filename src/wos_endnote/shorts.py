"""Convert WOS records to the legacy four-line display format, without screening."""
from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re

from .config import journal_key, load_config, normalize_title
from .wos import atomic_text, check_outputs, legacy_citation_score, read_wos

# Match the legacy explicit DOI marker; do not infer identifiers from other text.
REFERENCE_DOI = re.compile(r"\bDOI\s*:?\s*(?:https?://(?:dx\.)?doi\.org/)?(10\.\d{4,9}/\S+)", re.I)
JOURNAL_WORDS = {w.casefold(): w for w in
                 "and for in of on the with ACM AIAA ASME CAA ESAIM IEEE IET I II III IV IMA ISA SIAM".split()}


def extract_reference_dois(record):
    """Preserve DOI spelling and order, including repeated references."""
    return [doi for reference in record.fields.get("CR", ())
            for doi in REFERENCE_DOI.findall(reference)]


def journal_display(name):
    return " ".join(re.sub(r"[^\W_]+",
                           lambda m: JOURNAL_WORDS.get(m[0].casefold(), m[0].capitalize()),
                           w) for w in name.split())


def first_author(record):
    for tag in ("AF", "AU"):
        for value in record.fields.get(tag, []):
            if value.strip():
                return value.strip()
    return ""


def display_text(value):
    return " ".join(value.split())


def format_short_record(record, config, reference_date=None):
    """Return exactly four CRLF-terminated lines, even for missing fields."""
    author = display_text(first_author(record))
    title = normalize_title(display_text(record.text("TI")), config)
    journal = journal_display(record.text("SO"))
    year = record.text("PY") if record.integer("PY") is not None else ""
    metric = config.metrics.get(journal_key(record.text("SO")))
    impact, quartile = ("", "") if metric is None else (str(metric[0]), str(metric[1]))
    score = legacy_citation_score(record.integer("TC"), record.integer("PY"), reference_date)
    citations = "" if score is None else str(score)
    doi = record.text("DI")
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
    output_path = Path(output_path)
    check_outputs([output_path], [*inputs, *config.source_paths, *(r.source for r in records)])
    reference_date = reference_date or date.today()
    atomic_text(output_path, "".join(format_short_record(r, config, reference_date)
                                     for r in records))
    return ShortsResult(output_path, len(records),
                        sum(not r.text("CR") for r in records),
                        sum(journal_key(r.text("SO")) not in config.metrics for r in records))


def shorten_wos_records(input_path, output_path=None, config=None, reference_date=None):
    """Convert a single WOS file; default output is beside that file."""
    input_path = Path(input_path).resolve()
    if output_path is None:
        output_path = input_path.with_name(input_path.stem + "-shorts.txt")
    if config is None:
        config = load_config("data")
    return write_shorts(read_wos(input_path), output_path, config, reference_date,
                        inputs=[input_path])
