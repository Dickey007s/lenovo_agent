"""Meeting-by-meeting confirmation outcomes, from the validated trial receipts."""
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from .audit_demo2_bookmarks import audit_confirmation


def draw(src, dest):
    data=json.loads(Path(src).read_bytes())
    summary=audit_confirmation(data)["policy"]
    rows=data["rows"]
    plt.rcParams["font.sans-serif"]=["Microsoft YaHei","SimHei","DejaVu Sans"]
    routes=["single","own","independent_free","independent","standalone"]
    labels=["主控一次","主控见初判再核","独立核对＋自由裁决","独立核对＋保留交集","复核提示单独作答"]
    vals=[[int(r["score"][s]["pass"]) for r in rows] for s in routes]
    fig,ax=plt.subplots(figsize=(12.5,4.1))
    ax.imshow(vals,aspect="auto",cmap=ListedColormap(["#f1efec","#208066"]),vmin=0,vmax=1)
    for j,s in enumerate(routes):
        for i,v in enumerate(vals[j]):
            ax.text(i,j,"合格" if v else "未过",ha="center",va="center",color="white" if v else "#646460",fontsize=9)
    ax.set_yticks(range(5),[f"{n}   {summary[s]['passed']}/10" for n,s in zip(labels,routes,strict=True)])
    ax.set_xticks(range(len(rows)),[r["doc"].replace("education_","Edu-") for r in rows],fontsize=9)
    for side in ax.spines.values(): side.set_visible(False)
    ax.tick_params(length=0,pad=7)
    ax.set_title("同一场会议，换一种做法，能否交出完整且不多指的证据位置？",loc="left",fontsize=16,pad=18)
    fig.text(.22,.06,"十场新会议，每列一题。合格须覆盖所有人工标注区间，且不能指向区间外。",fontsize=10)
    fig.subplots_adjust(left=.22,bottom=.19,right=.99,top=.80)
    fig.savefig(dest,dpi=145,facecolor="white")
    plt.close(fig)


if __name__=="__main__":
    draw(*sys.argv[1:])
