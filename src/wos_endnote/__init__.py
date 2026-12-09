"""Public WOS records API."""
from .wos import WosRecord, DedupResult, read_wos, write_wos, deduplicate, remove_fields
from .config import Config, load_config, journal_key, normalize_title
from .filtering import FilterOptions, FilterResult, filter_wos, legacy_citation_score, write_report
