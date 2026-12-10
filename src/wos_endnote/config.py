"""Read the three legacy configuration files without changing their formats."""
from dataclasses import dataclass
from pathlib import Path
import re
import math
import unicodedata


def journal_key(name):
    name = unicodedata.normalize("NFKC", name).casefold().replace("&", " and ")
    name = " ".join(re.findall(r"[^\W_]+", name))
    if name == "journal of the franklin institute engineering and applied mathematics":
        return "journal of the franklin institute"
    return name


@dataclass(frozen=True)
class Config:
    journals: dict[str, str]
    words: dict[str, tuple[str, ...]]
    metrics: dict[str, tuple[float, int]]
    properwords: tuple[str, ...]
    tags: tuple[str, ...]
    jcr_year: int = 2025
    jcr_loaded: bool = True
    source_paths: tuple[Path, ...] = ()
    endnote_tags: tuple[str, ...] = ()


def load_config(folder, *, jcr_year=2025):
    folder = Path(folder).resolve()
    source_paths = tuple(folder / name for name in
                         ("group_refs.txt", "properwords.txt", "JCRZKY.txt"))
    groups = {}
    known = {"journals.a", "journals.b", "journals.c", "words.ignore.a",
             "words.ignore.b", "words.ignore.c", "tags.ignore"}
    path = folder / "group_refs.txt"
    for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith(("#", "%")):
            continue
        key, *values = line.split("|")
        key = key.strip().lower()
        if key not in known | {"tags.ignore.endnote"} or key in groups or not values:
            raise ValueError(f"{path}:{n}: invalid or duplicate configuration key {key}")
        groups[key] = tuple(dict.fromkeys(v.strip() for v in values if v.strip()))
    if known - groups.keys():
        raise ValueError(f"{path}: missing keys {sorted(known-groups.keys())}")
    journals = {}
    for group in "abc":
        for name in groups["journals."+group]:
            key = journal_key(name)
            if not key or key in journals and journals[key] != group.upper():
                raise ValueError(f"Conflicting journal group: {name}")
            journals[key] = group.upper()
    metrics = {}
    path = folder / "JCRZKY.txt"
    if (path.exists() or path.is_symlink()) and not path.is_file():
        raise ValueError(f"{path}: JCR source is not a regular file")
    loaded = path.is_file()
    if loaded:
        for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip() or line.lstrip().startswith(("#", "%")):
                continue
            try:
                name, raw_if, raw_q = line.split("\t")
                key = journal_key(name)
                value = (float(raw_if), int(raw_q.strip().upper().removeprefix("Q")))
                if not key or not math.isfinite(value[0]) or value[0] < 0 or value[1] not in (1,2,3,4):
                    raise ValueError
                if key in metrics and metrics[key] != value:
                    raise ValueError
                metrics[key] = value
            except ValueError:
                raise ValueError(f"{path}:{n}: invalid or conflicting JCR row") from None
    if loaded and not metrics:
        raise ValueError(f"{path}: no JCR data rows")
    proper = tuple(dict.fromkeys(w.strip() for w in
        (folder / "properwords.txt").read_text(encoding="utf-8-sig").splitlines() if w.strip()))
    tags = tuple(t.upper() for t in groups["tags.ignore"])
    if any(not re.fullmatch(r"[A-Z0-9]{2}", t) or t in {"FN","VR","PT","ER","EF"} for t in tags):
        raise ValueError("Invalid or structural tags.ignore entry")
    endnote_tags = groups.get("tags.ignore.endnote", ())
    if any(not re.fullmatch(r"%[!-~]", t) or t == "%0" for t in endnote_tags):
        raise ValueError("Invalid or structural tags.ignore.endnote entry")
    return Config(journals, {g:groups["words.ignore."+g] for g in "abc"},
                  metrics, proper, tags, jcr_year, loaded, source_paths, endnote_tags)


JOURNAL_WORDS = {w.casefold(): w for w in
                 "and for in of on the with ACM AI AIAA ASME CAA ESAIM IEEE IET IFAC I II III IV IMA ISA SIAM".split()}

def journal_display(name):
    return " ".join(re.sub(r"[^\W_]+",
                           lambda m: JOURNAL_WORDS.get(m[0].casefold(), m[0].capitalize()),
                           w) for w in name.split())



# Function words can also occur as short acronyms in properwords.txt.
# Do not interpret ordinary words in an all-capitals title as acronyms.
_FUNCTION_WORDS = frozenset(
    "a an and as at be by for from in is it of on or so the to up via with".split()
)
# Protect compact variable expressions, without treating ordinary hyphenated
# words as formulas. This is not a parser for arbitrary mathematical notation.
_ATOM = r"(?:[A-Za-z](?:[0-9]+|_[A-Za-z0-9]+)?|[0-9]+(?:\.[0-9]+)?)"
_COMPACT_MATH = r"(?<!\w)" + _ATOM + r"(?:[+\-*/=^<>−×÷]" + _ATOM + r")+(?!\w)"
_HTML_MATH = r"[A-Za-z0-9]+<(?:sub|sup)>[^<>]+</(?:sub|sup)>"
_TITLE_TOKEN = re.compile(
    _COMPACT_MATH + "|" + _HTML_MATH + "|" +
    r"\$\$[^$]+\$\$|\$[^$]+\$|\\\([^)]*\\\)|\\\[[^\]]*\\\]"
    r"|<[^<>]+>|&(?:#[0-9]+|#x[0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]+);"
    r"|\\[A-Za-z]+|[^\W_]+(?:_[^\W_]+)*|[^\W\d_][∞]", re.UNICODE
)


def normalize_title(title, config):
    """Sentence case, protecting known terms, mixed-case tokens and formulas.

    Whole-title uppercase input is not evidence that every word is an acronym.
    Unknown uppercase acronyms in such titles cannot be identified reliably.
    """
    candidates = {}
    for word in config.properwords:
        if len(word) >= 2:
            candidates.setdefault(word.casefold(), set()).add(word)
    plain_words = [m[0] for m in _TITLE_TOKEN.finditer(title)
                   if m[0].isalpha() and (m[0].isupper() or m[0].islower() or m[0].istitle()) and not (
                       len(m[0]) == 1 and m.end() < len(title)
                       and title[m.end()] in "∞₂₁₀₃₄₅₆₇₈₉")]
    all_caps = bool(plain_words) and all(word.isupper() for word in plain_words)

    def restore(match):
        word = match[0]
        if (word.startswith(("$", "\\", "<", "&")) or
                any(ch.isdigit() for ch in word) or "_" in word or
                not word.isalpha()):
            return word
        key = word.casefold()
        if key in _FUNCTION_WORDS:
            # An uppercase short word in otherwise mixed text may be an acronym.
            return word if not all_caps and word.isupper() and len(word) > 1 else key
        choices = candidates.get(key, set())
        if (not word.isupper() and not word.islower() and not word.istitle()
                or not all_caps and word.isupper() and len(word) >= 2):
            return word
        if len(choices) == 1:
            return next(iter(choices))
        return word.lower()

    # H-infinity and other one-letter mathematical symbols retain their case.
    # The token pattern's ordinary word alternative also matches the H alone.
    def protected_restore(match):
        if (len(match[0]) == 1 and match.end() < len(title)
                and title[match.end()] in "∞₂₁₀₃₄₅₆₇₈₉"):
            return match[0]
        return restore(match)

    result = _TITLE_TOKEN.sub(protected_restore, title)
    # Capitalize only a leading plain word, never a protected formula.
    first = _TITLE_TOKEN.match(result)
    if (first and first[0].isalpha() and first[0].islower()
            and not (len(first[0]) == 1 and first.end() < len(result)
                     and result[first.end()] in "∞₂₁₀₃₄₅₆₇₈₉")):
        result = result[:1].upper() + result[1:]
    return result
