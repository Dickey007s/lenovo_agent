"""Explicit, bounded real-provider checks through the public API.

No source edits, hidden task prompts or external business actions. Waiting gates
are saved before an explicitly selected test action. Never auto-select evidence.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx


SWARM = (
    "请形成一份跨职能只读风险与待办简报，分别核对以下五项要求：\n"
    "1. 核对产品管理目录的 PRD、上线配置、功能测试和兼容报告，列出上线证据与风险。\n"
    "2. 核对算法研发的 workflow.py、tools.py 和 search_agent.log，列出搜索 Agent 运行风险。\n"
    "3. 核对用户体验的交互规则、交互日志与页面规范，列出用户交互证据与未覆盖范围。\n"
    "4. 在第1项和第3项核对之后，比较产品风险与交互问题的影响和待办优先级。\n"
    "5. 在第2项核对之后，整理搜索 Agent 风险对应的待办与复核依据。\n"
    "前三项彼此独立，后两项须保留上述依赖；每项返回来源、关键发现、缺口与下一步。"
    "只核对材料，不生成代码或执行代码，不改原文件，不执行上线，不调用外部系统。"
    "不同工作线的样例资料不可当作同一产品的共同指标；只读风险发现不等于业务批准。"
)
CASES = {
    "onboarding": "请根据入职时间表和入职物资权限软件分配PDF，为3月20日至4月20日入职员工生成资产匹配表CSV，删除紧急联系人，新增电脑、显示器、其余物资、软件权限空间、独立工位五列，按日期排序并应用备注覆盖。不要采购或开通权限。",
    "finance": "核对2025年上半年、2025年下半年和2026年往来明细，生成2026年未付统计、未收统计及三期跨期核对说明，列出精确合计和固定口径的风险候选。不要付款、核销、记账或修改来源。",
    "release": "核对产品管理目录的PRD、上线配置及两份测试报告，判断能否上线。生成上线合规与风险报告和逐功能风险台账，列明未满足条件及整改建议；不执行上线或修改配置。",
    "swarm": SWARM,
    "single": SWARM,
}
READONLY = SWARM + (
    "本次只在任务页面展示核查发现，不生成任何新的报告或简报文件。"
    "五个工作包都只读取已有文件；第4、5项也只是只读交叉核对，不涉及业务审批或写入。"
    "请把五项都列入同一份依赖计划，前三项独立，后两项等其前置核对完成后执行，"
    "不要仅因尚未完成前序任务就将后两项从计划中移除。"
)
CASES.update({"swarm_readonly": READONLY, "single_readonly": READONLY})
CASES["swarm_handoff"] = (
    "只在页面展示只读分析，不要生成报告或文件。请分别核对以下五项要求，全部列入同一份依赖计划：\n"
    "1. 只读取产品管理 PRD_v2.5.md，摘出一项上线要求，明确这是规则而非已达标事实。\n"
    "2. 只读取算法研发 workflow.py，说明一个已经实现的流程步骤，不推断线上效果。\n"
    "3. 只读取用户体验 交互行为痛点及优化规则.md，说明一项明确的评估规则。\n"
    "4. 在第2项完成之后，基于其已采用摘要和同一 workflow.py，提出一个待人工复核的问题。\n"
    "5. 在第1、3项完成之后，基于这两项已采用摘要及两份原文，分别整理产品与交互复核待办，不当作同一项目的指标。\n"
    "前三项独立，后两项保留依赖且不得仅因等待就延后规划。每个下游须列明全部前序原文作为自己的输入来源。"
    "每项只形成一条简洁发现，引用一段唯一的连续原文；只讨论实际收到的片段。"
    "不修改原件、不执行代码、不调用外部系统、不审批或上线。"
)
TERMINAL = {"completed", "failed", "stopped"}


def save(path: Path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--base-url", default="http://localhost:8010")
    parser.add_argument("--output", type=Path, default=Path("docs/reports/demo12-reliability-20260920/live"))
    parser.add_argument("--continue-run", help="Continue one unfinished branch of this terminal Run")
    parser.add_argument("--stop-parent", action="store_true", help="Explicitly stop a waiting parent before targeted continuation")
    parser.add_argument("--run-id", help="Inspect/finish a previously started Run, without a new start")
    parser.add_argument("--pause-after-wave", action="store_true")
    args = parser.parse_args()
    folder = args.output / f"{args.case}-{datetime.now().strftime('%H%M%S')}"
    folder.mkdir(parents=True, exist_ok=False)
    start_time = time.monotonic()
    with httpx.Client(base_url=args.base_url, timeout=180, trust_env=False) as client:
        def request(method, path, **kwargs):
            response = client.request(method, "/v1/harness" + path, **kwargs)
            response.raise_for_status()
            return response.json()

        health = client.get("/v1/health").json()
        save(folder / "health.json", health)
        loop = {"max_rounds": 3, "max_files_per_round": 16, "max_model_calls": 12, "deadline_seconds": 600}
        if args.run_id:
            run = request("GET", f"/runs/{args.run_id}")
        elif args.continue_run:
            parent = request("GET", f"/runs/{args.continue_run}")
            if args.stop_parent and parent["status"] == "waiting_input":
                save(folder / "parent-waiting.json", parent)
                stop = {"command": "stop", "expected_version": parent["version"], "idempotency_key": str(uuid4())}
                request("POST", f"/runs/{parent['run_id']}/controls", json=stop)
                stop_deadline = time.monotonic() + 20
                while time.monotonic() < stop_deadline:
                    parent = request("GET", f"/runs/{args.continue_run}")
                    if parent["status"] in TERMINAL:
                        break
                    time.sleep(0.1)
            assert parent["status"] in TERMINAL
            branch = next(b for b in parent["branches"] if b["status"] != "completed")
            save(folder / "parent-before.json", parent)
            payload = {"branch_id": branch["branch_id"], "expected_version": parent["version"],
                       "expected_task_version": parent["task_version"], "idempotency_key": str(uuid4()), "loop": loop}
            save(folder / "continue-request.json", payload)
            run = request("POST", f"/runs/{parent['run_id']}/continue", json=payload)["run"]
            replay = request("POST", f"/runs/{parent['run_id']}/continue", json=payload)
            assert replay["run"]["run_id"] == run["run_id"] and replay["replayed"]
        else:
            payload = {"instruction": CASES[args.case], "idempotency_key": str(uuid4()), "loop": loop}
            save(folder / "start-request.json", payload)
            run = request("POST", "/runs", json=payload)["run"]
        run_id = run["run_id"]
        save(folder / "start.json", run)
        print(json.dumps({"case": args.case, "run_id": run_id, "folder": str(folder)}, ensure_ascii=False), flush=True)
        actions = []
        deadline = time.monotonic() + 750
        last_version = None
        waves = 0
        while time.monotonic() < deadline:
            run = request("GET", f"/runs/{run_id}")
            if run["version"] != last_version:
                save(folder / "snapshot.json", run)
                last_version = run["version"]
            if run["status"] in TERMINAL:
                break
            if run["status"] == "waiting_input":
                save(folder / f"waiting-{len(actions):02d}.json", run)
                step = run["rounds"][-1].get("next_step") or {}
                ready = step.get("ready_branch_ids") or []
                if not step and (run.get("topology_admission") or {}).get("mode") == "adaptive_readonly_workers":
                    # Initial admission precedes the first reservation/WorkUnit
                    # ledger. Only validated root Branches are dispatchable.
                    units = run["rounds"][-1].get("plan", {}).get("units", [])
                    roots = {unit["unit_id"] for unit in units if not unit.get("depends_on")}
                    ready = [branch["branch_id"] for branch in run["branches"]
                             if branch["unit_id"] in roots and branch["status"] == "running"
                             and not branch.get("depends_on")]
                if ready and args.case.startswith("single"):
                    body = {"command": "topology_override", "topology_mode": "single_controller",
                            "expected_version": run["version"], "idempotency_key": str(uuid4())}
                    request("POST", f"/runs/{run_id}/controls", json=body)
                elif ready and args.case.startswith("swarm"):
                    if args.pause_after_wave and waves:
                        break
                    body = {"branch_ids": ready[:3], "confirmed": True,
                            "expected_version": run["version"], "idempotency_key": str(uuid4())}
                    request("POST", f"/runs/{run_id}/workers", json=body)
                    waves += 1
                else:
                    # Evidence and business choices are not test harness decisions.
                    break
                actions.append(body)
                save(folder / "actions.json", actions)
                continue
            time.sleep(1)
        else:
            raise TimeoutError(f"Run {run_id} exceeded the bounded test deadline; inspect saved Snapshot")
        run = request("GET", f"/runs/{run_id}")
        save(folder / "snapshot.json", run)
        files = []
        for artifact in run.get("workspace_artifacts", []):
            if artifact["verifier_status"] != "passed":
                continue
            response = client.get(artifact["download_path"])
            response.raise_for_status()
            name = Path(artifact["file_name"]).name
            (folder / name).write_bytes(response.content)
            file = {"file_name": name, "bytes": len(response.content), "sha256": hashlib.sha256(response.content).hexdigest()}
            if name.endswith(".csv"):
                rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
                file["row_count"] = len(rows)
            files.append(file)
        if args.continue_run:
            after = request("GET", f"/runs/{parent['run_id']}")
            assert after == parent, "Parent Snapshot changed during child continuation"
            assert run["task_id"] == parent["task_id"]
            assert set(run["recheck_file_refs"]) == set(branch["missing_file_refs"] or branch["input_file_refs"])
            save(folder / "continuation-checks.json", {"parent_unchanged": True, "same_task": True, "exact_branch_scope": True, "idempotent_replay": True})
        receipt = {
            "captured_at": datetime.now(timezone.utc).isoformat(), "run_id": run_id,
            "task_id": run["task_id"], "status": run["status"], "case": args.case,
            "health": health, "budget": run["budget"], "topology": run.get("topology_admission"),
            "wall_seconds": round(time.monotonic() - start_time, 2), "confirmed_actions": len(actions),
            "worker_count": len(run.get("worker_runs", [])),
            "output_policy": run.get("contract", {}).get("output_policy"),
            "contributions": [{"gate_status": item["gate_status"], "branch_id": item["branch_id"],
                               "input_contribution_ids": item.get("input_contribution_ids", [])}
                              for item in run.get("contributions", [])],
            "narrative_reconciliation": run.get("narrative_reconciliation"), "files": files,
            "external_action": "none", "semantic_correctness_verified": False,
        }
        save(folder / "receipt.json", receipt)
        print(json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
