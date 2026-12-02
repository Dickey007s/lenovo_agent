"""Bind original figure numbers to DOCX drawings and actual PDF placements, not just captions."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
from zipfile import ZipFile

import fitz
from lxml import etree
import numpy as np
from PIL import Image


FIGURES=("f01_overview","f02_arch","f03_demo1_flow","p_b1_entry","p_b2_stop","p_b3_review","p_b3_decide",
         "f04_demo1_tech","f05_demo2_flow","p_b4_todos","p_b5_tree","f06_demo2_tech","f07_demo3_flow",
         "p_b6_entry","p_b6_lens","p_b8_c06","p_b7_mobile","f08_demo3_tech")
SECTIONS=("场景需求说明书","用户流程图","交互原型图","技术实现路径","创新点与亮点","用户体验指标")
RID="{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def pixels(data):
    with Image.open(BytesIO(data)) as im:
        rgba=im.convert("RGBA")
        rgb=Image.new("RGB",rgba.size,"white")
        rgb.paste(rgba,mask=rgba.getchannel("A"))
        return np.asarray(rgb.resize((160,90),Image.Resampling.LANCZOS),dtype=float)


def nearest(data, originals, expected):
    a=pixels(data)
    ranks=sorted((float(np.abs(a-v).mean()),k) for k,v in originals.items())
    if ranks[0][1]!=expected or ranks[0][0]>4 or ranks[1][0]-ranks[0][0]<2:
        raise ValueError(f"ambiguous image or wrong position: {expected}: {ranks[:2]}")
    return dict(mean_byte_error=round(ranks[0][0],4),next_error=round(ranks[1][0],4))


def inspect(bundle):
    with ZipFile(bundle) as z:
        blobs={s:z.read(f"original/figures/{s}.png") for s in FIGURES}
        doc_bytes=z.read(next(n for n in z.namelist() if n.startswith("original/") and n.endswith(".docx")))
        pdf_bytes=z.read("review/design.pdf")
    originals={s:pixels(v) for s,v in blobs.items()}
    with ZipFile(BytesIO(doc_bytes)) as doc:
        root=etree.fromstring(doc.read("word/document.xml"))
        links={e.get("Id"):e.get("Target") for e in etree.fromstring(doc.read("word/_rels/document.xml.rels"))}
        media=[doc.read(posixpath.normpath("word/"+links[x.get(RID+"embed")])) for x in root.xpath("//*[local-name()='blip']")]
        paras=["".join(p.xpath(".//*[local-name()='t']/text()")).strip() for p in root.xpath("//*[local-name()='p']")]
        word_captions=[s for s in paras if re.match(r"^图\s+\d+\s",s)]
    captions={};images=[];sections={k:[] for k in SECTIONS}
    with fitz.open(stream=pdf_bytes,filetype="pdf") as pdf:
        for page in pdf:
            physical=page.number+1
            if physical<=3:
                continue
            for line in page.get_text().splitlines():
                s=line.strip()
                cap=re.fullmatch(r"图\s+(\d+)\s+(.+)",s)
                if cap:
                    i=int(cap[1])
                    if i in captions:
                        raise ValueError(f"duplicate PDF caption {i}")
                    captions[i]=(physical,cap[2])
                for title in SECTIONS:
                    if re.fullmatch(r"（[一二三四五六]）\s*"+title,s):
                        sections[title].append(physical)
            for x in sorted(page.get_image_info(xrefs=True),key=lambda x:x["bbox"][1]):
                images.append((physical,pdf.extract_image(x["xref"])["image"]))
    if not (len(images)==len(word_captions)==len(media)==len(FIGURES)==len(captions)
            and all(len(seq)==3 for seq in sections.values())):
        raise ValueError("incomplete manuscript evidence")
    rows=[]
    for i,(stem,(page,im),wm,wcap) in enumerate(zip(FIGURES,images,media,word_captions,strict=True),1):
        cpage,ctitle=captions[i]
        norm=lambda s:re.sub(r"\s+","",s)
        if norm(wcap)!=norm(f"图 {i} {ctitle}"):
            raise ValueError((i,wcap,ctitle))
        rows.append(dict(number=i,title=ctitle,asset=stem,image_page=page,caption_page=cpage,
                    original_sha256=sha256(blobs[stem]).hexdigest(),word_bytes_identical=wm==blobs[stem],
                    word_match=nearest(wm,originals,stem),pdf_match=nearest(im,originals,stem)))
    return dict(word_sha256=sha256(doc_bytes).hexdigest(),pdf_sha256=sha256(pdf_bytes).hexdigest(),
                sections=sections,figures=rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v2",type=Path)
    parser.add_argument("new_json",type=Path)
    args=parser.parse_args()
    result=inspect(args.v2)
    with args.new_json.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2)
