"""Native box plots and tooltip transactions on the synthetic default source."""

import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.mcp import tools_workbook as tools
from cwtwb.validator import load_workbook_root, validate_against_schema


def table():
    editor = TWBEditor("")
    editor.add_worksheet("Source")
    editor.configure_chart(
        "Source", "Text", rows=["Category", "Sub-Category"],
        label="SUM(Profit)", tooltip=["SUM(Sales)"],
    )
    return editor


@pytest.mark.parametrize("before", [False, True])
@pytest.mark.parametrize("expression", ["Sales", "SUM(Sales)"])
@pytest.mark.parametrize("total", ["Sum", "Average", "Minimum"])
def test_tooltip_keeps_shelf_total_in_both_orders(before, expression, total):
    editor = table()

    def subtotals():
        editor.configure_subtotals(
            "Source", measure_fields=["Sales"], aggregation=total, subtotal_fields=["Category"]
        )

    if before:
        subtotals()
    editor.configure_custom_tooltip("Source", [{"field": expression}])
    if not before:
        subtotals()
    pane = editor.root.find(".//worksheet/table/panes/pane")
    shelf = pane.find("encodings/tooltip").get("column")
    marker = {"Average": "avg", "Minimum": "min", "Sum": "sum"}[total]
    assert f":vt{marker}:" in shelf
    assert pane.findtext("customized-tooltip/formatted-text/run") == f"<{shelf}>"
    assert len(editor.root.xpath("//worksheet//column-instance[contains(@name, 'sum:Sales')]")) == 1


def test_subtotal_does_not_rebind_an_explicit_other_aggregation():
    editor = table()
    editor.configure_subtotals("Source", measure_fields=["Sales"], aggregation="Sum")
    editor.configure_custom_tooltip("Source", [{"field": "AVG(Sales)"}])
    token = editor.root.findtext(".//customized-tooltip/formatted-text/run")
    assert "avg:Sales" in token and "vtsum" not in token


@pytest.mark.parametrize("invalid,exception", [
    ({"field": "Missing field"}, KeyError),
    ({"text": "both", "field": "Sales"}, ValueError),
    ({"sheet": {"name": "Detail", "maxwidth": -1}}, ValueError),
])
def test_tooltip_failure_is_atomic_across_sheet_links(invalid, exception):
    editor = table()
    editor.add_worksheet("Detail")
    editor.configure_chart("Detail", "Text", label="SUM(Sales)")
    editor.configure_custom_tooltip("Source", [{"text": "Keep this"}])
    initial = etree.tostring(editor.root)
    spec = {"name": "Detail", "filter_fields": ["Region", "Category"], "filter_context": True}
    with pytest.raises(exception):
        editor.configure_custom_tooltip(
            "Source", [{"field": "AVG(Profit)"}, {"sheet": spec}, invalid]
        )
    assert etree.tostring(editor.root) == initial
    editor.configure_custom_tooltip("Source", [{"sheet": spec}])
    current = etree.tostring(editor.root)
    with pytest.raises(exception):
        editor.configure_custom_tooltip(
            "Source", [{"sheet": {**spec, "filter_context": False}}, invalid]
        )
    assert etree.tostring(editor.root) == current


@pytest.mark.parametrize("shelf", ["rows", "columns"])
@pytest.mark.parametrize("options,expected", [
    ({"boxplot": True}, "standard"),
    ({"boxplot_whiskers": "standard"}, "standard"),
    ({"boxplot_whiskers": "minmax", "boxplot": True}, "minmax"),
])
def test_boxplot_preserves_grain_and_pane_order(tmp_path, shelf, options, expected):
    editor = TWBEditor("")
    editor.add_worksheet("Ages")
    editor.configure_chart("Ages", "Circle", detail="Category", **{shelf: ["SUM(Sales)"]})
    editor.configure_custom_label("Ages", [{"field": "Category"}])
    editor.configure_custom_tooltip("Ages", [{"field": "SUM(Sales)"}])
    editor.add_reference_line("Ages", axis_field="SUM(Sales)", value_field="SUM(Sales)", **options)
    pane = editor.root.find(".//worksheet/table/panes/pane")
    assert len(pane.findall("encodings/lod")) == 1
    assert "Category" in pane.find("encodings/lod").get("column")
    assert pane.find("reference-line").get("boxplot-whisker-type") == expected
    result = tmp_path / "ages.twb"
    editor.save(str(result))
    assert not validate_against_schema(load_workbook_root(result)).errors


def test_mcp_boxplot_and_regular_reference_lines(monkeypatch):
    editor = TWBEditor("")
    editor.add_worksheet("Distribution")
    editor.configure_chart("Distribution", "Circle", columns=["SUM(Sales)"], detail="Category")
    monkeypatch.setattr(tools, "get_editor", lambda: editor)
    tools.add_reference_line("Distribution", "SUM(Sales)", "SUM(Sales)", boxplot_whiskers="minmax")
    pane = editor.root.find(".//worksheet/table/panes/pane")
    assert pane.find("reference-line").get("boxplot-whisker-type") == "minmax"
    assert len(pane.findall("encodings/lod")) == 1
    editor.add_reference_line("Distribution", axis_field="SUM(Sales)", value_field="SUM(Sales)")
    assert len(pane.findall("encodings/lod")) == 2
    assert "sum:Sales" in pane.findall("encodings/lod")[1].get("column")


@pytest.mark.parametrize("options", [
    {"boxplot_whiskers": "median"},
    {"boxplot_whiskers": True},
    {"boxplot_whiskers": "standard", "constant": 1.25},
])
def test_invalid_boxplot_options_leave_editor_unchanged(options):
    editor = table()
    before = etree.tostring(editor.root)
    with pytest.raises(ValueError):
        editor.add_reference_line("Source", axis_field="Sales", value_field="Sales", **options)
    assert etree.tostring(editor.root) == before
