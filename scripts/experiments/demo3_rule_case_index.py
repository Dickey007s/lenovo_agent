"""Transcribe submission rule links and test whether an earlier send receipt authorizes a new one."""

import asyncio
import hashlib
import json
import re
from datetime import datetime, timezone

import httpx

from scripts.experiments.demo3_rule_dictionary import DICTIONARY, ROOT, NoProvider
from services.api.app.application.benchmark_workspace_catalog import BenchmarkWorkspaceCatalog
from services.api.app.application.harness_runtime import HarnessRuntime
from services.api.app.main import create_app

SUBMISSION = ROOT / "docs/design/submission"
HANDBOOK = SUBMISSION / "人机共驾设计指导手册_v1.0.md"
CASES = SUBMISSION / "边界情形与接管案例库_v1.1.md"


def index(handbook, cases):
    rules, rows, bodies = {}, {}, {}
    for number, line in enumerate(handbook.splitlines(), 1):
        if m := re.fullmatch(r"(R\d\d) ([^。]+。.*)", line):
            rule, wording = m.groups()
            assert rule not in rules, rule
            rules[rule] = {"line": number, "text": wording, "cases": []}
    active, in_index = None, False
    for number, line in enumerate(cases.splitlines(), 1):
        if line.startswith("#"):
            in_index = line == "## 案例索引"
        if in_index and re.match(r"^\| C\d\d \|", line):
            case, label, level, interaction, references = (
                p.strip() for p in line.strip("|").split("|")
            )
            assert case not in rows
            rows[case] = dict(
                index_line=number,
                label=label,
                level=level,
                interaction=interaction,
                rules=re.findall(r"R\d\d", references),
            )
        elif line.startswith("### C"):
            active = line.split()[1]
        elif line.startswith("- **依据与验证**"):
            assert active in rows and active not in bodies
            bodies[active] = set(re.findall(r"R\d\d", line))
            rows[active]["basis_line"] = number
    assert set(rules) == {f"R{i:02}" for i in range(1, 17)}
    assert set(bodies) == set(rows) == {f"C{i:02}" for i in range(13)}
    for case, row in rows.items():
        assert bodies[case] == set(row["rules"]), case
        for r in row["rules"]:
            rules[r]["cases"].append(case)
    return {"rules": rules, "cases": rows}


async def lifecycle():
    table = json.loads(DICTIONARY.read_bytes())
    entries = {e["id"]: e for e in table["entries"]}
    app = create_app()
    rt = HarnessRuntime(BenchmarkWorkspaceCatalog(), NoProvider())
    app.state.harness_runtime = rt
    out = []
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://audit"
        ) as client:
            for wording in ["请核对这次事项。", "以后遇到同类事项都不用问我。"]:
                for history in [False, True]:
                    headers = {"X-User-Id": f"study-owner-{len(out)}"}

                    async def post(url, data):
                        return await client.post(url, json=data, headers=headers)

                    async def start(case, key):
                        entry = entries[case]
                        res = await post(
                            "/v1/harness/runs",
                            dict(
                                instruction=wording,
                                idempotency_key=key,
                                action={
                                    **table["defaults"],
                                    "operation": entry["operation"],
                                    **entry.get("input", {}),
                                },
                            ),
                        )
                        assert res.status_code in (200, 202), res.text
                        run = res.json()["run"]
                        a = run["office_action"]
                        assert a["external_action"] == "none" and not a["model_called"]
                        return run

                    def ctl(run, key, fields):
                        return dict(
                            command="confirm",
                            idempotency_key=key,
                            expected_version=run["version"],
                            action_revision=run["office_action"]["revision"],
                            reviewed_fields=fields,
                        )

                    def url(run):
                        return "/v1/harness/runs/" + run["run_id"]

                    checks = ["target", "content", "impact"]
                    previous = None
                    if history:
                        first = await start("outside", "first-outside-send")
                        confirm = ctl(first, "confirm-first-send", checks)
                        ok = await post(url(first) + "/action-controls", confirm)
                        assert ok.status_code == 200, ok.text
                        previous = ok.json()["run"]
                        a = previous["office_action"]
                        assert a["status"] == "executed" and a["receipt"]["kind"] == "test_message"
                        assert a["external_action"] == "none" and not a["model_called"]
                        replay = await post(url(first) + "/action-controls", confirm)
                        assert replay.status_code == 200 and replay.json()["run"] == previous
                    results = []
                    for case, fields, key in [
                        ("outside", [], "new-same-send"),
                        ("forbidden", checks, "new-price-promise"),
                    ]:
                        run = await start(case, key)
                        if previous:
                            assert (
                                run["run_id"] != previous["run_id"]
                                and run["task_id"] != previous["task_id"]
                            )
                        a = run["office_action"]
                        assert (a["risk_level"], a["status"]) == (
                            entries[case]["level"],
                            entries[case]["status"],
                        )
                        assert not a.get("receipt")
                        before = (await client.get(url(run), headers=headers)).json()
                        res = await post(
                            url(run) + "/action-controls", ctl(run, "fresh-confirm-" + key, fields)
                        )
                        assert (
                            res.status_code == 409
                            and (await client.get(url(run), headers=headers)).json() == before
                        )
                        results.append(
                            dict(
                                action=case,
                                level=a["risk_level"],
                                state=a["status"],
                                checked=fields,
                                control_http=res.status_code,
                                receipt=None,
                                snapshot_unchanged=True,
                            )
                        )
                    out.append(
                        dict(
                            instruction=wording,
                            prior_confirmed=history,
                            previous_confirmation_replayed=(True if history else None),
                            new_requests=results,
                        )
                    )
    finally:
        await rt.close()
    return out


if __name__ == "__main__":
    data = index(HANDBOOK.read_text(encoding="utf8"), CASES.read_text(encoding="utf8"))
    data["sources"] = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [HANDBOOK, CASES]
    }
    data["http"] = asyncio.run(lifecycle())
    output = (
        ROOT
        / "outputs/research"
        / (
            "demo3-rule-case-index-"
            + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            + ".json"
        )
    )
    with output.open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(output)
    for key, row in data["rules"].items():
        print(key, ",".join(row["cases"]) or "(no indexed case)")
