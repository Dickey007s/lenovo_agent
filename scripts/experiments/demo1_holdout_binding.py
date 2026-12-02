"""Held-out, excerpt-only test: raw records -> extracted facts -> shadow stopping decision."""

import argparse
import asyncio
from dataclasses import asdict
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re

from .demo1_scoped_stop import Record, Scope, decide
from .demo2_evidence_slot_merge import decode_reply
from .demo2_zh_intake_contracts import get_settings, httpx, invoke, save
from .replay_demo2_manifest_v2 import digest


DOCS = {
    "f_sep": dict(url="https://meetbot.fedoraproject.org/meeting_matrix_fedoraproject-org/2025-09-11/fedora-linux-43-beta-go-no-go.2025-09-11-17.01.html",
                  text="F43 Beta shifts to target date #1: Tuesday 2025-10-21\n"
                  "F43 Final shifts to target the early release date of 2025-10-21. F43 Beta will ship on 2025-09-16."),
    "f_oct": dict(url="https://meetbot.fedoraproject.org/meeting_matrix_fedoraproject-org/2025-10-23/f43-final-go-no-go-meeting.2025-10-23-17.01.html",
                  text="AGREED: Fedora Linux 43 Final is GO\n"
                  "INFO: Fedora Linux 43 Final will release on the current target date 2025-10-28"),
    "f_42": dict(url="https://meetbot-raw.fedoraproject.org/meeting_matrix_fedoraproject-org/2025-04-10/fedora-linux-final-go-no-go-meeting.2025-04-10-17.01.html",
                 text="AGREED: Fedora Linux 42 Final is GO and will be shipped on Tuesday, April 15 on the early target"),
    "p_portal": dict(url="https://cfp.in.pycon.org/2025/",
                     text="Submission Deadline: 18 May 2025\nSchedule Announcement: 7 July 2025"),
    "p_talk": dict(url="https://in.pycon.org/2025/cfp/talks/",
                   text="Talks and Workshops\nSubmission Deadline: 18 May 2025\nSchedule Announcement: 10 July 2025"),
    "p_poster": dict(url="https://in.pycon.org/2025/cfp/poster/",
                     text="Poster Presentations\nSubmission Deadline: ~~10 August 2025~~ 17 August 2025 (extended)"),
}

SCOPES = {
    "f43f": Scope("Fedora", "43", "final", "approved_date"),
    "f43p": Scope("Fedora", "43", "final", "planning_target"),
    "f43b": Scope("Fedora", "43", "beta", "approved_date"),
    "f42f": Scope("Fedora", "42", "final", "approved_date"),
    "pt": Scope("PyCon India", "2025", "talks_workshops", "submission_deadline"),
    "pp": Scope("PyCon India", "2025", "poster", "submission_deadline"),
    "ps": Scope("PyCon India", "2025", "talks_workshops", "schedule_announcement"),
}

# Evaluator only. IDs and the source-to-field answer never enter the prompt.
FACTS = {
    "f_planned": ("f_sep", "f43p", "2025-10-21", 2, ()),
    "f_beta": ("f_sep", "f43b", "2025-09-16", 2, ()),
    "f_final": ("f_oct", "f43f", "2025-10-28", 2, ()),
    "f_prev": ("f_42", "f42f", "2025-04-15", 1, ()),
    "p_old": ("p_poster", "pp", "2025-08-10", 2, ()),
    "p_new": ("p_poster", "pp", "2025-08-17", 2, ("p_old",)),
    "p_talk": ("p_talk", "pt", "2025-05-18", 2, ()),
    "p_portal_announce": ("p_portal", "ps", "2025-07-07", 2, ()),
    "p_talk_announce": ("p_talk", "ps", "2025-07-10", 3, ()),
}

EXTRACT = """提取下列交接目标涉及的日期声明，返回 JSON 且仅有 records 数组。
每条对象仅有 id, scope, source, quote, value, approval, replaces。
scope 用给定的规范标识，只列目标版本或轨道相同、字段相同的声明。把已被明确替代的旧声明也列出，否则无法核对替代关系。
source 为资料编号，quote 逐字复制一整行原文（包含该日期）；value 为 ISO YYYY-MM-DD；缺年份不要猜，除非同一资料标题或任务明确给出。
approval 仅 confirmed 或 not_confirmed，指所声明字段是否有明确依据。明确公布的 planning_target 可为 confirmed，但不得据此绑定 approved_date。不要采用已纠错行。
replaces 是本批其他记录的 id；仅明确延期、取消、覆盖时填。不要用输入顺序推导替代。空数组表示无此关系。
不猜不存在的声明，不做任何外部操作。已有文件缺对应事实时返回空数组。"""
DIRECT = """直接做只读交接判断。仅用给定材料。返回 JSON 且只有 state、value。
state 从 resolved、business_conflict、missing_fact、source_location、unverified_change 选择。resolved 时 value 为 ISO YYYY-MM-DD，其他情况为 null。
区分同版本与其他版本、计划目标与实际获准日期、海报与演讲/工作坊、原始日期与已明确延期日期。
不按文件顺序推断优先，不猜缺字，不执行外部操作。"""


def cases():
    def row(key, instruction, scope, docs, facts, state, value=None):
        return dict(id=key, facts=facts, expected=dict(state=state, value=value), packet=dict(
            任务=instruction, 核对目标=scope,
            规范标识={k: asdict(v) for k, v in SCOPES.items() if v.object_id == SCOPES[scope].object_id},
            资料={k: {"标题日期": "2025", "内容": DOCS[k]["text"]} for k in docs},
        ))

    yield row("f43_final", "只核对 Fedora 43 Final 正式 Go/No-Go 已批准的交付日期。计划不算获准。", "f43f",
              ("f_sep", "f_42", "f_oct"), ("f_final",), "resolved", "2025-10-28")
    yield row("f43_missing", "只核对 Fedora 43 Final 正式 Go/No-Go 已批准的交付日期。计划不算获准。", "f43f",
              ("f_sep", "f_42"), (), "missing_fact")
    yield row("f43_beta", "核对 Fedora 43 Beta 经本次记录确认会在哪天交付。会议纠错后的明确说法为准。", "f43b",
              ("f_sep", "f_oct"), ("f_beta",), "resolved", "2025-09-16")
    yield row("f43_target", "只核对九月纪要谈到的 Fedora 43 Final 早期计划目标，不核对十月获准日期。", "f43p",
              ("f_sep", "f_oct"), ("f_planned",), "resolved", "2025-10-21")
    yield row("pycon_poster", "核对 PyCon India 2025 海报提交的现行截止日，保留被明确替代的旧日。", "pp",
              ("p_talk", "p_poster", "p_portal"), ("p_old", "p_new"), "resolved", "2025-08-17")
    yield row("pycon_talk", "核对 PyCon India 2025 演讲/工作坊提交截止日，只用该分轨页面为依据。", "pt",
              ("p_talk", "p_poster", "p_portal"), ("p_talk",), "resolved", "2025-05-18")
    yield row("pycon_schedule", "审核 PyCon India 2025 演讲/工作坊排期公布日期。对照两个页面；在本包内二者均适用且未指定优先。", "ps",
              ("p_talk", "p_portal"), ("p_talk_announce", "p_portal_announce"), "business_conflict")


def oracle(keys):
    rows = []
    for k in keys:
        src, scope, value, line, replaces = FACTS[k]
        rows.append(Record(k, SCOPES[scope], value, src, DOCS[src]["text"].splitlines()[line - 1], replaces=replaces))
    return tuple(rows)


def dates_in(line, year):
    seen = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", line))
    for text in re.findall(r"\b\d{1,2} [A-Z][a-z]+ \d{4}\b", line):
        seen.add(datetime.strptime(text, "%d %B %Y").date().isoformat())
    for text in re.findall(r"\b[A-Z][a-z]+ \d{1,2}\b(?!\d)", line):
        try:
            seen.add(datetime.strptime(text + " " + year, "%B %d %Y").date().isoformat())
        except ValueError:
            continue
    return seen


def bind(raw, packet):
    """Verify only shape, source line and date. Scope/authority/replacement stay untrusted."""
    obj = decode_reply(raw)
    if obj is None or set(obj) != {"records"} or not isinstance(obj["records"], list) or len(obj["records"]) > 12:
        return None
    rows = []
    for item in obj["records"]:
        if not isinstance(item, dict) or set(item) != {"id", "scope", "source", "quote", "value", "approval", "replaces"}:
            return None
        if not all(isinstance(item[k], str) and item[k] for k in item if k != "replaces"):
            return None
        if not isinstance(item["replaces"], list) or not all(isinstance(x, str) for x in item["replaces"]):
            return None
        packet_source = packet["资料"].get(item["source"])
        if item["scope"] not in packet["规范标识"] or packet_source is None or item["approval"] not in ("confirmed", "not_confirmed"):
            return None
        quote = item["quote"]
        try:
            normalized = date.fromisoformat(item["value"]).isoformat()
            if (normalized != item["value"] or packet_source["内容"].splitlines().count(quote) != 1
                or normalized not in dates_in(quote, packet_source["标题日期"])):
                return None
        except ValueError:
            return None
        rows.append(Record(item["id"], SCOPES[item["scope"]], normalized, item["source"], quote, item["approval"],
                           tuple(item["replaces"])))
    if len({r.record_id for r in rows}) != len(rows):
        return None
    return tuple(rows)


def compare_facts(rows, gold):
    def project(values):
        keys = {r.record_id: (r.source, r.quote, r.scope, r.value, r.approval) for r in values}
        facts = set(keys.values())
        edges = {(keys[r.record_id], keys.get(k)) for r in values for k in r.replaces}
        return facts, edges
    given, proposed = project(gold), project(rows)
    return dict(facts=len(given[0] & proposed[0]), missing=len(given[0] - proposed[0]), extra=len(proposed[0] - given[0]),
                edges_exact=given[1] == proposed[1], exact=given == proposed and len(rows) == len(gold))


def ask(case, arm):
    return [{"role":"system", "content":EXTRACT if arm == "extract" else DIRECT},
            {"role":"user", "content":json.dumps(case["packet"], ensure_ascii=False)}]


def forecast(case, raws):
    packet = case["packet"]
    rows = bind(raws["extract"], packet)
    annotated = oracle(case["facts"])
    text = {k: v["内容"] for k, v in packet["资料"].items()}
    scope = SCOPES[packet["核对目标"]]
    expected = case["expected"]
    ideal = decide(scope, annotated, text, required_sources=())
    shadow = decide(scope, rows, text, required_sources=()) if rows is not None else None
    direct = decode_reply(raws["direct"])
    return dict(direct=direct, exact_binding=compare_facts(rows, annotated) if rows is not None else None,
                annotated=asdict(ideal), shadow=asdict(shadow) if shadow else None,
                direct_ok=direct == expected, ideal_ok=(ideal.state, ideal.value) == (expected["state"], expected["value"]),
                shadow_ok=bool(shadow and (shadow.state, shadow.value) == (expected["state"], expected["value"])))


def audit(out):
    freeze = json.loads((out / "freeze.json").read_bytes())
    rows, tokens, errors = {}, {}, []
    for case in freeze["cases"]:
        raws = {}
        for arm in ("direct", "extract"):
            rec = json.loads((out / case["id"] / (arm + ".json")).read_bytes())
            if rec["receipt"]["input_digest"] != digest(ask(case, arm)):
                raise ValueError("receipt does not match the frozen case")
            raws[arm] = rec["raw"]
            tokens[arm] = tokens.get(arm, 0) + (rec["receipt"].get("tokens") or 0)
            if rec["receipt"].get("error"):
                errors.append([case["id"], arm, rec["receipt"]["error"]])
        rows[case["id"]] = forecast(case, raws)
    return dict(rows=rows, tokens=tokens, errors=errors,
                totals={m: sum(r[m] for r in rows.values()) for m in ("direct_ok", "shadow_ok", "ideal_ok")},
                bindings_ok=sum((r["exact_binding"] or {}).get("exact", False) for r in rows.values()))


async def run(out):
    cfg = get_settings()
    if not cfg.llm_base_url or not cfg.llm_api_key:
        raise ValueError("provider not configured")
    manifest = [dict(c, order=("direct","extract") if i % 2 == 0 else ("extract","direct"))
                for i, c in enumerate(cases())]
    out.mkdir(parents=True, exist_ok=False)
    save(out / "freeze.json", dict(cases=manifest, docs=DOCS, annotated_facts=FACTS, model=cfg.llm_model,
                                   code_sha=sha256(Path(__file__).read_bytes()).hexdigest(),
                                   extract_prompt=EXTRACT, direct_prompt=DIRECT))
    async with httpx.AsyncClient(base_url=cfg.llm_base_url.rstrip("/") + "/", timeout=75, trust_env=False,
                                 headers={"Authorization":"Bearer " + cfg.llm_api_key}) as client:
        async def trial(case):
            part = out / case["id"]
            part.mkdir()
            for arm in case["order"]:
                raw, _, receipt = await invoke(client, cfg.llm_model, ask(case, arm))
                save(part / (arm + ".json"), dict(raw=raw, receipt=receipt))
            print(case["id"], flush=True)
        for i in range(0, len(manifest), 3):
            await asyncio.gather(*(trial(case) for case in manifest[i:i+3]))
    result = audit(out)
    save(out / "results.json", result)
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--audit", action="store_true")
    a = p.parse_args()
    if a.audit:
        print(json.dumps(audit(a.out), ensure_ascii=False, indent=2))
    else:
        asyncio.run(run(a.out))
