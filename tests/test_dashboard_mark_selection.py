"""Dashboard mark selection through the public tool and editor."""

import json

import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.mcp import tools_workbook
from cwtwb.validator import load_workbook_root, validate_against_schema


@pytest.fixture
def selection_book():
    book = TWBEditor("")
    book.add_worksheet("Sales")
    book.configure_chart("Sales", columns=["Category"], rows=["SUM(Sales)"])
    book.add_dashboard("Overview", worksheet_names=["Sales"])
    return book


def select(book, values):
    return book.set_dashboard_mark_selection(
        "Overview", "Sales", x_fields=["Category"], y_fields=[],
        columns=["Category", "SUM(Sales)"], values=values,
    )


def test_mark_selection_replaces_only_its_viewpoint(selection_book, monkeypatch, tmp_path):
    book = selection_book
    select(book, [["A", 123]])
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: book)
    rows = [['A "quoted"', 11], ["汉字", -2.25]]
    tools_workbook.set_dashboard_mark_selection(
        "Overview", "Sales", ["Category"], [], ["Category", "SUM(Sales)"], rows
    )
    path = tmp_path / "selection.twb"
    book.save(path)
    root = load_workbook_root(path)
    check = validate_against_schema(root)
    assert check.schema_available and not check.errors, check.errors
    records = root.findall(".//viewpoint[@name='Sales']/selection-collection/tuple-selection/tuple-reference")
    assert [[json.loads(v.text) for v in r.findall("tuple/value")] for r in records] == rows
    select(book, [])
    assert book.root.find(".//selection-collection") is None


@pytest.mark.parametrize("invalid", [[["A"]], [["A", float("nan")]], [["A", []]], [["A", 1], ["A", 1]]])
def test_selection_rejection_is_atomic(selection_book, invalid):
    select(selection_book, [["A", 1]])
    before = etree.tostring(selection_book.root)
    with pytest.raises(ValueError):
        select(selection_book, invalid)
    with pytest.raises(ValueError):
        selection_book.set_dashboard_mark_selection(
            "Overview", "Sales", x_fields=["Region"], y_fields=[],
            columns=["Category"], values=[["A"]],
        )
    assert before == etree.tostring(selection_book.root)
