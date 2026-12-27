from cwtwb import TWBEditor
from cwtwb.validator import validate_against_schema, load_workbook_root
import pytest


def unbound():
    return TWBEditor("")


def bounds(**kwargs):
    return dict(type="container", direction="vertical", children=[dict(type="text", text="Monthly")], **kwargs)


def test_size_range_and_monthly_slider(tmp_path):
    e = unbound()
    e.add_parameter("Day", datatype="date", min_value="#2020-01-01#",
                    max_value="#2020-12-01#", default_value="#2020-02-01#",
                    granularity="1", period_type="month")
    e.add_dashboard("Range", 710, 840, bounds(sizing_mode="range", min_width=600, min_height=700))
    values = e.root.findall("./datasources/datasource[@name='Parameters']/column/members/member")
    assert [v.get("value") for v in values] == [f"#2020-{m:02d}-01#" for m in range(1,13)]
    size = e.root.find("./dashboards/dashboard/size")
    assert dict(size.attrib) == {"minwidth":"600", "maxwidth":"710", "minheight":"700",
                                 "maxheight":"840", "sizing-mode":"range"}
    target=tmp_path/'range.twb'
    e.save(str(target))
    report = validate_against_schema(load_workbook_root(target))
    assert not report.errors, report.errors


@pytest.mark.parametrize("changes", [
    {"min_width": True}, {"min_width": 701}, {"min_height": 0},
    {"min_height": "1"}, {"min_width": 1.4}, {"min_height": 901},
])
def test_size_rejects_invalid_bounds_without_replacing(changes):
    e=unbound()
    e.add_dashboard("Summary",700,900,bounds())
    options=dict(min_width=200, min_height=300, sizing_mode="range")
    options.update(changes)
    with pytest.raises(ValueError, match="range"):
        e.add_dashboard("Summary",700,900,bounds(**options))
    assert e.root.find("./dashboards/dashboard/size").get("sizing-mode")=="fixed"


@pytest.mark.parametrize("kw", [
    dict(datatype="date",period_type="no"),
    dict(datatype="date",period_type="month",domain_type="list"),
    dict(datatype="integer",period_type="month"),
    dict(datatype="date",period_type="month",granularity="0"),
])
def test_temporal_granularity_requires_a_date_range(kw):
    e=unbound()
    with pytest.raises(ValueError,match="period_type"):
        e.add_parameter("P", **kw)
    assert e.root.find("./datasources/datasource[@name='Parameters']/column") is None
