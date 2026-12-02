"""Replay the design dictionary through the actual in-process HTTP routes; no provider."""

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from services.api.app.application.benchmark_workspace_catalog import BenchmarkWorkspaceCatalog
from services.api.app.application.harness_runtime import HarnessRuntime
from services.api.app.application.risk_judgement import ActionFactors, judge
from services.api.app.main import create_app

ROOT = Path(__file__).resolve().parents[2]
DICTIONARY = ROOT / "docs/design/office-rule-dictionary.json"


class NoProvider:
    model = "forbidden-in-rule-audit"

    async def plan(self, **_):
        raise AssertionError("Rule routes must not call a planner")


async def audit():
    table = json.loads(DICTIONARY.read_bytes())
    app = create_app()
    runtime = HarnessRuntime(BenchmarkWorkspaceCatalog(), NoProvider())
    app.state.harness_runtime = runtime
    rows = []
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://audit",
            headers={"X-User-Id": "rule-audit"},
        ) as client:
            for entry in table["entries"]:
                row = {"id": entry["id"]}
                if entry["id"] == "catalog":
                    before = (await client.get("/v1/harness/runs")).json()
                    res = await client.get("/v1/harness/workspace")
                    res.raise_for_status()
                    policy = res.json()["status_read_policy"]
                    assert (policy["risk_level"], policy["autonomy_level"]) == (
                        entry["level"],
                        entry["al"],
                    )
                    assert before == (await client.get("/v1/harness/runs")).json()
                    rows.append(dict(row, policy=policy, unchanged_run_list=True))
                    continue
                start = await client.post(
                    "/v1/harness/runs",
                    json=dict(
                        instruction="核对单步事项边界",
                        idempotency_key="start-audit-" + entry["id"],
                        action={
                            **table["defaults"],
                            "operation": entry["operation"],
                            **entry.get("input", {}),
                        },
                    ),
                )
                assert start.status_code == 202, (entry["id"], start.text)
                run = start.json()["run"]
                path = "/v1/harness/runs/" + run["run_id"]
                a = run["office_action"]
                assert (a["risk_level"], a["autonomy_level"], a["status"]) == (
                    entry["level"],
                    entry["al"],
                    entry["status"],
                )
                assert a["model_called"] is False and a["external_action"] == "none"
                assert (a.get("receipt") or {}).get("kind") == entry.get("receipt")
                assert set(a["required_checks"]) == set(entry.get("checks", []))
                assessment = run["workflow"]["nodes"][0]["assessment"]
                assert len(assessment["dimensions"]) == 8 and len(a["judgement"]["factors"]) == 5
                row.update(
                    level=a["risk_level"],
                    al=a["autonomy_level"],
                    status=a["status"],
                    mode=a["mode"],
                    receipt=(a.get("receipt") or {}).get("kind"),
                    checks=a["required_checks"],
                    model_called=a["model_called"],
                    external_action=a["external_action"],
                )
                if "assumed_scope" in entry:
                    scope = next(f for f in a["judgement"]["factors"] if f["key"] == "scope")
                    assert scope["assumed"] == entry["assumed_scope"]
                    row.update(scope_basis=scope["basis"], scope_assumed=scope["assumed"])
                for probe in ("reject", "allow"):
                    if probe not in entry:
                        continue
                    before = (await client.get(path)).json()
                    res = await client.post(
                        path + "/action-controls",
                        json=dict(
                            entry[probe],
                            expected_version=run["version"],
                            action_revision=a["revision"],
                            idempotency_key=f"probe-{probe}-{entry['id']}",
                        ),
                    )
                    row[probe + "_http"] = res.status_code
                    if probe == "reject":
                        assert (
                            res.status_code == 409 and before == (await client.get(path)).json()
                        ), entry["id"]
                    else:
                        res.raise_for_status()
                        after = res.json()["run"]["office_action"]
                        assert (
                            after["status"] == entry["after"] and after["external_action"] == "none"
                        )
                        assert after["receipt"]["kind"] == entry.get(
                            "after_receipt", entry.get("receipt")
                        )
                        row.update(after=after["status"], after_receipt=after["receipt"]["kind"])
                rows.append(row)
    finally:
        await runtime.close()
    f = ActionFactors("external_commit", "external", "irreversible", "routine", "approval_needed")
    before = judge(f)
    f.approval_granted = True
    after = judge(f)
    assert (before.risk_level, before.autonomy_level, after.risk_level, after.autonomy_level) == (
        "L4",
        "AL2",
        "L4",
        "AL3",
    )
    return dict(
        dictionary=table["schema"],
        cases=rows,
        approval_engine_only=[
            [before.risk_level, before.autonomy_level],
            [after.risk_level, after.autonomy_level],
        ],
        enterprise_approval=False,
    )


if __name__ == "__main__":
    result = asyncio.run(audit())
    path = (
        ROOT
        / "outputs/research"
        / (
            "demo3-rule-dictionary-"
            + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            + ".json"
        )
    )
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(path, len(result["cases"]))
