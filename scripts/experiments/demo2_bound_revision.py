"""Prospective document substitution: separate context reuse from adding agents."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from . import demo2_bound_comparison as study
from .demo2_bound_comparison import api

REV = ("EventEmitter2", "EventEmitter2/EventEmitter2", "e0316595c0559becb6edb91f257537bd850730dc",
       "bad83d7379a6de77bccc4ddd24cd1eb12b857240b44e1f3756c7bd6959c8bb5b")
POS = {"E150", "E351", "E356"}  # Each explicitly declares or uses this exact API name.


def signature(model, msgs):
    return hashlib.sha256(json.dumps([model,msgs], ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def grade(cells):
    ok = study.score(cells,set())
    c = cells.get("E.prepend",{})
    ok["E.prepend"] = c.get("value") == "yes" and bool(POS & set(c.get("refs",[])))
    return ok


async def run(src, minutes, out):
    cfg = api.get_settings()
    out.mkdir(parents=True,exist_ok=False)
    cs = study.contracts(minutes)
    profiles = {"M":study.SOURCES["M"], "E":study.SOURCES["E"], "E2":REV}
    docs = {}
    for name, profile in profiles.items():
        f = src/(name+".md")
        if study.sha(f) != profile[-1]:
            raise ValueError("snapshot mismatch")
        docs[name] = {f"{name[0]}{n}":l for n,l in enumerate(f.read_text(encoding="utf8").splitlines(),1) if l.strip()}
    api.save(out/"freeze.json", dict(comparison=cs["compare"], profiles=profiles,
             code_sha=study.sha(Path(__file__)), base_sha=study.sha(Path(study.__file__)), model=cfg.llm_model,
             current_evidence={"E.prepend":["yes",sorted(POS)]}, previous_experiment_seen=True,
             plan="researcher replaces comparator, not a new meeting. Choose content-keyed refresh before observing E2 model outputs. Slot-key cache is an adverse control. Also run joint cold single and single reviewing its own work. Same stable M packet must be identical. Priority means documented configurable handler priority, not prepending." ))
    cache = {}
    receipts = {}
    async with api.httpx.AsyncClient(base_url=cfg.llm_base_url.rstrip("/")+"/", timeout=120, trust_env=False,
                                     headers={"Authorization":"Bearer "+cfg.llm_api_key}) as llm:
        def build(ids):
            ds = {name[0]:docs[name] for name in ids}
            # Restrict reusable judgments to unary predicates. Relational judgments must not enter this cache.
            obj = {"研究核对范围":"逐个组件核对自身文档，不判断跨组件优劣。",
                   "研究选定比较维度":study.DIMS, "组件":{n[0]:profiles[n][0] for n in ids}, "附件":ds}
            return ds, api.messages(study.PROMPT,obj)
        async def ask(label, ds, msgs):
            raw, res, receipt = await api.invoke(llm,cfg.llm_model,msgs)
            api.save(out/(label+".json"),dict(raw=raw,receipt=receipt))
            receipts[label] = receipt
            return raw, study.matrix(res,ds)
        async def unary(name):
            ds,msgs = build([name])
            key = signature(cfg.llm_model,msgs)
            if key in cache:
                return cache[key], "hit:"+key
            _, cells = await ask("local-"+name,ds,msgs)
            if len(cells) == len(study.DIMS):
                cache[key] = cells
            return cells, "miss:"+key
        m,e = await asyncio.gather(unary("M"),unary("E"))
        ds,joint = build(["M","E2"])
        raw, direct = await ask("joint-new",ds,joint)
        revised = (await ask("self-new",ds,joint+[{"role":"assistant","content":raw},
                   {"role":"user","content":"再次逐格核对正文与完整依据行。交回整表。"}]))[1] if raw else {}
        mm,ee = await asyncio.gather(unary("M"),unary("E2"))
        stale = {**m[0],**e[0]}
        fresh = {**mm[0],**ee[0]}
        results = dict(before=study.score(stale,set()), stale=grade(stale), refreshed=grade(fresh),
                       direct_new=grade(direct), self_new=grade(revised))
        api.save(out/"results.json",dict(grades=results,cache=[m[1],e[1],mm[1],ee[1]],receipts=receipts))
        print({k:sum(v.values()) for k,v in results.items()},flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("src","minutes","out"):
        p.add_argument(x,type=Path)
    a=p.parse_args()
    asyncio.run(run(a.src,a.minutes,a.out))
