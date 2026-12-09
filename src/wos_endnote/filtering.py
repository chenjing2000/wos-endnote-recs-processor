"""Deterministic selection, review and exclusion without rewriting source fields."""
from dataclasses import dataclass, field, asdict
from datetime import date
from collections import Counter
import re
import math
import json
import unicodedata
from .config import journal_key
from .records import RecordFormat, format_of_records, keyword_texts, KEYWORD_FIELDS
from .wos import atomic_text, check_outputs, legacy_citation_score


@dataclass
class FilterOptions:
    journal_groups: tuple[str, ...] = ()
    exclude_groups: tuple[str, ...] = ()
    journals: tuple[str, ...] = ()
    exclude_journals: tuple[str, ...] = ()
    quartiles: tuple[int, ...] = ()
    min_impact_factor: float | None = None
    max_impact_factor: float | None = None
    min_year: int | None = None
    max_year: int | None = None
    min_citations: int | None = None
    min_legacy_citation_score: float | None = None
    include_words: tuple[str, ...] = ()
    exclude_words: tuple[str, ...] = ()
    include_fields: tuple[str, ...] = ("TI", "AB", "DE", "ID")
    exclude_fields: tuple[str, ...] = ("TI",)
    ignore_a: str = "review"
    ignore_b: str = "keep"
    ignore_c: str = "keep"
    missing_jcr: str = "keep"
    document_types: tuple[str, ...] = ()
    exclude_retracted: bool = True
    reference_date: date = field(default_factory=date.today)

    def validate(self):
        for name in ("ignore_a", "ignore_b", "ignore_c", "missing_jcr"):
            if getattr(self, name) not in ("keep", "review", "exclude", "off"):
                raise ValueError(f"Invalid action: {name}")
        if self.missing_jcr == "off":
            raise ValueError("missing_jcr must be keep, review or exclude")
        if (set(self.journal_groups) | set(self.exclude_groups)) - {"A","B","C"}:
            raise ValueError("Journal groups must be A, B or C")
        if set(self.quartiles) - {1,2,3,4}:
            raise ValueError("Quartiles must be 1..4")
        for key in ("min_year","max_year","min_citations","min_legacy_citation_score",
                    "min_impact_factor","max_impact_factor"):
            val = getattr(self,key)
            if val is not None and (not math.isfinite(val) or val < 0):
                raise ValueError(f"Invalid {key}")
        for lo,hi in ((self.min_year,self.max_year),(self.min_impact_factor,self.max_impact_factor)):
            if lo is not None and hi is not None and lo > hi:
                raise ValueError("Minimum exceeds maximum")
        for tags in (self.include_fields,self.exclude_fields):
            if not tags or set(tags) - KEYWORD_FIELDS:
                raise ValueError("Keyword fields must be title, abstract, keywords, TI, AB, DE, ID, %T, %X or %K")


def normalize_text(s):
    s = unicodedata.normalize("NFKC", s).casefold()
    return " ".join(re.sub(r"[\u2010-\u2015-]", " ", s).split())


def compile_words(words):
    result = []
    for word in words:
        word = word.strip()
        prefix = word.endswith("*")
        term = normalize_text(word[:-1] if prefix else word)
        if not term:
            raise ValueError("Empty keyword")
        result.append((word, re.compile(r"(?<!\w)" + re.escape(term) +
                      (r"\w*" if prefix else "") + r"(?!\w)")))
    return result


def hits(patterns, texts):
    return [word for word, pattern in patterns if any(pattern.search(t) for t in texts)]


@dataclass
class FilterResult:
    selected: list = field(default_factory=list)
    review: list = field(default_factory=list)
    excluded: list = field(default_factory=list)
    decisions: list = field(default_factory=list)
    options: FilterOptions | None = None
    jcr_year: int = 2025
    jcr_loaded: bool = False
    config_paths: tuple = ()
    record_format: RecordFormat | None = None


def check_journal(r, options, config, allowed_journals, denied_journals, uses_jcr, action, require, reject):
    key = journal_key(r.journal)
    group = config.journals.get(key)
    metrics = config.metrics.get(key)
    if options.journal_groups and group not in options.journal_groups:
        reject.append("journal group not selected")
    if group in options.exclude_groups or key in denied_journals:
        reject.append("excluded journal/group")
    if allowed_journals and key not in allowed_journals:
        reject.append("journal not selected")
    if metrics is None:
        action(options.missing_jcr if uses_jcr else "keep",
               "JCR journal missing" if config.jcr_loaded else "JCR file missing")
    else:
        impact, q = metrics
        require(impact,options.min_impact_factor,options.max_impact_factor,"JIF")
        if options.quartiles and q not in options.quartiles:
            reject.append("JCR quartile not selected")
    return group, metrics


def check_citations(r, options, require):
    py, tc = r.year, r.citations
    require(py,options.min_year,options.max_year,"PY")
    require(tc,options.min_citations,None,"TC")
    require(legacy_citation_score(tc,py,options.reference_date),
            options.min_legacy_citation_score,None,"legacy citation score")


def check_keywords(r, options, include, exclude, ignores, action, reject, review):
    title = normalize_text(r.title)
    for g in "abc":
        matched = hits(ignores[g],[title])
        if matched:
            action(getattr(options,"ignore_"+g),f"ignore.{g}: "+", ".join(matched))
    inclusion_texts = keyword_texts(r, options.include_fields)
    included = hits(include, [normalize_text(t) for t in inclusion_texts])
    if include and not included:
        if not any(inclusion_texts):
            review.append("missing inclusion fields")
        else:
            reject.append("no inclusion keyword")
    matched = hits(exclude, [normalize_text(t) for t in keyword_texts(r, options.exclude_fields)])
    if matched:
        reject.append("excluded keyword: "+", ".join(matched))


def filter_records(records, options, config, *, conflicts=()):
    """Apply identical selection rules to one native record format."""
    options.validate()
    records = list(records)
    fmt = format_of_records(records)
    result = FilterResult(options=options, jcr_year=config.jcr_year,
                          jcr_loaded=config.jcr_loaded, config_paths=config.source_paths,
                          record_format=fmt)
    conflict_ids = {id(r) for r in conflicts}
    include = compile_words(options.include_words)
    exclude = compile_words(options.exclude_words)
    ignores = {g:compile_words(config.words[g]) for g in "abc"}
    allowed_journals = {journal_key(j) for j in options.journals}
    denied_journals = {journal_key(j) for j in options.exclude_journals}
    uses_jcr = bool(options.quartiles or options.min_impact_factor is not None
                    or options.max_impact_factor is not None)
    for r in records:
        reject, review, flags = [], [], []
        def action(mode, reason):
            if mode == "exclude":
                reject.append(reason)
            elif mode == "review":
                review.append(reason)
            elif mode == "keep":
                flags.append(reason)
        def require(value, low, high, label):
            if low is None and high is None:
                return
            if value is None:
                review.append("missing "+label)
            elif (low is not None and value < low) or (high is not None and value > high):
                reject.append(label+" outside range")

        group, metrics = check_journal(r, options, config, allowed_journals,
                                       denied_journals, uses_jcr, action, require, reject)
        check_citations(r, options, require)
        types = {t.strip().casefold() for t in r.document_types if t.strip()}
        if options.exclude_retracted and "retracted publication" in types:
            reject.append("retracted publication")
        if options.document_types:
            if not types:
                review.append("missing DT")
            elif not types.intersection(t.casefold() for t in options.document_types):
                reject.append("document type not selected")
        check_keywords(r, options, include, exclude, ignores, action, reject, review)
        if id(r) in conflict_ids:
            review.append("DOI/UT identity conflict")
        for tag, value in (("DI", r.doi), ("UT", r.ut), ("AB", r.abstract)):
            if not value:
                flags.append("missing "+tag)
        status = "excluded" if reject else "review" if review else "selected"
        getattr(result,status).append(r)
        result.decisions.append((r,status,reject+review+flags,group,metrics))
    return result


# Preserve the existing public API and WOS report conventions.
filter_wos = filter_records


def write_report(result, path, *, duplicates=(), notes=(), inputs=()):
    duplicates = list(duplicates)
    check_outputs([path],[*inputs,*result.config_paths,*(r.source for r,*_ in result.decisions),
                          *(r.source for r in duplicates)])
    counts = Counter(status for _,status,*_ in result.decisions)
    fmt = result.record_format or format_of_records(duplicates)
    label = "EndNote" if fmt == RecordFormat.ENDNOTE else "WOS"
    lines = [f"{label} processing report",
             f"JCR data year: {result.jcr_year}; file loaded: {result.jcr_loaded}",
             "Options: "+json.dumps(asdict(result.options),default=str,ensure_ascii=False,sort_keys=True),
             f"Input: {len(result.decisions)+len(duplicates)}",
             f"Selected: {counts['selected']}", f"Review: {counts['review']}",
             f"Excluded: {counts['excluded']}", f"Duplicates: {len(duplicates)}",
             f"JCR matched: {sum(m is not None for _,_,_,_,m in result.decisions)}",
             f"JCR missing: {sum(m is None for _,_,_,_,m in result.decisions)}",
             *notes, ""]
    for r,status,reasons,group,metrics in result.decisions:
        lines.append(f"{status.upper()} | {r.source}:{r.line} | {r.ut} | "
                     f"{r.doi} | {r.title} | group={group}; JCR={metrics} | "
                     +"; ".join(reasons))
    for r in duplicates:
        lines.append(f"DUPLICATE | {r.source}:{r.line} | {r.ut} | {r.doi} | {r.title}")
    atomic_text(path,"\n".join(lines)+"\n")
