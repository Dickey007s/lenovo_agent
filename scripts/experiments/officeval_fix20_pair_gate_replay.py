"""Replay the prior locked policy with working parsers; never expose grader scores to choose()."""
import hashlib
import json
import platform
import sys
from pathlib import Path

import docx
import openpyxl
import pptx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from officeval_fix20_generate03 import OUT, CS04, CS02R, DATA, sha
from officeval_hg_report import actual_artifacts
from officeval_fix20_select import choose
from officeval_fix20_plus import choose_plus


OLD = OUT.parent/"officeval-fix20-02-20261125"
HERE = Path(__file__).resolve().parent
DEST = OUT/"gate-replay"


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def save(path,value):
    with path.open("x",encoding="utf8") as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)


def main():
    m = load(CS02R/"manifest.json")
    previous = load(OLD/"policy-decisions.json")
    original = load(OUT/"selection-freeze.json")
    for name in ("officeval_fix20_select.py","officeval_fix20_plus.py","officeval_cs_survey.py","officeval_cs_audit.py"):
        if sha(HERE/name) != previous["methods"][name]:
            raise ValueError("policy drift")
    decisions = {}
    failures = {}
    for t in m["tasks"]:
        contract = m["contracts"][t]
        instruction = load(DATA/"tasks"/(t+".json"))["instruction"]
        seed = CS04/t
        if actual_artifacts(seed,load(seed/"result.json")) != original["items"][t]["B"]:
            raise ValueError("unbound seed")
        decisions[t] = {}
        for a, case in (("02",OLD/"tasks"/t),("C",OUT/"C"/"tasks"/t),("D",OUT/"D"/"tasks"/t)):
            meta = previous["items"][t] if a=="02" else original["items"][t][a]
            if meta["fresh"] and actual_artifacts(case,load(case/"result.json")) != meta["candidate"]:
                raise ValueError("unbound candidate")
            v = choose(instruction,contract,seed/"delivery",case/"delivery")
            w = choose_plus({"id":t,"inputs":m["inputs"][t]},instruction,contract,seed/"delivery",case/"delivery",v)
            if "ModuleNotFoundError" in json.dumps([v,w]):
                raise ValueError("unresolved dependency")
            if a == "02":
                if v != meta["gate"] or w != meta["extra_gate"]:
                    raise ValueError("FIX20-02 replay did not reproduce all receipt fields: "+t)
            else:
                decisions[t][a] = {"W":bool(meta["fresh"] and w["accepted"]),"original_W":meta["W"],
                                     "fresh":meta["fresh"],"V_gate":v,"W_gate":w}
                if "ModuleNotFoundError" in json.dumps([meta["v_gate"],meta["w_gate"]]):
                    failures.setdefault(a,[]).append(t)
    DEST.mkdir(exist_ok=False)
    save(DEST/"policy-decisions.json",{"original_policy_freeze":sha(OUT/"selection-freeze.json"),
         "reference":sha(OLD/"policy-decisions.json"),"reference_cases_exact_match":20,
         "python":sys.executable,"versions":[platform.python_version(),docx.__version__,pptx.__version__,openpyxl.__version__],
         "original_missing_dependency":failures,"items":decisions})
    # Only join scores after serializing the complete replay decisions above.
    src = OUT/"formal-v2"/"score-table.json"
    table = load(src)
    for row in table["rows"]:
        for arm in ("C","D"):
            row["W"+arm] = row["Raw"+arm] if decisions[row["task"]][arm]["W"] else row["B"]
    table.update(replay_decisions_sha256=sha(DEST/"policy-decisions.json"),formal_scores_sha256=sha(src))
    save(DEST/"score-table.json",table)
    print("20/20 exact FIX20-02 controls; 40 FIX20-03 replayed")


if __name__ == "__main__":
    main()
