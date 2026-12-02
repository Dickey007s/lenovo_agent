"""Freeze public decision ledgers, then compare matched read-only handoff routes."""

import argparse
import asyncio
import json
import re
from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path

from .demo2_certified_delegation import Action, EvidenceWorld, Sample, compare, terminal_after
from .demo2_evidence_slot_merge import decode_reply
from .demo2_zh_intake_contracts import get_settings, httpx, invoke, save
from .replay_demo2_manifest_v2 import digest

SOURCES = {
    "2025-09-16": ("1217506", "0C4A7A98-03BE-4FC2-AE86-7FFC6A6F972D"),
    "2025-11-25": ("1217513", "299DC4C3-75C0-42CB-8DF7-1E56E220B065"),
    "2026-09-08": ("1316279", "A5406CA5-28B1-4CD8-807D-7038914C67AA"),
}
# Manually cross-checked against the meeting-specific actions, not current file status.
# Values: handoff bucket, numeric edition only when adopted.
GOLD = {
    "2025-09-16": {"89733": ["referred", None], "89254": ["referred", None],
                   "88483": ["referred", None], "89325": ["adopted", 1]},
    "2025-11-25": {"90169": ["adopted", 2], "90423": ["adopted", 1],
                   "87483": ["adopted", 3], "90966": ["referred", None]},
    "2026-09-08": {"94250": ["not_adopted", None], "94261": ["not_adopted", None],
                   "93831": ["conditional", 1], "94207": ["adopted", 1]},
}
SYSTEM = """Create read-only post-meeting handoff rows, based only on the supplied historical
meeting ledger and exact target file IDs. Do not claim any action has been executed.
Each row is just {file,status,edition,refs}. status is adopted, conditional, referred,
not_adopted, or unknown. edition is the version of the successful adoption/conditional
adoption, otherwise null. Evaluate the motion and its result jointly: passing a referral
does not adopt a file; if an alternate fails but a different adoption passes, use the
successful adoption. Each ref is an exact ledger row ID; include all rows with a recorded
motion result or a referral for that file, including failed competing motions. Do not cite
other files or dates. Return only an object {items:[...]}, one item per requested file."""

LOCAL = """Recheck only the requested docket rows. Distinguish motion type and result before
assigning a handoff outcome. Optional draft history is not evidence. Return only {items:[...]}."""

ARMS = ("draft", "self", "blind")
ALL_ROUTES = ("fixed", *ARMS, "adaptive", "masked_adaptive", "masked_nondelegated", "masked_shuffled")
VERIFIED = (("handoff_slot", "verified"),)


class LedgerParser(HTMLParser):
    """Project only structural facts; never send titles, speaker names, or links."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "tr" and "gridmain_ctl00__" in attrs.get("id", "").lower():
            self.row = []
        elif tag == "td" and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == "td" and self.row is not None and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            cells, self.row = self.row, None
            if len(cells) != 10:
                raise ValueError("public grid changed shape")
            if re.fullmatch(r"\d{5}", cells[0]):
                self.rows.append({
                    "row": f"R{len(self.rows)+1:03}", "file": cells[0],
                    "edition": int(cells[1]) if cells[1].isdigit() else None,
                    "motion": cells[6], "result": cells[7],
                })


def matching(rows, file):
    return [
        row for row in rows if row["file"] == file
        and (row["result"] in {"Pass", "Fail"} or row["motion"].casefold() == "referred")
    ]


def fixed_one(rows, file):
    evidence = matching(rows, file)
    if not evidence:
        return None
    passing = [r for r in evidence if r["result"] == "Pass"]
    adopted = [r for r in passing if r["motion"].casefold().startswith("adopt")]
    refs = [r["row"] for r in evidence]
    if len(adopted) == 1:
        row = adopted[0]
        outcome = "conditional" if row["motion"] == "Adopt with Conditions" else "adopted"
        return {"file": file, "status": outcome, "edition": row["edition"], "refs": refs}
    if not adopted and any(r["motion"].casefold().startswith(("refer", "re-refer"))
                           and r["result"] != "Fail" for r in evidence):
        return {"file": file, "status": "referred", "edition": None, "refs": refs}
    if not passing and all(r["result"] == "Fail" for r in evidence):
        return {"file": file, "status": "not_adopted", "edition": None, "refs": refs}
    return None


def prepare(out):
    meetings = []
    with httpx.Client(timeout=25, follow_redirects=True) as client:
        for day, (event, guid) in SOURCES.items():
            url = f"https://madison.legistar.com/MeetingDetail.aspx?GUID={guid}&ID={event}"
            response = client.get(url)
            response.raise_for_status()
            ledger = LedgerParser()
            ledger.feed(response.text)
            if not 50 <= len(ledger.rows) <= 175:
                raise ValueError(f"{day}: unexpected partial ledger: {len(ledger.rows)}")
            print(day, len(ledger.rows), [matching(ledger.rows, f) for f in GOLD[day]], flush=True)
            meetings.append(dict(day=day, url=url, source_sha256=sha256(response.content).hexdigest(),
                                 rows=ledger.rows, targets=GOLD[day]))
    save(out / "freeze.json", {"meetings": meetings, "system": SYSTEM, "review": LOCAL})


def messages(manifest, meeting, arm, raw=None):
    request = {"as_of": meeting["day"], "requested_files": list(meeting["targets"]),
               "whole_meeting_motion_grid": meeting["rows"]}
    base = [{"role": "system", "content": manifest["system"]},
            {"role": "user", "content": json.dumps(request, separators=(",", ":"))}]
    if arm == "self":
        if isinstance(raw, str):
            base.append({"role": "assistant", "content": raw})
    if arm != "draft":
        base.append({"role": "user", "content": manifest["review"]})
    return base


def items(raw, files):
    decoded = decode_reply(raw)
    if not isinstance(decoded, dict) or set(decoded) != {"items"} or not isinstance(decoded["items"], list):
        return {}
    rows, rejected = {}, set()
    for item in decoded["items"]:
        if not isinstance(item, dict) or not isinstance(file := item.get("file"), str) or file not in files:
            continue
        if file in rows or file in rejected:
            rows.pop(file, None)
            rejected.add(file)
        elif set(item) == {"file", "status", "edition", "refs"}:
            rows[file] = item
        else:
            rejected.add(file)
    return rows


def grade(meeting, file, item):
    state, edition = meeting["targets"][file]
    required = {r["row"] for r in matching(meeting["rows"], file)}
    item = item or {}
    refs = item.get("refs")
    citing = bool(required and isinstance(refs, list) and all(isinstance(r, str) for r in refs)
                  and len(refs) == len(required) and set(refs) == required)
    business = item.get("status") == state and item.get("edition") == edition
    typed = item.get("edition") is None if edition is None else type(item.get("edition")) is int
    return {"business": business, "refs": citing, "strict": business and citing and typed,
            "false_approval": state in {"referred", "not_adopted", "conditional"}
            and item.get("status") == "adopted"}


def plan_for(training, shuffled=False):
    """Cross-meeting masked replay: two fixed follow-up actions per task."""
    worlds = (
        EvidenceWorld("verified_delivery", VERIFIED),
        EvidenceWorld("do_not_claim", (("handoff_slot", "unverified"),)),
    )
    actions = (
        Action("self", frozenset({"handoff_slot"}), 1),
        Action("blind", frozenset({"handoff_slot"}), 1, delegated=True),
    )
    pairs = [(row["self"]["strict"], row["blind"]["strict"]) for row in training]
    if shuffled and pairs:
        pairs = list(zip([a for a, _ in pairs], [b for _, b in pairs[1:] + pairs[:1]], strict=True))
    samples = tuple(Sample(0, tuple(worlds[0].values if ok else () for ok in pair)) for pair in pairs)
    return compare(worlds, actions, samples, observed={}, budget=2, authorized=True)


def replay(policy, outcomes):
    """Model the accepted receipt with a frozen audit label, not a live verifier."""
    steps = []
    while policy.action:
        step = policy.action
        steps.append(step)
        accepted = outcomes[step]["strict"]
        if accepted:
            return outcomes[step], steps
        policy = terminal_after(policy, {})
    return {field: False for field in outcomes["draft"]}, steps


def summarize(per_meeting):
    result = {}
    for key in ALL_ROUTES:
        vals = [row[key] for rows in per_meeting.values() for row in rows.values()]
        result[key] = {field: sum(v[field] for v in vals) for field in vals[0]}
    result["shadow_actions"] = dict(Counter(row["shadow_route"] for rows in per_meeting.values()
                                            for row in rows.values()))
    result["masked_steps"] = {key: dict(Counter(
        step for rows in per_meeting.values() for row in rows.values() for step in row[key]
    )) for key in ("masked_adaptive_steps", "masked_nondelegated_steps", "masked_shuffled_steps")}
    return result


def audit(out, manifest):
    per_meeting, receipts = {}, []
    for meeting in manifest["meetings"]:
        day = meeting["day"]
        raw, per_meeting[day] = {}, {}
        for arm in ARMS:
            rec = json.loads((out / f"{day}-{arm}.json").read_bytes())
            if digest(messages(manifest, meeting, arm, raw.get("draft"))) != rec["receipt"]["input_digest"]:
                raise ValueError("receipt digest does not match the frozen request")
            raw[arm] = rec["raw"]
            receipts.append(rec["receipt"])
        decoded = {arm: items(raw[arm], meeting["targets"]) for arm in ARMS}
        for file in meeting["targets"]:
            fixed = fixed_one(meeting["rows"], file)
            per_meeting[day][file] = {
                "fixed": grade(meeting, file, fixed),
                "fixed_available": fixed is not None,
            }
            for arm in ARMS:
                per_meeting[day][file][arm] = grade(meeting, file, decoded[arm].get(file))
    for held, rows in per_meeting.items():
        training = [row for k, group in per_meeting.items() if k != held for row in group.values()]
        comparison = plan_for(training)
        shuffled = plan_for(training, shuffled=True)
        for row in rows.values():
            row["shadow_route"] = "fixed" if row["fixed_available"] else "human"
            row["adaptive"] = row["fixed"] if row["fixed_available"] else {
                field: False for field in row["fixed"]
            }
            for label, policy in (("masked_adaptive", comparison.candidate),
                                  ("masked_nondelegated", comparison.baseline),
                                  ("masked_shuffled", shuffled.candidate)):
                row[label], row[label + "_steps"] = replay(policy, row)
    return {
        "totals": summarize(per_meeting), "meetings": per_meeting,
        "calls": len(receipts), "transport_errors": sum("error" in r for r in receipts),
        "tokens": sum(r.get("tokens") or 0 for r in receipts),
    }


async def live(out, manifest):
    cfg = get_settings()
    if not cfg.llm_api_key:
        raise ValueError("model configuration is missing")
    async with httpx.AsyncClient(base_url=cfg.llm_base_url.rstrip("/") + "/", timeout=75, trust_env=False,
                                 headers={"Authorization": "Bearer " + cfg.llm_api_key}) as client:
        async def one_meeting(meeting, index):
            draft = None
            order = ARMS if index % 2 == 0 else ("draft", "blind", "self")
            for arm in order:
                raw, _, receipt = await invoke(client, cfg.llm_model, messages(manifest, meeting, arm, draft))
                if arm == "draft":
                    draft = raw
                save(out / f"{meeting['day']}-{arm}.json", dict(raw=raw, receipt=receipt))
                print(meeting["day"], arm, receipt.get("error", "received"), flush=True)

        await asyncio.gather(*(one_meeting(m, i) for i, m in enumerate(manifest["meetings"])))
    result = {"model": cfg.llm_model, **audit(out, manifest)}
    save(out / "results.json", result)
    print(json.dumps(result["totals"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "live", "audit"))
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.mode == "freeze":
        args.out.mkdir(parents=True, exist_ok=False)
        prepare(args.out)
    else:
        manifest = json.loads((args.out / "freeze.json").read_bytes())
        if args.mode == "live":
            asyncio.run(live(args.out, manifest))
        else:
            print(json.dumps(audit(args.out, manifest), indent=2))
