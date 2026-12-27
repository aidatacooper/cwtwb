import pytest
from lxml import etree
from cwtwb import TWBEditor
from cwtwb.validator import validate_against_schema, load_workbook_root


def sheet():
    e = TWBEditor("")
    e.add_worksheet("Inventory")
    e.configure_chart("Inventory", "Circle", rows=["Category","Sub-Category"],
                      columns=["SUM(Sales)"], color="Region")
    return e


def test_hierarchy_sorts_and_named_palette(tmp_path):
    e = sheet()
    for field in ("Category","Sub-Category"):
        e.set_computed_sort("Inventory", field, "SUM(Sales)")
    e.set_computed_sort("Inventory", "Category", "SUM(Sales)", direction="ASC")
    tags = e.root.findall(".//worksheet/table/view/computed-sort")
    assert len(tags) == 2
    assert all("sum:sales" in t.get("using").lower() for t in tags)
    assert [t.get("direction") for t in tags if "sub-category" in t.get("column").lower()] == ["DESC"]
    e.set_datasource_color_palette("Region", {"South":"#101010"})
    e.set_named_color_palette("Region", "cyclic_10_0")
    color = [tag for tag in e._datasource.findall("./style/style-rule/encoding") if "region" in tag.get("field","").lower()]
    assert len(color) == 1 and color[0].get("palette") == "cyclic_10_0"
    assert not color[0].findall("map")
    path = tmp_path / "inventory.twb"
    e.save(str(path))
    assert not validate_against_schema(load_workbook_root(path)).errors


@pytest.mark.parametrize("args", [
    ("Category","SUM(Sales)","bad"), ("SUM(Sales)","SUM(Sales)","DESC"),
    ("Category","Region","DESC"), ("Category","AVG(Sales)","DESC"),
    ("Segment","SUM(Sales)","ASC")
])
def test_reject_bad_sorts_without_mutation(args):
    e = sheet()
    before = etree.tostring(e.root)
    with pytest.raises(ValueError):
        e.set_computed_sort("Inventory",*args)
    assert etree.tostring(e.root) == before


@pytest.mark.parametrize("name", ["", 42, "  "])
def test_palette_must_be_named(name):
    e = sheet()
    with pytest.raises(ValueError):
        e.set_named_color_palette("Region", name)


def test_date_slider_preserves_anchor_day():
    e = TWBEditor("")
    e.add_parameter("Month end",datatype="date",min_value="#2024-01-31#",max_value="#2024-04-30#",
                    default_value="#2024-03-31#",period_type="month")
    assert [tag.get("value") for tag in e.root.findall("datasources/datasource[@name='Parameters']/column/members/member")] == [
        "#2024-01-31#", "#2024-02-29#", "#2024-03-31#", "#2024-04-30#"]


def test_invalid_default_and_unsafe_expansion():
    e = TWBEditor("")
    for time, period in [("#2024-04-30 00:00:00#", "second"), ("#2024-01-01 08:00:00#", "month")]:
        with pytest.raises(ValueError):
            e.add_parameter("Time", datatype="datetime",min_value="#2024-01-01 00:00:00#",
                            max_value="#2024-04-30 00:00:00#",default_value=time,period_type=period)
    assert e.root.find("datasources/datasource[@name='Parameters']") is None


def test_italic_runs():
    e=TWBEditor("")
    e.add_dashboard("Summary",layout=dict(type="container",direction="vertical",
                    children=[dict(type="text",runs=[dict(text="Total",italic=True)])]))
    assert e.root.find(".//dashboard//formatted-text/run").get("italic") == "true"
