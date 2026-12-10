"""Loss-preserving Web of Science plain-text records."""
from dataclasses import dataclass, field
from pathlib import Path
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import re
import os
import tempfile
from .deduplication import DedupResult, deduplicate, normalize_doi, title_key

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

    @property
    def title(self):
        return self.text("TI")

    @property
    def short_title(self):
        return ""

    @property
    def authors(self):
        return tuple(v for v in self.fields.get("AF", ()) if v.strip()) or tuple(v for v in self.fields.get("AU", ()) if v.strip())

    @property
    def journal(self):
        return self.text("SO")

    @property
    def year(self):
        return self.integer("PY")

    @property
    def doi(self):
        return self.text("DI")

    @property
    def ut(self):
        return self.text("UT")

    @property
    def abstract(self):
        return self.text("AB")

    @property
    def keywords(self):
        return tuple(v.strip() for tag in ("DE", "ID") for value in self.fields.get(tag, ()) for v in value.split(";") if v.strip())

    @property
    def citations(self):
        return self.integer("TC")

    @property
    def document_types(self):
        return tuple(v.strip() for v in self.text("DT").split(";") if v.strip())

    @property
    def volume(self):
        return self.text("VL")

    @property
    def issue(self):
        return self.text("IS")

    @property
    def pages(self):
        return "-".join(dict.fromkeys(v for v in (self.text("BP"), self.text("EP")) if v))

    @property
    def article_number(self):
        return self.text("AR")

    @property
    def attachments(self):
        return ()

    @property
    def cited_references(self):
        return tuple(v for v in self.fields.get("CR", ()) if v.strip())

    def _dedup_quality(self):
        return quality(self)

    def _dedup_protected(self):
        # Preserve the established V1 WOS quality/selection policy.
        return {}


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


# Configuration filenames are reserved, even for commands that do not load config.
_RESERVED_OUTPUT_NAMES = {"group_refs.txt", "properwords.txt", "jcrzky.txt",
                          "jcrzky.example.txt"}


def _check_output_kind(path):
    """Protect PDF and configuration destinations for every writing operation."""
    raw = Path(path)
    if raw.is_symlink():
        raise ValueError(f"Output must not be a symbolic link: {raw}")
    resolved = raw.resolve()
    for p in (raw, resolved):
        if p.suffix.casefold() == ".pdf" or p.name.casefold() in _RESERVED_OUTPUT_NAMES:
            raise ValueError(f"Protected PDF or configuration output: {p}")
    if resolved.is_file():
        # Only inspect the existing destination's signature, not a PDF's body.
        # A renamed PDF/hard-link can otherwise evade the extension check.
        with resolved.open("rb") as stream:
            if re.search(rb"(?:^|[\r\n])%PDF-[0-9]\.[0-9]", stream.read(1024)):
                raise ValueError(f"Output contains a PDF signature: {resolved}")
    return resolved


def check_outputs(paths, inputs=()):
    """Reject output/input collisions, including symlinks and hard links."""
    sources = [Path(p).resolve() for p in inputs if p is not None]
    outputs = []
    for p in paths:
        p = _check_output_kind(p)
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
    check_outputs([path])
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
    if not all(isinstance(r, WosRecord) for r in records):
        raise ValueError("Expected WosRecord objects")
    check_outputs([path], [*inputs, *(r.source for r in records)])
    atomic_text(path, wos_text(records), "utf-8-sig")


def wos_text(records):
    """Serialize without altering any record field."""
    return ("FN Clarivate Analytics Web of Science\r\nVR 1.0\r\n"
            + "".join("\r\n".join(r.raw_lines) + "\r\n\r\n" for r in records)
            + "EF\r\n")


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

