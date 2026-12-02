"""Server-bound extraction for the declared two-workbook feature request."""
from dataclasses import dataclass
import re
from typing import Any


FUNCTION = "功能测试报告.xlsx"
MATRIX = "线上兼容环境测试报告.xlsx"
CONTRACT = re.compile(
    r"(?:请)?核对(?P<name>[^（）()：:\n]{1,45})[（(](?P<key>F[0-9]{2,4})[）)]："
    r"从《功能测试报告\.xlsx》摘录用例总数、通过数和(?:功能)?测试结论；"
    r"从《线上兼容环境测试报告\.xlsx》摘录 (?P<browser1>[A-Za-z]+ [\d.]+) / (?P<os1>[A-Za-z]+ [\d.]+)、"
    r"(?P<browser2>[A-Za-z]+ [\d.]+) / (?P<os2>[A-Za-z]+ [\d.]+) 两格(?:的结果)?。"
    r"分别附(?:行列依据|原表依据)，不推断上线批准。"
)
WRAPPER = re.compile(r"仅根据现有资料办理下列材料核对或文稿准备，缺材料时说明缺件。\n"
                     r"议题背景：[^\n]+\n纪要原文：([^\n]+)\n不作实施操作，不替人评审或批准。")


class FeatureBindingError(ValueError):
    pass


@dataclass(frozen=True)
class FeatureCard:
    ref: str
    title: str
    fact: str
    quotes: tuple[tuple[str, str, str], ...]
    projection: dict[str, Any]


def requested_feature(instruction: str) -> re.Match[str] | None:
    text = instruction.strip()
    wrapper = WRAPPER.fullmatch(text)
    return CONTRACT.fullmatch(wrapper[1] if wrapper else text)


def bind_feature(target: re.Match[str], files: list[dict[str, Any]]) -> tuple[FeatureCard, FeatureCard]:
    by_title = {item.get("display_label"):item for item in files}
    if (len(files) != 2 or set(by_title) != {FUNCTION,MATRIX}
            or any(f.get("display_group")!="产品管理" or f.get("kind")!="table" or f.get("truncated") for f in files)):
        raise FeatureBindingError("指定功能的两份完整表格未同时纳入本轮")
    key, name = target["key"], target["name"]
    cards=[]
    for label, head_count in ((FUNCTION,1),(MATRIX,2)):
        f=by_title[label]
        entries=f.get("rows") or []
        by_row={r["row_number"]:r for r in entries}
        if len(entries)!=len(by_row) or len(entries)!=f.get("total_rows"):
            raise FeatureBindingError("表格记录不完整或行号重复")
        headers=[by_row.get(n) for n in range(2,2+head_count)]
        if any(h is None for h in headers):
            raise FeatureBindingError("缺少与目标列对应的表头")
        candidates=[r for r in entries if r["row_number"]>=2+head_count and r["values"]
                    and str(r["values"][0])==key]
        if (len(candidates)!=1 or len(candidates[0]["values"])<2
                or candidates[0]["values"][1]!=name):
            raise FeatureBindingError("功能编号与名称无法在两份资料中唯一对应")
        row=candidates[0]
        row_no=row["row_number"]
        cells=row["values"]
        if any(len(h["values"])!=len(cells) for h in headers) or not 2 <= len(cells) <= 26:
            raise FeatureBindingError("表头和目标行列数不一致")
        columns=list(zip(*(h["values"] for h in headers),strict=True))
        wanted=(("用例总数",),("通过数",),("测试结论",)) if head_count==1 else tuple(
            (target[f"browser{i}"],target[f"os{i}"]) for i in (1,2))
        if len(set(wanted))!=len(wanted):
            raise FeatureBindingError("两个环境重复，无法形成两列对照")
        positions=[]
        for w in wanted:
            found=[i for i,p in enumerate(columns) if p==w]
            if len(found)!=1 or cells[found[0]] in ("", None):
                raise FeatureBindingError("所要求的字段或环境不能唯一定位，或目标单元格为空")
            positions.append(found[0])
        values=[str(cells[p]) for p in positions]
        if head_count==1:
            if (not all(re.fullmatch(r"[0-9]{1,6}",v) for v in values[:2])
                    or int(values[1]) > int(values[0]) or values[2] not in {"通过","有条件通过","不通过"}):
                raise FeatureBindingError("测试记录的计数或状态不合约")
        elif any(v not in {"通过","部分通过","兼容问题"} for v in values):
            raise FeatureBindingError("兼容结论不合约")
        addresses="、".join(f"{chr(65+p)}{row_no}" for p in positions)
        texts="；".join(" / ".join(w)+"："+v for w,v in zip(wanted,values,strict=True))
        fact=f"{key} {name}：{texts}。"
        source_rows=[*headers,row]
        quotes=tuple(("context" if r is not row else "observed",
                      f"表头第 {r['row_number']} 行" if r is not row else f"{key} · {addresses}",
                      " | ".join(str(v) for v in r["values"])) for r in source_rows)
        if any(not 4 <= len(q) <= 600 for _,_,q in quotes):
            raise FeatureBindingError("目标单元格无法按现有原文引用范围出示")
        keep=[0,1,*positions]
        projection = {**f,
            "columns":[f["columns"][p] for p in keep],
            "rows":[{**r,"values":[r["values"][p] for p in keep]} for r in source_rows],
            "truncated":True,
        }
        cards.append(FeatureCard(f["file_ref"],label,fact,quotes,projection))
    return cards[0],cards[1]
