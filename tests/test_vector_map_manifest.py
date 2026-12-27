"""Map styles from the facade must work for custom spatial layers as well."""
from cwtwb import TWBEditor
import pytest

@pytest.mark.parametrize("style", [{"map_style":"dark"}, {"layers":{"tab_base":False}}])
def test_vector_map_style_declares_feature_once(style):
    e = TWBEditor("")
    e.add_worksheet("Synthetic")
    for _ in range(2):
        e.configure_worksheet_style("Synthetic", map_style=style)
    assert len(e.root.findall("document-format-change-manifest/MapboxVectorStylesAndLayers")) == 1

def test_unrelated_worksheet_does_not_add_map_feature():
    e = TWBEditor("")
    e.add_worksheet("Ordinary")
    e.configure_worksheet_style("Ordinary", hide_gridlines=True)
    assert e.root.find("document-format-change-manifest/MapboxVectorStylesAndLayers") is None


def test_compatibility_style_preserves_layer_formats(monkeypatch):
    from cwtwb.mcp import tools_workbook
    ed = TWBEditor("")
    ed.add_worksheet("Sites")
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: ed)
    settings = {"map_style": "light", "layers": {"water": False},
                "washout": 0.5, "declare_vector_style": False}
    tools_workbook.configure_worksheet_style("Sites", map_style=settings)
    assert settings["declare_vector_style"] is False
    assert ed.root.find("document-format-change-manifest/MapboxVectorStylesAndLayers") is None
    style = ed.root.find(".//worksheet[@name='Sites']/table/style")
    map_rule = style.find("style-rule[@element='map']")
    assert map_rule.find("format[@attr='map-style']").get("value") == "light"
    assert map_rule.find("format[@attr='washout']").get("value") == "0.5"
    assert map_rule.find("format[@attr='declare-vector-style']") is None
    layer = style.find("style-rule[@element='map-layer']/format[@id='water']")
    assert layer.get("value") == "false"


def test_style_opt_out_does_not_clear_existing_workbook_feature():
    ed = TWBEditor("")
    for sheet, flag in (("Main", True), ("Inset", False)):
        ed.add_worksheet(sheet)
        ed.configure_worksheet_style(sheet, map_style={"map_style": "light",
                                                       "declare_vector_style": flag})
    assert len(ed.root.findall("document-format-change-manifest/MapboxVectorStylesAndLayers")) == 1


@pytest.mark.parametrize("flag", [None, 0, 1, "false", []])
def test_declare_vector_style_rejects_non_boolean_values(flag):
    ed = TWBEditor("")
    ed.add_worksheet("Map")
    with pytest.raises(ValueError, match="declare_vector_style must be a boolean"):
        ed.configure_worksheet_style("Map", map_style={"map_style":"light", "declare_vector_style":flag})
    assert ed.root.find("document-format-change-manifest/MapboxVectorStylesAndLayers") is None
