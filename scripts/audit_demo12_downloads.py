"""Independently inspect downloaded bytes; does not call the application adapters."""

import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile


def main():
    root = Path("docs/reports/demo12-reliability-20260920")
    checks = []
    for receipt_path in sorted((root / "live").glob("*/receipt.json")):
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        snapshot = json.loads(receipt_path.with_name("snapshot.json").read_text(encoding="utf-8"))
        for artifact in receipt["files"]:
            path = receipt_path.with_name(artifact["file_name"])
            data = path.read_bytes()
            assert hashlib.sha256(data).hexdigest() == artifact["sha256"]
            assert len(data) == artifact["bytes"]
            record = {"run_id": receipt["run_id"], "file": str(path), "bytes_match_receipt": True}
            if path.suffix == ".csv":
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    reader = csv.DictReader(stream)
                    rows = list(reader)
                    columns = reader.fieldnames
                assert len(rows) == artifact["row_count"]
                record["row_count"] = len(rows)
                if path.stem in {"未付统计", "未收统计"}:
                    prefix = "unpaid" if path.stem == "未付统计" else "unreceived"
                    facts = next(item["finance_review_outcome"] for item in snapshot["effect_receipts"] if item.get("finance_review_outcome"))
                    total = sum((Decimal(row["期末余额"]) for row in rows), Decimal(0))
                    assert total == Decimal(str(facts[f"{prefix}_total"]))
                    assert len(rows) == facts[f"{prefix}_count"]
                    record["independent_total"] = str(total)
                if path.stem == "入职资产匹配表":
                    assert "紧急联系人" not in columns
                    assert len(rows) == 9
                    record["sensitive_column_removed"] = True
            if path.suffix == ".docx":
                with ZipFile(path) as archive:
                    document = ElementTree.fromstring(archive.read("word/document.xml"))
                    text = "".join(document.itertext())
                assert "71.4" in text and "100" in text
                record["release_actual_and_threshold_present"] = True
            checks.append(record)
    assert checks
    (root / "download-audit.json").write_text(json.dumps({"passed": True, "checks": checks,
        "boundary": "byte, row and Decimal consistency only; not business or semantic correctness"},
        ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"PASS: {len(checks)} downloaded files independently inspected")


if __name__ == "__main__":
    main()
