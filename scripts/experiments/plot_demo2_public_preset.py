"""Plot paired deliveries and measured usage; a nested draft is a non-additive comparator."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter


def draw(report,output):
    r=json.loads(report.read_bytes())
    for font in ("Microsoft YaHei","Noto Sans CJK SC","SimHei"):
        if font in font_manager.get_font_names():
            plt.rcParams["font.family"]=font
            break
    arms=["direct","full_history","serial","isolated"]
    labels=["主控首稿","主控自查后修订","固定串行分读","隔离分读再汇总"]
    fig,(a,b)=plt.subplots(1,2,figsize=(10,3.8),gridspec_kw={"width_ratios":[1,1.15]})
    fig.subplots_adjust(left=.18,right=.92,bottom=.22,top=.74,wspace=.25)
    fig.suptitle("同一份办公摘要：交付正确性与模型用量分开看",x=.06,ha="left",fontsize=15)
    for ax,title in [(a,"A   每列为一次重复"),(b,"B   每份稿平均使用的 tokens")]:
        ax.set_title(title,loc="left",fontsize=11,pad=13)
        ax.set_ylim(3.55,-.55)
        for spine in ax.spines.values(): spine.set_visible(False)
        ax.tick_params(length=0,pad=7,labelsize=9)
    a.set_yticks(range(4),labels)
    a.set_xticks(range(1,6))
    a.set_xlim(.5,5.5)
    b.set_yticks([])
    b.xaxis.set_major_formatter(FuncFormatter(lambda x,_:f"{x:,.0f}"))
    for i,arm in enumerate(arms):
        for row in [x for x in r["rows"] if x["arm"]==arm]:
            ok=row["score"]["usable"]
            a.scatter(row["rep"],i,s=95,marker="o" if ok else "X",color="#187967" if ok else "#ae4623")
        avg=r["totals"][arm]["tokens"]/r["totals"][arm]["n"]
        b.barh(i,avg,height=.45,color="#496e99")
        b.text(avg,i,f"  {avg:,.0f}",va="center",fontsize=9)
    b.set_xlim(0,b.get_xlim()[1]*1.21)
    fig.text(.06,.06,"圆点＝字段、条件与依据均合格。五列来自同一待办；首稿取自主控第一步，并非额外五次请求。",fontsize=9)
    fig.savefig(output,dpi=165,facecolor="white")
    plt.close(fig)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    draw(args.report,args.output)
