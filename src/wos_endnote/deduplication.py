"""Shared DOI/UT identity grouping with format-specific retention policies."""
from collections import Counter
from dataclasses import dataclass
import re
import unicodedata

def normalize_doi(value):
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "",
                  value.strip(), flags=re.I).strip().casefold()


def title_key(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


_PLACEHOLDERS = frozenset(("", "-", "n/a", "na", "none", "null", "unknown"))


def identity_values(record):
    """Individual native identity values, without concatenating repeated tags."""
    is_endnote = "%0" in record.fields
    doi_tag, ut_tag = ("%R", "%M") if is_endnote else ("DI", "UT")
    dois = {normalize_doi(v) for v in record.fields.get(doi_tag, ())} - _PLACEHOLDERS
    uts = {v.strip().casefold() for v in record.fields.get(ut_tag, ())} - _PLACEHOLDERS
    return dois, uts


def usable_doi(value):
    return bool(re.fullmatch(r"10\.[0-9]{4,}/\S+", value))


@dataclass
class DedupResult:
    unique: list
    duplicates: list
    conflicts: list
    notes: list


def _retracted(record):
    return "retracted publication" in {t.casefold() for t in record.document_types}


def _eligible(records, indices):
    """Only retain candidates containing every protected field value.

    Exact value multiset inclusion avoids silently merging or losing notes,
    custom fields, attachments and unknown fields. WOS provides no additional
    protected fields and retains the original V1 quality policy.
    """
    required = {}
    protected = {}
    for i in indices:
        protected[i] = records[i]._dedup_protected()
        for tag, values in protected[i].items():
            required[tag] = required.get(tag, Counter()) | values
    any_retracted = any(_retracted(records[i]) for i in indices)
    return [
        i for i in indices
        if (not any_retracted or _retracted(records[i]))
        and all(values <= protected[i].get(tag, Counter())
                for tag, values in required.items())
    ]


def deduplicate(records):
    """Group by connected DOI/UT identities, then conservatively resolve."""
    records = list(records)
    if len({type(r) for r in records}) > 1:
        raise ValueError("Cannot deduplicate mixed record formats")
    parent = list(range(len(records)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    identities = [identity_values(r) for r in records]
    seen = {}
    for i, (dois, uts) in enumerate(identities):
        for kind, value in ([("UT", v) for v in sorted(uts)] +
                            [("DOI", v) for v in sorted(dois) if usable_doi(v)]):
            key = (kind, value)
            if key in seen:
                parent[root(i)] = root(seen[key])
            else:
                seen[key] = i
    groups = {}
    for i in range(len(records)):
        groups.setdefault(root(i), []).append(i)
    retained, removed, conflicts, notes = [], [], [], []

    def conflict(indices, reason):
        retained.extend(indices)
        conflicts.extend(indices)
        notes.append(reason + ": " + ", ".join(
            f"{records[i].source}:{records[i].line}" for i in indices))

    for indices in groups.values():
        if any(len(identities[i][0]) > 1 or len(identities[i][1]) > 1
               for i in indices):
            conflict(indices, "Repeated conflicting DOI/UT")
            continue
        if len(indices) == 1:
            retained.extend(indices)
            continue
        dois = set().union(*(identities[i][0] for i in indices))
        uts = set().union(*(identities[i][1] for i in indices))
        titles = {title_key(records[i].title) for i in indices}
        if (len(dois) > 1 or len(titles - {""}) > 1
                or (len(uts) > 1 and "" in titles)):
            conflict(indices, "Identity conflict")
            continue
        eligible = _eligible(records, indices)
        if not eligible:
            conflict(indices, "Protected data conflict")
            continue
        best = max(eligible, key=lambda i: records[i]._dedup_quality())
        retained.append(best)
        removed.extend(i for i in indices if i != best)
        if len(uts) > 1:
            notes.append("Same DOI/title, different UT: " + ", ".join(sorted(uts)))
    return DedupResult([records[i] for i in sorted(retained)],
                       [records[i] for i in sorted(removed)],
                       [records[i] for i in sorted(conflicts)], notes)
