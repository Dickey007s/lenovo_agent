"""Independent untouched-source control for tasks with no seed submission."""
import shutil
from pathlib import Path

from officeval_fix20_evaluate import BASE, UPSTREAM, immutable, manifest
from officeval_rg_grade import grade_new, read, sha256


def main():
    m = manifest()
    out = Path("outputs/officeval-fix20-02-20261125/copy-control")
    for t in m["tasks"]:
        if read(BASE/t/"result.json")["files"]:
            continue
        root = out/t
        receipt = root/"grade.json"
        if receipt.exists():
            raise FileExistsError(receipt)
        folder = root/"delivery"
        folder.mkdir(parents=True, exist_ok=False)
        files = {}
        for u in m["contracts"][t]["units"]:
            name = u["name"]
            src = Path("outputs/ov-full-data/task_files")/t/u["base"] if u.get("base") else None
            if not src or not src.is_file():
                break
            if Path(name).name != name or sha256(src) != m["inputs"][t][u["base"]]:
                raise ValueError(f"unbound source or filename: {t}")
            shutil.copyfile(src,folder/name)
            files[name] = sha256(folder/name)
            if files[name] != sha256(src):
                raise ValueError("copy changed")
        if len(files) == len(m["contracts"][t]["units"]):
            grade = grade_new(t,{"files":files,"status":"submitted"},root,UPSTREAM)
        else:
            grade = {"task":t,"execution":"source_unavailable","normalized":None}
        immutable(receipt,{**grade,"files":files,"policy":"unchanged_declared_source"})


if __name__ == "__main__":
    main()
