"""Post-hoc native positive control for existing 089 series, not a general writer."""
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.chart.data_source import AxDataSource, NumDataSource, NumRef, StrRef
from openpyxl.utils.cell import absolute_coordinate, quote_sheetname


def edit(obj, assigned: list[dict], source_path: Path):
    path = Path(source_path)
    if path.is_dir():
        [path] = path.glob("*.xlsx")
    source = load_workbook(path, read_only=True)
    try:
        name = source.worksheets[0].title
    finally:
        source.close()
    if name not in obj or obj.worksheets[1].title == name:
        raise ValueError("missing original or target worksheet")
    charts = obj.worksheets[1]._charts
    updates = []
    touched = set()
    for row in assigned:
        [candidate] = row["observed"]["candidates"]
        key = tuple(candidate[n] for n in ("chart_index", "plot_index", "series_index"))
        if key in touched or not all(type(i) is int and i >= 0 for i in key):
            raise ValueError("invalid or repeated series assignment")
        touched.add(key)
        ci, pi, si = key
        series = charts[ci]._charts[pi].ser[si]
        refs = []
        for ref in row["source_refs"]:
            sheet, addr = ref.rsplit("!", 1)
            if sheet != name:
                raise ValueError("source mismatch")
            refs.append(quote_sheetname(name) + "!" + absolute_coordinate(addr))
        cat, val = refs
        updates.append((series, cat, val))
    for series, cat, val in updates:
        series.cat = AxDataSource(strRef=StrRef(f=cat))
        series.val = NumDataSource(numRef=NumRef(f=val))
