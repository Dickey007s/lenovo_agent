from zipfile import ZipFile

from scripts.experiments.meeting_rule_sources import extract, hits


def test_source_terms_do_not_promote_six_levels_or_sixteen_r_rules():
    assert not hits("六级 L0–L5；6 项待办；R01 至 R16")
    assert "D-rule" in hits("设计规则 Ｄ ０ １ ～ D14")
    assert "D-rule" not in hits("RD010")
    assert "six-criteria" in hits("6 个评判维度")
    assert "sixteen-rules" in hits("16 条可复用设计规则")
    assert "fourteen-rules" in hits("14条设计规则")


def test_presentation_order_not_internal_filename(tmp_path):
    file = tmp_path / "test.pptx"
    with ZipFile(file, "w") as z:
        z.writestr("ppt/presentation.xml", '<p xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sldIdLst><sldId r:id="r2"/><sldId r:id="r1"/></sldIdLst></p>')
        z.writestr("ppt/_rels/presentation.xml.rels", '<R><r Id="r1" Target="slides/slide1.xml"/><r Id="r2" Target="slides/slide6.xml"/></R>')
        z.writestr("ppt/slides/slide1.xml", "<p><t>八个问题</t></p>")
        z.writestr("ppt/slides/slide6.xml", "<p><t>六个评判维度</t></p>")
    units = extract(file, {}, tmp_path)
    assert [(u["location"], list(u["text_hits"])) for u in units] == [
        ("slide-1", ["six-criteria"]), ("slide-2", ["eight-questions"])]
