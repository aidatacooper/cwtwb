"""Synthetic coverage for native Excel sheet unions."""

from zipfile import ZipFile

import pytest
from lxml import etree
from openpyxl import Workbook

from cwtwb import TWBEditor
from cwtwb.physical_union import set_excel_union_connection
from cwtwb.validator import validate_against_schema


def make_book(path, columns=("Person", "Sales"), last_columns=None):
    book = Workbook()
    book.remove(book.active)
    for year in ("2010", "2011", "2012"):
        sheet = book.create_sheet(year)
        sheet.append(last_columns if last_columns and year == "2012" else columns)
        sheet.append(["A", 7.25 if year == "2011" else 1])
    book.save(path)
    return path


def test_union_uses_selected_sheets_for_both_relations(tmp_path):
    book = make_book(tmp_path / "sample.xlsx")
    editor = TWBEditor("")
    set_excel_union_connection(editor, book, ["2011", "2010"], name="Annual")
    editor.add_worksheet("Totals")
    editor.configure_chart(
        "Totals", mark_type="Bar", columns=["Sheet"], rows=["SUM(Sales)"]
    )
    package = tmp_path / "example.twbx"
    editor.save(package)
    with ZipFile(package) as archive:
        assert archive.read(book.name) == book.read_bytes()
        root = etree.fromstring(archive.read("example.twb"))
    result = validate_against_schema(root)
    assert not result.errors, result.to_text()
    source = root.find("datasources/datasource")
    connection = source.find("connection/named-connections/named-connection")
    assert connection.find("connection").get("filename") == book.name
    direct = source.find("connection/relation")
    mirror = source.find("object-graph/objects/object/properties/relation")
    assert etree.tostring(direct, with_tail=False) == etree.tostring(
        mirror, with_tail=False
    )
    assert direct.attrib == {"name": "Annual", "all": "true", "type": "union"}
    assert direct.xpath("columns/column/@name") == [
        "Person",
        "Sales",
        "Sheet",
        "Table Name",
    ]
    assert direct.find("columns/column[@name='Sales']").get("datatype") == "real"
    assert direct.xpath("relation/@name") == ["2011", "2010"]
    for tab in direct.findall("relation"):
        assert tab.get("connection") == connection.get("name")
        assert tab.get("type") == "table"
        assert tab.get("table") == f"['{tab.get('name')}$']"
        assert tab.xpath("columns/column/@name") == ["Person", "Sales"]
        assert tab.xpath("columns/column/@ordinal") == ["0", "1"]
    assert "[none:Sheet:nk]" in root.findtext("worksheets/worksheet/table/cols")


def test_overrides_allow_string_codes(tmp_path):
    source = make_book(tmp_path / "sample.xlsx")
    editor = TWBEditor("")
    set_excel_union_connection(
        editor, source, ["2010", "2012"], datatypes={"Sales": "string"}
    )
    assert editor.root.xpath(
        "./datasources/datasource/connection/relation/columns/column[@name='Sales']/@datatype"
    ) == ["string"]


@pytest.mark.parametrize(
    "names", [["2010"], ["2010", "2010"], ["2010", "missing"], "2010"]
)
def test_invalid_sheet_selection_does_not_reconfigure(tmp_path, names):
    editor = TWBEditor("")
    snapshot = etree.tostring(editor.root)
    with pytest.raises(ValueError):
        set_excel_union_connection(editor, make_book(tmp_path / "s.xlsx"), names)
    assert etree.tostring(editor.root) == snapshot


@pytest.mark.parametrize(
    "headers,second",
    [
        (["A", "B"], ["B", "A"]),
        (["A", "a"], None),
        (["A", "Sheet"], None),
        (["A", "table name"], None),
        (["A", None], None),
    ],
)
def test_duplicate_reserved_missing_or_inconsistent_headers(tmp_path, headers, second):
    editor = TWBEditor("")
    source = make_book(tmp_path / "s.xlsx", headers, second)
    with pytest.raises(ValueError):
        set_excel_union_connection(editor, source, ["2010", "2012"])


@pytest.mark.parametrize("schema", [{"X": "real"}, {"Sales": "nonnumeric"}])
def test_invalid_type_overrides(tmp_path, schema):
    editor = TWBEditor("")
    source = make_book(tmp_path / "s.xlsx")
    with pytest.raises(ValueError):
        set_excel_union_connection(editor, source, ["2010", "2011"], datatypes=schema)


def test_excel_union_through_editor_spec_and_mcp(tmp_path, monkeypatch):
    from cwtwb.commands.run_spec import _apply_connection
    from cwtwb.mcp import tools_workbook

    book = str(make_book(tmp_path / "example.xlsx"))
    sheets = ["2010", "2011"]
    first, second, third = [TWBEditor("") for _ in range(3)]
    first.set_excel_connection(book, union_sheets=sheets)
    _apply_connection(second, {"type": "excel", "path": book, "union_sheets": sheets})
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: third)
    tools_workbook.set_excel_connection(book, union_sheets=sheets)
    for editor in (first, second, third):
        assert editor._datasource.xpath(
            "connection/relation[@type='union']/relation/@name"
        ) == sheets
        with pytest.raises(ValueError, match="without"):
            editor.set_excel_connection(book, sheet_name="2012", union_sheets=sheets)
