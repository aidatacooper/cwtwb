"""Native spatial parameter actions use Tableau's feature-gated collect type."""
import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.mcp import tools_workbook
from cwtwb.validator import validate_against_schema


@pytest.fixture
def spatial_editor():
    editor = TWBEditor("")
    editor.add_parameter("Selection", datatype="spatial", domain_type="any", default_value="POINT EMPTY")
    editor.add_parameter("Number", datatype="real", default_value="0")
    editor.add_calculated_field("Location", "MAKEPOINT(45, 12)", datatype="spatial")
    editor.add_calculated_field("Elsewhere", "MAKEPOINT(18, 36)", datatype="spatial")
    editor.add_worksheet("Locations")
    editor.configure_chart("Locations", "Map", geographic_field="COLLECT(Location)",
                           map_layer_mode="native", map_layers=[
                               {"name": "Map", "mark_type": "Circle", "geometry": "COLLECT(Location)"}
                           ])
    editor.add_worksheet("Totals")
    editor.configure_chart("Totals", "Text", label="SUM(Sales)")
    editor.add_dashboard("Dashboard", worksheet_names=["Locations", "Totals"])
    return editor


def test_spatial_collect_mcp_roundtrip(spatial_editor, tmp_path, monkeypatch):
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: spatial_editor)
    tools_workbook.add_dashboard_action(
        "Dashboard", "parameter", source_sheet="Locations",
        source_field="COLLECT([Location])", target_parameter="Selection",
        aggregation="collect", event_type="on-select", clear_behavior="set-value",
        clear_value="g:GEOGRAPHY()",
    )
    target = tmp_path / "collected.twb"
    spatial_editor.save(target, validate=False)
    root = TWBEditor.open_existing(target).root
    result = validate_against_schema(root)
    assert result.schema_available and not result.errors
    view = root.find("./worksheets/worksheet[@name='Locations']/table/view")
    group, = view.xpath('./datasource-dependencies[@datasource="Parameters"]')
    spatial, = group.xpath('./*[@datatype="spatial"]')
    assert spatial.get("name") == "[Parameter 1]" and spatial.get("value") is None
    assert len(view.xpath('./datasources/datasource[@name="Parameters"]')) == 1
    action, = root.xpath("./actions/edit-parameter-action")
    assert action.find("agg-type").attrib == {
        "_.fcp.SpatialParameters.false...type": "sum",
        "_.fcp.SpatialParameters.true...type": "collect",
    }
    assert action.find("clear-option").attrib == {
        "type": "assign-fixed-value", "value": "g:GEOGRAPHY()",
    }
    source, = root.xpath('./worksheets/worksheet[@name="Locations"]//encodings/geometry/@column')
    params = {n.get("name"): n.get("value") for n in action.findall("params/param")}
    assert params["source-field"] == source
    assert params["target-parameter"] == "[Parameters].[Parameter 1]"


@pytest.mark.parametrize("changes", [
    {"target_parameter": "Number"},
    {"source_sheet": "Totals"},
    {"source_field": "Location"},
    {"source_field": "COLLECT(Elsewhere)"},
    {"source_field": "COLLECT(Unknown)"},
    {"source_field": "COLLECT(Sales)"},
    {"clear_behavior": "set-value", "clear_value": "i:1"},
])
def test_bad_collect_is_atomic(spatial_editor, changes):
    before = etree.tostring(spatial_editor.root)
    args = dict(source_sheet="Locations", source_field="COLLECT(Location)",
                target_parameter="Selection", aggregation="collect")
    args.update(changes)
    with pytest.raises(ValueError, match="collect"):
        spatial_editor.add_dashboard_action("Dashboard", "parameter", **args)
    assert etree.tostring(spatial_editor.root) == before


def test_numeric_parameter_action_unchanged(spatial_editor):
    spatial_editor.add_dashboard_action(
        "Dashboard", "parameter", source_sheet="Totals",
        source_field="SUM(Sales)", target_parameter="Number", aggregation="sum",
    )
    assert spatial_editor.root.find("actions/edit-parameter-action/agg-type").attrib == {"type": "sum"}


def test_collect_adds_missing_dependency_once(tmp_path):
    editor = TWBEditor("")
    editor.add_parameter("Bounds", datatype="spatial", domain_type="any", default_value="POINT EMPTY")
    editor.add_parameter("Unused", datatype="spatial", domain_type="any", default_value="POINT EMPTY")
    editor.add_calculated_field("Geometry", "MAKEPOINT(12, 34)", datatype="spatial")
    editor.add_worksheet("Map")
    editor.configure_chart("Map", "Map", geographic_field="COLLECT(Geometry)",
                           map_layer_mode="native", map_layers=[
                               {"name": "Map", "mark_type": "Circle", "geometry": "COLLECT(Geometry)"}
                           ])
    editor.add_dashboard("Dashboard", worksheet_names=["Map"])
    view = editor._find_worksheet("Map").find("table/view")
    assert not view.xpath('./datasource-dependencies[@datasource="Parameters"]')
    for _ in range(2):
        editor.add_dashboard_action("Dashboard", "parameter", source_sheet="Map",
                                    source_field="COLLECT(Geometry)", target_parameter="Bounds",
                                    aggregation="collect")
    dep, = view.xpath('./datasource-dependencies[@datasource="Parameters"]')
    assert len(dep) == 1 and dep[0].get("name") == "[Parameter 1]" and dep[0].get("value") is None
    assert len(view.xpath('./datasources/datasource[@name="Parameters"]')) == 1
    path = tmp_path / "spatial-only.twb"
    editor.save(path, validate=False)
    result = validate_against_schema(TWBEditor.open_existing(path).root)
    assert result.schema_available and not result.errors
