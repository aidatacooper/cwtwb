"""Synthetic map gestures and tooltip button contracts."""
import pytest
from lxml import etree
from cwtwb import TWBEditor

def make():
    ed = TWBEditor("")
    ed.add_calculated_field("Point", "MAKEPOINT(1, 2)", datatype="spatial")
    ed.add_worksheet("Map")
    ed.configure_chart("Map", "Map", geographic_field="Point")
    return ed

def test_selection_and_read_only_tips_before_after(tmp_path):
    ed = make()
    layout = dict(type="worksheet", name="Map", fit="entire")
    ed.add_dashboard("Before", layout=layout)
    ed.configure_map_selection("Map", tool="rectangle", lock_navigation=True)
    ed.add_dashboard("After", layout=layout)
    ed.configure_map_selection("Map", tool="rectangle", lock_navigation=True)
    ed.configure_custom_tooltip("Map", [dict(text="Details")], show_buttons=False)
    f = tmp_path/"map.twb"
    ed.save(str(f))
    tree = etree.parse(str(f))
    assert len(tree.findall(".//default-map-tool-selection[@tool='2']")) == 3
    assert len(tree.findall(".//map-navigation[@value='1']")) == 3
    assert len(tree.findall(".//geo-search-visibility[@value='1']")) == 3
    assert len(tree.findall(".//customized-tooltip[@show-buttons='false']")) == 1
    ed.configure_map_selection("Map", tool="drive_time", lock_navigation=False)
    assert len(ed.root.findall(".//map-navigation[@value='1']")) == 0
    ed.configure_custom_tooltip("Map", [dict(text="Update")], show_buttons=True)
    assert ed.root.find(".//customized-tooltip").get("show-buttons") == "true"
    ed.configure_custom_tooltip("Map", [dict(text="Original")])
    assert ed.root.find(".//customized-tooltip").get("show-buttons") is None

@pytest.mark.parametrize("arg", ["yes", 1, 0, []])
def test_booleans(arg):
    ed = make()
    before = etree.tostring(ed.root)
    with pytest.raises(ValueError):
        ed.configure_map_selection("Map", tool="rectangle", lock_navigation=arg)
    with pytest.raises(ValueError):
        ed.configure_custom_tooltip("Map", [dict(text="No")], show_buttons=arg)
    assert etree.tostring(ed.root) == before

def test_mcp_options(monkeypatch):
    from cwtwb.mcp import tools_workbook as tools
    ed = make()
    monkeypatch.setattr(tools, "get_editor", lambda: ed)
    tools.configure_map_selection("Map", tool="rectangle", lock_navigation=True)
    tools.configure_custom_tooltip("Map", [dict(text="Test")], show_buttons=False)
    assert ed.root.find(".//map-navigation").get("value") == "1"
    assert ed.root.find(".//customized-tooltip").get("show-buttons") == "false"
