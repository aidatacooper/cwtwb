import pytest
from lxml import etree
from cwtwb import TWBEditor
from cwtwb.validator import load_workbook_root, validate_against_schema


def sheet():
    e = TWBEditor("")
    e.add_worksheet("Plot")
    e.configure_chart("Plot", "Circle", columns=["SUM(Sales)"], rows=["SUM(Profit)"], detail="Region")
    return e


def test_native_annotations_and_shared_exclusions(tmp_path):
    e = sheet()
    e.add_shared_filter("Region", values=['North', 'South'], exclude=True)
    e.configure_worksheet_style("Plot", disable_tooltip=True)
    for left in [0, 120]:
        e.add_area_annotation("Plot", "SUM(Sales)", "SUM(Profit)", [left, 150, left + 80, -5],
                              [dict(text="Review "),dict(text="Sales",bold=True,fontcolor="#335577")],
                              background_color="#fffefdbc")
    view = e.root.find('shared-views/shared-view')
    excluded = view.find('filter/groupfilter')
    assert excluded.get('function')=='except'
    assert [c.get('member') for c in excluded.findall("groupfilter/groupfilter")] == ['"North"','"South"']
    assert excluded.find('groupfilter').get('function') == 'level-members'
    table = e.root.find('worksheets/worksheet/table')
    area = table.findall('annotations/annotation')
    assert len(area)==2
    assert [c.get("id") for c in area]==['0','1']
    assert area[1].find("top-left/visual-coordinate/x-coord").get('axis-value')=='120'
    assert area[0].find("formatted-text/run[@bold='true']").text=="Sales"
    path=tmp_path/'plot.twb'
    e.save(str(path))
    report=validate_against_schema(load_workbook_root(path))
    assert not report.errors,report.errors


@pytest.mark.parametrize('wrong', [
    dict(bounds=[5,1,3,0]),dict(bounds=[4,1,7,float("nan")]),
    dict(bounds=[4,1,7]),dict(bounds=[4,1,7,3]),dict(x_axis="Region"),
    dict(y_axis="SUM(Discount)"),dict(runs=[]),dict(runs=[dict(text="z",bad=True)]),
    dict(background_color='none')])
def test_invalid_annotation_is_atomic(wrong):
    e=sheet();snapshot=etree.tostring(e.root)
    spec=dict(x_axis='SUM(Sales)',y_axis='SUM(Profit)',bounds=[1,2,4,1],runs=[dict(text='ok')])
    with pytest.raises(ValueError):
        e.add_area_annotation("Plot",**dict(spec,**wrong))
    assert etree.tostring(e.root)==snapshot


@pytest.mark.parametrize('wrong',[{},dict(values=[]),dict(values=[1]),dict(values=['North'],all_members=True)])
def test_exclusion_needs_explicit_members(wrong):
    e=sheet()
    with pytest.raises(ValueError):
        e.add_shared_filter("Region", exclude=True, **wrong)
    assert e.root.find("shared-views") is None
