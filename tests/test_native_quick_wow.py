"""Two quick calculations on one shelf, a raw aggregate, and constants."""
import pytest
from cwtwb import TWBEditor
from cwtwb.validator import validate_against_schema,load_workbook_root

X='RUNNINGPERCENT(COUNTD(Region), Region)'
Y='RUNNINGPERCENT(SUM(Sales), Region)'

def create():
    e=TWBEditor('')
    e.add_worksheet('Cumulative')
    e.configure_layered_chart('Cumulative',columns=[X],rows=[Y],panes=[
        dict(axis=Y,mark_type='Line',detail='Region',tooltip=['SUM(Sales)'])])
    return e

def test_native_cumulative_percent(tmp_path):
    e=create()
    e.configure_custom_tooltip('Cumulative',[dict(field=X),dict(field=Y),dict(field='SUM(Sales)')])
    out=tmp_path/'quick.twb'
    e.save(out)
    root=load_workbook_root(out)
    assert not validate_against_schema(root).errors
    sheet=root.find("worksheets/worksheet[@name='Cumulative']")
    rapid=[col for col in sheet.findall(".//column-instance") if len(col.findall('table-calc'))==2]
    assert sorted(c.get('derivation') for c in rapid)==['CountD','Sum']
    for col in rapid:
        first,second=col.findall('table-calc')
        assert first.get('type')=='CumTotal' and first.get('aggregation')=='Sum'
        assert second.get('type')=='PctTotal' and second.get('ordering-field')==first.get('ordering-field')
        assert first.get('ordering-field').endswith('.'+e.field_registry.parse_expression('Region').instance_name)
    assert any(t.get('derivation')=='Sum' and not t.findall('table-calc') for t in sheet.findall('.//column-instance'))

def test_native_numeric_constant(tmp_path):
    e=TWBEditor('')
    e.add_worksheet('View')
    e.configure_chart('View','Line',columns=['Region'],rows=['SUM(Sales)'])
    e.add_reference_line('View',axis_field='SUM(Sales)',value_field='SUM(Sales)',constant=0,scope='per-table')
    e.add_reference_line('View',axis_field='SUM(Sales)',value_field='SUM(Sales)',constant=.8)
    p=tmp_path/'constants.twb';e.save(p)
    root=load_workbook_root(p)
    assert not validate_against_schema(root).errors
    a,b=root.findall(".//worksheet[@name='View']//reference-line")
    assert all(n.get("formula")=='constant' and n.get('axis-column')==n.get('value-column') for n in (a,b))
    assert [float(i.get("value")) for i in (a,b)]==[0,.8]
    assert not root.findall(".//worksheet[@name='View']//lod")

@pytest.mark.parametrize("v",[True,float('nan'),float('inf'),'a'])
def test_constant_rejects_bad_values(v):
    e=TWBEditor('')
    with pytest.raises(ValueError,match="constant"):
        e.add_reference_line('Missing',axis_field='SUM(Sales)',value_field='SUM(Sales)',constant=v)

def test_quick_requires_bound_dimension():
    e=TWBEditor('')
    e.add_worksheet('Main')
    with pytest.raises(ValueError,match='RUNNINGPERCENT'):
        e.configure_layered_chart('Main',columns=[X],rows=[Y],panes=[dict(axis=Y,mark_type='Line',detail='Category')])

def test_quick_requires_aggregate():
    with pytest.raises(ValueError,match='RUNNINGPERCENT'):
        TWBEditor('').field_registry.parse_expression("RUNNINGPERCENT(Region, Category)")
