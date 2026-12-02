"""Draw the 4 x 5 evidence matrix from the audited JSON. Requires Pillow."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def render(report, dest, font_path):
    im=Image.new('RGB',(1170,516),'white')
    draw=ImageDraw.Draw(im)
    def label(x,y,text,size,color='#18252b'):
        draw.text((x,y),text,font=ImageFont.truetype(str(font_path),size),fill=color)
    label(30,20,'长文档核对：答对了，还要看引到哪里',32)
    label(30,73,'每格是一份最终稿。比较同一列，才能看出分工救回或漏掉了哪一题。',20)
    groups=['语义角色','检测方法','字符建模','翻译语对']
    order=['direct','full_history','serial','isolated','retrieved']
    names=['主控首稿','主控自查','串行分读','隔离分读','检索后主控']
    rows={(r['paper'],r['arm']):r['score'] for r in report['rows']}
    for i,title in enumerate(groups):
        label(226+232*i,129,title,22)
    for j,(arm,name) in enumerate(zip(order,names)):
        y=174+55*j
        label(30,y+4,name,22)
        for i,c in enumerate(report['cases']):
            s=rows[c['paper'],arm]
            if not s['schema']: cell,color='格式不合格','#f3d5d4'
            elif not s['answer_correct']: cell,color='结论未对','#f3d5d4'
            elif s['handoff']: cell,color='精确命中','#bedfd5'
            elif s['complete_reference']: cell,color='含标注段，多引','#d6ebe6'
            else: cell,color='对结论，缺标注段','#f2e3bb'
            x=210+232*i
            draw.rounded_rectangle((x,y,x+214,y+44),radius=4,fill=color)
            label(x+10,y+6,cell,19)
    label(30,467,'依据为 QASPER 人工标注；多引不自动等于错引，缺标注段也不排除替代依据。',19)
    with dest.open('xb') as stream:
        im.save(stream,format='PNG')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--font',type=Path,default=Path('C:/Windows/Fonts/msyh.ttc'))
    args=p.parse_args()
    render(json.loads(args.report.read_bytes()),args.out,args.font)
