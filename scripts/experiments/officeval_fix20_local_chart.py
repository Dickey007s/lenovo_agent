"""Bounded, local chart repair adapter for OfficeVal 089/097/099.

Uses only the existing source-only CS audits. It never reads graders, invokes
models, or modifies the supplied source workbook.
"""
from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference

try:
    from scripts.experiments.officeval_cs_audit import verify as audit_089
    from scripts.experiments.officeval_cs_finance_tool import edit as edit_finance_bindings
    from scripts.experiments.officeval_cs_survey import verify as audit_survey
except ModuleNotFoundError:
    from officeval_cs_audit import verify as audit_089
    from officeval_cs_finance_tool import edit as edit_finance_bindings
    from officeval_cs_survey import verify as audit_survey


TASKS = {"officeval_089", "officeval_097", "officeval_099"}
MAX_WORKBOOK_BYTES = 128 * 1024 * 1024


def _task(task: str) -> str:
    key = str(task).lower()
    if key.isdigit():
        key = "officeval_" + key.zfill(3)
    if key not in TASKS:
        raise ValueError("unsupported chart task")
    return key


def _one_xlsx(path: Path) -> Path:
    path = Path(path)
    files = [path] if path.is_file() else sorted(path.glob("*.xlsx"))
    if len(files) != 1 or files[0].is_symlink() or files[0].stat().st_size > MAX_WORKBOOK_BYTES:
        raise ValueError("expected one bounded, regular XLSX")
    return files[0]


def _digest(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _audit(task: str, instruction: str, source_dir: Path, delivery: Path) -> list[dict]:
    task = _task(task)
    _one_xlsx(source_dir)
    if task.endswith("089"):
        rows = audit_089(task, source_dir, delivery)
    else:
        rows = audit_survey(task, source_dir, delivery)
    # The adapter may only operate on stable, independent chart requirement IDs.
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("duplicate audit requirement IDs")
    return rows


def inspect(task: str, instruction: str, source_dir: Path, seed_file: Path) -> list[dict]:
    """Return source-audit requirement states; no rubric or grade is consulted."""
    try:
        rows = _audit(task, instruction, source_dir, Path(seed_file))
    except (ValueError, OSError, KeyError, TypeError):
        return []
    source_ok = (all(row.get("protected", False) for row in rows) if _task(task).endswith("089")
                 else next((r.get("state") == "correct" for r in rows
                            if r.get("id") == "source_region"), False))
    normalized = []
    for row in rows:
        original = row.get("state", "unknown")
        can_repair = row.get("id") != "source_region" and source_ok and original in {"missing", "wrong"}
        if original == "wrong" and _task(task).endswith("089"):
            can_repair = can_repair and len(row.get("observed", {}).get("candidates", [])) == 1
        state = ("met" if original in {"correct", "met"} else
                 "missing" if original == "missing" and source_ok else
                 "missing" if original == "wrong" and can_repair else "unknown")
        normalized.append({**row, "prior_state": original,
                           "state": state,
                           "eligible": bool(can_repair), "evidence": row.get("observed", {})})
    return normalized


def _question_rows(source, question: int) -> tuple[int, int, list[int]]:
    starts = [(r, int(m.group(1))) for r in range(1, source.max_row + 1)
              if (m := re.match(r"第(\d+)题", str(source.cell(r, 1).value)))]
    for i, (start, q) in enumerate(starts):
        if q != question:
            continue
        end = starts[i + 1][0] - 1 if i + 1 < len(starts) else source.max_row
        data = [r for r in range(start + 2, end + 1)
                if source.cell(r, 2).value is not None and source.cell(r, 1).value != "本题有效填写人次"]
        return start, end, data
    raise ValueError("question anchor unavailable")


def _survey_chart(task: str, source, output, requirement: dict) -> None:
    question = int(requirement["observed"]["question"])
    start, end, data_rows = _question_rows(source, question)
    if not data_rows:
        raise ValueError("no supported source distribution")
    kind = requirement["chart_kind"]
    if kind == "pie":
        chart = PieChart()
    elif kind == "horizontal_bar":
        chart = BarChart()
        chart.type = "bar"
    else:
        raise ValueError("unsupported chart kind")
    # Preserve source rows and bind directly to the approved source sheet.
    chart.add_data(Reference(source, min_col=2, max_col=2,
                             min_row=data_rows[0], max_row=data_rows[-1]))
    chart.set_categories(Reference(source, min_col=1, min_row=data_rows[0], max_row=data_rows[-1]))
    output.add_chart(chart, f"E{start}")


def _finance_chart(task: str, source, output, requirement: dict) -> None:
    m = re.fullmatch(r"089-([A-Z])-([a-z]+)", requirement["id"])
    if not m or m.group(2) not in {"line", "column"}:
        raise ValueError("unsupported finance requirement")
    col, kind = m.groups()
    chart = LineChart() if kind == "line" else BarChart()
    if kind == "column":
        chart.type = "col"
    chart.add_data(Reference(source, min_col=ord(col) - 64, max_col=ord(col) - 64,
                             min_row=3, max_row=12), titles_from_data=True)
    chart.set_categories(Reference(source, min_col=1, min_row=4, max_row=12))
    output.add_chart(chart, f"N{2 + len(output._charts) * 15}")


def apply(task: str, instruction: str, source_dir: Path, src: Path, dst: Path,
          ids: list[str]) -> list[str]:
    """Copy a seed and repair only explicitly selected, audited missing/wrong IDs."""
    task = _task(task)
    source_path = _one_xlsx(source_dir)
    src, dst = Path(src), Path(dst)
    if not src.is_file() or src.is_symlink() or src.stat().st_size > MAX_WORKBOOK_BYTES:
        raise ValueError("invalid seed workbook")
    if src.resolve() == dst.resolve() or dst.exists():
        raise ValueError("destination must be new and distinct")
    before_source = _digest(source_path)
    baseline = _audit(task, instruction, source_dir, src)
    by_id = {row["id"]: row for row in baseline}
    if task.endswith("089"):
        if any(not by_id[i].get("protected") for i in ids if i in by_id):
            raise ValueError("finance source worksheet is not protected")
    elif by_id.get("source_region", {}).get("state") != "correct":
        raise ValueError("survey source region is not intact")
    if not ids or len(ids) != len(set(ids)) or any(i not in by_id for i in ids):
        raise ValueError("IDs must be unique audited requirements")
    if any(by_id[i]["state"] not in {"missing", "wrong"} for i in ids):
        raise ValueError("only verified missing/wrong requirements can be repaired")

    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    book = load_workbook(dst)
    try:
        if task.endswith("089"):
            wrong = [by_id[i] for i in ids if by_id[i]["state"] == "wrong"]
            for row in wrong:
                candidates = row.get("observed", {}).get("candidates", [])
                if len(candidates) != 1:
                    raise ValueError("wrong finance series is not uniquely addressable")
            if wrong:
                edit_finance_bindings(book, wrong, source_path)
            source = load_workbook(source_path, data_only=False, read_only=False)
            try:
                if len(book.worksheets) < 2:
                    raise ValueError("finance output requires existing chart worksheet")
                for req_id in ids:
                    if by_id[req_id]["state"] == "wrong":
                        continue
                    _finance_chart(task, source.worksheets[0], book.worksheets[1], by_id[req_id])
            finally:
                source.close()
        else:
            source = load_workbook(source_path, data_only=False, read_only=False)
            try:
                if source.worksheets[0].title not in book:
                    raise ValueError("seed must retain source worksheet")
                target = book[source.worksheets[0].title]
                # Wrong means one unambiguous chart was audited for this question;
                # replace only that question's chart, never neighboring charts.
                for req_id in ids:
                    req = by_id[req_id]
                    if req["state"] == "wrong":
                        q = int(req["observed"]["question"])
                        start, end, _ = _question_rows(source.worksheets[0], q)
                        matches = []
                        for chart in target._charts:
                            anchor = getattr(chart.anchor, "_from", None)
                            if anchor is not None and start <= anchor.row + 1 <= end:
                                matches.append(chart)
                        if len(matches) != 1:
                            raise ValueError("wrong chart is no longer uniquely addressable")
                        target._charts.remove(matches[0])
                    _survey_chart(task, source.worksheets[0], target, req)
            finally:
                source.close()
        book.save(dst)
    finally:
        book.close()
    if _digest(source_path) != before_source:
        raise RuntimeError("source workbook changed during repair")
    return list(ids)


def verify(task: str, instruction: str, source_dir: Path, src: Path, dst: Path,
           ids: list[str]) -> bool:
    """Require strict selected gain, no collateral regression, and immutable source."""
    task = _task(task)
    source_path = _one_xlsx(source_dir)
    src, dst = Path(src), Path(dst)
    if not src.is_file() or not dst.is_file() or src.resolve() == dst.resolve():
        return False
    source_before = _digest(source_path)
    try:
        before = _audit(task, instruction, source_dir, src)
        after = _audit(task, instruction, source_dir, dst)
    except (ValueError, OSError, KeyError, TypeError):
        return False
    if _digest(source_path) != source_before or len(ids) == 0 or len(ids) != len(set(ids)):
        return False
    b, a = {r["id"]: r for r in before}, {r["id"]: r for r in after}
    if set(b) != set(a) or any(i not in b for i in ids):
        return False
    if task.endswith("089"):
        if not all(r.get("protected", False) for r in before + after):
            return False
    else:
        if (b.get("source_region", {}).get("state") != "correct" or
                a.get("source_region", {}).get("state") != "correct"):
            return False
    if any(a[k].get("state") != b[k].get("state") or
           a[k].get("progress") != b[k].get("progress") for k in b if k not in ids):
        return False
    for key in ids:
        if b[key].get("state") not in {"missing", "wrong"}:
            return False
        if a[key].get("state") != "correct":
            return False
    return True
