"""Loss-preserving Web of Science plain-text records."""
from dataclasses import dataclass, field
from pathlib import Path
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import re
import os
import tempfile
import unicodedata

TAG = re.compile(r"^([A-Z0-9]{2})(?: (.*))?$")
PROTECTED = {"FN", "VR", "PT", "ER", "EF"}


@dataclass
class WosRecord:
    raw_lines: tuple[str, ...]
    source: Path | None = None
    line: int = 0
    fields: dict[str, list[str]] = field(init=False)

    def __post_init__(self):
        self.raw_lines = tuple(self.raw_lines)
        self.fields = {}
        tag = None
        if (not self.raw_lines or not self.raw_lines[0].startswith("PT ")
                or self.raw_lines[-1] != "ER"):
            raise ValueError("Record must start with PT and end with ER")
        for index, line in enumerate(self.raw_lines):
            if "\r" in line or "\n" in line or "\x00" in line:
                raise ValueError(f"{self.source}:{self.line+index}: invalid embedded control character")
            if line.startswith("   ") and tag and tag not in PROTECTED:
                self.fields[tag].append(line[3:])
                continue
            match = TAG.fullmatch(line)
            if not match:
                raise ValueError(f"{self.source}:{self.line+index}: invalid record line")
            tag, value = match.groups()
            if tag in PROTECTED and not (
                tag == "PT" and index == 0 or
                tag == "ER" and index == len(self.raw_lines)-1
            ):
                raise ValueError(f"{self.source}:{self.line+index}: unexpected {tag}")
            self.fields.setdefault(tag, []).append(value or "")

    def text(self, tag):
        return " ".join(self.fields.get(tag, [])).strip()

    def integer(self, tag):
        value = self.text(tag)
        return int(value) if re.fullmatch(r"[0-9]+", value) else None


def read_wos(paths):
    """Read one file or an iterable of files. Reject malformed framing."""
    if isinstance(paths, (str, os.PathLike)):
        paths = [paths]
    records = []
    for path in paths:
        path = Path(path).resolve()
        state = "FN"
        block = []
        start = 0
        with path.open(encoding="utf-8-sig") as stream:
            for n, raw in enumerate(stream, 1):
                line = raw.rstrip("\r\n")
                if state == "record":
                    block.append(line)
                    if line == "ER":
                        records.append(WosRecord(tuple(block), path, start))
                        state = "body"
                    elif line.startswith("PT ") or line == "EF":
                        raise ValueError(f"{path}:{n}: missing ER")
                    continue
                if not line.strip():
                    continue
                if state == "FN" and line.startswith("FN "):
                    state = "VR"
                elif state == "VR" and line == "VR 1.0":
                    state = "body"
                elif state == "body" and line.startswith("PT "):
                    block, start, state = [line], n, "record"
                elif state == "body" and line == "EF":
                    state = "done"
                else:
                    raise ValueError(f"{path}:{n}: unexpected line in {state}: {line[:80]}")
        if state != "done":
            raise ValueError(f"{path}: incomplete WOS file; expected ER/EF")
    return records


def check_outputs(paths, inputs=()):
    """Reject output/input collisions, including symlinks and hard links."""
    sources = [Path(p).resolve() for p in inputs if p is not None]
    outputs = []
    for p in paths:
        p = Path(p).resolve()
        if p.exists() and not p.is_file():
            raise ValueError(f"Output is not a regular file: {p}")
        for ancestor in p.parents:
            if ancestor.exists() and not ancestor.is_dir():
                raise ValueError(f"Output parent is not a directory: {ancestor}")
        for q in sources + outputs:
            if p == q or (p.exists() and q.exists() and p.samefile(q)):
                raise ValueError(f"Output collides with input or another output: {p}")
            if p in q.parents or q in p.parents:
                raise ValueError(f"Output path overlaps input or another output: {p}")
        outputs.append(p)


def atomic_text(path, content, encoding="utf-8"):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding=encoding, newline="",
                                         dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(content)
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def write_wos(records, path, *, inputs=()):
    records = list(records)
    check_outputs([path], [*inputs, *(r.source for r in records)])
    atomic_text(path, wos_text(records), "utf-8-sig")


def wos_text(records):
    """Serialize without altering any record field."""
    return ("FN Clarivate Analytics Web of Science\r\nVR 1.0\r\n"
            + "".join("\r\n".join(r.raw_lines) + "\r\n\r\n" for r in records)
            + "EF\r\n")


def normalize_doi(value):
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "",
                  value.strip(), flags=re.I).strip().casefold()


def title_key(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def quality(record):
    try:
        exported = date.fromisoformat(record.text("DA"))
    except ValueError:
        exported = date.min
    cr = [x for x in record.fields.get("CR", []) if x.strip()]
    nr = record.integer("NR")
    return (bool(cr), nr is not None and len(cr) == nr, len(cr),
            bool(record.text("AB")), bool(record.text("DI")),
            len(record.fields.get("AF", [])), exported)


@dataclass
class DedupResult:
    unique: list[WosRecord]
    duplicates: list[WosRecord]
    conflicts: list[WosRecord]
    notes: list[str]


def deduplicate(records):
    """Group by connected DOI/UT identities, then conservatively resolve."""
    records = list(records)
    parent = list(range(len(records)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    seen = {}
    for i, record in enumerate(records):
        for kind, value in (("UT", record.text("UT").casefold()),
                            ("DOI", normalize_doi(record.text("DI")))):
            if value:
                key = (kind, value)
                if key in seen:
                    parent[root(i)] = root(seen[key])
                else:
                    seen[key] = i
    groups = {}
    for i in range(len(records)):
        groups.setdefault(root(i), []).append(i)
    retained, removed, conflicts, notes = [], [], [], []
    for indices in groups.values():
        if len(indices) == 1:
            retained.extend(indices)
            continue
        dois = {normalize_doi(records[i].text("DI")) for i in indices} - {""}
        uts = {records[i].text("UT").casefold() for i in indices} - {""}
        titles = {title_key(records[i].text("TI")) for i in indices}
        if (len(dois) > 1 or len(titles - {""}) > 1
                or (len(uts) > 1 and "" in titles)):
            retained.extend(indices)
            conflicts.extend(indices)
            notes.append("Identity conflict: " + ", ".join(
                f"{records[i].source}:{records[i].line}" for i in indices))
            continue
        best = max(indices, key=lambda i: ("retracted publication" in {
            t.strip().casefold() for t in records[i].text("DT").split(";")},
            quality(records[i])))
        retained.append(best)
        removed.extend(i for i in indices if i != best)
        if len(uts) > 1:
            notes.append("Same DOI/title, different UT: " + ", ".join(sorted(uts)))
    return DedupResult([records[i] for i in sorted(retained)],
                       [records[i] for i in sorted(removed)],
                       [records[i] for i in sorted(conflicts)], notes)


def remove_fields(records, tags):
    tags = {t.upper() for t in ([tags] if isinstance(tags, str) else tags)}
    if tags & PROTECTED or any(not re.fullmatch(r"[A-Z0-9]{2}", t) for t in tags):
        raise ValueError("Cannot remove structural or invalid tags")
    result = []
    for record in records:
        lines, skip = [], False
        for line in record.raw_lines:
            if not line.startswith("   "):
                skip = line[:2] in tags
            if not skip:
                lines.append(line)
        result.append(WosRecord(tuple(lines), record.source, record.line))
    return result


def legacy_citation_score(tc, py, reference_date=None):
    reference_date = reference_date or date.today()
    if tc is None or py is None or tc < 0 or py <= 0:
        return None
    gap = reference_date.year + 1 + (reference_date.month > 10) - py
    return float((Decimal(tc)/Decimal(gap)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) if gap > 2 else tc

