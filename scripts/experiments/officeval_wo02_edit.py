"""Private sandbox adapter: commit a genuinely mutated in-memory Office object."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile


def state(obj):
    stream=BytesIO()
    obj.save(stream)
    with ZipFile(stream) as z:
        return tuple(sorted((n,sha256(z.read(n)).digest()) for n in z.namelist()
                            if n not in ("docProps/core.xml","docProps/app.xml")))


def main():
    contract=json.loads(sys.argv[1])
    units={u["name"]:u for u in contract}
    opened={}
    def working(name):
        if name not in units:
            raise ValueError("not an owned output")
        if name not in opened:
            p=Path("/out")/name
            base=Path("/input")/units[name]["base"] if units[name].get("base") else None
            src=p if p.is_file() else base
            if name.lower().endswith(".docx"):
                from docx import Document
                obj=Document(src)
            elif name.lower().endswith(".pptx"):
                from pptx import Presentation
                obj=Presentation(src)
            elif name.lower().endswith(".xlsx"):
                from openpyxl import Workbook, load_workbook
                obj=load_workbook(src) if src else Workbook()
            else:
                raise ValueError("write this format directly")
            opened[name]=(obj,state(obj))
        return opened[name][0]
    exec(compile(sys.stdin.buffer.read(),"<work-package>","exec"),{"working":working,"__name__":"__main__"})
    for name,(obj,initial) in opened.items():
        if state(obj)!=initial:
            obj.save(Path("/out")/name)
            print("Changed object committed:",name)


if __name__=="__main__":
    main()
