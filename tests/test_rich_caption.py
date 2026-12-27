"""Workbook captions and dashboard caption visibility for an isolated model."""
import pytest
from cwtwb import TWBEditor
from cwtwb.validator import validate_against_schema,load_workbook_root

def make():
    e=TWBEditor("")
    e.add_worksheet("Sales")
    e.configure_chart("Sales","Bar",rows=["Region"],columns=["SUM(Sales)"])
    return e

def test_rich_caption(tmp_path):
    e=make()
    e.set_worksheet_rich_title("Sales",[{"text":"View","fontname":"Tableau Medium","fontalignment":0}])
    e.set_worksheet_caption("Sales",runs=[{"text":"Note: ","fontsize":12,"fontalignment":1},{"text":"Details","bold":True,"fontname":"Tableau Book"}])
    layout=e.root.find("worksheets/worksheet/layout-options")
    assert layout.find("title/formatted-text/run").get("fontname")=="Tableau Medium"
    assert layout.find("title/formatted-text/run").get("fontalignment")=="0"
    a,b=layout.findall("caption/formatted-text/run")
    assert (a.text,b.text)==("Note: ","Details")
    assert a.get("fontsize")=="12" and b.get("bold")=="true"
    out=tmp_path/"view.twb"
    e.save(out)
    assert not validate_against_schema(load_workbook_root(out)).errors
    with pytest.raises(ValueError): e.set_worksheet_caption("Sales","Competing",runs=[{"text":"Conflict"}])
    with pytest.raises(ValueError): e.set_worksheet_caption("Sales",runs=[{"text":"Broken","fontsize":"huge"}])
    assert layout.find("caption/formatted-text/run").text=="Note: "
    e.set_worksheet_caption("Sales","OK")
    assert len(layout.findall("caption/formatted-text/run"))==1
    e.set_worksheet_caption("Sales","")
    assert layout.find("caption") is None and layout.find("title") is not None

@pytest.mark.parametrize("flag",[True,False,None])
def test_caption_visibility(flag,tmp_path):
    e=make()
    e.set_worksheet_caption("Sales","Monthly totals")
    node={"type":"worksheet","name":"Sales","show_title":False}
    if flag is not None: node["show_caption"]=flag
    e.add_dashboard("View",layout={"type":"container","direction":"vertical","children":[node]})
    zone=e.root.find("dashboards/dashboard//zone[@name='Sales']")
    assert zone.get("show-caption")==("true" if flag else None)
    assert zone.get("show-title")=="false"
    out=tmp_path/"view.twb"
    e.save(out)
    assert not validate_against_schema(load_workbook_root(out)).errors
