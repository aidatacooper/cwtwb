"""Guard worksheet and dashboard bindings before replacing existing objects."""
from lxml import etree
import pytest

from cwtwb import TWBEditor
from cwtwb.mcp import tools_workbook
from cwtwb.validator import validate_against_schema


def build():
    editor = TWBEditor("")
    editor.add_parameter("Period", "string", "A", domain_type="list", allowed_values=["A", "B"])
    editor.add_worksheet("Sales")
    editor.configure_chart("Sales", mark_type="Text", rows=["Category"], label="SUM(Sales)")
    editor.add_dashboard("Board", worksheet_names=["Sales"])
    return editor


@pytest.mark.parametrize("bad", [
    {"type": "paramctrl", "parameter": "Perido"},
    {"type": "paramctrl", "parameter": "Period", "mode": "nonsense"},
    {"type": "text", "runs": [{"field": "SUM(Sales)"}]},
    {"type": "text", "runs": [{"parameter": "missing"}]},
    {"type": "text", "runs": [{"parameter": "Period", "text": "ambiguous"}]},
])
def test_dashboard_invalid_control_preserves_existing_dashboard(bad):
    editor = build()
    before = etree.tostring(editor.root)
    with pytest.raises(ValueError):
        editor.add_dashboard("Board", layout={"type": "container", "children": [
            {"type": "worksheet", "name": "Sales"}, bad,
        ]})
    assert etree.tostring(editor.root) == before


def test_title_field_mcp_round_trip_and_rejected_update(monkeypatch, tmp_path):
    editor = build()
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: editor)
    tools_workbook.set_worksheet_rich_title("Sales", [
        {"text": "Sales "}, {"field": "SUM(Sales)", "bold": True},
    ])
    before = etree.tostring(editor.root)
    with pytest.raises(ValueError, match="already be present"):
        editor.set_worksheet_rich_title("Sales", [{"field": "SUM(Profit)"}])
    assert etree.tostring(editor.root) == before
    path = tmp_path / "title.twb"
    editor.save(path, validate=False)
    root = TWBEditor(path, clear_existing_content=False).root
    assert not validate_against_schema(root).errors
    measure = root.find(".//worksheet/table/panes/pane/encodings/text").get("column")
    run = root.find(".//worksheet/layout-options/title/formatted-text/run[@bold='true']")
    assert run.text == f"<{measure}>"


def test_phone_omissions_and_replacements_compose():
    editor = build()
    editor.add_dashboard("Board", layout={"type": "container", "children": [
        {"type": "text", "text": "Wide heading"},
        {"type": "worksheet", "name": "Sales", "show_title": False},
        {"type": "paramctrl", "parameter": "Period", "mode": "compact"},
    ]})
    options = dict(worksheet_heights={"Sales": 315}, text_replacements={"Wide heading": "Short"},
                   titled_worksheets=["Sales"])
    tools = editor.enable_automatic_phone_layout
    tools("Board", **options)
    dashboard = editor.root.find("dashboards/dashboard[@name='Board']")
    assert dashboard.findtext("zones//zone[@type-v2='text']/formatted-text/run") == "Wide heading"
    assert dashboard.findtext("devicelayouts//zone[@type-v2='text']/formatted-text/run") == "Short"
    sheet = dashboard.find("devicelayouts//zone[@name='Sales']")
    assert sheet.get("fixed-size") == "315" and sheet.get("show-title") != "false"
    before = etree.tostring(editor.root)
    with pytest.raises(ValueError, match="match no default"):
        tools("Board", worksheet_heights={"Sales": None}, titled_worksheets=["Sales"])
    assert etree.tostring(editor.root) == before
