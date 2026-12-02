"""Audit a downloaded Finance-018 delivery independently with openpyxl.

Uses only pinned public inputs and saved public receipts, never the application
builder/verifier or private benchmark task/solution. Run with the bundled Python
runtime containing openpyxl; it is not a new production dependency.
"""

import argparse
import csv
import hashlib
import json
import shutil
import tempfile
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook


PERIODS = {
    "2025_h1": "2025往来明细-上半年.xlsx",
    "2025_h2": "2025往来明细-下半年.xlsx",
    "2026": "2026往来明细.xlsx",
}
HEADERS = ["科目名称", "客商名称", "方向", "期初余额", "本期借方", "本期贷方", "借方累计", "贷方累计", "方向", "期末余额"]
CSV_HEADERS = ["科目名称", "客商名称", "方向", "期末余额", "来源文件", "来源文件Ref", "来源位置"]


def source_rows(path):
    workbook = load_workbook(path, read_only=True, data_only=False)
    try:
        assert len(workbook.worksheets) == 1
        sheet = workbook.active
        values = list(sheet.values)
        assert list(values[0]) == HEADERS
        rows = {}
        for number, row in enumerate(values[1:], 2):
            if not any(value is not None for value in row):
                continue
            account = str(row[0]).strip()
            customer = str(row[1]).strip().strip("【】")
            direction = str(row[8]).strip()
            balance = Decimal(str(row[9])) if row[9] is not None else Decimal(0)
            assert direction in {"借", "贷", "平"} and balance.is_finite() and balance >= 0
            assert direction != "平" or balance == 0
            assert (account, customer) not in rows
            rows[(account, customer)] = (direction, balance, f"{sheet.title}!A{number}:J{number}")
        assert rows
        return rows
    finally:
        workbook.close()


def audit(folder, source_root):
    manifest = json.loads((source_root / "public-suite-manifest.json").read_text(encoding="utf-8"))
    inputs = [item for task in manifest["tasks"] for item in task["input_files"]]
    for item in inputs:
        path = source_root / item["path"]
        assert not path.is_symlink()
        data = path.read_bytes()
        assert len(data) == item["size"] and hashlib.sha256(data).hexdigest() == item["sha256"]
    receipt = json.loads((folder / "receipt.json").read_text(encoding="utf-8"))
    snapshot = json.loads((folder / "snapshot.json").read_text(encoding="utf-8"))
    assert {item["file_name"] for item in receipt["files"]} == {"未付统计.csv", "未收统计.csv", "跨期核对说明.md"}
    for item in receipt["files"]:
        data = (folder / item["file_name"]).read_bytes()
        assert len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"]
    tables = {}
    refs = {}
    for period, filename in PERIODS.items():
        matches = [item for item in inputs if Path(item["path"]).name == filename]
        assert len(matches) == 1
        tables[period] = source_rows(source_root / matches[0]["path"])
        identity = f"{manifest['source_commit']}:{matches[0]['path']}"
        refs[period] = "forte-" + hashlib.sha256(identity.encode()).hexdigest()[:16]
    facts = next(item["finance_review_outcome"] for item in snapshot["effect_receipts"] if item.get("finance_review_outcome"))
    files = []
    for filename, direction, prefix in [("未付统计.csv", "贷", "unpaid"), ("未收统计.csv", "借", "unreceived")]:
        expected = {key: value for key, value in tables["2026"].items() if value[0] == direction and value[1] > 0}
        with (folder / filename).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            assert reader.fieldnames == CSV_HEADERS
            actual = list(reader)
        keys = [(row["科目名称"], row["客商名称"]) for row in actual]
        assert len(keys) == len(set(keys)) == len(expected)
        assert set(keys) == set(expected)
        assert keys == sorted(keys, key=lambda key: (key[1], -expected[key][1], key[0]))
        for row, key in zip(actual, keys):
            expected_direction, expected_balance, locator = expected[key]
            assert row["方向"] == expected_direction
            assert Decimal(row["期末余额"]) == expected_balance
            assert row["来源位置"] == locator
            assert row["来源文件"] == PERIODS["2026"]
            assert row["来源文件Ref"] == refs["2026"]
        total = sum((value[1] for value in expected.values()), Decimal(0))
        assert len(expected) == facts[f"{prefix}_count"] and total == Decimal(facts[f"{prefix}_total"])
        artifact = next(item for item in snapshot["workspace_artifacts"] if item["file_name"] == filename)
        assert artifact["source_file_refs"] == [refs["2026"]]
        files.append({"file": filename, "rows": len(actual), "total": str(total), "all_rows_match_original": True, "locators_and_sort_match": True, "period": "2026"})
    common = set.intersection(*(set(table) for table in tables.values()))
    candidates = {key for key in common if all(table[key][0] == "借" and table[key][1] > 0 for table in tables.values())
                  and len({table[key][1] for table in tables.values()}) == 1}
    assert candidates == {(item["subject"], item["customer"]) for item in facts["candidates"]}
    assert len(candidates) == facts["candidate_count"]
    note = (folder / "跨期核对说明.md").read_text(encoding="utf-8")
    assert note.count("```json\n") == 1
    note_facts = json.loads(note.split("```json\n", 1)[1].split("```", 1)[0])
    for field in ("candidate_count", "candidates", "unpaid_count", "unpaid_total", "unreceived_count", "unreceived_total"):
        assert note_facts[field] == facts[field]
    for period, rows in tables.items():
        period_total = sum((row[1] for row in rows.values() if row[0] == "借" and row[1] > 0), Decimal(0))
        assert len(rows) == note_facts["period_summaries"][period]["row_count"]
        assert period_total == Decimal(note_facts["period_summaries"][period]["positive_debit_total"])
        assert note_facts["period_summaries"][period]["source_file_ref"] == refs[period]
        assert PERIODS[period] in note
    assert "不是付款、核销、记账或坏账确认" in note and "仍需财务复核" in note
    return {"passed": True, "run_id": snapshot["run_id"], "original_inputs_matching_manifest": len(inputs),
            "method": "openpyxl + Decimal + downloaded CSV and Markdown; no application adapter imports",
            "files": files, "three_period_candidates": len(candidates), "note_matches_recomputed_periods": True,
            "boundary": "Fixed Finance-018 arithmetic, rows, source locators and deliverable coverage only; not accounting approval or general model quality."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--source-root", type=Path, default=Path("demo-enterprise-data/forte"))
    parser.add_argument("--negative-checks", action="store_true")
    args = parser.parse_args()
    result = audit(args.folder, args.source_root)
    if args.negative_checks:
        result["tamper_detection"] = check_tamper_detection(args.folder, args.source_root)
    (args.folder / "independent-audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))


def check_tamper_detection(folder, source_root):
    detected = []
    for fault in ("amount", "locator", "missing_row"):
        with tempfile.TemporaryDirectory(prefix="finance-audit-") as temporary:
            target = Path(temporary)
            for name in ("receipt.json", "snapshot.json", "未付统计.csv", "未收统计.csv", "跨期核对说明.md"):
                shutil.copy2(folder / name, target / name)
            csv_path = target / "未付统计.csv"
            with csv_path.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            if fault == "amount":
                rows[0]["期末余额"] = str(Decimal(rows[0]["期末余额"]) + 1)
            elif fault == "locator":
                rows[0]["来源位置"] = "Sheet1!A999:J999"
            else:
                rows.pop()
            with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=CSV_HEADERS)
                writer.writeheader()
                writer.writerows(rows)
            # Refresh the receipt so rejection must come from source comparison.
            receipt = json.loads((target / "receipt.json").read_text(encoding="utf-8"))
            data = csv_path.read_bytes()
            for item in receipt["files"]:
                if item["file_name"] == csv_path.name:
                    item.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            (target / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
            try:
                audit(target, source_root)
            except AssertionError:
                detected.append(fault)
            else:
                raise AssertionError(f"Tamper was not detected: {fault}")
    return {"detected": detected, "updated_download_receipts": True, "original_delivery_unchanged": True}


if __name__ == "__main__":
    main()
