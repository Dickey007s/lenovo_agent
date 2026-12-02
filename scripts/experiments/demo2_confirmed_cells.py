"""Candidate extraction route for an explicitly bound row and ordered set of columns. No model."""
import json
from datetime import datetime, timezone

from .demo2_field_review import SCHEMA, SPEC, cases, digest
from .replay_demo2_manifest_v2 import ROOT
from services.api.app.application.benchmark_workspace_catalog import BenchmarkWorkspaceCatalog


def extract(preview, *, file_ref, row_number, bindings, identifiers, required):
    if preview.get("file_ref") != file_ref or preview.get("kind") != "table":
        raise ValueError("source changed")
    if not required or len(set(required)) != len(required) or not identifiers:
        raise ValueError("incomplete field contract")
    rows = [r for r in preview["rows"] if r["row_number"] == row_number]
    if len(rows) != 1:
        raise ValueError("row unavailable or ambiguous")
    values, headers = rows[0]["values"], preview["columns"]
    if len(headers) != len(values):
        raise ValueError("incomplete row")
    seen = set()
    for field in dict.fromkeys([*identifiers, *required]):
        if field not in bindings:
            raise ValueError("unknown field")
        pos, title = bindings[field]
        if type(pos) is not int or not 1 <= pos <= len(headers) or headers[pos-1] != title or pos in seen:
            raise ValueError("column changed or ambiguous")
        seen.add(pos)
    if any(values[bindings[k][0]-1] != v for k, v in identifiers.items()):
        raise ValueError("row identity changed")
    return [{"field": field, "value": values[bindings[field][0]-1],
             "anchor": {"file_ref": file_ref, "row": row_number, "column": bindings[field][0]}}
            for field in required]


def run():
    catalog = BenchmarkWorkspaceCatalog()
    spec = json.loads(SPEC.read_bytes())
    results = []
    for case_id, problem, _ in cases(spec):
        name = case_id.split("-")[0]
        table = spec["tables"][name]
        ids = SCHEMA[name][2]
        bindings = {k:(i, "方向" if k in {"期初方向", "期末方向"} else k) for i,k in enumerate(ids,1)}
        preview = catalog.public_file(table["source"])
        items = extract(preview, file_ref=table["source"], row_number=table["row"], bindings=bindings,
                        identifiers={k:table["values"][k] for k in table["keys"]}, required=problem["required"])
        # Fixture intentionally pseudonymizes this one value. Compare the live cell to the frozen
        # de-identified value only through the same substitution used when creating the fixture.
        original_row = next(r for r in preview["rows"] if r["row_number"] == table["row"])
        results.append(dict(case=case_id, fields=[i["field"] for i in items], anchors=[i["anchor"] for i in items],
                            correct_values=all(item["value"] == original_row["values"][item["anchor"]["column"]-1]
                            and ("样例联系人甲（脱敏）" if item["field"] == "紧急联系人" else item["value"])
                            == table["values"][item["field"]] for item in items),
                            exact_fields=[i["field"] for i in items] == problem["required"]))
    dest = ROOT/"outputs/research"/("demo2-confirmed-cells-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    with dest.open("x", encoding="utf-8") as f:
        json.dump(dict(spec_digest=digest(spec), model_calls=0, rows=results), f, ensure_ascii=False, indent=2)
    print(dest.name, sum(r["correct_values"] and r["exact_fields"] for r in results), "/", len(results))


if __name__ == "__main__":
    run()
