"""Round-trip Tableau's URL Image Role on physical and calculated strings."""

import json

import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.capability_registry import get_capability
from cwtwb.cli import main
from cwtwb.validator import load_workbook_root, validate_workbook_file


LINK = "Image Link"
ICON = "Icon"
FORMULA = 'IF [Kind] = "Country" THEN [Image Link] ELSE "https://images.example.invalid/grape.png" END'


def _make_hyper(path):
    hyper = pytest.importorskip("tableauhyperapi")
    table = hyper.TableDefinition(hyper.TableName("Extract", "Extract"), [
        hyper.TableDefinition.Column("Kind", hyper.SqlType.text()),
        hyper.TableDefinition.Column(LINK, hyper.SqlType.text()),
    ])
    with hyper.HyperProcess(hyper.Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as process:
        with hyper.Connection(process.endpoint, str(path), hyper.CreateMode.CREATE_AND_REPLACE) as connection:
            connection.catalog.create_schema("Extract")
            connection.catalog.create_table(table)
            with hyper.Inserter(connection, table) as inserter:
                inserter.add_rows([
                    ("Country", "https://images.example.invalid/country.png"),
                    ("Grape", "https://images.example.invalid/source-grape.png"),
                ])
                inserter.execute()


def _make_csv(path):
    path.write_text("Kind,Image Link,Score,City\nCountry,https://images.example.invalid/country.png,1,Paris\n", encoding="utf-8")
    return [
        {"name": "Kind", "datatype": "string"},
        {"name": LINK, "datatype": "string", "semantic_role": "[URL]"},
        {"name": "Score", "datatype": "integer"},
        {"name": "City", "datatype": "string", "semantic_role": "[City].[Name]"},
    ]


def _add_sheet(editor, name, field):
    editor.add_worksheet(name)
    editor.configure_chart(name, mark_type="Text", rows=[field], label="Kind")


def _assert_saved_workbook(path, caption, expected, sheet_names, *, calculated):
    validation = validate_workbook_file(path, require_schema=True)
    assert validation.schema_available and not validation.errors, validation.to_text()
    if not validation.valid:
        warning, = validation.compatibility_warnings
        assert "Element 'workbook': Missing child element(s)." in warning
        assert "( referenced-extensions, explain-data )" in warning
    root = load_workbook_root(path)
    source, = root.xpath("./datasources/datasource/column[@caption=$caption or @name=$name]",
                         caption=caption, name=f"[{caption}]")
    for sheet in sheet_names:
        view, = root.xpath("./worksheets/worksheet[@name=$sheet]/table", sheet=sheet)
        dependency, = view.xpath("./view/datasource-dependencies[@datasource=$ds]/column[@name=$name]",
                                 ds=source.getparent().get("name"), name=source.get("name"))
        assert f"[none:{source.get('name')[1:-1]}:nk]" in view.findtext("rows")
        for node in (source, dependency):
            assert (node.get("datatype"), node.get("role"), node.get("type")) == ("string", "dimension", "nominal")
            assert node.get("semantic-role") == expected
            assert node.xpath("./calculation/@formula") == ([FORMULA] if calculated else [])
    return root


@pytest.mark.parametrize("calculated", [False, True], ids=["physical-hyper", "calculated-string"])
def test_set_and_clear_image_role_after_reopening(tmp_path, calculated):
    editor = TWBEditor("")
    if calculated:
        csv_path = tmp_path / "sources.csv"
        editor.set_csv_connection(str(csv_path), fields=_make_csv(csv_path))
        editor.add_calculated_field(ICON, FORMULA, datatype="string", role="dimension", field_type="nominal")
        field = ICON
    else:
        hyper_path = tmp_path / "sources.hyper"
        _make_hyper(hyper_path)
        editor.set_hyper_connection(str(hyper_path), field_overrides={LINK: {"caption": "Renamed Link"}})
        field = "Renamed Link"

    _add_sheet(editor, "Existing", field)
    editor.set_field_image_role(field, "url")
    editor.set_field_image_role(field, "url")
    _add_sheet(editor, "After Set", field)
    output = tmp_path / "assigned.twb"
    editor.save(output, validate=False)
    root = _assert_saved_workbook(output, field, "[URL]", ("Existing", "After Set"), calculated=calculated)
    if calculated:
        assert root.xpath("./datasources/datasource/column[@name='[Image Link]']/@semantic-role") == ["[URL]"]
        assert root.xpath("./datasources/datasource/column[@name='[City]']/@semantic-role") == ["[City].[Name]"]

    reopened = TWBEditor(output, clear_existing_content=False)
    reopened.set_field_image_role(field if calculated else "[Image Link]", "")
    reopened.set_field_image_role(field, "")
    _add_sheet(reopened, "After Clear", field)
    cleared = tmp_path / "cleared.twb"
    reopened.save(cleared, validate=False)
    _assert_saved_workbook(cleared, field, None, ("Existing", "After Set", "After Clear"), calculated=calculated)


def test_sets_role_on_hyper_field_declared_only_in_metadata(tmp_path):
    hyper_path = tmp_path / "sources.hyper"
    _make_hyper(hyper_path)
    editor = TWBEditor("")
    editor.set_hyper_connection(str(hyper_path))
    column, = editor.root.xpath("./datasources/datasource/column[@name='[Image Link]']")
    column.getparent().remove(column)
    template = tmp_path / "metadata-only.twb"
    editor.save(template, validate=False)

    reopened = TWBEditor(template, clear_existing_content=False)
    _add_sheet(reopened, "Existing", LINK)
    reopened.set_field_image_role(LINK, "url")
    _add_sheet(reopened, "After Set", LINK)
    output = tmp_path / "assigned.twb"
    reopened.save(output, validate=False)
    _assert_saved_workbook(output, LINK, "[URL]", ("Existing", "After Set"), calculated=False)


def test_rejects_invalid_fields_roles_and_geographic_conflicts(tmp_path):
    csv_path = tmp_path / "sources.csv"
    editor = TWBEditor("")
    editor.set_csv_connection(str(csv_path), fields=_make_csv(csv_path))
    before = etree.tostring(editor.root)
    for role in (None, True, "[URL]", "city"):
        with pytest.raises(ValueError, match="image_role"):
            editor.set_field_image_role(LINK, role)
    with pytest.raises(ValueError, match="nonempty"):
        editor.set_field_image_role("", "url")
    with pytest.raises(KeyError, match="Unknown field"):
        editor.set_field_image_role("Missing Field", "url")
    assert editor.field_registry.get("Missing Field") is None
    with pytest.raises(ValueError, match="string dimension"):
        editor.set_field_image_role("Score", "url")
    with pytest.raises(ValueError, match="semantic or derived geographic"):
        editor.set_field_image_role("City", "url")
    with pytest.raises(ValueError, match="geographic role"):
        editor.set_field_aggregate_role_from("Kind", LINK)
    with pytest.raises(ValueError, match="geographic_role"):
        editor.set_field_geographic_role("Kind", "[URL]")
    editor.set_field_image_role("City", "")
    assert etree.tostring(editor.root) == before


def test_run_spec_and_mcp_image_role(tmp_path, monkeypatch):
    from cwtwb.mcp import tools_workbook

    csv_path = tmp_path / "sources.csv"
    output = tmp_path / "spec.twb"
    spec = tmp_path / "workbook.json"
    spec.write_text(json.dumps({
        "connection": {"type": "csv", "path": str(csv_path), "fields": _make_csv(csv_path)},
        "calculated_fields": [{"name": ICON, "formula": FORMULA, "datatype": "string"}],
        "field_properties": [{"field": ICON, "image_role": "url"}, {"field": LINK, "image_role": ""}],
        "worksheets": [{"name": "Rows", "mark_type": "Text", "rows": [ICON], "label": "Kind"}],
    }), encoding="utf-8")
    assert main(["run", str(spec), "--out", str(output), "--no-save-validation"]) == 0
    root = _assert_saved_workbook(output, ICON, "[URL]", ("Rows",), calculated=True)
    assert not root.xpath("./datasources/datasource/column[@name='[Image Link]']/@semantic-role")

    editor = TWBEditor(output, clear_existing_content=False)
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: editor)
    tools_workbook.set_field_image_role(ICON, "")
    editor.save(output, validate=False)
    _assert_saved_workbook(output, ICON, None, ("Rows",), calculated=True)
    assert get_capability("feature", "image role").canonical == "set_field_image_role"
