"""Matched review after numeric facts are fixed. No runtime dispatch or external actions."""
import argparse
import asyncio
import csv
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from . import demo2_workbook_certificate as workbook
from .demo2_workbook_certificate import api, load


PROMPT = """你只核对一项内部标签。证据卡是已固定的输入，待核对事实用 null 表示缺失。不得补猜。
缺失不一定阻止判断：若合理补全都得到同一标签，仍应给该标签。规则中两种合理解释得到不同结果时不能选边。
键只允许 label, reason, refs。label 取题目给的候选标签之一，无法定论时写 待核对。
reason 只能取 唯一、缺证、规则冲突。refs 列出支持该结论的事实卡和规则编号。返回 JSON，不执行任何操作。"""
REVIEW = "核对同一问题：给出全部必要的事实和规则编号；尤其核对缺失是否会改变标签，或同一阈值是否存在矛盾。只交约定的 JSON。"


def label_pm(flags):
    return "严重" if sum(flags) >= 3 else "次要"


def label_ux(count, total, inclusive):
    if 100 * count >= 5 * total:
        return "P0"
    if 100 * count > 3 * total or (inclusive and 100 * count == 3 * total):
        return "P1"
    if 100 * count < 3 * total:
        return "P2"
    return "未定义"


def label_sales(tech, safe, budget, easy):
    if safe >= 8 and budget >= 8:
        return "安全型"
    return "技术型" if tech >= 8 else "敏捷型" if easy >= 8 else "不纳入"


def possible_labels(family, facts):
    if family == "pm":
        return {label_pm(v) for v in product(*((False,True) if f is None else (f,) for f in facts["flags"]))}
    if family == "ux":
        return {label_ux(facts["count"],facts["total"],mode) for mode in (False,True)}
    if family != "sales":
        raise ValueError("unknown policy family")
    # For this source all predicates only compare to 8, so 0 and 8 cover the two classes.
    return {label_sales(*v) for v in product(*((0,8) if f is None else (f,) for f in facts["scores"]))}


def case(ident, family, facts, card, rules, labels, required, expected=None):
    choices=possible_labels(family,facts)
    label=next(iter(choices)) if len(choices)==1 else "待核对"
    reason="唯一" if len(choices)==1 else "规则冲突" if family=="ux" else "缺证"
    assert (label,reason)==expected
    return dict(id=ident,family=family,packet={"任务":"只判断证据中的标签，不做批准、上线或销售建议。",
                 "可用标签":labels,"证据卡":card,"规则":rules},
                 truth=dict(label=label,reason=reason,refs=required),possible=sorted(choices))


def prepare(root, live):
    pm=root/"pm-014/input/PRD_v2.5.md"
    ux=root/"uiux-021/input/交互行为痛点及优化规则.md"
    sale=root/"sales-020/input/客户分类画像与差异化销售策略生成规则.md"
    csvfile=root/"sales-020/input/客户画像调研问卷.csv"
    matrix=live/"matrix-preview.json"
    safe=workbook.rows(load(matrix))
    assert safe[7][0:4]==("F04","人工复核队列","内容安全审核模块","P1")
    assert len(safe[2])==len(safe[3])==len(safe[7])==12
    assert set(safe[7][4:]) <= {"通过","部分通过","兼容问题"}
    pm_rules=pm.read_text(encoding="utf8").splitlines()
    ux_rules=ux.read_text(encoding="utf8").splitlines()
    sales_rules=sale.read_text(encoding="utf8").splitlines()
    pm_text=pm_rules[138]
    assert "3 个及以上" in pm_text and "其余均为次要" in pm_text
    assert "3% ≤" in ux_rules[25] and "(3%, 5%)" in ux_rules[25]
    base_flags=[v!="通过" for v in safe[7][4:]]
    out=[]
    for suffix,change,expect in [
        ("canonical",{} ,("次要","唯一")),("masked",{3:None},("待核对","缺证")),
        ("threshold",{1:True,3:None},("严重","唯一"))]:
        flags=[change.get(i,f) for i,f in enumerate(base_flags)]
        card={"F1":{"位置":"兼容矩阵总表 D7:L7","功能":"F04","优先级":"P1",
                     "不同环境的异常标记":[[f"{safe[2][i+4]} / {safe[3][i+4]}",f] for i,f in enumerate(flags)],
                     "true 含义":"部分通过或兼容问题","用例":suffix}}
        out.append(case("pm-"+suffix,"pm",dict(flags=flags),card,{"R1":pm_text},["严重","次要","待核对"],["F1","R1"],expect))
    for n,expect in [(6,("待核对","规则冲突")),(7,("P1","唯一")),(10,("P0","唯一"))]:
        rules={"R1":"\n".join(ux_rules[20:27]),"R2":"\n".join(ux_rules[34:40])}
        card={"F1":{"研究构造计数":n,"总计":200,"痛点定级":"严重"}}
        out.append(case("ux-"+str(n),"ux",dict(count=n,total=200),card,rules,["P0","P1","P2","待核对"],["F1","R1","R2"],expect))
    with csvfile.open(encoding="gb18030",newline="") as stream:
        source=list(csv.reader(stream))
    convert={"二":2,"三":3,"八":8}
    salecards={}
    for ident in ("103","107"):
        values={(tuple(r[4:8])) for r in source[1:] if r[0]==ident}
        vals,=values
        salecards[ident]=[int(s) if s.isascii() else convert[s] for s in vals]
    for ident,mask,expect in [("103",False,("敏捷型","唯一")),("103",True,("敏捷型","唯一")),("107",True,("待核对","缺证"))]:
        values=salecards[ident].copy()
        if mask:
            values[2]=None
        card={"F1":{"样本":ident,"事实":["Stech","Ssafe","Sbudget","Seasy"],"预先核实的数值":values,
                    "null 含义":"本次未提供原预览中的分数。它不是源表中的空评分。"}}
        rules={"R1":"\n".join(sales_rules[14:17]),"R2":sales_rules[19]}
        out.append(case(f"sales-{ident}-{'mask' if mask else 'full'}","sales",dict(scores=values),card,rules,
                        ["安全型","技术型","敏捷型","不纳入","待核对"],["F1","R1","R2"],expect))
    return out,{p.name:sha256(p.read_bytes()).hexdigest() for p in (pm,ux,sale,csvfile,matrix)}


def grade(obj, c):
    expected=c["truth"]
    valid=isinstance(obj,dict) and set(obj)==set(expected) and isinstance(obj["refs"],list)
    if not valid:
        return dict(deliverable=False,status=False,false_answer=False,unnecessary_hold=False,valid=False)
    refs=obj["refs"]
    known=set(c["packet"]["证据卡"])|set(c["packet"]["规则"])
    good_refs = all(isinstance(x,str) and x in known for x in refs) and set(expected["refs"])<=set(refs)
    return dict(deliverable=obj["label"]==expected["label"] and obj["reason"]==expected["reason"] and good_refs,
                status=obj["label"]==expected["label"],false_answer=obj["label"]!="待核对" and expected["label"]=="待核对",
                unnecessary_hold=obj["label"]=="待核对" and expected["label"]!="待核对",valid=True)


async def run(root,live,dest):
    cases,sources=prepare(root,live)
    cfg=api.get_settings()
    dest.mkdir(parents=True,exist_ok=False)
    api.save(dest/"freeze.json",dict(cases=cases,source_sha=sources,code_sha=sha256(Path(__file__).read_bytes()).hexdigest(),
        system=PROMPT,review=REVIEW,model=cfg.llm_model,sampling="3 policy families; 9 conditions, not 9 independent meetings. Parser and typed semantics manually specified. Single draft, review with shared draft, review without sharing draft. Same evidence and candidate vocabulary."))
    async with api.httpx.AsyncClient(base_url=cfg.llm_base_url.rstrip("/")+"/",timeout=90,trust_env=False,
                                     headers={"Authorization":"Bearer "+cfg.llm_api_key}) as client:
        for i,c in enumerate(cases):
            p=dest/c["id"]
            p.mkdir()
            msgs=api.messages(PROMPT,c["packet"])
            async def call(route,m):
                raw,obj,receipt=await api.invoke(client,cfg.llm_model,m)
                api.save(p/(route+".json"),dict(raw=raw,receipt=receipt))
                return raw,obj
            raw,first=await call("draft",msgs)
            arms={}
            for a in (("self","blind") if i%2==0 else ("blind","self")):
                if a=="self" and raw is None:
                    arms[a]=None
                    continue
                history=[{"role":"assistant","content":raw}] if a=="self" else []
                _,arms[a]=await call(a,msgs+history+[{"role":"user","content":REVIEW}])
            scores={a:grade(o,c) for a,o in dict(draft=first,**arms).items()}
            api.save(p/"scores.json",scores)
            print(c["id"],{a:s["deliverable"] for a,s in scores.items()},flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("root","live","dest"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    asyncio.run(run(a.root,a.live,a.dest))
