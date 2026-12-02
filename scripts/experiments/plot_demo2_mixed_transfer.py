"""Plot decisions next to outcomes for every admitted case, without pooling cells as samples."""
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Patch, Rectangle


def draw(data, filename):
    font=FontProperties(fname="C:/Windows/Fonts/msyh.ttc")
    routes=["direct","main","delegate","adaptive"]
    names=["仅首稿","总是主控复核","总是独立复核","按规则选路"]
    colors=["#bd644e","#e7be6c","#398375"]
    rows=data["rows"]
    grid=[[2 if r["grades"][a]["delivery"] else int(r["grades"][a]["value"]) for a in routes] for r in rows]
    fig,ax=plt.subplots(figsize=(7.7,5.3),layout="constrained")
    ax.imshow(grid,cmap=ListedColormap(colors),vmin=0,vmax=2,aspect="auto",interpolation="nearest")
    for i,r in enumerate(rows):
        j=routes.index(r["choice"])
        ax.add_patch(Rectangle((j-.46,i-.43),.92,.86,fill=False,edgecolor="#1c3345",linewidth=2.3))
    ax.set_xticks(range(4),names,fontproperties=font)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(rows)),[r["group"] for r in rows],fontsize=9)
    ax.set_xticks([.5,1.5,2.5],minor=True)
    ax.set_yticks([i+.5 for i in range(len(rows)-1)],minor=True)
    ax.grid(which="minor",color="white",linewidth=1.5)
    ax.tick_params(which="both",length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    legend=[Patch(color=c,label=t) for c,t in zip(colors,["结论不符","结论对，依据未全匹配","严格交付通过"])]
    legend.append(Patch(edgecolor="#1c3345",facecolor="white",label="事先选择的路线"))
    fig.legend(handles=legend,loc="outside lower center",prop=font,ncol=2,frameon=False)
    fig.savefig(filename,dpi=160,bbox_inches="tight")
    plt.close(fig)


if __name__=="__main__":
    draw(json.loads(Path(sys.argv[1]).read_bytes()),sys.argv[2])
