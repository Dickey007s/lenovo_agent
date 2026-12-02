"""Render only a self-check worksheet when the locked two-arm contrast is not identifiable."""
import argparse
import json
from pathlib import Path

from .demo2_attention_notice import FIELDS, archive_cases
from .demo2_notice_scope import scope


def render(report,template):
    if report["admit_original_ab"] or report["selection"]["policy"]!=report["selection"]["random"]:
        raise ValueError("not a collapsed attention comparison")
    cases=archive_cases()
    rows=[dict(id=c["id"],round=c["round"],asof=c["asof"],draft=c["draft"],gold=c["gold"],
               allowed=list(scope(c["sources"],c["round"],c["asof"]))) for c in cases]
    payload=dict(cases=rows,fields=FIELDS,sources=cases[0]["sources"],hints=report["selection"]["policy"])
    return template.replace("NOTICE_PAYLOAD",json.dumps(payload,ensure_ascii=False).replace("<",r"\u003c"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report",type=Path)
    p.add_argument("new_html",type=Path)
    a=p.parse_args()
    text=render(json.loads(a.report.read_bytes()),Path(__file__).with_suffix(".html").read_text(encoding="utf-8"))
    with a.new_html.open("x",encoding="utf-8") as f:
        f.write(text)
