"""Automatic format identification and independent readers for WOS/EndNote."""
from dataclasses import dataclass
from enum import Enum
import os
from pathlib import Path
import re
from typing import Protocol, runtime_checkable

from .endnote import EndNoteRecord, read_endnote, write_endnote, remove_endnote_fields, split_tag
from .wos import (TAG as WOS_TAG, WosRecord, normalize_doi, read_wos, write_wos,
                  remove_fields as remove_wos_fields)


@runtime_checkable
class Record(Protocol):
    """Read-only semantic interface; native field APIs remain available."""
    source: Path | None
    line: int

    @property
    def title(self) -> str: ...

    @property
    def short_title(self) -> str: ...

    @property
    def authors(self) -> tuple[str, ...]: ...

    @property
    def journal(self) -> str: ...

    @property
    def year(self) -> int | None: ...

    @property
    def doi(self) -> str: ...

    @property
    def ut(self) -> str: ...

    @property
    def abstract(self) -> str: ...

    @property
    def keywords(self) -> tuple[str, ...]: ...

    @property
    def citations(self) -> int | None: ...

    @property
    def document_types(self) -> tuple[str, ...]: ...

    @property
    def volume(self) -> str: ...

    @property
    def issue(self) -> str: ...

    @property
    def pages(self) -> str: ...

    @property
    def article_number(self) -> str: ...

    @property
    def attachments(self) -> tuple[str, ...]: ...

    @property
    def cited_references(self) -> tuple[str, ...]: ...


class RecordFormat(str, Enum):
    WOS = "wos"
    ENDNOTE = "endnote"


# Only these six distinct semantic fields contribute to identification.
_FIELDS = {
    RecordFormat.WOS: (("TI",), ("AU", "AF"), ("SO",), ("PY",), ("DI",), ("AB",)),
    RecordFormat.ENDNOTE: (("%T",), ("%A",), ("%B",), ("%D",), ("%R",), ("%X",)),
}


def _samples(stream):
    """Yield candidate records in file order; framing only locates boundaries."""
    block = []
    kind = None
    for raw in stream:
        line = raw.rstrip("\r\n")
        entry = split_tag(line)
        if entry and entry[0] == "%0":
            if block:
                yield block
            block, kind = [line], RecordFormat.ENDNOTE
        elif line.startswith("PT ") and kind != RecordFormat.ENDNOTE:
            if block:
                yield block
            block, kind = [line], RecordFormat.WOS
        elif line == "ER" and kind != RecordFormat.ENDNOTE:
            if block:
                yield block
            block, kind = [], None
        elif kind is None and (not line.strip() or line == "EF"
                              or line.startswith(("FN ", "VR "))):
            if block:
                yield block
            block = []
        else:
            block.append(line)
    if block:
        yield block


def _values(lines, fmt):
    values = {}
    tag = None
    for line in lines:
        if fmt == RecordFormat.ENDNOTE:
            entry = split_tag(line)
        else:
            match = WOS_TAG.fullmatch(line)
            entry = match.groups() if match else None
        if entry:
            tag, value = entry
            values.setdefault(tag, []).append(value or "")
        elif tag and (fmt == RecordFormat.ENDNOTE or line.startswith("   ")):
            values[tag][-1] += " " + line.strip()
        else:
            tag = None
    return values


def _score(lines, fmt):
    values = _values(lines, fmt)
    count = 0
    for index, tags in enumerate(_FIELDS[fmt]):
        candidates = [value.strip() for tag in tags for value in values.get(tag, [])]
        if index == 3:  # year
            valid = any(re.fullmatch(r"[0-9]{4}", v) and int(v) > 0 for v in candidates)
        elif index == 4:  # DOI
            valid = any(re.fullmatch(r"10\.[0-9]{4,}/\S+", normalize_doi(v))
                        for v in candidates)
        else:
            valid = any(candidates)
        count += int(valid)
    return count


def detect_format(path):
    """Inspect at most ten candidate references, never using framing as evidence."""
    path = Path(path).resolve()
    checked = 0
    with path.open(encoding="utf-8-sig") as stream:
        for block in _samples(stream):
            checked += 1
            matches = [fmt for fmt in RecordFormat if _score(block, fmt) >= 4]
            if len(matches) > 1:
                raise ValueError(f"{path}: ambiguous format in reference {checked}")
            if matches:
                return matches[0]
            if checked == 10:
                break
    raise ValueError(f"{path}: cannot identify record format after {checked} reference(s)")


def read_records(paths):
    """Read a single file or same-format files; reject mixed input formats."""
    if isinstance(paths, (str, os.PathLike)):
        paths = [paths]
    paths = list(paths)
    if not paths:
        raise ValueError("No input files")
    formats = [detect_format(path) for path in paths]
    if len(set(formats)) != 1:
        raise ValueError("Cannot combine WOS and EndNote files")
    reader = read_wos if formats[0] == RecordFormat.WOS else read_endnote
    return reader(paths)


def format_of_records(records):
    """Return the format of a nonempty homogeneous record collection."""
    fmt = None
    for record in records:
        if isinstance(record, WosRecord):
            current = RecordFormat.WOS
        elif isinstance(record, EndNoteRecord):
            current = RecordFormat.ENDNOTE
        else:
            raise TypeError("Expected WosRecord or EndNoteRecord")
        if fmt is not None and fmt != current:
            raise ValueError("Cannot combine WOS and EndNote records")
        fmt = current
    return fmt


def write_records(records, path, *, record_format=None, inputs=()):
    """Write native format; empty results require the known input format.

    The optional format is for serialization only, not an input override.
    """
    records = list(records)
    fmt = format_of_records(records)
    requested = RecordFormat(record_format) if record_format is not None else None
    if fmt is not None and requested is not None and fmt != requested:
        raise ValueError("Output format does not match records")
    fmt = fmt or requested
    if fmt is None:
        raise ValueError("Empty output requires its source record format")
    writer = write_wos if fmt == RecordFormat.WOS else write_endnote
    writer(records, path, inputs=inputs)


def remove_fields(records, tags):
    """Remove native tags and their continuations without changing the inputs."""
    records = list(records)
    tags = [tags] if isinstance(tags, str) else list(tags)
    fmt = format_of_records(records)
    if fmt == RecordFormat.ENDNOTE or (fmt is None and tags and
                                        all(t.startswith("%") for t in tags)):
        return remove_endnote_fields(records, tags)
    return remove_wos_fields(records, tags)


KEYWORD_FIELDS = frozenset(("title", "abstract", "keywords", "TI", "AB",
                            "DE", "ID", "%T", "%X", "%K"))


def keyword_texts(record, fields):
    """Resolve shared names and native aliases without changing V1 matching.

    DE/ID remain distinct in WOS; EndNote %K has no corresponding distinction.
    """
    if isinstance(record, WosRecord):
        native_keywords = ("DE", "ID")
    elif isinstance(record, EndNoteRecord):
        native_keywords = ("%K",)
    else:
        raise TypeError("Expected WosRecord or EndNoteRecord")
    texts = []
    for name in fields:
        if name in ("title", "TI", "%T"):
            texts.append(record.title)
        elif name in ("abstract", "AB", "%X"):
            texts.append(record.abstract)
        elif name in ("keywords", "%K", "DE", "ID"):
            tags = (name,) if name in native_keywords else native_keywords
            texts.extend(record.text(tag) for tag in tags)
        else:
            raise ValueError(f"Invalid keyword field: {name}")
    return tuple(dict.fromkeys(texts))


@dataclass(frozen=True)
class RecordStats:
    records: int
    missing_doi: int
    missing_ut: int
    with_cr: int
    missing_title: int
    missing_journal: int
    missing_year: int
    missing_abstract: int
    missing_keywords: int
    missing_citations: int
    with_attachments: int
    format: RecordFormat | None


def record_stats(records):
    """Count present/missing metadata; zero citations is not missing."""
    records = list(records)
    fmt = format_of_records(records)
    return RecordStats(
        records=len(records),
        missing_doi=sum(not r.doi for r in records),
        missing_ut=sum(not r.ut for r in records),
        with_cr=sum(bool(r.cited_references) for r in records),
        missing_title=sum(not r.title for r in records),
        missing_journal=sum(not r.journal for r in records),
        missing_year=sum(r.year is None for r in records),
        missing_abstract=sum(not r.abstract for r in records),
        missing_keywords=sum(not r.keywords for r in records),
        missing_citations=sum(r.citations is None for r in records),
        with_attachments=sum(bool(r.attachments) for r in records),
        format=fmt,
    )



def replace_fields(record, replacements):
    """Return a native record with only specified field occurrences replaced.

    Values are strings or sequences of strings (one new tag per value).
    Existing equal occurrences are left untouched. New WOS fields precede ER;
    new EndNote fields follow existing fields. Structural fields are protected.
    """
    fmt = format_of_records([record])
    if fmt == RecordFormat.WOS:
        def tag_of(line):
            match = WOS_TAG.fullmatch(line)
            return match[1] if match else None
        valid = lambda tag: re.fullmatch(r"[A-Z0-9]{2}", tag) and tag not in {
            "FN", "VR", "PT", "ER", "EF"}
    else:
        def tag_of(line):
            entry = split_tag(line)
            return entry[0] if entry else None
        valid = lambda tag: re.fullmatch(r"%[!-~]", tag) and tag != "%0"

    changes = {}
    for tag, value in replacements.items():
        if not valid(tag):
            raise ValueError(f"Cannot replace structural or invalid tag: {tag}")
        values = (value,) if isinstance(value, str) else tuple(value)
        if any(not isinstance(v, str) or any(c in v for c in "\r\n\x00") for v in values):
            raise ValueError(f"Invalid replacement value for {tag}")
        if list(values) != record.fields.get(tag, []):
            changes[tag] = values
    if not changes:
        return record

    lines = []
    seen = set()
    skip = False
    for line in record.raw_lines:
        tag = tag_of(line)
        if tag is not None:
            skip = tag in changes
            if skip and tag not in seen:
                lines.extend(f"{tag} {v}" for v in changes[tag])
                seen.add(tag)
            if fmt == RecordFormat.WOS and tag == "ER":
                for missing, values in changes.items():
                    if missing not in seen:
                        lines.extend(f"{missing} {v}" for v in values)
                        seen.add(missing)
        if not skip:
            lines.append(line)
    if fmt == RecordFormat.ENDNOTE:
        for tag, values in changes.items():
            if tag not in seen:
                lines.extend(f"{tag} {v}" for v in values)
    return type(record)(tuple(lines), record.source, record.line)
