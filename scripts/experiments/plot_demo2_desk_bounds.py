"""Draw identified ranges, not observed individual transactions or confidence intervals."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, pyplot as plt


def draw(report, destination):
    font = font_manager.FontProperties(fname="C:/Windows/Fonts/msyh.ttc")
    rows = json.loads(report.read_bytes())["witnesses"]["20240731"]
    fig,ax = plt.subplots(figsize=(8,2.9),layout="constrained")
    for i,(k,color) in enumerate([("mmf","#916016"),("gse","#187264")]):
        lo,hi = [x/1e9 for x in rows[k]["attained"]]
        ax.plot([lo,hi],[i,i],linewidth=4,color=color,solid_capstyle="round")
        ax.scatter([lo,hi],[i,i],s=30,color=color)
        ax.text(hi,i+.13,f"{lo:.3f}  ~  {hi:.3f}",fontsize=11,ha="right" if hi>100 else "center",color=color)
    ax.axvline(160,color="#9d3049",linestyle="--",linewidth=1.5)
    ax.text(162,1.32,"单家限额 160",fontproperties=font,color="#9d3049")
    ax.set(xlim=(-4,350),ylim=(-.5,1.56),yticks=[0,1])
    ax.set_yticklabels(["货币市场基金","政府支持企业"],fontproperties=font)
    ax.set_xlabel("可能的最大单家金额（十亿美元）",fontproperties=font)
    for edge in ("top","right","left"):
        ax.spines[edge].set_visible(False)
    ax.spines["bottom"].set_color("#a5a5a5")
    ax.tick_params(axis="y",length=0,pad=10)
    fig.savefig(destination,dpi=165,bbox_inches="tight")
    plt.close(fig)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report",type=Path)
    p.add_argument("destination",type=Path)
    a=p.parse_args()
    draw(a.report,a.destination)
