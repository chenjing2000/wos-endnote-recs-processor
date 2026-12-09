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

    seen = {}
    for i, record in enumerate(records):
        for kind, value in (("UT", record.ut.casefold()),
                            ("DOI", normalize_doi(record.doi))):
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

    def conflict(indices, reason):
        retained.extend(indices)
        conflicts.extend(indices)
        notes.append(reason + ": " + ", ".join(
            f"{records[i].source}:{records[i].line}" for i in indices))

    for indices in groups.values():
        if len(indices) == 1:
            retained.extend(indices)
            continue
        dois = {normalize_doi(records[i].doi) for i in indices} - {""}
        uts = {records[i].ut.casefold() for i in indices} - {""}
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
