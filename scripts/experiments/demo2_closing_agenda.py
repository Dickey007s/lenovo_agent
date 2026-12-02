"""Paired HTTP probes for final meeting decisions; calls minutes/split only."""
import argparse
import json
from pathlib import Path

import httpx

FIRST = "请从《青枫画册清单》摘录归档介质和签名要求。"
SECOND = "请从《海棠展签说明》核对底色和页脚。"
AGENDA = f"本周待办\n1. {FIRST}\n2. {SECOND}"
CASES = [
    ("keep-first", AGENDA + "\n会末更正：主持人撤回第二项，第一项照办。", ["青枫"]),
    ("keep-second", AGENDA + "\n会末更正：第一项取消；保留第2项。", ["海棠"]),
    ("keep-none", AGENDA + "\n会末更正：撤回第一项、撤回第二项。", []),
    ("keep-both", AGENDA + "\n会末更正：第一项照办，第二项照办。", ["青枫", "海棠"]),
    ("conditional", AGENDA + "\n会末更正：如果时间不够就撤回第二项。", None),
    ("unknown-number", AGENDA + "\n会末更正：撤回第三项。", None),
    ("old-record", AGENDA + "\n三、上周回顾\n会末更正：撤回第二项。", ["青枫", "海棠"]),
]


def probe(client, url, name, minutes, expected, rules):
    r = client.post(url + "/v1/harness/minutes/split", json=dict(minutes=minutes, simulated=rules))
    if r.status_code not in (200, 422):
        r.raise_for_status()
    body = r.json()
    todos = body.get("todos", [])
    witnesses = []
    for t in todos:
        quote = t["source_quote"]
        keys = [k for k in ("青枫", "海棠") if k in t["instruction"]]
        witnesses.append(keys[0] if len(keys) == 1 and keys[0] in quote and quote in minutes else "?")
    matches = ((r.status_code == 422 and "会末更正" in str(body.get("detail")))
               if expected is None else r.status_code == 200 and sorted(witnesses) == sorted(expected))
    return dict(case=name, route="rules" if rules else "model-enabled", http=r.status_code,
                method=body.get("method"), witnesses=witnesses, matches=matches, response=body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", help="old local API URL")
    parser.add_argument("after", help="new local API URL")
    parser.add_argument("new_report", type=Path)
    parser.add_argument("--model", action="store_true", help="also probe two unambiguous notes with configured provider")
    args = parser.parse_args()
    rows = []
    with httpx.Client(timeout=90, trust_env=False) as client:
        for case in CASES:
            for rules in ([True, False] if args.model and case[0] in ("keep-first", "keep-none") else [True]):
                for version, url in (("before", args.before), ("after", args.after)):
                    row = probe(client, url.rstrip("/"), *case, rules)
                    rows.append(dict(version=version, **row))
                    print(version, row["case"], row["route"], row["http"], row["method"], row["matches"], flush=True)
    with args.new_report.open("x", encoding="utf-8") as f:
        json.dump(dict(cases=CASES, rows=rows), f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
