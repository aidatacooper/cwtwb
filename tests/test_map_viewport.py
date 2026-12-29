import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.capability_registry import get_capability
from cwtwb.mcp import tools_workbook
from cwtwb.validator import validate_against_schema


SPATIAL = "_.fcp.SpatialParameters.true..."
VIEWPORT = "_.fcp.DynamicViewportParameter.true..."


@pytest.fixture
def viewport_editor(editor, tmp_path):
    source = tmp_path / "synthetic.csv"
    source.write_text("State,Value\nCalifornia,1\nWashington,2\n", encoding="utf-8")
    editor.set_csv_connection(str(source))
    editor.add_parameter("Bounds", datatype="spatial", domain_type="any", default_value="POINT EMPTY")
    editor.add_parameter("Numeric")
    for name in ("Source", "Other", "Outside"):
        editor.add_worksheet(name)
        editor.configure_chart(name, "Map", geographic_field="State")
    editor.add_worksheet("Text")
    editor.configure_chart("Text", "Text", label="SUM(Value)")
    editor.add_dashboard("Maps", worksheet_names=["Source", "Other", "Text"])
    return editor


def test_map_viewport_mcp_round_trip_and_replacement(viewport_editor, tmp_path, monkeypatch):
    editor = viewport_editor
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: editor)
    assert get_capability("feature", "map-viewport-parameter").canonical == "bind_map_viewport_parameter"
    tools_workbook.bind_map_viewport_parameter("Maps", "Source", "Bounds")
    output = tmp_path / "viewport.twbx"
    editor.save(output)
    saved = TWBEditor.open_existing(output)
    assert saved._parameters["Bounds"]["internal_name"] == "[Parameter 1]"
    assert saved._parameters["Numeric"]["internal_name"] == "[Parameter 2]"
    assert "already bound" in saved.bind_map_viewport_parameter("Maps", "Source", "Bounds")
    assert not validate_against_schema(saved.root).errors
    graph = saved.root.find("datagraph/graph")
    viewport = graph.find("nodes/" + VIEWPORT + "map-viewport-node")
    sink = graph.find("nodes/" + VIEWPORT + "parameter-sink-node")
    assert viewport.get("sheet-identifier") == saved._find_worksheet("Source").find("simple-id").get("uuid")
    assert graph.find("edges/edge").attrib == {"from": viewport.get("viewport-output-guid"), "to": sink.get("input-guid")}
    parameter = saved.root.find("datasources/datasource[@name='Parameters']/" + SPATIAL + "column")
    assert parameter.get("value") == "POINT EMPTY"
    assert parameter.get("type") == "nominal" and parameter.find("calculation").attrib == {"class": "tableau"}
    assert not saved.root.findall("actions/edit-parameter-action")

    saved.add_dashboard("Maps", worksheet_names=["Source", "Other"])
    assert not list(graph.find("nodes")) and not list(graph.find("edges"))
    assert not list(graph.find("node-execution-subgraphs"))
    saved.bind_map_viewport_parameter("Maps", "Other", "Bounds")
    saved.clear_worksheets()
    assert not list(graph.find("nodes")) and not list(graph.find("edges"))


@pytest.mark.parametrize(("dashboard", "sheet", "parameter", "message"), [
    ("Missing", "Source", "Bounds", "existing dashboard"),
    ("Maps", "Outside", "Bounds", "on the dashboard"),
    ("Maps", "Text", "Bounds", "configured source map"),
    ("Maps", "Source", "Numeric", "existing spatial parameter"),
    ("Maps", "Source", "Missing", "existing spatial parameter"),
])
def test_map_viewport_rejects_invalid_requests(viewport_editor, dashboard, sheet, parameter, message):
    before = etree.tostring(viewport_editor.root)
    with pytest.raises(ValueError, match=message):
        viewport_editor.bind_map_viewport_parameter(dashboard, sheet, parameter)
    assert etree.tostring(viewport_editor.root) == before


def test_map_viewport_rejects_second_writer(viewport_editor):
    viewport_editor.bind_map_viewport_parameter("Maps", "Source", "Bounds")
    before = etree.tostring(viewport_editor.root)
    with pytest.raises(ValueError, match="already has a datagraph sink"):
        viewport_editor.bind_map_viewport_parameter("Maps", "Other", "Bounds")
    assert etree.tostring(viewport_editor.root) == before


@pytest.mark.parametrize(("domain", "value"), [("range", "POINT EMPTY"), ("any", "0")])
def test_spatial_parameter_rejects_invalid_domain_or_default(editor, domain, value):
    before = etree.tostring(editor.root)
    with pytest.raises(ValueError):
        editor.add_parameter("Bounds", datatype="spatial", default_value=value, domain_type=domain)
    assert etree.tostring(editor.root) == before
