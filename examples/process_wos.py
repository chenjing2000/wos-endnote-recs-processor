from pathlib import Path
import argparse
from literature_records import (read_wos, write_wos, deduplicate, load_config,
                         FilterOptions, filter_wos, write_report)
from literature_records.wos import check_outputs

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--config", type=Path, default=Path("data"))
    parser.add_argument("-o", "--output", type=Path)
    a = parser.parse_args()
    inputs = sorted(a.folder.glob("savedrecs*.txt"))
    if not inputs:
        parser.error("No savedrecs files")
    config = load_config(a.config)
    d = deduplicate(read_wos(inputs))
    # Edit options here as needed. No journal or citation threshold by default.
    result = filter_wos(d.unique, FilterOptions(), config, conflicts=d.conflicts)
    out = a.output if a.output is not None else a.folder / "output"
    paths = [out/(name+".txt") for name in ("selected","review","excluded","duplicates","report")]
    check_outputs(paths, inputs + [a.config/n for n in ("group_refs.txt","properwords.txt","JCRZKY.txt")])
    for path, records in zip(paths, (result.selected,result.review,result.excluded,d.duplicates)):
        write_wos(records,path,inputs=inputs)
    write_report(result,paths[-1],duplicates=d.duplicates,notes=d.notes,inputs=inputs)
    print(f"Input: {len(d.unique)+len(d.duplicates)}; selected: {len(result.selected)}")

if __name__ == "__main__":
    main()
