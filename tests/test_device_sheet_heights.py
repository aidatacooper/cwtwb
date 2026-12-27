"""Device layouts must preserve desktop objects and shared worksheet IDs."""

from unittest.mock import Mock

import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.mcp import tools_workbook
from cwtwb.validator import validate_against_schema


def _editor():
    editor = TWBEditor("")
    children = [dict(type="text", text="Overview", fixed_size=48)]
    for name in ("Gutter", "A", "B", "C"):
        editor.add_worksheet(name)
        editor.configure_chart(name, mark_type="Text", label="SUM(Sales)")
        children.append(dict(type="worksheet", name=name))
    editor.add_dashboard(
        "Overview", 1120, 840, layout=dict(
            type="container", direction="vertical", children=children,
        )
    )
    return editor


def test_phone_sizes_omit_gutter_and_keep_ids(tmp_path):
    editor = _editor()
    dash = editor.root.find("dashboards/dashboard")
    initial = etree.tostring(dash.find("zones"))
    options = dict(worksheet_height=310, worksheet_heights={"A": 360, "C": 230, "Gutter": None})
    for _ in range(2):
        editor.enable_automatic_phone_layout("Overview", **options)
    (phone,) = dash.findall("devicelayouts/devicelayout")
    leaves = phone.findall("zones/zone/zone/zone")
    assert [x.get("name") for x in leaves] == [None, "A", "B", "C"]
    assert [int(x.get("fixed-size")) for x in leaves] == [48, 360, 310, 230]
    assert set(x.get("id") for x in leaves) < set(x.get("id") for x in dash.findall("zones//zone"))
    assert int(phone.find("size").get("minheight")) == 48 + 360 + 310 + 230 + 16
    assert etree.tostring(dash.find("zones")) == initial
    output = tmp_path / "phone.twb"
    editor.save(output)
    result = validate_against_schema(etree.parse(str(output)).getroot())
    assert result.schema_available and not result.errors, result.errors


@pytest.mark.parametrize("overrides", [
    ["A"], {"X": 200}, {"A": -1}, {"B": False}, {"A": 0}, {"B": 10.5}, {"C": "40"}, {7: 55},
])
def test_invalid_phone_overrides_are_atomic(overrides):
    editor = _editor()
    editor.enable_automatic_phone_layout("Overview")
    original = etree.tostring(editor.root)
    with pytest.raises(ValueError):
        editor.enable_automatic_phone_layout("Overview", worksheet_heights=overrides)
    assert etree.tostring(editor.root) == original


def test_explicitly_empty_device_fails_before_mutation():
    editor = TWBEditor("")
    editor.add_worksheet("Only")
    editor.configure_chart("Only", mark_type="Text", label="SUM(Sales)")
    editor.add_dashboard("Dash", 900, 500, layout=dict(
        type="container", direction="vertical",
        children=[dict(type="worksheet", name="Only")],
    ))
    initial = etree.tostring(editor.root)
    with pytest.raises(ValueError):
        editor.enable_automatic_phone_layout("Dash", worksheet_heights={"Only": None})
    assert etree.tostring(editor.root) == initial


def test_mcp_forwards_per_sheet_height_map(monkeypatch):
    editor = Mock()
    editor.enable_automatic_phone_layout.return_value = "done"
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: editor)
    overrides = {"Chart": 180, "Empty": None}
    assert tools_workbook.enable_automatic_phone_layout("Dash", 320, overrides) == "done"
    editor.enable_automatic_phone_layout.assert_called_once_with(
        "Dash", 320, worksheet_heights=overrides
    )
