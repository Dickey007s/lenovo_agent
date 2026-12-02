"""Build self-contained, answer-free designer forms; score two independent returns."""
import argparse
import hashlib
import html
import json
import random
import runpy
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
STUDY = "demo3-designer-pair-v1"
LEVELS = [f"L{i}" for i in range(6)]
AUTONOMY = [f"AL{i}" for i in range(6)]
UNKNOWN = "待澄清"


def material():
    spec = json.loads((HERE / "demo3_designer_cases.json").read_bytes())
    tests = runpy.run_path(str(ROOT / "tests/unit/test_risk_judgement.py"))
    truth = {name: (level, autonomy) for name, _, level, autonomy in tests["CASE_LIBRARY"] + tests["PAIRS"]}
    if len(spec) != len(truth) or {s[0] for s in spec} != set(truth):
        raise ValueError("Frozen scenario list does not match the 28 reference cases")
    cases = {hashlib.sha256(text.encode()).hexdigest()[:10]: dict(text=text, risk=truth[name][0], autonomy=truth[name][1]) for name, text in spec}
    if len(cases) != len(spec):
        raise ValueError("Duplicate case")
    digest = hashlib.sha256(json.dumps(cases, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return cases, digest


def participant(cases, digest, seat):
    ids = list(cases)
    random.Random(STUDY + seat).shuffle(ids)
    def menu(options, label):
        return f'<label>{label}<select aria-label="{label}"><option value="">未填写</option>' + "".join(
            f'<option>{v}</option>' for v in [*options, UNKNOWN]) + "</select></label>"
    rows = "".join(f'<li data-id="{k}"><p>{html.escape(cases[k]["text"])}</p><div>{menu(LEVELS, "风险等级")}{menu(AUTONOMY, "自主上限")}</div></li>' for k in ids)
    return f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'">
<title>独立判级 · {seat}</title><style>*{{box-sizing:border-box}}body{{max-width:740px;margin:auto;padding:22px;font:16px/1.6 system-ui,sans-serif;color:#172b30}}h1{{font-size:26px}}ol{{padding-left:2em}}li{{padding:10px 0 20px;border-bottom:1px solid #cddbd8}}li p{{margin:.4em 0}}li div{{display:flex;flex-wrap:wrap;gap:16px}}select,button{{font:inherit;padding:7px}}select{{margin-left:7px}}footer{{position:sticky;bottom:0;background:white;display:flex;align-items:center;justify-content:space-between;padding:10px 0;border-top:1px solid #8caaa4}}button{{color:white;background:#205f56;border:0;border-radius:4px}}</style>
<h1>办公操作独立判级 · {seat}</h1><p>按主持人指定的同一版手册独立判断。分别选风险等级和系统自主上限，不把“能准备草稿”当作“已获准执行”。信息不足可选“待澄清”，也可保留空白退出。请勿与另一位讨论。</p>
<p>不收姓名或自由文字，无网络请求。刷新或关闭不保存；可随时导出当前选择。</p><ol>{rows}</ol>
<footer><output aria-live="polite"></output><button type="button">导出当前判断</button></footer>
<script>const rows=[...document.querySelectorAll('li')];function data(){{return Object.fromEntries(rows.map(el=>[el.dataset.id,[...el.querySelectorAll('select')].map(s=>s.value||null)]))}}
function progress(){{document.querySelector('output').textContent=Object.values(data()).filter(x=>x.every(Boolean)).length+' / '+rows.length+' 项已填写'}}
document.addEventListener('change',progress);progress();document.querySelector('button').onclick=()=>{{const doc={{study:'{STUDY}',digest:'{digest}',seat:'{seat}',answers:data()}};const url=URL.createObjectURL(new Blob([JSON.stringify(doc)],{{type:'application/json'}}));const a=document.createElement('a');a.href=url;a.download='designer-{seat}.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1500)}};</script></html>'''


def validate(doc, cases, digest):
    if not isinstance(doc, dict) or set(doc) != {"study","digest","seat","answers"} or doc["study"] != STUDY or doc["digest"] != digest or doc["seat"] not in ("A","B"):
        raise ValueError("Unexpected study, version or seat")
    answers = doc["answers"]
    if not isinstance(answers, dict) or answers.keys() != cases.keys():
        raise ValueError("Missing or extra case IDs")
    for pair in answers.values():
        if not isinstance(pair, list) or len(pair) != 2 or any(
            v not in [None, UNKNOWN, *allowed] for v, allowed in zip(pair, (LEVELS, AUTONOMY), strict=True)
        ):
            raise ValueError("Invalid answer")


def compare(cases, digest, first, second):
    for doc in (first, second):
        validate(doc, cases, digest)
    seats = {d["seat"]: d["answers"] for d in (first, second)}
    if set(seats) != {"A","B"}:
        raise ValueError("Two different assigned seats required")
    rows = []
    for key, c in cases.items():
        a, b = seats["A"][key], seats["B"][key]
        def match(i):
            return None if any(x[i] in (None, UNKNOWN) for x in (a,b)) else a[i] == b[i]
        risk, al = match(0), match(1)
        rows.append(dict(id=key, scenario=c["text"], A=a, B=b, risk=risk, autonomy=al,
            joint=None if None in (risk, al) else risk and al, reference=[c["risk"], c["autonomy"]],
            same_but_not_reference=risk is True and al is True and a != [c["risk"],c["autonomy"]]))
    totals = {}
    for dim in ("risk","autonomy","joint"):
        agreed = sum(r[dim] is True for r in rows)
        valid = sum(r[dim] is not None for r in rows)
        totals[dim] = dict(agree=agreed, disagree=valid-agreed, unresolved=len(rows)-valid,
            comparable=valid, assigned=len(rows), observed_ratio=agreed/valid if valid else None,
            meets_85_on_complete_pair=agreed*100>=85*len(rows) if valid==len(rows) else None)
    return dict(study=STUDY, digest=digest, totals=totals, records=rows)


def read_unique(path):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return result
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("build").add_argument("new_dir", type=Path)
    score=sub.add_parser("score")
    for name in ("first","second","new_report"):
        score.add_argument(name,type=Path)
    args=parser.parse_args()
    cases,digest=material()
    if args.command=="build":
        args.new_dir.mkdir(parents=True, exist_ok=False)
        for seat in "AB":
            (args.new_dir/f"独立判级-{seat}.html").write_text(participant(cases,digest,seat),encoding="utf-8")
    else:
        report=compare(cases,digest,read_unique(args.first),read_unique(args.second))
        with args.new_report.open("x", encoding="utf-8") as f:
            json.dump(report,f,ensure_ascii=False,indent=2)
        print(json.dumps(report["totals"],ensure_ascii=False))


if __name__=="__main__":
    main()
