"""A one-page meeting insert. Counts come from the source-replayed audit."""
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from .audit_demo2_full_minutes_repair import audit


def draw(src,pdf,png):
    d=audit(json.loads(Path(src).read_bytes()))
    plt.rcParams.update({"font.sans-serif":["Microsoft YaHei","SimHei","DejaVu Sans"],"pdf.fonttype":42})
    fig=plt.figure(figsize=(11.69,8.27),facecolor="white")
    ax=fig.add_axes([0,0,1,1]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.axis("off")
    ink="#152625"; quiet="#465854"; teal="#116454"
    def put(x,y,s,size=12,weight="normal",color=ink):
        ax.text(x,y,s,size=size,weight=weight,color=color,va="top",ha="left")
    def rule(y): ax.plot([.055,.945],[y,y],color="#cbd5d1",lw=1)
    put(.055,.947,"阶段评审   /   办公 Agent   /   Demo 2",12,"bold",teal)
    put(.055,.894,"多一个读者，还是多一段证据？",26,"bold")
    put(.055,.819,"纪要拆出几份待办，由用户确认。是否委派，要在每份交付里单独判断。",13)
    rule(.76)
    put(.055,.728,"01   同权取材的路线对照",15,"bold")
    put(.055,.684,"两栏都恰好选中全部人工标注的发言，整份才记为匹配。",11,color=quiet)
    for x,h in zip((.057,.333,.504,.716),("执行方式","旧题复查（7 份）","不同系列（6 份）","不同系列调用数")): put(x,.628,h,11,"bold",teal)
    names=[("base","主控读完整会议一次"),("extend","主控＋按发言人补邻句"),("self","主控＋看初判复核一栏"),("blind","主控＋不看初判独立复核")]
    for j,(key,label) in enumerate(names):
        y=.58-j*.047
        if j%2==0: ax.add_patch(Rectangle((.05,y-.032),.895,.044,facecolor="#f3f6f4",edgecolor="none"))
        put(.057,y,label,11)
        for x,phase in ((.35,"replay"),(.53,"transfer")):
            z=d["tables"][phase][key]
            put(x,y,f"{z['packet']} / {z['n']}",12,"bold")
        put(.745,y,str(d["tables"]["transfer"][key]["calls"]),12)
    rule(.371)
    put(.055,.34,"02   新题：失败发生在哪一步？",15,"bold")
    parts=d["error_partition"]["transfer"]
    labels=[("both_wrong","两栏都错"),("wrong_slot","选错了要改的栏"),("no_reader_solved","选对栏但没修好"),
            ("policy_missed","有可行路线却没选"),("delivered","最终整份匹配")]
    colors=["#844646","#944e20","#59558a","#346a86",teal]
    for j,((key,name),color) in enumerate(zip(labels,colors,strict=True)):
        x=.057+.179*j
        put(x,.277,str(parts[key]),23,"bold",color)
        put(x,.221,name,10,color=quiet)
    rule(.164)
    put(.055,.137,"验收判断",11,"bold",teal)
    put(.173,.137,"先看是否多交对、是否改坏，再看模型用量。路由研究不替代目标用户实际改稿。",11)
    put(.055,.069,"数据：MeetingQA 官方原始发言标注。不同系列来自公开 train 文件，但未用于本次校准。",9,color=quiet)
    fig.savefig(pdf,format="pdf",facecolor="white")
    fig.savefig(png,dpi=130,facecolor="white")
    plt.close(fig)


if __name__=="__main__": draw(*sys.argv[1:])
