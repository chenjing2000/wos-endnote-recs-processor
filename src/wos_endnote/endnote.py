"""Loss-preserving EndNote Tagged records (project V2 format)."""
from dataclasses import dataclass, field
import os
from pathlib import Path
import re

from .wos import WosRecord, atomic_text, check_outputs

# EndNote tags are '%' followed by one printable non-space ASCII character.
# Some real exports omit the space (e.g. %[17) or use %9; Early Access.
TAG = re.compile(r"^(%[!-~])(.*)$")


def split_tag(line):
    match = TAG.fullmatch(line)
    if match is None:
        return None
    tag, value = match.groups()
    if tag == "%9":
        value = value.lstrip().removeprefix(";")
    return tag, value.lstrip(" \t")


def _reject_embedded_wos(lines, source, start):
    """Fail closed on an actual WOS record embedded in a Tagged record."""
    candidate = None
    for index, line in enumerate(lines):
        if line.startswith("PT "):
            candidate = index
        elif line == "ER" and candidate is not None:
            try:
                WosRecord(tuple(lines[candidate:index + 1]), source, start + candidate)
            except ValueError:
                candidate = None
            else:
                raise ValueError(f"{source}:{start + candidate}: mixed WOS/EndNote records")
        elif candidate is not None and not line.strip():
            candidate = None


@dataclass
class EndNoteRecord:
    raw_lines: tuple[str, ...]
    source: Path | None = None
    line: int = 0
    fields: dict[str, list[str]] = field(init=False)

    def __post_init__(self):
        self.raw_lines = tuple(self.raw_lines)
        first = split_tag(self.raw_lines[0]) if self.raw_lines else None
        if not first or first[0] != "%0" or not first[1].strip():
            raise ValueError(f"{self.source}:{self.line}: expected nonempty %0 reference type")
        self.fields = {}
        tag = None
        for index, line in enumerate(self.raw_lines):
            if any(c in line for c in ("\r", "\n", "\x00")):
                raise ValueError(f"{self.source}:{self.line + index}: invalid embedded control character")
            entry = split_tag(line)
            if entry:
                tag, value = entry
                if tag == "%0" and index:
                    raise ValueError(f"{self.source}:{self.line + index}: unexpected %0")
                self.fields.setdefault(tag, []).append(value)
            else:
                self.fields[tag][-1] += "\n" + line
        if len(self.fields) == 1:
            raise ValueError(f"{self.source}:{self.line}: reference has no data fields")
        _reject_embedded_wos(self.raw_lines, self.source, self.line)

    def text(self, tag):
        return " ".join(" ".join(v.splitlines()) for v in self.fields.get(tag, [])).strip()

    def integer(self, tag):
        value = self.text(tag)
        return int(value) if re.fullmatch(r"[0-9]+", value) else None

    @property
    def attachments(self):
        return tuple(line.strip() for value in self.fields.get("%>", [])
                     for line in value.splitlines() if line.strip())


def read_endnote(paths):
    """Read one or more UTF-8 Tagged files; retain field order and continuations."""
    if isinstance(paths, (str, os.PathLike)):
        paths = [paths]
    records = []
    for path in paths:
        path = Path(path).resolve()
        block = []
        start = 0
        with path.open(encoding="utf-8-sig") as stream:
            for number, raw in enumerate(stream, 1):
                line = raw.rstrip("\r\n")
                entry = split_tag(line)
                if entry and entry[0] == "%0":
                    if block:
                        while block and not block[-1].strip():
                            block.pop()
                        records.append(EndNoteRecord(tuple(block), path, start))
                    block, start = [line], number
                elif block:
                    block.append(line)
                elif line.strip():
                    raise ValueError(f"{path}:{number}: data before first %0")
        if block:
            while block and not block[-1].strip():
                block.pop()
            records.append(EndNoteRecord(tuple(block), path, start))
    return records


def endnote_text(records):
    """Serialize field lines with CRLF and one blank separator per reference."""
    return "".join("\r\n".join(r.raw_lines) + "\r\n\r\n" for r in records)


def write_endnote(records, path, *, inputs=()):
    records = list(records)
    if not all(isinstance(r, EndNoteRecord) for r in records):
        raise ValueError("Expected EndNoteRecord objects")
    check_outputs([path], [*inputs, *(r.source for r in records)])
    atomic_text(path, endnote_text(records), "utf-8-sig")
