"""Single model/tool smoke on a native DOCX. No verifier or model-generated code is loaded."""

import argparse
import hashlib
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zipfile import ZipFile

import requests
from lxml import etree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
PART = "word/document.xml"


def contents(cell):
    return "".join(cell.itertext(W + "t")).strip()


def run(dataset, task, out):
    out.mkdir(parents=True, exist_ok=False)
    definition = json.loads((dataset / "tasks" / f"{task}.json").read_text("utf-8"))
    (entry,) = definition["origin_files"]
    source = dataset / "task_files" / task / entry["dest"]
    with ZipFile(source) as z:
        root = ET.fromstring(z.read(PART))
    groups, tables = {}, []
    for t in root.iter(W + "tbl"):
        rows = [r.findall(W + "tc") for r in t.findall(W + "tr")]
        if len(rows) < 2:
            continue
        headers = tuple(contents(c) for c in rows[0])
        if headers not in groups:
            groups[headers] = dict(id=len(groups), headers=headers,
                                   example=[contents(c)[:60] for c in rows[1]])
        tables.append((groups[headers]["id"], rows[1:]))
    prompt = dict(instruction=definition["instruction"], tables=list(groups.values()),
                  tool="Apply a multiplier to numeric cells beneath selected columns. Return only a JSON object with factor (decimal string), decimal_places (null to keep exact result, otherwise 0..8), selections (array of {id, columns}, zero-based indices). Omit groups that should not change.")
    cfg = {}
    for line in Path(".env").read_text("utf-8-sig").splitlines():
        if line.startswith(("LLM_MODEL=", "LLM_API_KEY=", "LLM_BASE_URL=")):
            k, v = line.split("=", 1)
            cfg[k] = v.strip().strip("\"'")
    (out / "request.json").write_text(json.dumps(prompt, ensure_ascii=False), "utf-8")
    r = requests.post(cfg["LLM_BASE_URL"].rstrip("/") + "/responses",
                      headers={"Authorization": "Bearer " + cfg["LLM_API_KEY"]},
                      json={"model": cfg["LLM_MODEL"], "input": json.dumps(prompt, ensure_ascii=False),
                            "max_output_tokens": 6000}, timeout=(12, 150))
    r.raise_for_status()
    reply = r.json()
    body = "".join(c["text"] for m in reply["output"] for c in m.get("content", [])
                   if c.get("type") == "output_text")
    plan = json.loads(re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", body))
    (out / "decision.json").write_text(json.dumps(plan, ensure_ascii=False), "utf-8")
    factor, places = Decimal(str(plan["factor"])), plan["decimal_places"]
    assert factor.is_finite() and abs(factor) < 10000
    assert places is None or type(places) is int and 0 <= places <= 8
    signatures = list(groups)
    chosen = {}
    for s in plan["selections"]:
        i, cols = s["id"], s["columns"]
        assert type(i) is int and 0 <= i < len(signatures) and i not in chosen
        assert all(type(c) is int and 0 <= c < len(signatures[i]) for c in cols)
        chosen[i] = set(cols)
    edits = 0
    for i, rows in tables:
        for row in rows:
            for col in chosen.get(i, ()):
                if col >= len(row):
                    continue
                nodes = list(row[col].iter(W + "t"))
                if len(nodes) != 1 or not re.fullmatch(r"\d+(?:\.\d+)?", nodes[0].text or ""):
                    continue
                amount = Decimal(nodes[0].text) * factor
                if places is not None:
                    amount = amount.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
                nodes[0].text = format(amount.normalize(), "f")
                edits += 1
    dest = out / "delivery" / "result.docx"
    dest.parent.mkdir()
    with ZipFile(source) as original, ZipFile(dest, "x") as result:
        for info in original.infolist():
            result.writestr(info, ET.tostring(root, encoding="UTF-8", xml_declaration=True, standalone=True)
                            if info.filename == PART else original.read(info))
    receipt = dict(kind="restricted_docx_tool_not_codex_runner", model=cfg["LLM_MODEL"],
                   edits=edits, usage=reply.get("usage"), sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2), "utf-8")
    print(json.dumps(receipt))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("task")
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.dataset, a.task, a.out)
