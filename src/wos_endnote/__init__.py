"""Public records API (V2 development)."""
from .wos import WosRecord, DedupResult, read_wos, write_wos, deduplicate, remove_fields
from .config import Config, load_config, journal_key, normalize_title
from .filtering import FilterOptions, FilterResult, filter_wos, write_report

from .wos import legacy_citation_score
from .shorts import extract_reference_dois, format_short_record, write_shorts, shorten_wos_records

from .endnote import EndNoteRecord, read_endnote, write_endnote
from .records import Record, RecordFormat, detect_format, read_records
