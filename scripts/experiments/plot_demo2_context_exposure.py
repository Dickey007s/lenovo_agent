"""Draw separately scaled counts from the frozen exposure audit."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("summary",type=Path)
    p.add_argument("new_png",type=Path)
    args=p.parse_args()
    data=json.loads(args.summary.read_bytes())
    arms=["full_joint","full_separate","project_joint","project_separate","local_table"]
    labels=["原表合读","原表分读","只取必要列 · 合读","只取必要列 · 分读","本地固定查表"]
    plt.rcParams["font.sans-serif"]=["Microsoft YaHei","Noto Sans CJK SC","DejaVu Sans"]
    fig,axes=plt.subplots(1,3,figsize=(10,3.25),sharey=True,layout="constrained")
    for ax,key,title,color,cap in zip(axes,["markers_sum","joint_calls","passed"],
          ["传给模型的无关标记","同时含两表的请求","首次合格的交付"],
          ["#a45231","#36739a","#268369"],[12,3,3]):
        vals=[data[a][key] for a in arms]
        ax.barh(range(5),vals,height=.42,color=color)
        for i,v in enumerate(vals):
            ax.text(v+cap*.035,i,str(v),va="center",fontsize=10)
        ax.set(xlim=(0,cap*1.18),ylim=(4.6,-.6),yticks=range(5),yticklabels=labels,xticks=[0,cap])
        ax.set_title(title,fontsize=12,pad=12)
        ax.spines[["top","right","left"]].set_visible(False)
        ax.tick_params(axis="y",length=0,pad=8)
    fig.suptitle("同一批三条待办：少看无关字段，与分开读两表，不是一回事",fontsize=14)
    with args.new_png.open("xb") as out:
        fig.savefig(out,format="png",dpi=160)
    plt.close(fig)

if __name__=="__main__":
    main()
