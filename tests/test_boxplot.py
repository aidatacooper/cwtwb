"""Native box-and-whisker reference analytics on synthetic data."""
from cwtwb import TWBEditor
from cwtwb.validator import load_workbook_root, validate_against_schema
import pytest

def demo():
    e=TWBEditor("")
    e.add_worksheet("Distribution")
    e.configure_chart("Distribution","Circle",columns=["SUM(Sales)"],rows=["Region"],detail="Category")
    return e

def test_native_box(tmp_path):
    e=demo()
    e.add_reference_line("Distribution",axis_field="SUM(Sales)",value_field="SUM(Sales)",scope="per-cell",boxplot=True)
    e.configure_reference_line_style("Distribution","refline0",{"palette":"bp_gray30","whisker-end":"small"})
    e.add_reference_line("Distribution",axis_field="SUM(Sales)",value_field="SUM(Sales)")
    e.configure_reference_line_style("Distribution","refline1",{"stroke-color":"#808080"})
    fn=tmp_path/"boxes.twb"
    e.save(fn)
    root=load_workbook_root(fn)
    a,b=root.findall(".//reference-line")
    assert a.get("boxplot-whisker-type")=="standard"
    assert a.get("boxplot-mark-exclusion")=="false"
    assert a.get("scope")=="per-cell"
    assert b.get("boxplot-whisker-type") is None
    assert root.find(".//style-rule[@element='refboxplot']/format[@id='refline0']") is not None
    assert root.find(".//style-rule[@element='refline']/format[@id='refline1']") is not None
    assert not validate_against_schema(root).errors

def test_reject_ambiguous_box():
    e=demo()
    with pytest.raises(ValueError):
        e.add_reference_line("Distribution",axis_field="SUM(Sales)",value_field="SUM(Sales)",boxplot="False")
    assert not e.root.findall(".//reference-line")
