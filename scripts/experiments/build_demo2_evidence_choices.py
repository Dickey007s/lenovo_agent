"""Render Fig. 11's proposed route-detail drilldown from the audited decision tree."""
import json
from pathlib import Path

from . import demo2_next_evidence as alg

ROOT=alg.cert.study.ROOT
DIR=ROOT/"docs/设计方案/figma/demo2-evidence-choices"
REPORT=ROOT/"docs/evidence/DEMO2-NEXT-EVIDENCE-20261122.json"
NAMES={"禁设计软件":"是否禁用设计专属软件","禁研发软件":"是否禁用研发专属软件","共享工位":"是否共享工位","岗位":"岗位记录"}


def build(receipt):
    if receipt!=json.loads(json.dumps(alg.run(),ensure_ascii=False)):
        raise ValueError("stale measurement; do not publish")
    model=alg.model()
    ind=receipt["results"]["individual"]
    boards=[]
    # Two source rows illustrate different stopping points; neither is a live Run or a new task.
    def path(row,stem):
        traj=ind["archived_rows"][row]["visits"]
        ids=model.start
        for j in range(len(traj)+1):
            rec=model.advice(3-j,verified_domain=True,ids=ids)
            known=rec["certified"]
            next_read=traj[j][0] if j<len(traj) else None
            assert rec["next"]==next_read
            name=f"{stem}-{j}"
            next_id=f"{stem}-{j+1}" if next_read else "whole"
            lanes=[]
            for f in alg.FIELDS:
                value=known.get(f)
                txt="、".join(value) if isinstance(value,list) else value
                lanes.append(dict(title=f,steps=[
                    ["岗位原文","已核对" if j else "尚未查阅","done" if j else "pending"],
                    ["适用备注","依据足够" if txt else "待核对","done" if txt else "wait"],
                    ["交接值",txt if txt and not isinstance(value,list) else ("通用软件" if txt else "待补依据"),"done" if txt else "pending"]],
                    cta=f+("：评审依据" if txt else "：所缺依据"),to=("sources" if txt else "basis")))
            links=[]
            if next_read: links.append(["查"+NAMES[next_read],next_id])
            if j==0 and stem=="design": links.extend([["对照整行读取","whole"],["切换运营样例","ops-0"]])
            else: links.append(["返回起点","design-0"])
            if j==len(traj): links.append(["为何不增派","basis"])
            # The generic folded view adds its own navigation control. Stay within 3 per row.
            fold=(j==0 and stem=="design")
            if fold: links=links[:2]
            b=dict(id=name,section=f"逐项核对 / {row}",title="准备入职交接表",
                   meta=f"限定规则回放 · {len(known)} / 2 栏可确定 · 已查 {j} 项",lanes=lanes,
                   rows=[],foot="只整理表格。没有开通账号、分配工位或运行子 Agent。",links=links)
            if fold: b["foldSummary"]=["完整软件清单待核对","是否独立工位待核对"]
            if not fold and j:
                observation,value=traj[j-1]
                display=value if isinstance(value,str) else ("是" if value else "否")
                b["rows"]=[["已核原文",NAMES[observation],f"入职时间表 {row}：{display}。"]]
            boards.append(b)
            if next_read: ids=model.split(ids,next_read)[traj[j][1]]
        assert known==ind["archived_rows"][row]["fields"]
    path("R19","design")
    path("R17","ops")
    full=receipt["results"]["whole_row_allowed"]["archived_rows"]["R19"]
    boards.extend([
        dict(id="whole",section="整行已授权 / R19",title="一次核对，两栏均可交",
             meta=f"限定规则回放 · 2 / 2 栏可确定 · 已查 {len(full['visits'])} 次整行",
             rows=[["软件范围","仅全员通用","、".join(full["fields"]["软件权限空间"])],
                   ["独立工位",full["fields"]["独立工位"],"设计行同时注明不开通设计软件权限、共享工位。"]],
             foot="已获准整行读取时，不拆成三次查询。两种读取方式都是研究对照，不是权限绕行。",
             links=[["返回逐项核对","design-0"],["切换运营样例","ops-0"],["为何不增派","basis"]]),
        dict(id="basis",section="路线依据",title="这里缺的是原文，不是读者",
             meta="研究对照 · 不是当前任务的收益预测",
             rows=[["缺原文","只补能改变交接值的事实","设计岗是否禁设计软件，决定软件栏；是否共享工位，决定工位栏。"],
                   ["可判定","运营行可以提前结束","在本回放的四类备注中，运营岗的软件和工位均不受它们影响。"],
                   ["未证明","多读一遍不增加来源","同资料独立复核可能减少误读，但本例不把这种可能性算作已验证收益。"]],
             foot="自由文本或未知规则不能按四类枚举放行。只要未确认适用范围，就停在补证。",
             links=[["对照运营行","ops-0"],["遇到未知备注","unknown"],["返回起点","design-0"]]),
        dict(id="unknown",section="规则适用范围",title="备注不在已核实规则内",
             meta=model.advice(3,verified_domain=False)["status"]+" · 暂不填交接值",
             rows=[["待补","补充有效的分配依据","自由备注可能规定新的软件或工位例外。不能用已知四类备注覆盖所有情形。"],
                   ["未启动","没有派读者代猜","本页不签批、不登记资产，也不把用户未回复当作默认同意。"]],
             foot="这是范围异常的设计分支，不是 R19 的实测结果。",
             links=[["返回路线依据","basis"],["返回起点","design-0"]]),
        dict(id="sources",section="交接依据",title="岗位规则与个人备注",
             meta="档案切片 · 不显示姓名或联系人",
             rows=[["规则","入职物资权限软件分配.pdf，第 2 页","软件和工位先取岗位默认值，个人备注覆盖对应栏，多条例外同时生效。"],
                   ["R19","入职时间表，第 19 行","设计；不开通设计软件权限、共享工位。"],
                   ["R17","入职时间表，第 17 行","运营；特殊备注为空。"]],
             foot="此页是评审对照答案。打开不会把原文自动记入任何样例的已查进度。",
             links=[["返回起点","design-0"],["对照整行读取","whole"]])
    ])
    return dict(title="图11 · 交接路线依据",start="design-0",prefix="D2 · 查证路线 / ",boards=boards)


if __name__=="__main__":
    DIR.mkdir(exist_ok=True)
    data=build(json.loads(REPORT.read_bytes()))
    (DIR/"boards.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
