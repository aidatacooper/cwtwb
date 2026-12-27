from lxml import etree
import pytest
from cwtwb import TWBEditor
from cwtwb.validator import validate_against_schema, load_workbook_root


def chart():
    e = TWBEditor("")
    e.add_worksheet("Orders")
    e.configure_chart("Orders", "Bar", columns=["SUM(Sales)"], rows=["Category"])
    return e


def test_field_label_styles(tmp_path):
    e = chart()
    e.set_field_label_style("Orders", font_family="Tableau Book", font_size=10)
    e.set_field_label_style("Orders", font_family="Tableau Bold", font_size=12,
                         color="#effffe", alignment="left")
    style = e.root.find("worksheets/worksheet[@name='Orders']/table/style")
    labels = style.findall("style-rule[@element='field-labels']/format")
    assert [(n.get("attr"), n.get("value")) for n in labels if n.get("attr") == "font-size"] == [("font-size", "12")]
    assert style.find("style-rule[@element='field-labels-decoration']/format[@attr='text-align']").get("value") == "left"
    e.set_field_label_style("Orders", color="#224488")
    assert len(style.findall("style-rule[@element='field-labels']/format[@attr='color']")) == 1
    path = tmp_path / "new.twb"
    e.save(str(path))
    assert not validate_against_schema(load_workbook_root(path)).errors


@pytest.mark.parametrize("opts", [{"font_size":649}, {"color":"white"},
    {"alignment":"bottom"}, {"font_family":"  "}, {"font_size":True}, {"font_size":-2}, {"font_size":8.1}, {}])
def test_label_style_no_mutation(opts):
    e = chart()
    before = etree.tostring(e.root)
    with pytest.raises(ValueError):
        e.set_field_label_style("Orders", **opts)
    assert before == etree.tostring(e.root)
