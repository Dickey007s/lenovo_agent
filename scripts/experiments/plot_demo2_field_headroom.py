"""Plot the attainable ceiling separately from observed policies."""
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
from .audit_demo2_reply_veto import audit


def draw(src,dst):
    d=audit(json.loads(Path(src).read_bytes()))
    plt.rcParams["font.sans-serif"]=["Microsoft YaHei","SimHei","DejaVu Sans"]
    fig,axs=plt.subplots(1,2,figsize=(10,3.8))
    labels=["顺手取下一句","主控筛一次","再请独立复核","事后可达上限"]
    entries=[d["totals"][k] for k in ("source","base","blind")]+[d["ceiling"]]
    for ax,k,cap,title in zip(axs,("packet","exact"),(d["n"],2*d["n"]),("整份交接都匹配","单栏完整匹配"),strict=True):
        for j,(x,label,color) in enumerate(zip(entries,labels,["#99958e","#247963","#49719b","#733e78"],strict=True)):
            ax.barh(j,x[k],color=color,height=.58)
            ax.text(x[k]+.16,j,f"{x[k]}/{cap}",va="center",fontsize=12)
        ax.set_yticks(range(4),labels)
        ax.invert_yaxis()
        ax.set_xlim(0,cap+.9)
        ax.set_xticks([])
        ax.tick_params(length=0)
        ax.set_title(title,loc="left",fontsize=14)
        for spine in ax.spines.values(): spine.set_visible(False)
    fig.subplots_adjust(left=.15,right=.98,top=.84,bottom=.20,wspace=.58)
    fig.text(.02,.05,"七场不同会议，每场两栏。上限可看参考答案，但也只能保留或删除现有原句，不是可部署路线。",fontsize=10)
    fig.savefig(dst,dpi=155,facecolor="white"); plt.close(fig)


if __name__=="__main__": draw(*sys.argv[1:])
