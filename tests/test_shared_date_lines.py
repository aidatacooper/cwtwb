"""Synthetic checks for constant reference lines shared across chart layers."""
import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.mcp import tools_workbook
from cwtwb.validator import load_workbook_root, validate_against_schema


MONTH = "MONTHTRUNC(Order Date)"


def layered():
    e = TWBEditor("")
    e.add_worksheet("Trend")
    e.configure_layered_chart(
        "Trend", columns=[MONTH], rows=["SUM(Sales)", "SUM(Profit)"],
        panes=[{"axis": "SUM(Sales)", "mark_type": "Area"},
               {"axis": "SUM(Profit)", "mark_type": "Line"}], fold_axes=False,
    )
    return e


def test_shared_lines_preserve_mark_grain_and_style(tmp_path):
    e = layered()
    for i, day in enumerate(["2024-02-29", "2025-01-01"]):
        e.add_reference_line("Trend", axis_field=MONTH, value_field=MONTH,
                             date_constant=day, shared=True, label_type="custom", label=day)
        e.configure_reference_line_style("Trend", f"refline{i}", {"line-pattern-only": "dashed"})
    path = tmp_path / "shared.twb"
    e.save(path)
    root = load_workbook_root(path)
    validation = validate_against_schema(root)
    assert validation.schema_available and not validation.errors
    table = root.find("worksheets/worksheet[@name='Trend']/table")
    common, first, second = table.findall("panes/pane")
    assert common.get("id") is None and common.get("y-axis-name") is None
    assert [p.find("mark").get("class") for p in [first, second]] == ["Area", "Line"]
    assert not table.findall("panes/pane/encodings/lod")
    lines = common.findall("reference-line")
    assert [r.get("value") for r in lines] == ["#2024-02-29 00:00:00#", "#2025-01-01 00:00:00#"]
    for i, line in enumerate(lines):
        assert line.get("id") == f"refline{i}"
        assert line.get("z-order") == str(i+1)
        assert line.get("axis-column") == line.get("value-column") == table.findtext("cols")
        assert line.get("formula") == "constant" and line.get("probability") is None


def test_mcp_shared_number_and_layer_specific_date(monkeypatch):
    e = layered()
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: e)
    tools_workbook.add_reference_line("Trend", MONTH, MONTH, date_constant="2025-04-01", pane_index=1)
    tools_workbook.add_reference_line("Trend", "SUM(Sales)", "SUM(Sales)", constant=0, shared=True)
    panes = e.root.findall(".//panes/pane")
    assert panes[0].find("reference-line").get("value") in ("0", "0.0")
    assert panes[-1].find("reference-line").get("value") == "#2025-04-01 00:00:00#"
    assert len({n.get("id") for n in e.root.findall(".//reference-line")}) == 2
    e.add_reference_line("Trend", axis_field=MONTH, value_field=MONTH,
                         date_constant="2025-07-01", pane_index=0)
    assert panes[1].find("reference-line").get("value") == "#2025-07-01 00:00:00#"


@pytest.mark.parametrize("field, opts", [
    (MONTH, {"date_constant": "2025-02-29"}),
    (MONTH, {"date_constant": "20250101"}),
    (MONTH, {"date_constant": "2025-01-01", "shared": "false"}),
    (MONTH, {"date_constant": "2025-01-01", "shared": True, "pane_index": 1}),
    (MONTH, {"date_constant": "2025-01-01", "constant": 3}),
    (MONTH, {"date_constant": "2025-01-01", "boxplot": True}),
    (MONTH, {"shared": True}),
    ("SUM(Sales)", {"date_constant": "2025-01-01"}),
    ("MONTHTRUNC(Ship Date)", {"date_constant": "2025-01-01"}),
])
def test_invalid_options_do_not_change_view(field, opts):
    e = layered()
    before = etree.tostring(e.root)
    with pytest.raises((ValueError, TypeError)):
        e.add_reference_line("Trend", axis_field=field, value_field=field, **opts)
    assert etree.tostring(e.root) == before
