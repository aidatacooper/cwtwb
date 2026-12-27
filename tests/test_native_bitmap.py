"""Local packaged image object. Synthetic 1x1 PNG only."""
import base64
import zipfile
import pytest
from cwtwb import TWBEditor
from cwtwb.validator import validate_against_schema,load_workbook_root
PNG="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
def project():
    e=TWBEditor("")
    e.add_worksheet("Sales")
    e.configure_chart("Sales","Bar",rows=["Region"],columns=["SUM(Sales)"])
    return e
def view(e,payload=PNG):
    node={"type":"bitmap","data_base64":payload}
    e.add_dashboard("Board",layout={"type":"container","direction":"vertical","children":[
        node,dict(node),{"type":"worksheet","name":"Sales"}]})

def test_native_bitmap(tmp_path):
    e=project()
    view(e)
    out=tmp_path/"view.twbx"
    e.save(out)
    xml=load_workbook_root(out)
    assert not validate_against_schema(xml).errors
    a,b=xml.findall("dashboards/dashboard//zone[@type-v2='bitmap']")
    assert a.get("param").startswith("Image/") and a.get("param")==b.get("param")
    assert a.get("is-scaled") in ("true","1")
    with zipfile.ZipFile(out) as z:
        assert z.read(a.get("param"))==base64.b64decode(PNG)
        assert z.namelist().count(a.get("param"))==1
    with pytest.raises(ValueError,match="twbx"):
        e.save(tmp_path/"view.twb")
    e.add_dashboard("Board",layout={"type":"container","children":[{"type":"worksheet","name":"Sales"}]})
    e.save(out)
    with zipfile.ZipFile(out) as z:
        assert not any(k.startswith("Image/") for k in z.namelist())

@pytest.mark.parametrize("data",["", "https://example.com", "YWJj", 123, None])
def test_reject_before_replacement(data):
    e=project()
    view(e)
    with pytest.raises(ValueError):
        view(e,data)
    assert len(e.root.findall("dashboards/dashboard//zone[@type-v2='bitmap']"))==2
