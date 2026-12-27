"""Synthetic palettes for Measure Names in shape charts."""
import base64
import json
import pytest
from lxml import etree
from cwtwb import TWBEditor

def demo():
    ed = TWBEditor("")
    ed.add_calculated_field("Example A", "1.0")
    ed.add_calculated_field("Example B", "2.0")
    ed.add_calculated_field("Category", "'a'", "string", "dimension")
    return ed

def test_measure_shape_palette(tmp_path, monkeypatch):
    from cwtwb.mcp import tools_workbook as tools
    ed = demo()
    monkeypatch.setattr(tools, "get_editor", lambda: ed)
    f = tmp_path/"mark.png"
    f.write_bytes(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="))
    shapes = {"MIN(Example A)":":filled/circle","MAX(Example B)":str(f)}
    for _ in range(2):
        tools.set_shape_palette("Measure Names", shapes, "Data marks")
    out = tmp_path/"sample.twb"
    ed.add_worksheet("Plot")
    ed.configure_layered_chart("Plot", columns=["Multiple Values"], rows=["Category"],
        axis_shelf="cols", panes=[dict(axis="Multiple Values",mark_type="Shape",
            shape="Measure Names",measure_values=list(shapes))])
    ed.save(str(out))
    root = etree.parse(str(out))
    group, = root.findall(".//datasource/style/style-rule/encoding[@attr='shape']")
    assert group.get("field") == "[:Measure Names]"
    items = group.findall("map")
    assert [e.get("to") for e in items] == [":filled/circle","Data marks/mark.png"]
    assert len(root.findall(".//external/shapes/shape")) == 1
    for (expr, entry) in zip(shapes, items):
        ci = ed.field_registry.parse_expression(expr)
        assert json.loads(entry.findtext("bucket")) == ed.field_registry.resolve_full_reference(ci.instance_name)
        assert root.find(f".//datasource/column-instance[@name='{ci.instance_name}']") is not None

@pytest.mark.parametrize("bad", ["Category", "Missing", ""])
def test_measure_shape_validation(bad):
    ed = demo()
    before = etree.tostring(ed.root)
    with pytest.raises(ValueError):
        ed.set_shape_palette("Measure Names", {bad:":filled/circle"})
    assert etree.tostring(ed.root)==before
