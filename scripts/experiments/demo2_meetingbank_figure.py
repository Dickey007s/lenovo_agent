"""Draw the two experimental factors and their observed cost tradeoff."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

stem=Path(__file__).resolve().parents[2]/"docs/evidence/DEMO2-MEETINGBANK-REVIEW-20261122"
data=json.loads(stem.with_suffix(".json").read_bytes())
d=data["common_totals"]
n=data["common_meetings"]
img=Image.new("RGB",(1100,495),"#ffffff")
draw=ImageDraw.Draw(img)

def txt(x,y,t,size,color="#24383c"):
    draw.text((x,y),str(t),font=ImageFont.truetype("msyh.ttc",size),fill=color,anchor="lm")

txt(36,40,"换读者之前，先看它有没有拿到足够的材料",30)
txt(37,84,f"{n} 场会议有四路可比结果。每格为所有句子均与人工标注一致的摘要数。",19)
txt(415,140,"保留主控初判",20)
txt(760,140,"不看主控初判",20)
for i,(scope,name) in enumerate([("local","仅看检索片段"),("full","补全会议记录")]):
    y=175+93*i
    txt(38,y+43,name,23)
    for j,arm in enumerate(["keep","fresh"]):
        x=342+333*j
        count=d[arm+"_"+scope]["exact"]
        draw.rectangle((x,y,x+295,y+77),fill=["#eff3f4","#dceee8"][i])
        txt(x+43,y+40,f"{count} / {n}",32)
        txt(x+145,y+40,"整份判对",17)
delta=data["paired"]["fresh_full_vs_keep_full"]
txt(37,391,f"在完整材料下不看初判：多判对 {delta['rescued']} 份，也多放过 {delta['delta_miss']} 个错句、多误退 {delta['delta_false_return']} 个好句。",23)
txt(37,446,"两种核对都使用同一模型；“不看初判”是上下文隔离，不是换用更强的模型。",18,"#526467")
img.save(stem.with_suffix(".png"))
