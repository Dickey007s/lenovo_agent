"""A frozen, research-only paired comparison. No workspace Task or action is created."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from . import demo2_zh_intake_contracts as api
from .demo2_intake_obligation_graph import sections, index


SOURCES = {
    "M": ("Mbassador", "bennidi/mbassador", "3da444255c2abf840c3cafda73081e9b3476098e",
          "6f95189b907077a7e1417d65b631d79904dd3d35034f8ff0b763abb579dfb483"),
    "E": ("EventEmitter3", "primus/eventemitter3", "8c11c89178153ca14c656917413af8b2bcedaeb4",
          "35ae4860cd00c8ee75204c03da101b459af308a3fe1576d17fb733bd9339e64b"),
}
MEETING_SHA = "746eac117c607ac7d226b81b656397fa19bd2f6aefedfe45d93f2647976554a9"
DIMS = {"async": "发布立即返回，库在另一个线程派发消息",
        "priority": "可给处理器设置优先级来改变消息投递顺序",
        "prepend": "提供名称正好为 prependListener 的方法"}
# Alternative sufficient witness sets, chosen before model runs. Headings are not witnesses.
GOLD = {"M.async": ("yes", [{"M84"}]), "M.priority": ("yes", [{"M140"}]),
        "E.prepend": ("no", [{"E18", "E19"}])}
MASK = {"complete": set(), "without-denial": {"E18", "E19"},
        "without-priority": {"M138", "M140"}}
PROMPT = """你准备给开发前评审用的只读比较表。仅依据随附文档，不作选型、批准或实施。
每个组件对每个维度都填一格。yes=正文明确支持；no=正文明确否定；unknown=该文档不足以判断。
没搜到不能写no。不要凭常识；库名相似不表示能力相同。对 yes/no 给足以证明完整判断的所有行号，必要时跨行。
unknown 的 refs 必须为空。只返回 {"cells":{"组件字母.维度键":{"value":"yes|no|unknown","refs":["行号"]}}}。"""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def contracts(minutes):
    if sha(minutes) != MEETING_SHA:
        raise ValueError("meeting revision changed")
    rows = index(sections(minutes, "first"))
    def bind(k, term):
        if term not in rows[k]["text"]:
            raise ValueError("span no longer binds")
        return {"row": k, "quote": term}
    return {
        "compare": {"object": bind("R05", "Mbassador"), "output": bind("R07", "进行对比"),
                    "counterpart_class": bind("R07", "js社区已有的事件组件三方库"),
                    "boundary": bind("R07", "开发前评审"), "decision": bind("R06", "暂不同意新建"),
                    "needs": ["official:Mbassador", "official:EventEmitter3"],
                    "research_choice_not_in_minutes": "EventEmitter3; three comparison dimensions"},
        "measure": {"object": bind("R04", "NewIP"), "output": bind("R04", "内存占用情况"),
                    "boundary": bind("R04", "评估rk3568是否默认开启"), "needs": ["measurement:rk3568-NewIP"]},
    }


def missing(contract, attachments):
    return sorted(set(contract["needs"]) - set(attachments))


def matrix(result, docs):
    keys = {d + "." + k for d in docs for k in DIMS}
    cells = result.get("cells") if isinstance(result, dict) and set(result) == {"cells"} else None
    if not isinstance(cells, dict) or set(cells) != keys:
        return {}
    valid = {}
    for key, c in cells.items():
        if not isinstance(c, dict) or set(c) != {"value", "refs"}:
            continue
        val, refs = c["value"], c["refs"]
        if (val not in ("yes", "no", "unknown") or not isinstance(refs, list)
                or not all(isinstance(x, str) and x in docs[key[0]] for x in refs)
                or len(set(refs)) != len(refs) or bool(refs) != (val != "unknown")):
            continue
        valid[key] = c
    return valid


def score(cells, masked):
    ok = {}
    for d in SOURCES:
        for k in DIMS:
            key = d + "." + k
            val, witnesses = GOLD.get(key, ("unknown", []))
            eligible = [w for w in witnesses if not (masked & w)]
            c = cells.get(key, {})
            ok[key] = (c.get("value") == val and any(w <= set(c["refs"]) for w in eligible)
                       if eligible else c.get("value") == "unknown" and c.get("refs") == [])
    return ok


async def run(src, minutes, out):
    docs = {}
    for d, (name, repo, rev, checksum) in SOURCES.items():
        f = src / (d + ".md")
        if sha(f) != checksum:
            raise ValueError(name + " revision changed")
        docs[d] = {f"{d}{n}": line for n, line in enumerate(f.read_text(encoding="utf8").splitlines(), 1)
                   if line.strip()}
    cs = contracts(minutes)
    attached = ["official:" + v[0] for v in SOURCES.values()]
    gates = {k: missing(c, attached) for k, c in cs.items()}
    assert not gates["compare"] and gates["measure"]
    cfg = api.get_settings()
    out.mkdir(parents=True, exist_ok=False)
    api.save(out / "freeze.json", dict(sources=SOURCES, meeting_sha=MEETING_SHA, contracts=cs, gates=gates,
             code_sha=sha(Path(__file__)), model=cfg.llm_model, dims=DIMS, prompt=PROMPT,
             masks={k: sorted(v) for k,v in MASK.items()}, witness={k:[v,[sorted(a) for a in w]]
             for k,(v,w) in GOLD.items()}, endpoint="offline comparison only; full vs two source deletions"))
    async with api.httpx.AsyncClient(base_url=cfg.llm_base_url.rstrip("/")+"/", timeout=90, trust_env=False,
                                      headers={"Authorization":"Bearer "+cfg.llm_api_key}) as llm:
        for i, (name, mask) in enumerate(MASK.items()):
            part = out/name
            part.mkdir()
            packets = {d:{k:v for k,v in rows.items() if k not in mask} for d,rows in docs.items()}
            def packet(ds):
                return {"合同": cs["compare"], "研究选定比较维度":DIMS,
                        "组件":{d:SOURCES[d][0] for d in ds}, "附件":ds}
            async def call(arm, ds, history=None):
                msgs = api.messages(PROMPT, packet(ds))
                if history:
                    msgs += [{"role":"assistant","content":history},
                             {"role":"user","content":"对照原文复核每一格，补全明确判断的全部依据行，再交整张表。"}]
                raw, res, receipt = await api.invoke(llm, cfg.llm_model, msgs)
                api.save(part/(arm+".json"), dict(raw=raw, receipt=receipt))
                return raw, matrix(res, ds)
            async def single():
                raw, direct = await call("direct", packets)
                revised = (await call("self", packets, raw))[1] if raw else {}
                return direct, revised
            async def readers():
                left, right = await asyncio.gather(*(call("reader-"+d, {d:packets[d]}) for d in packets))
                return {**left[1], **right[1]}
            if i%2:
                isolated = await readers()
                direct, revised = await single()
            else:
                direct, revised = await single()
                isolated = await readers()
            scores = {k:score(v, mask) for k,v in {"direct":direct, "self":revised,"isolated":isolated}.items()}
            api.save(part/"scores.json", scores)
            print(name, {k:sum(v.values()) for k,v in scores.items()}, flush=True)


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for fld in ("src","minutes","out"):
        p.add_argument(fld,type=Path)
    a=p.parse_args()
    asyncio.run(run(a.src,a.minutes,a.out))
