"""Run inside the offline officeval-lab container; never submit the shadow workbook."""
import json
import posixpath
import re
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

from lxml import etree
from openpyxl import load_workbook

src, = Path("/source").glob("*.xlsx")
work = Path("/input") / src.name
code = json.loads(Path("/program").read_text())["code"]
observed = {}
for arm in ("original", "shadow"):
    if arm == "original":
        shutil.copyfile(src, work)
    else:
        with ZipFile(src) as z, ZipFile(work, "w") as out:
            wb = etree.fromstring(z.read("xl/workbook.xml"))
            sheet, = wb.xpath("//*[local-name()='sheet' and @name='Sheet1']")
            rid, = sheet.xpath("@*[local-name()='id']")
            rel = etree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
            target, = rel.xpath("//*[@Id=$rid]/@Target", rid=rid)
            part = target.lstrip("/") if target.startswith("/") else posixpath.normpath("xl/" + target)
            for info in z.infolist():
                data = z.read(info)
                if info.filename == part:
                    pattern = rb'(<c\b[^>]*\br="H19"[^>]*>\s*<v>)0\.049(</v>)'
                    data, n = re.subn(pattern, rb'\g<1>0.059\2', data)
                    assert n == 1
                out.writestr(info, data)
    result = subprocess.run([sys.executable, "-"], input=code.encode(), capture_output=True, timeout=90)
    result.check_returncode()
    product, = Path("/out").glob("*.xlsx")
    w = load_workbook(product, data_only=True)
    s = w["汇总"]
    assert s["C3"].value == "Sheet1"
    observed[arm] = [s[k].value for k in ("F3", "G3", "F4", "G4")]
    w.close()
    product.unlink()
a, b = observed.values()
print(json.dumps(dict(observed=observed, expected_F3=[.049,.059],
                      target_pass=a[0]==.049 and b[0]==.059,
                      controls_unchanged=a[1:]==b[1:])))
