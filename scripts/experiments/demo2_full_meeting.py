"""Whole-meeting A1 check. Never dispatch a Run; never use the answer summary as input."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.api.app.api.minutes_routes import router
from services.api.app.application.minutes_splitter import MAX_MINUTES_CHARS
from services.api.app.config import get_settings

URL = "https://www.w3.org/2011/08/10-i18n-minutes.html"
SOURCE_SHA = "926eae024b94bf9c4f451eaab071f6152e0c4943f874d0f567628f4ebc1f6046"
# Original meeting-body positions; the five distinct scribe assignments precede five bot copies.
GOLD = {14: "action01", 17: "action02", 22: "action03", 36: "action04", 41: "action05"}
CONDITIONS = ("with_scribe", "discussion_only")


def sha(content):
    return hashlib.sha256(content).hexdigest()


def projection(content, condition):
    if sha(content) != SOURCE_SHA or condition not in CONDITIONS:
        raise ValueError("Unknown source revision or condition")
    root = ET.fromstring(content.replace(b"&nbsp;", b"&#160;"))
    body = root.find(".//{*}body")
    # Use one continuous body, never select topics by whether they have an outcome.
    meeting = body.find("{*}div[@class='meeting']")
    summary_ids = {a.get("href", "").split("#")[-1] for a in body.findall("{*}a")}
    assert set(GOLD.values()) == summary_ids
    rows = {}
    for i, n in enumerate(meeting):
        line = " ".join("".join(n.itertext()).split())
        if not line or line.startswith("<trackbot> Created ACTION-"):
            continue
        if i in GOLD:
            assert line.startswith("<scribe> ACTION:") and "#" + GOLD[i] + "]" in line
            if condition == "discussion_only":
                continue
            line = line.split(" [recorded in ", 1)[0]
        rows[i] = line
    text = "\n".join(rows.values())
    assert len(text) <= MAX_MINUTES_CHARS and len(text) > 4000
    assert "Summary of Action Items" not in text and "[recorded in" not in text
    assert "<trackbot> Created" not in text and "close ACTION-62" in text
    assert text.count("<scribe> ACTION:") == (5 if condition == "with_scribe" else 0)
    return text, rows


def locate(quote, rows):
    # Keep reconstructible offsets, not a second published copy of the meeting transcript.
    return {"chars": len(quote), "sha256": sha(quote.encode()), "positions": [
        [i, m.start()] for i, line in rows.items() for m in re.finditer(re.escape(quote), line)
    ] if quote else []}


def trial(content, condition, client, simulated):
    text, rows = projection(content, condition)
    r = client.post("/v1/harness/minutes/split", json={"minutes": text, "simulated": simulated})
    out = {"condition": condition, "requested": "rules" if simulated else "model-enabled",
           "chars": len(text), "meeting_nodes": list(rows), "input_sha256": sha(text.encode()), "http": r.status_code}
    if not r.is_success:
        return out
    s = r.json()
    out.update(method=s["method"], human=[[locate(q, rows) for q in h["quotes"]] for h in s["human_followups"]],
               candidates=[{"kind": t["candidate_kind"], "title": t["title"],
                            "anchor": locate(t["source_quote"], rows)} for t in s["todos"]])
    return out


def audit_recorded_assignments(report):
    """Check direct scribe anchors, not whether other discussion paraphrases were sufficient."""
    if report["html_sha256"] != SOURCE_SHA or {int(k): v for k, v in report["reference_nodes"].items()} != GOLD:
        raise ValueError("receipt does not match the pinned reference")
    matches = [a for a in report["attempts"] if a["condition"] == "with_scribe" and a["requested"] == "model-enabled"]
    if len(matches) != 1 or matches[0].get("method") != "model":
        raise ValueError("no unique adopted model split")
    rows = matches[0]["human"]
    groups = [{GOLD[n] for q in note if len(q["positions"]) == 1
               for n, _ in q["positions"] if n in GOLD} for note in rows]
    return {aid: {"notes": [i for i, group in enumerate(groups, 1) if aid in group],
                  "status": "no_direct_anchor" if not any(aid in g for g in groups) else
                            "duplicated" if sum(aid in g for g in groups) > 1 else
                            "merged" if any(aid in g and len(g) > 1 for g in groups) else "separate"}
            for aid in GOLD.values()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_output", type=Path)
    p.add_argument("--model", action="store_true", help="Also call the configured splitter once per condition")
    p.add_argument("--audit", action="store_true", help="Audit existing receipt without fetching or calling a model")
    args = p.parse_args()
    if args.audit:
        if args.model:
            p.error("audit cannot request a model")
        print(json.dumps(audit_recorded_assignments(json.loads(args.new_output.read_bytes())), indent=2))
        return
    content = httpx.get(URL, timeout=30).raise_for_status().content
    for condition in CONDITIONS:
        projection(content, condition)
    settings = get_settings()
    if args.model and not (settings.llm_api_key and settings.llm_base_url):
        p.error("model credentials not configured")
    app = FastAPI()
    app.include_router(router)
    result = {"url": URL, "html_sha256": SOURCE_SHA, "reference_nodes": GOLD,
              "model": settings.llm_model if args.model else None, "attempts": []}
    with args.new_output.open("x", encoding="utf-8") as f, TestClient(app) as client:
        for condition in CONDITIONS:
            for simulated in ([True, False] if args.model else [True]):
                row = trial(content, condition, client, simulated)
                result["attempts"].append(row)
                f.seek(0)
                json.dump(result, f, ensure_ascii=False, indent=2)
                f.truncate()
                f.flush()
                print(condition, row.get("method"), row["http"], "human:", len(row.get("human", [])),
                      "candidates:", len(row.get("candidates", [])), flush=True)


if __name__ == "__main__":
    main()
