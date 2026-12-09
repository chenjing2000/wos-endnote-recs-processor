"""Command line entry point; all business rules live in the Python API."""
import argparse
from datetime import date
from pathlib import Path
import glob
import sys
from collections import Counter
from . import (read_wos, write_wos, deduplicate, remove_fields, load_config,
               filter_wos, FilterOptions, write_report)
from .wos import check_outputs, atomic_text


def expand_inputs(patterns):
    paths = []
    for pattern in patterns:
        found = sorted(glob.glob(pattern))
        if not found:
            raise ValueError(f"No input files match {pattern}")
        paths.extend(Path(p).resolve() for p in found)
    return list(dict.fromkeys(paths))


def parser():
    p = argparse.ArgumentParser(prog="wos-recs")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("merge","deduplicate","filter","strip-fields","info"):
        s = sub.add_parser(name)
        s.add_argument("inputs", nargs="+")
        if name in ("merge","deduplicate","strip-fields"):
            s.add_argument("-o","--output",required=True,type=Path)
        if name in ("filter","strip-fields"):
            s.add_argument("--config",type=Path,default=Path("data"))
            s.add_argument("--jcr-year",type=int,default=2025)
        if name == "deduplicate":
            s.add_argument("--duplicates",type=Path)
            s.add_argument("--report",type=Path)
        if name == "strip-fields":
            s.add_argument("--tags",nargs="+")
        if name == "filter":
            s.add_argument("-o","--output",type=Path,default=Path("output"))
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


def main(argv=None):
    p = parser()
    a = p.parse_args(argv)
    try:
        inputs = expand_inputs(a.inputs)
        records = read_wos(inputs)
        if a.command == "info":
            print(f"Records: {len(records)}")
            print(f"Missing DOI: {sum(not r.text('DI') for r in records)}")
            print(f"Missing UT: {sum(not r.text('UT') for r in records)}")
            print(f"With CR: {sum(bool(r.text('CR')) for r in records)}")
        elif a.command == "merge":
            write_wos(records,a.output,inputs=inputs)
            print(f"Merged: {len(records)}")
        elif a.command == "deduplicate":
            d = deduplicate(records)
            duplicates = a.duplicates or a.output.with_name(a.output.stem+".duplicates.txt")
            report = a.report or a.output.with_name(a.output.stem+".report.txt")
            check_outputs([a.output,duplicates,report],inputs)
            write_wos(d.unique,a.output,inputs=inputs)
            write_wos(d.duplicates,duplicates,inputs=inputs)
            atomic_text(report,"\n".join([f"Input: {len(records)}",f"Unique: {len(d.unique)}",
              f"Duplicates: {len(d.duplicates)}",f"Conflict records: {len(d.conflicts)}",*d.notes,
              *(f"DUPLICATE | {r.source}:{r.line} | {r.text('UT')} | {r.text('DI')}" for r in d.duplicates)])+"\n")
            print(f"Unique: {len(d.unique)}; duplicates: {len(d.duplicates)}; conflicts: {len(d.conflicts)}")
        elif a.command == "strip-fields":
            tags = a.tags or load_config(a.config,jcr_year=a.jcr_year).tags
            protected = inputs + ([] if a.tags else [a.config/n for n in ("group_refs.txt","properwords.txt","JCRZKY.txt")])
            write_wos(remove_fields(records,tags),a.output,inputs=protected)
        else:
            config = load_config(a.config,jcr_year=a.jcr_year)
            if not config.jcr_loaded:
                print("Warning: JCRZKY.txt missing; no journal metrics loaded",file=sys.stderr)
            d = deduplicate(records) if a.deduplicate else None
            values = {k:getattr(a,k) for k in FilterOptions.__dataclass_fields__
                      if hasattr(a,k)}
            for k,v in values.items():
                if isinstance(v,list):
                    values[k]=tuple(v)
            options = FilterOptions(**values,exclude_retracted=not a.keep_retracted)
            result = filter_wos(d.unique if d else records,options,config,
                                conflicts=d.conflicts if d else ())
            outputs = [a.output/(name+".txt") for name in ("selected","review","excluded","duplicates","report")]
            check_outputs(outputs,inputs+[a.config/n for n in ("group_refs.txt","properwords.txt","JCRZKY.txt")])
            duplicates = d.duplicates if d else []
            for path,rs in zip(outputs,[result.selected,result.review,result.excluded,duplicates]):
                write_wos(rs,path,inputs=inputs)
            write_report(result,outputs[-1],duplicates=duplicates,notes=d.notes if d else (),inputs=inputs)
            print(f"Selected: {len(result.selected)}; review: {len(result.review)}; "
                  f"excluded: {len(result.excluded)}; duplicates: {len(duplicates)}")
    except (OSError,ValueError) as e:
        p.exit(2,f"error: {e}\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
