from lxml import etree
import pytest
from cwtwb import TWBEditor
from cwtwb.validator import validate_against_schema, load_workbook_root


def board():
    e = TWBEditor("")
    for n in ("Products","Guide"):
        e.add_worksheet(n)
        e.configure_chart(n,"Text",rows=["Category"],label="SUM(Sales)")
    e.add_dashboard("Help",500,400,layout=dict(type="container",direction="floating",children=[
        dict(type="worksheet",name="Products",absolute=dict(x=0,y=0,w=100000,h=100000)),
        dict(type="container",direction="vertical",absolute=dict(x=50000,y=2000,w=45000,h=30000),
             children=[dict(type="worksheet",name="Guide")])]))
    return e


@pytest.mark.parametrize("hidden", [True,False])
def test_use_native_icons(tmp_path,hidden):
    e = board()
    e.add_dashboard_toggle_button("Help",["Guide"],initially_hidden=hidden,use_default_icons=True,
                                  position=dict(x=456,y=2,w=42,h=42))
    b=e.root.find("dashboards/dashboard/zones/zone/button")
    assert b.get("button-type") is None and b.get("active-visual-state-index")==str(int(hidden))
    states=b.findall("button-visual-state")
    assert len(states)==2 and not any(len(s) for s in states)
    assert "toggle-button-click-action" in b.findtext("toggle-action")
    path=tmp_path/"guide.twb"
    e.save(str(path))
    root = load_workbook_root(path)
    manifest = root.find("document-format-change-manifest")
    assert manifest.find("BasicButtonObject") is not None
    assert manifest.find("CollapsiblePane") is not None
    assert not validate_against_schema(root).errors


def test_reject_invalid_icon_option():
    e = board()
    before=etree.tostring(e.root)
    with pytest.raises(ValueError):
        e.add_dashboard_toggle_button("Help",["Guide"],use_default_icons="true")
    assert before==etree.tostring(e.root)
