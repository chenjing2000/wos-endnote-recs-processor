# V1 design

Scope: WOS plain-text records and generation-only legacy shorts display files. No shorts parsing, citation network or EndNote Tagged processing.
Use original record lines for output; normalize only comparison keys.
Input UTF-8 with optional BOM; output UTF-8 BOM and CRLF. Require FN, VR 1.0, PT, ER, EF. Preserve unknown tags and continuation lines.
Group A/B/C and JCR quartiles are independent. JCR 2025 is local user data, not distributed here. Missing JCR defaults to keep and flag. Ignore A defaults to review; B/C flags only. Explicit exclusions override review. Keyword matches use whole words/phrases, explicit trailing * for prefixes.
Duplicate identity: normalized DOI or UT; contradictory identifiers or differing titles for same DOI are retained for review. Select a complete original record, not merged fields. Keep source files intact.
Historical citation score: reference year + 1 + (month > 10) minus PY; if gap > 2, TC/gap rounded to one decimal, otherwise TC. No change to TC.
Python API and CLI share code. Standard library at runtime.

Default output follows input directory; explicit output paths retain standard CLI semantics. Shorts conversion is independent of screening, uses shared historical citation score and local JCR lookup, and writes four CRLF lines per record without BOM. No metrics added to WOS fields.
