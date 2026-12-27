"""Field-aligned images and independent native density layers, using generic coordinates."""
from cwtwb import TWBEditor
from cwtwb.validator import validate_against_schema, load_workbook_root
from cwtwb.mcp import tools_workbook
import pytest
import base64
import zipfile

PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
def fixture():
    e = TWBEditor("")
    e.add_worksheet("View")
    e.configure_layered_chart("View", columns=["Sales"], rows=["Profit", "Discount"],
                              panes=[dict(axis=k, mark_type="Heatmap") for k in ("Profit", "Discount")])
    return e

def test_field_aligned_image_and_archive(tmp_path):
    e = fixture()
    for name in ("Profit", "Profit", "Discount"):
        e.add_background_image("Sales", name, PNG, left=-4, right=9, bottom=-3, top=8)
    e.add_calculated_field("Delta", "[Sales]-[Profit]")
    book = tmp_path/"coordinates.twbx"
    e.save(book)
    root = load_workbook_root(book)
    result = validate_against_schema(root)
    assert result.schema_available and not result.errors, result.errors
    imgs = root.findall("./datasources/datasource/mapped-images/mapped-image")
    assert len(imgs) == 2 and imgs[0].get("name") != imgs[1].get("name")
    assert imgs[0].find("mapping").attrib == dict(x=e.field_registry.parse_expression("Sales").column_local_name, y=e.field_registry.parse_expression("Profit").column_local_name, left="-4.0", right="9.0", bottom="-3.0", top="8.0")
    assert imgs[0].find("image-options").attrib == {"show-entire-image":"true"}
    with zipfile.ZipFile(book) as z:
        image, = [n for n in z.namelist() if n.endswith(".png")]
        assert z.read(image) == base64.b64decode(PNG)
        assert all(x.get("expression") == "file:"+image for x in imgs)
    with pytest.raises(ValueError):
        e.save(tmp_path/"plain.twb")

def test_density_panes_are_independent():
    e = fixture()
    for ix,col in [(0,"blue_10_0"),(1,"red_gold_10_0"),(0,"gray_10_0")]:
        e.configure_density_palette("View",col,pane_index=ix)
    sh = e.root.find(".//worksheet[@name='View']")
    panes = sh.findall("table/panes/pane")
    assert [d.find("mark").get("class") for d in panes] == ["Heatmap","Heatmap"]
    found = sh.findall("table/panes/pane/style/style-rule[@element='mark']/encoding[@attr='density-color']")
    assert [d.get('palette') for d in found] == ["gray_10_0","red_gold_10_0"]
    assert all(d.get("type")=="interpolated" for d in found)
    with pytest.raises(ValueError):
        e.configure_density_palette("View","gray_10_0",pane_index=-1)
    with pytest.raises(ValueError):
        e.configure_density_palette("View","bad/name")
    e.add_worksheet("Plain")
    e.configure_chart("Plain", "Circle",columns=["SUM(Sales)"])
    with pytest.raises(ValueError):
        e.configure_density_palette("Plain","gray_10_0")

@pytest.mark.parametrize("payload", [dict(x_field="Region"),dict(x_field="Profit"),dict(data_base64="file:example"),dict(left=2,right=2),dict(top=-5),dict(right=float("inf")),dict(show_entire_image=1)])
def test_invalid_mapping_has_no_side_effects(payload):
    e=fixture()
    kwargs=dict(x_field="Sales", y_field="Profit", data_base64=PNG, left=-1, right=1, bottom=-1, top=3)
    with pytest.raises(ValueError):
        e.add_background_image(**{**kwargs,**payload})
    assert e.root.find(".//mapped-images") is None

def test_api_delegation(monkeypatch):
    e=fixture()
    monkeypatch.setattr(tools_workbook, "get_editor", lambda:e)
    assert tools_workbook.add_background_image("Sales","Profit",PNG,-1,1,-1,1)
    assert tools_workbook.configure_density_palette("View","gray_10_0",1)
