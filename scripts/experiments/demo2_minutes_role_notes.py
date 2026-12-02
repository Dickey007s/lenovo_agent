"""Replay current split endpoint in-process; send minutes only, never create Runs."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from fastapi import FastAPI
from fastapi.testclient import TestClient

from scripts.experiments.demo2_route_quality_pilot import load_env
from services.api.app.api import minutes_routes


ZH = {
    "assigned": ("本次会后分工：\n陈宁：界面草图。\n李言：组件方案。", ["陈宁：界面草图。", "李言：组件方案。"]),
    "role_only": ("岗位说明（不是本次分工）：\n陈宁：界面草图。\n李言：组件方案。\n本次未分派新工作。", []),
    "past": ("上周回顾：\n陈宁：界面草图。\n李言：组件方案。\n以上已交付，本周没有新增分工。", []),
    "unassigned": ("讨论备选分工：\n陈宁：界面草图？\n李言：组件方案？\n两人均未认领，本次暂不安排。", []),
    "mixed": ("岗位介绍：陈宁平时负责界面草图。\n会后已定分工：李言：组件方案。\n请办公助手摘录本期材料里的验收日期。", ["李言：组件方案。"]),
}


def main(out):
    out.mkdir(exist_ok=False, parents=True)
    def save(name, obj):
        with (out / name).open("x", encoding="utf8") as stream:
            json.dump(obj, stream, ensure_ascii=False, indent=2)
    with ZipFile("docs/evidence/DEMO2-AMI-MINUTES-RECEIPTS-20261122.zip") as z:
        freeze = json.loads(z.read(next(n for n in z.namelist() if "holdout" in n and n.endswith("freeze.json"))))
    targets = ["UID: user interface concept.", "ME: trend watching.", "ID: components concept."]
    cases = {**ZH, **{arm: (text, targets) for arm, text in freeze["minutes"]["ES2006b"].items()}}
    save("protocol.json", dict(cases=cases, todo_expected_only_in="mixed", credit=freeze["provenance"],
         standard="Chinese sets are authored controls. For AMI count only three source-supported reference records, allow unrelated valid notes. 422 is a refusal, not a passed extraction."))
    cfg = load_env()
    app = FastAPI()
    app.include_router(minutes_routes.router)
    settings = SimpleNamespace(llm_model=cfg["LLM_MODEL"], llm_api_key=cfg["LLM_API_KEY"],
                               llm_base_url=cfg["LLM_BASE_URL"], llm_timeout_seconds=90)
    with patch.object(minutes_routes, "get_settings", return_value=settings), TestClient(app) as client:
        for name, (text, expected) in cases.items():
            response = client.post("/v1/harness/minutes/split", json={"minutes": text})
            body = response.json()
            notes = body.get("human_followups", [])
            hits = [s for s in expected if any(s in q for n in notes for q in n["quotes"])]
            save(name+".json", dict(status=response.status_code, response=body, witnesses_found=hits,
                                    model=settings.llm_model))
            print(name, response.status_code, body.get("method"), len(notes), len(hits), len(body.get("todos", [])), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("outputs/research") /
                        ("demo2-role-notes-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")))
    main(parser.parse_args().out)
