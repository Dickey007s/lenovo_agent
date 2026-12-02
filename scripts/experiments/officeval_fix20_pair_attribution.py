"""Independent score reconciliation and descriptive paired attribution, without a model."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

from officeval_fix20_generate03 import OUT, messages


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(rows):
    metrics = ("B", "PC", "PD", "WC", "WD")
    paired = [r for r in rows if all(r[k] is not None for k in metrics)]
    if len(paired) < 2:
        raise ValueError("too few comparable tasks")
    values = {}
    for r in paired:
        b,c,d,wc,wd = (r[k] for k in metrics)
        values[r["task"]] = {
            "raw_difference":d-c, "differential_selection":(wd-d)-(wc-c),
            "final_difference":wd-wc,"D_complement_oracle":max(b,c,d)-max(b,c),
        }
    a = {k: mean(x[k] for x in values.values()) for k in next(iter(values.values()))}
    require(math.isclose(a["final_difference"], a["raw_difference"]+a["differential_selection"],
                         abs_tol=1e-9), "gate decomposition mismatch")
    delta = [x["final_difference"] for x in values.values()]
    without = [(sum(delta)-x)/(len(paired)-1) for x in delta]
    return {"common_tasks": list(values), "excluded": [r["task"] for r in rows if r not in paired],
            "means":{k:mean(r[k] for r in paired) for k in metrics}, "paired_effects":a,
            "W_D_minus_C_leave_one_out_range":[min(without),max(without)], "by_task":values}


def main(replayed=False):
    table_path = OUT/("gate-replay" if replayed else "formal-v2")/"score-table.json"
    table = load(table_path)
    selections = load(OUT/"selection-freeze.json")["items"]
    if replayed:
        rp = OUT/"gate-replay"/"policy-decisions.json"
        replay = load(rp)["items"]
        require(table["replay_decisions_sha256"] == digest(rp) and
                table["formal_scores_sha256"] == digest(OUT/"formal-v2"/"score-table.json"), "unbound replay")
    frozen = load(OUT/"freeze.json")
    ids = frozen["tasks"]
    require(ids == [r["task"] for r in table["rows"]] and len(set(ids)) == 20, "panel changed")
    require(table["frozen_selection_sha256"] == digest(OUT/"selection-freeze.json"), "unbound score table")
    require(frozen["method_sha256"]["officeval_fix20_generate03.py"] ==
            digest(Path(__file__).with_name("officeval_fix20_generate03.py")), "writer changed")
    for r in table["rows"]:
        t = r["task"]
        packet_file = OUT/"packets"/(t+".json")
        require(frozen["packets"][t] == digest(packet_file), "packet hash mismatch")
        pkt = load(packet_file)
        arms = [messages(pkt, arm) for arm in ("C","D")]
        require("\n".join(m["content"] for m in arms[0]) == "\n".join(m["content"] for m in arms[1]),
                "wording changed across authors")
        for arm, msgs in zip(("C","D"),arms):
            folder = OUT/arm/"tasks"/t
            attempt = load(folder/"attempt.json")
            sel = selections[t][arm]
            require(sel["attempt_sha256"] == digest(folder/"attempt.json"), "unbound attempt")
            require(attempt["request_attempts"] == 1 and attempt["packet_sha256"] == pkt["packet_sha256"],
                    "paid opportunity not bound to packet")
            request_digest = hashlib.sha256(json.dumps(msgs,ensure_ascii=False).encode()).hexdigest()
            require(request_digest == attempt["request_messages_sha256"], "request digest mismatch")
            raw = r["Raw"+arm]
            require(r["P"+arm] == (raw if sel["fresh"] else r["B"]), "fallback accounting mismatch")
            gate = replay[t][arm]["W"] if replayed else sel["W"]
            require(r["W"+arm] == (raw if gate else r["B"]), "acceptance accounting mismatch")
    summary = summarize(table["rows"])
    result = {"score_table_sha256":digest(table_path),
              "verified_request_and_packet_bindings":40, **summary}
    with ((table_path.parent if replayed else OUT)/"attribution.json").open("x",encoding="utf8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k!="by_task"},ensure_ascii=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--replayed",action="store_true")
    main(cli.parse_args().replayed)
