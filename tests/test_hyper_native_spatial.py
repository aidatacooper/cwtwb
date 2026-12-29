from zipfile import ZipFile

import pytest
from lxml import etree

from cwtwb.mcp import tools_workbook
from cwtwb.validator import validate_against_schema


@pytest.mark.parametrize("via_mcp", [False, True], ids=["python", "mcp"])
def test_hyper_geography_remains_native_in_both_sources(editor, tmp_path, monkeypatch, via_mcp):
    hyper = pytest.importorskip("tableauhyperapi")
    inputs = {"Pins": ("Pin Geometry", "POINT (10 40)"),
              "Areas": ("Boundary Geometry", "POLYGON ((9 39, 11 39, 11 41, 9 41, 9 39))")}
    table = hyper.TableName("Extract", "Extract")
    with hyper.HyperProcess(hyper.Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as process:
        for name, (geometry, wkt) in inputs.items():
            column = hyper.TableDefinition.Column
            definition = hyper.TableDefinition(table, [
                column("Place Key", hyper.SqlType.text()), column(geometry, hyper.SqlType.tabgeography()),
                column("Latitude", hyper.SqlType.double()), column("Longitude", hyper.SqlType.double()),
            ])
            with hyper.Connection(process.endpoint, str(tmp_path / f"{name}.hyper"), hyper.CreateMode.CREATE) as connection:
                connection.catalog.create_schema("Extract")
                connection.catalog.create_table(definition)
                connection.execute_command(f"INSERT INTO {table} VALUES ('K-01', CAST('{wkt}' AS TABLEAU.TABGEOGRAPHY), 40, 10)")

    if via_mcp:
        monkeypatch.setattr(tools_workbook, "get_editor", lambda: editor)
    api = tools_workbook if via_mcp else editor
    api.set_hyper_connection(str(tmp_path / "Pins.hyper"))
    primary = editor.field_registry.datasource_name
    api.add_hyper_datasource("Areas", str(tmp_path / "Areas.hyper"))
    areas_ds = editor.field_registry.datasource_name
    assert areas_ds != primary

    editor.add_worksheet("Overlay")
    api.select_datasource(primary)
    api.configure_chart("Overlay", mark_type="Map", map_layer_mode="native", map_layers=[
        {"datasource": areas_ds, "mark_type": "Multipolygon", "geometry": "Boundary Geometry", "detail": "Place Key"},
        {"datasource": primary, "mark_type": "Circle", "geometry": "Pin Geometry", "detail": "Place Key"},
    ])
    output = tmp_path / "native.twbx"
    editor.save(output)
    with ZipFile(output) as archive:
        extracts = [member for member in archive.namelist() if member.endswith(".hyper")]
        assert sorted(extracts) == ["Areas.hyper", "Pins.hyper"]
        assert all(archive.read(name) == (tmp_path / name).read_bytes() for name in extracts)
        member, = [name for name in archive.namelist() if name.endswith(".twb")]
        root = etree.fromstring(archive.read(member))
    assert not validate_against_schema(root).errors
    view, = root.xpath('worksheets/worksheet[@name="Overlay"]/table')
    assert view.find("panes").get("customization-axis") == "layer"
    for datasource, geometry, mark in ((primary, "Pin Geometry", "Circle"), (areas_ds, "Boundary Geometry", "Multipolygon")):
        source, = root.xpath('datasources/datasource[@name=$source]', source=datasource)
        record, = source.xpath('connection/metadata-records/metadata-record[remote-name=$geometry]', geometry=geometry)
        assert [record.findtext(tag) for tag in ("remote-type", "local-type", "aggregation")] == ["128", "spatial", "Collect"]
        assert record.find("collation") is None and record.find("attributes") is None
        assert source.xpath('.//relation/columns/column[@name=$geometry]/@datatype', geometry=geometry) == ["spatial", "spatial"]
        for coord in ("Latitude", "Longitude"):
            assert source.xpath('column[@name=$coord]/@semantic-role', coord=f"[{coord}]") == [f"[Geographical].[{coord}]"]
        dependency, = view.xpath('view/datasource-dependencies[@datasource=$source]', source=datasource)
        physical, = dependency.xpath('column[@name=$name]', name=f"[{geometry}]")
        assert (physical.get("datatype"), physical.get("role"), physical.get("type")) == ("spatial", "measure", "nominal")
        assert physical.find("calculation") is None
        instance, = dependency.xpath('column-instance[@column=$name]', name=f"[{geometry}]")
        assert instance.get("derivation") == "Collect"
        pane, = view.xpath('panes/pane[mark/@class=$mark and encodings/geometry]', mark=mark)
        assert pane.find("encodings/geometry").get("column") == f"[{datasource}].[clct:{geometry}:nk]"
        assert pane.find("encodings/lod").get("column") == f"[{datasource}].[none:Place Key:nk]"
