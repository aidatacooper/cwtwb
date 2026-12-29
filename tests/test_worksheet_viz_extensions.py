from zipfile import ZipFile

import pytest
from lxml import etree

from cwtwb.validator import validate_against_schema


@pytest.fixture
def configured(editor, tmp_path):
    source = tmp_path / "synthetic.csv"
    source.write_text("Category,Sales,Quantity\nA,2,10\nB,4,28\n", encoding="utf-8")
    editor.set_csv_connection(str(source))
    editor.add_worksheet("Example")
    editor.configure_layered_chart(
        "Example", columns=["Measure Names"], rows=["Multiple Values"],
        panes=[{"axis": "Multiple Values", "mark_type": "Circle", "detail": "Category",
                "measure_values": ["SUM(Sales)", "SUM(Quantity)"]}],
    )
    return editor


@pytest.fixture
def extension_manifest():
    return {
        "id": "org.example.inert.gauge", "version": "1.0.0",
        "url": "https://example.invalid/inert", "name": "Inert fixture",
        "author": {"name": "Fixture", "email": "", "website": "https://example.invalid"},
        "disable_sorting_ui": True,
        "encodings": [
            {"id": "level", "display_name": "Level", "max_count": 1},
            {"id": "angle", "display_name": "Angle", "max_count": 1},
            {"id": "center", "display_name": "Center", "data_types": ["numeric"],
             "role_types": ["continuous-measure"], "max_count": 1},
        ],
    }


def _packaged_root(editor, tmp_path):
    path = tmp_path / "synthetic.twbx"
    editor.save(path)
    with ZipFile(path) as archive:
        workbook, = [member for member in archive.namelist() if member.endswith(".twb")]
        return etree.fromstring(archive.read(workbook))


def test_worksheet_extension_packs_custom_slots(configured, extension_manifest, tmp_path):
    configured.add_worksheet_extension("Example", extension_manifest, {
        "level": ["Measure Names"], "angle": ["Measure Values"], "center": ["SUM(Sales)"],
    }, {"inert": True})
    root = _packaged_root(configured, tmp_path)
    pane = root.find("worksheets/worksheet[@name='Example']/table/panes/pane")
    assert pane.find("mark").get("class") == "VizExtension"
    assert pane.find("add-in/type-settings/worksheet") is not None
    assert pane.find("add-in/instance-settings/setting").attrib == {"key": "inert", "value": "true"}
    custom = pane.findall("encodings/custom")
    assert [(item.get("custom-type-name"), item.get("column").split(".")[-1]) for item in custom] == [
        ("level", "[:Measure Names]"), ("angle", "[Multiple Values]"), ("center", "[sum:Sales:qk]"),
    ]
    flag = "_.fcp.VizExtensionsDupEncodingUUID.true..."
    assert len({item.attrib[flag + "encoding-id"] for item in custom}) == 3
    reference = root.find("referenced-extensions/referenced-extension")
    assert reference.find("manifest/worksheet-extension").get("id") == pane.find("add-in").get("add-in-id")
    assert reference.find("referenced-views/referenced-view").attrib == {"instances": "1", "viewId": "Example"}
    assert root.find("document-format-change-manifest/" + flag + "VizExtensionsDupEncodingUUID") is not None
    assert not validate_against_schema(root).errors


def test_worksheet_extension_identifies_ordered_native_detail_fields(configured, extension_manifest, tmp_path):
    configured.configure_layered_chart("Example", panes=[{
        "mark_type": "Circle", "detail": "Category", "detail_extra": ["DISCRETE(SUM(Quantity))"],
    }])
    configured.add_worksheet_extension("Example", extension_manifest, {})
    root = _packaged_root(configured, tmp_path)
    detail = root.findall("worksheets/worksheet/table/panes/pane/encodings/lod")
    assert [node.get("column").rsplit(".", 1)[-1] for node in detail] == [
        "[none:Category:nk]", "[sum:Quantity:ok]",
    ]
    attribute = "_.fcp.VizExtensionsDupEncodingUUID.true...encoding-id"
    assert len({node.attrib[attribute] for node in detail}) == 2
    assert not validate_against_schema(root).errors


@pytest.mark.parametrize("bindings", [{"unknown": ["SUM(Sales)"]}, {"center": ["Measure Names"]}, {"center": ["AVG(Sales)"]},
                                      {"center": ["SUM(Sales)", "SUM(Quantity)"]}])
def test_worksheet_extension_rejects_invalid_bindings_atomically(configured, extension_manifest, bindings):
    before = etree.tostring(configured.root)
    with pytest.raises(ValueError):
        configured.add_worksheet_extension("Example", extension_manifest, bindings)
    assert etree.tostring(configured.root) == before

def test_extension_slot_respects_declared_role(configured, extension_manifest):
    extension_manifest["encodings"][2]["role_types"] = ["discrete-measure"]
    with pytest.raises(ValueError, match="role_types"):
        configured.add_worksheet_extension("Example", extension_manifest, {"center": ["SUM(Sales)"]})
