"""Automatic format identification and independent readers for WOS/EndNote."""
from enum import Enum
import os
from pathlib import Path
import re
from typing import Protocol, runtime_checkable

from .endnote import read_endnote, split_tag
from .wos import TAG as WOS_TAG, normalize_doi, read_wos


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
