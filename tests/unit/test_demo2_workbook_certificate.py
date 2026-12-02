from scripts.experiments.demo2_workbook_certificate import certificate, score


def test_binding_uses_both_headers_and_changed_target_position():
    data={2:("","Firefox 124","Edge 122","Firefox 124"),
          3:("","macOS 14","Windows 11","Windows 10"),
          6:("F12","通过","兼容问题","通过"),
          10:("F04","通过","通过","兼容问题")}
    assert certificate(data,"firefox")=={"value":"兼容问题","refs":["A10","D2","D3","D10"]}
    assert certificate(data,"edge")=={"value":"通过","refs":["A10","C2","C3","C10"]}


def test_no_inference_from_neighboring_os_or_duplicate_id():
    data={2:("","Firefox 124","Firefox 124"),3:("","","macOS 14"),
          7:("F04","兼容问题","通过")}
    assert certificate(data,"firefox")=={"value":None,"refs":[]}
    data[3]=("","Windows 10","macOS 14")
    data[9]=("F04","通过","通过")
    assert certificate(data,"firefox")=={"value":None,"refs":[]}


def test_wrong_source_row_is_not_a_deliverable_even_if_value_matches():
    truth={"edge":{"value":"通过","refs":["A7","H2","H3","H7"]}}
    out={"fields":{"edge":{"value":"通过","refs":["A7","H2","H3","H4"]}}}
    assert score(out,truth)["edge"]=={"value":True,"strict":False,"false_value_when_missing":False}
