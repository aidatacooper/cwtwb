"""Two synthetic PNG icons exercise native shape palette and asset contracts."""

import base64
import struct
import zlib

import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.shape_assets import set_shape_palette


def icon(path, red):
    def chunk(kind, data):
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    data = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes([0, red, 0, 0, 255])))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(data)
    return str(path)


def test_embeds_category_icons_and_replaces_palette_idempotently(tmp_path):
    e = TWBEditor("")
    csv = tmp_path / "data.csv"
    csv.write_text("Category,Value\nA,1\nB,2\n", encoding="utf-8")
    e.set_csv_connection(str(csv))
    images = {"A": icon(tmp_path / "a.png", 100), "B": icon(tmp_path / "b.png", 200)}
    set_shape_palette(e, "Category", images)
    set_shape_palette(e, "Category", images)
    shapes = e.root.findall("external/shapes/shape")
    assert len(shapes) == 2
    assert {n.get("name") for n in shapes} == {"Custom/a.png", "Custom/b.png"}
    for n in shapes:
        assert (
            base64.b64decode(n.text)
            == (tmp_path / n.get("name").split("/")[-1]).read_bytes()
        )
    encoding = e._datasource.xpath("style/style-rule/encoding[@attr='shape']")
    assert len(encoding) == 1 and encoding[0].get("field") == "[none:Category:nk]"
    assert encoding[0].xpath("map/bucket/text()") == ['"A"', '"B"']
    e.add_worksheet("Icons")
    e.configure_layered_chart(
        "Icons", rows=["Category"], panes=[{"mark_type": "Shape", "shape": "Category"}]
    )
    assert e.root.xpath("//worksheet[@name='Icons']/table/panes/pane/encodings/shape")


@pytest.mark.parametrize("palette_first", [True, False])
def test_shape_palette_targets_the_same_instance_in_datasource_and_view(tmp_path, palette_first):
    from cwtwb.validator import load_workbook_root

    editor = TWBEditor("")
    editor.add_calculated_field("Status", '"sample"', "string", "dimension", "nominal")
    asset = icon(tmp_path / "sample.png", 100)

    def configure_palette():
        editor.set_shape_palette("Status", {"sample": asset}, "Symbols", null_shape=asset)

    if palette_first:
        configure_palette()
    for title in ("First", "Second"):
        editor.add_worksheet(title)
        editor.configure_layered_chart(title, panes=[{"mark_type": "Shape", "shape": "Status"}])
        if title == "First" and not palette_first:
            configure_palette()
    output = tmp_path / "shapes.twb"
    editor.save(output, validate=False)

    root = load_workbook_root(output)
    source, = root.xpath("./datasources/datasource[style/style-rule/encoding[@attr='shape']]")
    encoding, = source.xpath("./style/style-rule/encoding[@attr='shape']")
    instance, = source.xpath("./column-instance[@name=$name]", name=encoding.get("field"))
    assert encoding.attrib == {"attr": "shape", "field": instance.get("name"), "type": "shape"}
    assert encoding.xpath("./map/@to") == ["Symbols/sample.png", "Symbols/sample.png"]
    assert encoding.xpath("./map/bucket/text()") == ['"sample"', "%null%"]
    shapes = root.xpath("./worksheets/worksheet/table/panes/pane/encodings/shape")
    assert len(shapes) == 2
    for shape in shapes:
        assert shape.get("column") == f"[{source.get('name')}].{instance.get('name')}"
        worksheet, = shape.xpath("ancestor::worksheet")
        dependency, = worksheet.xpath("./table/view/datasource-dependencies/column-instance[@name=$name]", name=instance.get("name"))
        assert dependency.attrib == instance.attrib


def test_rejects_bad_assets_palette_and_measures_without_mutation(tmp_path):
    e = TWBEditor("")
    e.add_calculated_field(
        "Category", "'A'", datatype="string", role="dimension", field_type="nominal"
    )
    good = icon(tmp_path / "good.png", 100)
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"not a PNG")
    before = etree.tostring(e.root)
    for field, paths, palette in [
        ("Category", {}, "Custom"),
        ("Category", {"A": str(bad)}, "Custom"),
        ("Category", {"A": good}, "../escape"),
        ("Sales", {"A": good}, "Custom"),
    ]:
        with pytest.raises(ValueError):
            set_shape_palette(e, field, paths, palette)
        assert etree.tostring(e.root) == before


def test_rejects_same_name_different_images(tmp_path):
    e = TWBEditor("")
    e.add_calculated_field(
        "Category", "'A'", datatype="string", role="dimension", field_type="nominal"
    )
    first = icon(tmp_path / "icon.png", 100)
    other = tmp_path / "other"
    other.mkdir()
    second = icon(other / "icon.png", 200)
    set_shape_palette(e, "Category", {"A": first})
    before = etree.tostring(e.root)
    with pytest.raises(ValueError, match="already uses"):
        set_shape_palette(e, "Category", {"A": second})
    assert etree.tostring(e.root) == before


def test_dimension_palette_mixes_native_symbols_and_png(tmp_path):
    editor = TWBEditor("")
    icons = {
        "A": ":filled/asterisk",
        "B": ":filled/times",
        "C": icon(tmp_path / "c.png", 100),
    }
    set_shape_palette(editor, "Category", icons)
    mapping = editor._datasource.xpath("style/style-rule/encoding[@attr='shape']/map")
    assert [m.findtext("bucket") for m in mapping] == ['"A"', '"B"', '"C"']
    assert [m.get("to") for m in mapping] == [
        ":filled/asterisk", ":filled/times", "Custom/c.png"
    ]
    assert editor.root.xpath("external/shapes/shape/@name") == ["Custom/c.png"]


def test_literal_and_native_null_shapes_round_trip_separately(tmp_path):
    from cwtwb.validator import load_workbook_root

    editor = TWBEditor("")
    editor.add_calculated_field("Status", 'IF 1 = 2 THEN "sample" END', "string", "dimension", "nominal")
    members = {
        "": icon(tmp_path / "bar.png", 60),
        "%null%": icon(tmp_path / "triangle.png", 120),
        "sample": icon(tmp_path / "diamond.png", 180),
    }
    missing = icon(tmp_path / "disk.png", 240)
    output = tmp_path / "marks.twb"
    for _ in range(2):
        editor.set_shape_palette("Status", members, "Icons", null_shape=missing)
    editor.save(output, validate=False)
    root = load_workbook_root(output)
    encoding, = root.xpath("./datasources/datasource/style/style-rule/encoding[@attr='shape']")
    assert [(m.findtext("bucket"), m.get("to")) for m in encoding.findall("map")] == [
        ('""', "Icons/bar.png"),
        ('"%null%"', "Icons/triangle.png"),
        ('"sample"', "Icons/diamond.png"),
        ("%null%", "Icons/disk.png"),
    ]
    assets = root.xpath("./external/shapes/shape")
    assert sorted(asset.get("name") for asset in assets) == [
        "Icons/bar.png", "Icons/diamond.png", "Icons/disk.png", "Icons/triangle.png"
    ]
    for asset in assets:
        filename = asset.get("name").removeprefix("Icons/")
        assert base64.b64decode(asset.text) == (tmp_path / filename).read_bytes()
    reopened = TWBEditor(output, clear_existing_content=False)
    reopened.set_shape_palette("Status", members, "Icons")
    assert reopened.root.xpath("//encoding[@attr='shape']/map/bucket/text()") == ['""', '"%null%"', '"sample"']


def test_null_only_palette_via_cli_and_mcp(tmp_path, monkeypatch):
    import json
    from cwtwb.cli import main
    from cwtwb.mcp import tools_workbook

    missing = icon(tmp_path / "no-value.png", 0)
    output = tmp_path / "null-only.twb"
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({
        "calculated_fields": [{"name": "Present", "formula": "IF 1 = 2 THEN TRUE END",
                               "role": "dimension", "datatype": "boolean", "field_type": "nominal"}],
        "shape_palettes": [{"field": "Present", "shapes": {}, "null_shape": missing}]
    }), encoding="utf-8")
    assert main(["run", str(spec), "--out", str(output), "--no-save-validation"]) == 0
    editor = TWBEditor(output, clear_existing_content=False)
    assert editor.root.xpath("//encoding[@attr='shape']/map/bucket/text()") == ["%null%"]
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: editor)
    tools_workbook.set_shape_palette("Present", {"true": missing}, null_shape=missing)
    assert editor.root.xpath("//encoding[@attr='shape']/map/bucket/text()") == ["true", "%null%"]
    assert editor.root.xpath("./external/shapes/shape/@name") == ["Custom/no-value.png"]


def test_invalid_null_shape_preserves_existing_mapping(tmp_path):
    editor = TWBEditor("")
    editor.add_calculated_field("Status", "'sample'", "string", "dimension", "nominal")
    member = icon(tmp_path / "member.png", 100)
    editor.set_shape_palette("Status", {"ok": member})
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"invalid PNG")
    before = etree.tostring(editor.root)
    with pytest.raises(ValueError, match="PNG"):
        editor.set_shape_palette("Status", {"new": member}, null_shape=str(broken))
    assert etree.tostring(editor.root) == before
