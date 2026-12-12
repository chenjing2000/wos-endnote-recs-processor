"""Optional real-data acceptance; never upload or alter source documents.

Run from repository root after pip install -e .; see docs/ACCEPTANCE.md.
"""
import argparse
from datetime import date
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from literature_records import (
    RecordFormat, read_records, read_wos, read_endnote, write_records,
    deduplicate, filter_records, FilterOptions, write_report, record_stats,
    load_config, format_records, enrich_records, write_enrichment_report,
    remove_fields, write_shorts, attach_records, write_attachment_outputs,
)
from literature_records.cli import expand_inputs


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def fingerprint(path):
    digest = sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(paths, expected_format, config, day, *, expected_v1=False,
           pdf_dir=None, recursive=False):
    inputs = expand_inputs(paths)
    protected = dict.fromkeys([*inputs, *(p for p in config.source_paths if p.is_file())])
    before = {p: fingerprint(p) for p in protected}
    records = read_records(inputs)
    stats = record_stats(records)
    require(stats.format == expected_format, "Unexpected record format")
    native_read = read_wos if expected_format == RecordFormat.WOS else read_endnote
    original = [r.raw_lines for r in records]
    print(f"\n{expected_format.value}: {len(records)} records; {len(inputs)} file(s)")
    print(stats)
    with TemporaryDirectory(prefix="records-acceptance-") as tmp:
        root = Path(tmp)
        def write_and_check(items, name):
            p = root/name
            write_records(items,p,record_format=expected_format,inputs=protected)
            restored = native_read(p)
            require([r.raw_lines for r in restored] == [r.raw_lines for r in items],
                    f"Round-trip changed records: {name}")
            require([r.fields for r in restored] == [r.fields for r in items],
                    f"Round-trip changed fields: {name}")
            return p

        write_and_check(records,"roundtrip.txt")
        d = deduplicate(records)
        require(len(d.unique)+len(d.duplicates)==len(records),"Deduplication lost records")
        result = filter_records(d.unique,FilterOptions(reference_date=day),config,
                                conflicts=d.conflicts)
        counts = tuple(map(len,(result.selected,result.review,result.excluded,d.duplicates)))
        require(sum(counts)==len(records),"Filter count conservation failed")
        print(f"Selected/review/excluded/duplicates: {counts}; conflicts: {len(d.conflicts)}")
        if expected_v1:
            require(len(records)==4000 and counts==(3319,5,2,674),
                    f"V1 baseline differs: input={len(records)}; counts={counts}")
        for name, items in zip(("selected","review","excluded","duplicates"),
                               (result.selected,result.review,result.excluded,d.duplicates)):
            write_and_check(items,name+".txt")
        write_report(result,root/"report.txt",duplicates=d.duplicates,
                     notes=d.notes,inputs=protected)
        tags = config.tags if expected_format==RecordFormat.WOS else config.endnote_tags
        stripped = remove_fields(records,tags)
        write_and_check(stripped,"stripped.txt")
        formatted = format_records(records,config)
        require([r.raw_lines for r in format_records(formatted,config)] ==
                [r.raw_lines for r in formatted],"Name formatting is not idempotent")
        write_and_check(formatted,"formatted.txt")
        enriched = enrich_records(records,config,day)
        require([r.citations for r in enriched.records] == [r.citations for r in records],
                "Enrichment changed original citation counts")
        require([r.raw_lines for r in enrich_records(enriched.records,config,day).records] ==
                [r.raw_lines for r in enriched.records],"Enrichment is not idempotent")
        if expected_format==RecordFormat.WOS:
            require(all("AAC" not in r.fields for r in enriched.records),
                    "Unexpected WOS AAC tag")
        write_and_check(enriched.records,"enriched.txt")
        write_enrichment_report(enriched,root/"enrichment-report.txt",inputs=protected)
        print(f"JCR matched/unmatched: {enriched.matched}/{enriched.missing}; "
              f"AAC calculated/unrefreshed: {enriched.aac_calculated}/{enriched.aac_missing}")
        shorts_path=root/"shorts.txt"
        shorts=write_shorts(result.selected,shorts_path,config,day,inputs=protected)
        data=shorts_path.read_bytes()
        require(not data.startswith(b"\xef\xbb\xbf"),"Unexpected shorts BOM")
        require(data.count(b"\r\n")==4*len(result.selected),"Shorts line count differs")
        if expected_format==RecordFormat.ENDNOTE:
            lines=data.split(b"\r\n")
            require(all(line==b"" for line in lines[1:-1:4]),"EndNote CR line not blank")
        if expected_v1:
            require(data.count(b"\r\n")==13276,"V1 shorts line count differs")
        print(f"Shorts: {shorts.records} records; missing JCR: {shorts.missing_jcr}")
        if pdf_dir is not None:
            attached=attach_records(records,pdf_dir,recursive=recursive)
            require(sum(attached.counts.values())==len(records),"Attachment count mismatch")
            require(all(old.raw_lines==new.raw_lines for old,new in zip(records,attached.records)
                        if old.attachments),"Existing attachment changed")
            # Snapshot scanned paths before writing. Do not inspect PDF bodies.
            pdf_before={p:(p.stat().st_size,p.stat().st_mtime_ns) for p in attached.index.files}
            write_attachment_outputs(attached,root/"attached.txt",root/"attachment-report.txt",
                                     inputs=protected)
            require([r.raw_lines for r in native_read(root/"attached.txt")] ==
                    [r.raw_lines for r in attached.records],"Attachment round-trip changed records")
            require(pdf_before=={p:(p.stat().st_size,p.stat().st_mtime_ns)
                                 for p in attached.index.files},"PDF metadata changed")
            print(f"Attachment results: {dict(attached.counts)}; "
                  f"added={attached.added_attachments}; scan issues={len(attached.index.issues)}")
        require(original==[r.raw_lines for r in records],"In-memory input mutated")
    require(before=={p:fingerprint(p) for p in before},"Input/config bytes changed")
    print("PASS: real-data regression; temporary output removed")


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wos",nargs="+")
    parser.add_argument("--endnote",action="append",default=[],
                        help="One EndNote file or pattern per check; repeat as needed")
    parser.add_argument("--config",type=Path,default=Path("data"))
    parser.add_argument("--jcr-year",type=int,default=2025)
    parser.add_argument("--reference-date",type=date.fromisoformat,default=date(2026,12,9))
    parser.add_argument("--expect-wos-v1",action="store_true",
                        help="Use only with the exact original 4000 records and config")
    parser.add_argument("--pdf-dir",type=Path)
    parser.add_argument("--recursive",action="store_true")
    args=parser.parse_args(argv)
    if not args.wos and not args.endnote:
        parser.error("Specify at least one --wos or --endnote")
    if args.expect_wos_v1 and not args.wos:
        parser.error("--expect-wos-v1 requires --wos")
    if args.pdf_dir and not args.endnote:
        parser.error("--pdf-dir requires --endnote")
    config=load_config(args.config,jcr_year=args.jcr_year)
    if not config.jcr_loaded:
        parser.error("A real JCRZKY.txt is needed for full regression")
    if args.wos:
        verify(args.wos,RecordFormat.WOS,config,args.reference_date,
               expected_v1=args.expect_wos_v1)
    for pattern in args.endnote:
        for path in expand_inputs([pattern]):
            verify([str(path)],RecordFormat.ENDNOTE,config,args.reference_date,
                   pdf_dir=args.pdf_dir,recursive=args.recursive)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
