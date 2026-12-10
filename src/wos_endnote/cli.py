"""Command line entry point; all business rules live in the Python API."""
import argparse
from datetime import date
from pathlib import Path
import glob
import sys
from . import (read_records, write_records, deduplicate, remove_fields, load_config,
               filter_records, FilterOptions, write_report, write_shorts, record_stats,
               format_records, enrich_records, write_enrichment_report,
               attach_records, write_attachment_outputs)
from .records import RecordFormat, format_of_records
from .wos import check_outputs, atomic_text


def expand_inputs(patterns):
    paths = []
    for pattern in patterns:
        found = [pattern] if Path(pattern).is_file() else sorted(glob.glob(pattern))
        if not found:
            raise ValueError(f"No input files match {pattern}")
        for p in found:
            if not Path(p).is_file():
                raise ValueError(f"Input is not a regular file: {p}")
            paths.append(Path(p).resolve())
    return list(dict.fromkeys(paths))


def parser():
    p = argparse.ArgumentParser(prog="records", description="Process WOS or EndNote tagged records")
    sub = p.add_subparsers(dest="command", required=True)
    commands = {
        "info": "Summarize record metadata",
        "merge": "Merge same-format inputs without deduplication",
        "deduplicate": "Deduplicate by DOI/UT with conflict protection",
        "filter": "Select, review and exclude records",
        "strip-fields": "Remove specified native fields",
        "format": "Normalize titles and journal names",
        "enrich": "Refresh journal metrics and EndNote AAC",
        "shorten": "Generate four-line shorts from one input",
        "attach": "Associate exact filename matches (EndNote only)",
    }
    for name, description in commands.items():
        s = sub.add_parser(name, help=description, description=description)
        s.add_argument("inputs", nargs="+")
        if name != "info":
            s.add_argument("-o","--output",type=Path,help="Output directory for filter; output file otherwise")
        if name in ("filter","strip-fields","shorten","format","enrich"):
            s.add_argument("--config",type=Path,default=Path("data"))
            s.add_argument("--jcr-year",type=int,default=2025)
        if name == "deduplicate":
            s.add_argument("--duplicates",type=Path)
            s.add_argument("--report",type=Path)
        if name == "strip-fields":
            s.add_argument("--tags",nargs="+")
        if name in ("shorten","enrich"):
            s.add_argument("--reference-date",type=date.fromisoformat,default=date.today())
        if name == "format":
            s.add_argument("--title", action="store_true", help="Normalize titles")
            s.add_argument("--journal", action="store_true", help="Normalize journal names")
        if name == "attach":
            s.add_argument("--pdf-dir", required=True, type=Path)
            s.add_argument("--recursive", action="store_true")
        if name == "filter":
            s.add_argument("--deduplicate",action="store_true")
            for arg, dest in (("groups","journal_groups"),("exclude-groups","exclude_groups"),
                              ("journals","journals"),("exclude-journals","exclude_journals"),
                              ("include-words","include_words"),("exclude-words","exclude_words"),
                              ("document-types","document_types")):
                s.add_argument("--"+arg,dest=dest,nargs="+",default=())
            s.add_argument("--quartiles",nargs="+",type=int,default=())
            for arg in ("min-year","max-year","min-citations"):
                s.add_argument("--"+arg,type=int)
            for arg in ("min-impact-factor","max-impact-factor","min-legacy-citation-score"):
                s.add_argument("--"+arg,type=float)
            s.add_argument("--include-fields",nargs="+",default=("TI","AB","DE","ID"))
            s.add_argument("--exclude-fields",nargs="+",default=("TI",))
            for g in "abc":
                s.add_argument("--ignore-"+g,choices=("keep","review","exclude","off"),
                               default="review" if g=="a" else "keep")
            s.add_argument("--missing-jcr",choices=("keep","review","exclude"),default="keep")
            s.add_argument("--keep-retracted",action="store_true")
            s.add_argument("--reference-date",type=date.fromisoformat,default=date.today())
    return p


def resolve_output_path(command, inputs, output=None):
    if output is not None:
        return Path(output).absolute()
    if command == "shorten":
        return inputs[0].with_name(inputs[0].stem + "-shorts.txt")
    parents = {p.parent for p in inputs}
    if len(parents) != 1:
        raise ValueError("Inputs span multiple directories; specify -o/--output")
    folder = parents.pop() / "output"
    names = {"merge": "total.txt", "deduplicate": "unique.txt", "strip-fields": "stripped.txt",
             "format": "formatted.txt", "enrich": "enriched.txt", "attach": "attached.txt"}
    return folder if command == "filter" else folder / names[command]


def config_paths(a):
    folder = getattr(a, "config", Path("data"))
    return [folder/n for n in ("group_refs.txt","properwords.txt","JCRZKY.txt",
                                "JCRZKY.example.txt")]


def read_config(a):
    config = load_config(a.config, jcr_year=a.jcr_year)
    if not config.jcr_loaded:
        print("Warning: JCRZKY.txt missing; no journal metrics loaded",file=sys.stderr)
    return config


def run_info(a, inputs, records):
    stats = record_stats(records)
    print(f"Format: {stats.format.value}")
    print(f"Records: {stats.records}")
    for name, label in (
        ("missing_doi","Missing DOI"), ("missing_ut","Missing UT"),
        ("with_cr","With CR"), ("missing_title","Missing title"),
        ("missing_journal","Missing journal"), ("missing_year","Missing year"),
        ("missing_abstract","Missing abstract"), ("missing_keywords","Missing keywords"),
        ("missing_citations","Missing citations"), ("with_attachments","With attachments"),
    ):
        print(f"{label}: {getattr(stats, name)}")


def run_merge(a, inputs, records):
    write_records(records,a.output,inputs=inputs)
    print(f"Merged: {len(records)}")


def run_deduplicate(a, inputs, records):
    d = deduplicate(records)
    duplicates = a.duplicates or a.output.with_name(a.output.stem+".duplicates.txt")
    report = a.report or a.output.with_name(a.output.stem+".report.txt")
    check_outputs([a.output,duplicates,report],inputs)
    write_records(d.unique,a.output,record_format=a.record_format,inputs=inputs)
    write_records(d.duplicates,duplicates,record_format=a.record_format,inputs=inputs)
    atomic_text(report,"\n".join([f"Input: {len(records)}",f"Unique: {len(d.unique)}",
      f"Duplicates: {len(d.duplicates)}",f"Conflict records: {len(d.conflicts)}",*d.notes,
      *(f"DUPLICATE | {r.source}:{r.line} | {r.ut} | {r.doi}" for r in d.duplicates)])+"\n")
    print(f"Unique: {len(d.unique)}; duplicates: {len(d.duplicates)}; conflicts: {len(d.conflicts)}")


def run_strip_fields(a, inputs, records):
    protected = list(inputs)
    if a.tags is None:
        config = read_config(a)
        tags = config.endnote_tags if a.record_format == RecordFormat.ENDNOTE else config.tags
        protected.extend(config.source_paths)
    else:
        tags = a.tags
    check_outputs([a.output], protected)
    write_records(remove_fields(records,tags),a.output,
                  record_format=a.record_format,inputs=protected)
    print("Removed tags: " + (", ".join(tags) if tags else "(none configured)"))


def run_filter(a, inputs, records):
    config = read_config(a)
    d = deduplicate(records) if a.deduplicate else None
    values = {k:getattr(a,k) for k in FilterOptions.__dataclass_fields__ if hasattr(a,k)}
    for k,v in values.items():
        if isinstance(v,list):
            values[k]=tuple(v)
    options = FilterOptions(**values,exclude_retracted=not a.keep_retracted)
    result = filter_records(d.unique if d else records,options,config,
                        conflicts=d.conflicts if d else ())
    outputs = [a.output/(name+".txt") for name in ("selected","review","excluded","duplicates","report")]
    check_outputs(outputs,inputs+config_paths(a))
    duplicates = d.duplicates if d else []
    for path,rs in zip(outputs,[result.selected,result.review,result.excluded,duplicates]):
        write_records(rs,path,record_format=a.record_format,inputs=inputs+config_paths(a))
    write_report(result,outputs[-1],duplicates=duplicates,notes=d.notes if d else (),inputs=inputs)
    print(f"Selected: {len(result.selected)}; review: {len(result.review)}; "
          f"excluded: {len(result.excluded)}; duplicates: {len(duplicates)}")


def run_shorten(a, inputs, records):
    result = write_shorts(records,a.output,read_config(a),a.reference_date,inputs=inputs)
    print(f"Shorts: {result.records}; missing CR: {result.missing_cr}; "
          f"missing JCR: {result.missing_jcr}")


def run_format(a, inputs, records):
    config = read_config(a)
    title, journal = a.title or not a.journal, a.journal or not a.title
    result = format_records(records,config,title=title,journal=journal)
    write_records(result,a.output,record_format=a.record_format,
                  inputs=inputs+list(config.source_paths))
    print(f"Formatted: {sum(a.raw_lines != b.raw_lines for a,b in zip(records,result))}"
          f"/{len(records)}")


def run_enrich(a, inputs, records):
    config = read_config(a)
    result = enrich_records(records,config,a.reference_date)
    report = a.output.with_name("enrichment-report.txt")
    protected = inputs+list(config.source_paths)
    check_outputs([a.output,report],protected)
    write_records(result.records,a.output,record_format=a.record_format,inputs=protected)
    write_enrichment_report(result,report,inputs=protected)
    print(f"JCR matched: {result.matched}; unmatched: {result.missing}; "
          f"AAC calculated: {result.aac_calculated}; unrefreshed: {result.aac_missing}")
    print(f"Report: {report}")


def run_attach(a, inputs, records):
    result = attach_records(records,a.pdf_dir,recursive=a.recursive)
    report = a.output.with_name("attachment-report.txt")
    write_attachment_outputs(result,a.output,report,inputs=inputs)
    counts = result.counts
    print(f"Matched: {result.matched}; added attachments: {result.added_attachments}; "
          f"existing: {counts['existing']}; unmatched: {counts['unmatched']}; "
          f"conflicts: {counts['conflict']}; scan issues: {len(result.index.issues)}")
    print(f"Report: {report}")
    if result.index.issues:
        print("Warning: review attachment scan issues",file=sys.stderr)


def main(argv=None):
    p = parser()
    a = p.parse_args(argv)
    try:
        inputs = expand_inputs(a.inputs)
        if a.command == "shorten" and len(inputs) != 1:
            raise ValueError("shorten accepts exactly one input file; merge first if necessary")
        if a.command != "info":
            a.output = resolve_output_path(a.command, inputs, a.output)
        records = read_records(inputs)
        a.record_format = format_of_records(records)
        handlers = {"info":run_info,"merge":run_merge,"deduplicate":run_deduplicate,
                    "strip-fields":run_strip_fields,"filter":run_filter,
                    "shorten":run_shorten,"format":run_format,"enrich":run_enrich,
                    "attach":run_attach}
        handlers[a.command](a,inputs+config_paths(a),records)
        if a.command != "info":
            print(f"Output: {a.output}")
    except (OSError,ValueError,RuntimeError) as e:
        p.exit(2,f"error: {e}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
