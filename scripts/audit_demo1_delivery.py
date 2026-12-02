"""Inspect downloaded CSV/DOCX bytes independently of the application adapters."""
import csv
import json
import sys
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

root = Path(sys.argv[1])
snapshot = json.loads((root / "snapshot.json").read_text(encoding="utf-8"))
checks = []
levels = {"none": "无", "minor": "次要", "major": "主要", "severe": "严重"}
for artifact in snapshot["workspace_artifacts"]:
    file = root / artifact["file_name"]
    assert file.stat().st_size == artifact["size"]
    outcome = artifact["business_gate_outcome"]
    check = {"file": file.name, "bytes": file.stat().st_size, "size_matches": True}
    if file.suffix == ".csv":
        with file.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        by_id = {row["功能编号"]: row for row in rows}
        assert len(by_id) == len(rows) == len(outcome["records"])
        for record in outcome["records"]:
            row = by_id[record["record_id"]]
            assert row["最终等级"] == levels[record["final_risk_level"]]
            assert row["功能名称"] == record["title"]
            assert row["整改动作"] == record["remediation_action"]
        check.update(row_count=len(rows), unique_ids=True, records_match_snapshot=True)
    if file.suffix == ".docx":
        with ZipFile(file) as archive:
            assert archive.testzip() is None
            doc = ElementTree.fromstring(archive.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        text = "".join(doc.itertext())
        assert outcome["decision"] in text
        assert "没有执行上线" in text or "不执行上线" in text
        tables = doc.findall(".//w:tbl", ns)
        assert len(tables) >= 6
        check.update(valid_zip_xml=True, table_count=len(tables), decision_present=True)
    checks.append(check)
assert len(checks) == 2
result = {"passed": True, "checks": checks,
          "boundary": "File structure and Snapshot consistency only; not independent source-rule or business approval verification"}
(root / "download-audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False))
