"""Public records API (V2 development)."""
from .wos import WosRecord, DedupResult, read_wos, write_wos, deduplicate
from .config import Config, load_config, journal_key, normalize_title, journal_display
from .filtering import FilterOptions, FilterResult, filter_wos, filter_records, write_report

from .wos import legacy_citation_score
from .shorts import extract_reference_dois, format_short_record, write_shorts, shorten_wos_records, shorten_records

from .endnote import EndNoteRecord, read_endnote, write_endnote
from .records import (Record, RecordFormat, detect_format, read_records, write_records,
                      remove_fields, RecordStats, record_stats, replace_fields)

from .formatting import (format_records, enrich_records, EnrichmentResult,
                         write_enrichment_report)

from .attachments import (pdf_title_key, build_pdf_index, attach_records,
                          AttachmentResult, write_attachment_outputs)
