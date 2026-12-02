from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

import pytest
from openpyxl import Workbook, load_workbook

from scripts.experiments.officeval_cs_bind_action_v2 import edit


@pytest.mark.parametrize("k,start,first,last",[(97,2,4,8),(99,25,27,30),(0,1,2,3)])
def test_missing_dimensions_with_real_bounds(tmp_path,k,start,first,last):
    if k:
        inputs=Path(__file__).resolve().parents[1]/"outputs/ov-full-data/task_files"/f"officeval_{k:03}"
        if not inputs.exists():
            pytest.skip("requires local OfficeVal source")
        path=next(inputs.glob("*.xlsx"))
    else:
        orig=tmp_path/"orig.xlsx"
        path=tmp_path/"no_dimension.xlsx"
        book=Workbook()
        for row in [("label","n"),("a","4"),("b","6")]:
            book.active.append(row)
        book.save(orig)
        with ZipFile(orig) as src, ZipFile(path,"w") as dst:
            for entry in src.infolist():
                data=src.read(entry)
                if entry.filename=="xl/worksheets/sheet1.xml":
                    root=ET.fromstring(data)
                    root.remove(root.find("{*}dimension"))
                    data=ET.tostring(root,encoding="utf-8")
                dst.writestr(entry,data)
    ro=load_workbook(path,read_only=True)
    assert (ro.active.max_row,ro.active.max_column)==(None,None)
    ro.close()
    book=load_workbook(path)
    sheet=book.active.title
    action=dict(id="test",kind="pie",source_sheet=sheet,target_sheet=sheet,
                categories=f"A{first}:A{last}",values=f"B{first}:B{last}",anchor=f"E{start}")
    owner=[dict(id="test",anchor_rows=[start,last])]
    with pytest.raises(ValueError,match="outside source bounds"):
        edit(book,[action|{"values":"ZZ1000:ZZ1001"}],owner,path)
    assert edit(book,[action],owner,path)=={"applied":["test"]}
