"""Native single-selection filter and action-scope forwarding, synthetic data only."""
import pytest
from lxml import etree
from cwtwb import TWBEditor

def fixture():
    e = TWBEditor("")
    for name in ["Points", "Card"]:
        e.add_worksheet(name)
        e.configure_chart(name, "Circle", detail="Region", columns=["SUM(Sales)"])
    e.add_dashboard("Board", layout={"type":"container","direction":"vertical","children":[
        {"type":"worksheet","name":name} for name in ["Points","Card"]]})
    return e

def test_self_drill_scope():
    e = fixture()
    e.add_dashboard_action("Board", "filter", "Points","Points", fields=["Region"],
        action_scope="datasource", single_select=True)
    a = e.root.find("actions/action")
    assert a.find("source").attrib == {"type":"datasource", "datasource":e._datasource.get("name")}
    assert a.find("link").get("expression").startswith("tsl:Points?")
    assert a.find("command/param[@name='single-select']").get("value") == ""
    assert a.find("command/param[@name='target']").get("value") == "Points"
    assert a.find("command/param[@name='exclude']") is None
    e.add_dashboard_action("Board", "highlight", "Points","Points", fields=["Region"], action_scope="worksheet")
    b = e.root.findall("actions/action")[1]
    assert b.find("source").attrib == {"type":"sheet","worksheet":"Points"}
    assert b.find("command/param[@name='target']").get("value") == "Points"

def test_default_filter():
    e = fixture()
    e.add_dashboard_action("Board", "filter", "Points", "Card", fields=["Region"])
    a = e.root.find("actions/action")
    assert a.find("command/param[@name='single-select']") is None
    assert a.find("source").get("dashboard") == "Board"
    assert a.find("command/param[@name='target']").get("value") == "Board"

@pytest.mark.parametrize("action,kw",[
    ("filter",{"single_select":1}),("filter",{"action_scope":"unknown"}),
    ("highlight",{"single_select":True}),("url",{"action_scope":"worksheet"}),
    ("filter",{"action_scope":"datasource","event_type":"on-menu","single_select":True})
])
def test_invalid_before_mutation(action,kw):
    e = fixture()
    old = etree.tostring(e.root)
    with pytest.raises(ValueError):
        e.add_dashboard_action("Board", action, "Points", "Card", fields=["Region"], **kw)
    assert old == etree.tostring(e.root)

def test_mcp_forwarding(monkeypatch):
    from cwtwb.mcp import tools_workbook
    e = fixture()
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: e)
    tools_workbook.add_dashboard_action("Board", "filter", "Points", "Card",
        fields=["Region"],single_select=True,action_scope="worksheet")
    assert e.root.find("actions/action/command/param[@name='single-select']") is not None
