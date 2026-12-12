"""Exact title-based PDF attachment association. Never modify PDF files."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import os
from pathlib import Path
import stat
import unicodedata

from .deduplication import identity_values, title_key, usable_doi
from .records import RecordFormat, format_of_records, replace_fields, write_records
from .wos import atomic_text, check_outputs


# Ordinary punctuation is a separator, not silently discarded. Preserve
# mathematical operators and symbols, including +, =, /, *, ^, %, and U+2212.
_SEPARATORS = frozenset("_-.,:;!?\"'‘’“”()[]{}…‐‑‒–—―")


def pdf_title_key(value):
    """Only normalize spelling representation, case, separators and spacing."""
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join("".join(" " if c in _SEPARATORS else c for c in value).split())


@dataclass
class PdfIndex:
    root: Path
    recursive: bool
    by_title: dict
    files: tuple
    issues: tuple


def _path_sort(path):
    value = str(path)
    return value.casefold(), value


def _safe_attachment_path(path):
    value = str(path)
    return (len(value.splitlines()) == 1 and
            not any(unicodedata.category(c) in ("Cc", "Cs") for c in value))


def build_pdf_index(pdf_dir, *, recursive=False):
    """Scan the explicit root once; do not follow child symlinks/reparse points."""
    root = Path(pdf_dir).resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"PDF directory is not a directory: {root}")
    by_title = defaultdict(list)
    files, issues = [], []
    pending = [root]
    seen_dirs = set()
    while pending:
        folder = pending.pop()
        try:
            metadata = folder.stat()
            identity = (metadata.st_dev, metadata.st_ino)
            if metadata.st_ino and identity in seen_dirs:
                issues.append((folder, "skipped repeated directory identity"))
                continue
            if metadata.st_ino:
                seen_dirs.add(identity)
            with os.scandir(folder) as stream:
                entries = sorted(stream, key=lambda e: (e.name.casefold(), e.name))
        except OSError as exc:
            if folder == root:
                raise
            issues.append((folder, f"cannot scan directory: {exc}"))
            continue
        for entry in entries:
            path = Path(entry.path)
            try:
                meta = entry.stat(follow_symlinks=False)
                if (stat.S_ISLNK(meta.st_mode) or
                        getattr(meta, "st_file_attributes", 0) &
                        getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)):
                    issues.append((path, "skipped symlink or reparse point"))
                    continue
                if stat.S_ISDIR(meta.st_mode):
                    if recursive:
                        pending.append(path)
                    continue
                if not stat.S_ISREG(meta.st_mode) or path.suffix.casefold() != ".pdf":
                    continue
                files.append(path)
                if not _safe_attachment_path(path):
                    issues.append((path, "unsafe attachment path; skipped"))
                    continue
                key = pdf_title_key(path.stem)
                if key:
                    by_title[key].append(path)
                else:
                    issues.append((path, "empty normalized PDF filename; skipped"))
            except OSError as exc:
                issues.append((path, f"cannot inspect entry: {exc}"))
    return PdfIndex(root, bool(recursive),
                    {k: tuple(sorted(v, key=_path_sort)) for k, v in by_title.items()},
                    tuple(sorted(files, key=_path_sort)),
                    tuple(sorted(issues, key=lambda x: (_path_sort(x[0]), x[1]))))


def _same_identity(records):
    """Multiple same-key references need a shared explicit identifier.

    A common DOI permits differing UT only under the existing same-title rule.
    A common UT permits missing DOI, but not conflicting nonempty DOI values.
    """
    values = [identity_values(r) for r in records]
    if any(len(dois) > 1 or len(uts) > 1 for dois, uts in values):
        return False
    if len(records) == 1:
        return True
    if len({title_key(r.title) for r in records}) != 1:
        return False
    dois = [next(iter(d), "") for d, _ in values]
    uts = [next(iter(u), "") for _, u in values]
    if len(set(dois) - {""}) > 1:
        return False
    return ((all(usable_doi(v) for v in dois) and len(set(dois)) == 1) or
            (all(uts) and len(set(uts)) == 1))


@dataclass(frozen=True)
class AttachmentDecision:
    record: object
    status: str
    paths: tuple = ()
    reason: str = ""


@dataclass
class AttachmentResult:
    records: list
    decisions: list
    index: PdfIndex

    @property
    def counts(self):
        return Counter(d.status for d in self.decisions)

    @property
    def matched(self):
        return self.counts["matched"]

    @property
    def added_attachments(self):
        return sum(len(d.paths) for d in self.decisions if d.status == "matched")


def attach_records(records, pdf_dir, *, recursive=False):
    """Associate all exactly matching paths only for records without attachments."""
    records = list(records)
    if format_of_records(records) == RecordFormat.WOS:
        raise ValueError("PDF attachments require EndNote records")
    index = build_pdf_index(pdf_dir, recursive=recursive)
    groups = defaultdict(list)
    keys = []
    for record in records:
        values = record.fields.get("%T", ())
        key = pdf_title_key(record.title) if len(values) == 1 else ""
        keys.append(key)
        # Repeated titles cannot be matched, but can make other candidates ambiguous.
        for candidate in {pdf_title_key(v) for v in values if v.strip()} - {""}:
            groups[candidate].append(record)
    ambiguous = {key for key, group in groups.items()
                 if key in index.by_title and (any(len(r.fields.get("%T", ())) != 1 for r in group)
                    or not _same_identity(group))}
    result = AttachmentResult([], [], index)
    for record, key in zip(records, keys):
        output = record
        paths = ()
        reason = ""
        if record.attachments:
            status = "existing"
        elif len(record.fields.get("%T", ())) > 1:
            status, reason = "conflict", "multiple Title fields"
        elif not key:
            status, reason = "unmatched", "missing or empty normalized title"
        elif key in ambiguous:
            status, reason = "conflict", "normalized title shared by ambiguous identities"
            paths = index.by_title[key]
        elif key not in index.by_title:
            status, reason = "unmatched", "no exact PDF filename match"
        else:
            paths = index.by_title[key]
            output = replace_fields(record, {"%>": tuple(str(p) for p in paths)})
            status = "matched"
        result.records.append(output)
        result.decisions.append(AttachmentDecision(output, status, paths, reason))
    return result


def _report_text(result):
    counts = result.counts
    lines = [
        "PDF attachment report",
        f"PDF directory: {result.index.root}",
        f"Recursive: {result.index.recursive}",
        f"Scanned PDFs: {len(result.index.files)}",
        f"Input: {len(result.records)}",
        f"Matched: {counts['matched']}",
        f"Added attachments: {result.added_attachments}",
        f"Existing attachments skipped: {counts['existing']}",
        f"Unmatched: {counts['unmatched']}",
        f"Conflicts: {counts['conflict']}",
        f"Scan issues: {len(result.index.issues)}",
        "",
    ]
    if result.index.issues:
        lines.append("WARNING: search may be incomplete; review scan issues.")
        lines.extend(f"SCAN | {str(path)!r} | {reason}" for path, reason in result.index.issues)
    for decision in result.decisions:
        r = decision.record
        lines.append(f"{decision.status.upper()} | {r.source}:{r.line} | "
                     f"{r.ut} | {r.doi} | {r.title} | {decision.reason}")
        lines.extend(f"  {p}" for p in decision.paths)
    # POSIX can contain undecodable filename bytes represented as surrogates.
    # Reports must remain writable even for those skipped paths.
    return ("\n".join(lines) + "\n").encode("utf-8", "backslashreplace").decode("utf-8")


def write_attachment_outputs(result, output_path, report_path, *, inputs=()):
    """Check both outputs together before writing; protect sources and PDFs."""
    for path in (output_path, report_path):
        path = Path(path)
        if path.suffix.casefold() == ".pdf" or path.resolve().suffix.casefold() == ".pdf":
            raise ValueError(f"Output must not be a PDF path: {path}")
    protected = [*inputs, *(r.source for r in result.records), *result.index.files]
    check_outputs([output_path, report_path], protected)
    write_records(result.records, output_path, record_format=RecordFormat.ENDNOTE,
                  inputs=protected)
    atomic_text(report_path, _report_text(result))
