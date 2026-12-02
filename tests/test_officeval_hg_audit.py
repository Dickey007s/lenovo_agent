from docx import Document
from openpyxl import Workbook
from pptx import Presentation

from scripts.experiments.officeval_hg_audit import compile_checks, evaluate, groups


def test_compiler_does_not_promote_references_negation_or_invented_values():
    u=[dict(name="a.docx")]
    q='Include "profit".'
    s=dict(target="a.docx",quote=q,region="document",kind="contains",value="profit")
    for text in ('Do not '+q, 'Use the title "profit" as a reference.', 'Only if approved, '+q):
        assert not compile_checks([s],text,u)[0]
    assert compile_checks([s,dict(s,value="fit"),dict(s,target="x.docx"),dict(s,kind="absent")],q,u)[0]==compile_checks([s],q,u)[0]


def test_missing_output_and_gradual_count(tmp_path):
    u=[dict(name="a.docx")]
    q='Include “A” exactly 3 times.'
    c,r=compile_checks([dict(target="a.docx",quote=q,region="document",kind="count",count=3,value="A")],q,u)
    assert len(c)==1 and not r
    rows=evaluate(c,u,tmp_path,tmp_path)
    assert [x["state"] for x in rows]==["fail","unknown"]
    assert groups(rows)==[[rows[0]]]
    doc=Document()
    for n in range(1,4):
        doc.add_paragraph("A")
        doc.save(tmp_path/"a.docx")
        check=evaluate(c,u,tmp_path,tmp_path)[1]
        assert check["progress"]==1/(4-n)
        assert check["state"]==("pass" if n==3 else "fail")


def test_native_named_sheets_and_scopes(tmp_path):
    u=[dict(name="a.xlsx")]
    wb=Workbook()
    wb.active.title="North"
    wb.active["A1"]="sales"
    wb.create_sheet("South")
    wb.save(tmp_path/"a.xlsx")
    qs=['In sheet "South", include "sales".','Create a sheet named "North".']
    raw=[dict(target="a.xlsx",quote=q,region=r,kind=k,value=v) for q,r,k,v in
         zip(qs,["sheet:South","document"],["contains","sheet_exists"],["sales","North"])]
    c,reasons=compile_checks(raw,"\n".join(qs),u)
    assert not reasons
    assert [r["state"] for r in evaluate(c,u,tmp_path,tmp_path)]==["pass","fail","pass"]


def test_independent_slides_and_coupled_rows(tmp_path):
    u=[dict(name="a.pptx")]
    prs=Presentation()
    for _ in range(2):
        prs.slides.add_slide(prs.slide_layouts[6])
    prs.save(tmp_path/"a.pptx")
    qs=[f'On slide {i}, include "cat".' for i in (1,2)]
    raw=[dict(target="a.pptx",quote=q,region=f"slide:{i}",kind="contains",value="cat") for i,q in enumerate(qs,1)]
    c,reasons=compile_checks(raw,"\n".join(qs),u)
    assert not reasons
    rows=evaluate(c,u,tmp_path,tmp_path)
    assert len(groups(rows))==2
    assert len(groups(rows+[dict(rows[1],region="document")]))==1
    assert len(groups(rows+[dict(rows[1],target="b.docx")]))==1


def test_docx_replacement_abstains_without_unique_source(tmp_path):
    inputs=tmp_path/"inputs"
    inputs.mkdir()
    u=[dict(name="a.docx",base="source.docx")]
    q='将“甲”改为“乙”。'
    c,why=compile_checks([dict(target="a.docx",region="document",quote=q,kind="replace",old="甲",value="乙")],q,u)
    assert not why
    d=Document()
    p=d.add_paragraph("甲部门")
    d.save(inputs/"source.docx")
    d.save(tmp_path/"a.docx")
    assert evaluate(c,u,tmp_path,inputs)[1]["state"]=="fail"
    p.text="乙部门"
    d.save(tmp_path/"a.docx")
    assert evaluate(c,u,tmp_path,inputs)[1]["state"]=="pass"
    d.add_paragraph("未修改")
    d.save(tmp_path/"a.docx")
    assert evaluate(c,u,tmp_path,inputs)[1]["state"]=="unknown"


def test_native_titles_and_counts_are_not_body_matches(tmp_path):
    unit=[dict(name="d.pptx")]
    prs=Presentation()
    s=prs.slides.add_slide(prs.slide_layouts[1])
    s.shapes.title.text="Other"
    s.placeholders[1].text="Overview"
    prs.save(tmp_path/"d.pptx")
    qs=['第1页标题为“Overview”。','制作2页PPT。']
    raw=[dict(kind="slide_title",region="slide:1",value="Overview",target="d.pptx",quote=qs[0]),
         dict(kind="slide_count",region="document",value="2",count=2,target="d.pptx",quote=qs[1])]
    c,why=compile_checks(raw,"\n".join(qs),unit)
    assert not why
    rows=evaluate(c,unit,tmp_path,tmp_path)
    assert [r["state"] for r in rows]==["pass","fail","fail"]
    assert len(groups(rows))==1
    for bad in (dict(raw[0],region="slide:2"),dict(raw[1],value="1"),dict(raw[1],kind="sheet_count")):
        assert not compile_checks([bad],"\n".join(qs),unit)[0]


def test_workbook_count_and_opaque_formula_abstention(tmp_path):
    unit=[dict(name="d.xlsx")]
    wb=Workbook()
    wb.active["A1"]='="unseen"'
    wb.save(tmp_path/"d.xlsx")
    qs=['共1个工作表。','Remove "unseen".']
    raw=[dict(kind="sheet_count",region="document",value="1",target="d.xlsx",quote=qs[0]),
         dict(kind="absent",region="document",value="unseen",target="d.xlsx",quote=qs[1])]
    c,why=compile_checks(raw,"\n".join(qs),unit)
    assert not why
    assert [r["state"] for r in evaluate(c,unit,tmp_path,tmp_path)]==["pass","pass","unknown"]


def test_distinct_unique_replacement_paragraphs_split(tmp_path):
    unit=[dict(name="d.docx",base="src.docx")]
    a=Document()
    a.add_paragraph("vintage group")
    a.add_paragraph("warm team")
    a.save(tmp_path/"d.docx")
    a.save(tmp_path/"src.docx")
    raw=[dict(kind="replace",region="document",value=new,old=old,target="d.docx",
              quote=f'Replace "{old}" with "{new}".') for old,new in (("vintage","fresh"),("warm","cool"))]
    c,why=compile_checks(raw,"\n".join(s["quote"] for s in raw),unit)
    assert not why
    result=groups(evaluate(c,unit,tmp_path,tmp_path))
    assert [[r["region"] for r in group] for group in result]==[["paragraph:1"],["paragraph:2"]]
