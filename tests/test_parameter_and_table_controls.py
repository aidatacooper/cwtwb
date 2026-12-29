"""Native Tableau contracts using synthetic calculated fields and the empty template."""

import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.capability_registry import get_capability
from cwtwb.commands import run_spec
from cwtwb.mcp import tools_workbook
from cwtwb.validator import load_workbook_root, validate_against_schema

USER = "{http://www.tableausoftware.com/xml/user}"


def saved(e, tmp_path):
    path = tmp_path / "table-controls.twb"
    e.save(path)
    doc = load_workbook_root(path)
    result = validate_against_schema(doc)
    assert result.schema_available and not result.errors, result.errors
    return doc


def dates():
    e = TWBEditor("")
    e.add_calculated_field(
        "Last day",
        "{ FIXED : MAX([Order Date]) }",
        datatype="date",
        role="dimension",
        field_type="ordinal",
    )
    return e


@pytest.mark.parametrize("domain", ["list", "range"])
def test_parameter_refreshes_domain_and_open_value(tmp_path, domain):
    e = dates()
    e.add_parameter(
        "Date",
        datatype="date",
        default_value="#2025-01-31#",
        domain_type=domain,
        source_field="Order Date",
        default_value_field="Last day",
    )
    e.add_worksheet("Dates")
    e.configure_chart(
        "Dates", "Line", columns=["WEEKTRUNC(Order Date)"], rows=["SUM(Sales)"]
    )
    root = saved(e, tmp_path)
    flag = (
        "ParameterDefaultValues" if domain == "list" else "RefreshableParameterRanges"
    )
    assert root.find("document-format-change-manifest/" + flag) is not None
    parameter = root.find("datasources/datasource[@name='Parameters']/column")
    registry = e.field_registry
    for key, field in [
        ("source-field", "Order Date"),
        ("default-value-field", "Last day"),
    ]:
        assert parameter.get(key) == registry.resolve_full_reference(
            registry._find_field(field).local_name
        )
    assert not parameter.xpath("members|range")
    assert (
        parameter.get("value")
        == parameter.find("calculation").get("formula")
        == "#2025-01-31#"
    )
    dep = root.find(".//view/datasource-dependencies[@datasource='Parameters']/column")
    assert dep.attrib == parameter.attrib


def test_independent_refresh_modes(tmp_path):
    e = dates()
    e.add_parameter("Names", "string", "Furniture", "list", source_field="Category")
    e.add_parameter(
        "Anchor",
        "date",
        "#2025-01-31#",
        "any",
        default_value_field="Last day",
    )
    e.add_parameter(
        "Saved",
        "date",
        "#2025-01-31#",
        "list",
        allowed_values=["#2025-01-31#"],
        default_value_field="Last day",
    )
    e.add_worksheet("Chart")
    e.configure_chart("Chart", "Text", rows=["Category"], label="SUM(Sales)")
    root = saved(e, tmp_path)
    domain, default, static = root.findall(
        "datasources/datasource[@name='Parameters']/column"
    )
    assert domain.get("source-field") and not domain.get("default-value-field")
    assert domain.get("value") == '"Furniture"'
    assert default.get("default-value-field") and not default.get("source-field")
    assert static.find("members/member").get("value") == "#2025-01-31#"
    assert (
        len(root.findall("document-format-change-manifest/ParameterDefaultValues")) == 1
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"domain_type": "list", "source_field": "Missing"},
        {"domain_type": "list", "source_field": "Order Date", "allowed_values": []},
        {
            "domain_type": "range",
            "source_field": "Order Date",
            "min_value": "#2024-01-01#",
        },
        {"domain_type": "any", "source_field": "Order Date"},
        {"domain_type": "list", "source_field": "Category"},
        {"domain_type": "list", "source_field": "[Other].[Order Date]"},
        {"domain_type": "any", "default_value_field": "Sales"},
        {"domain_type": "any", "default_value_field": "Bad field"},
    ],
)
def test_bad_dynamic_binding_does_not_modify_editor(kwargs):
    e = dates()
    before = etree.tostring(e.root)
    with pytest.raises(ValueError):
        e.add_parameter("Date", "date", "#2025-01-31#", **kwargs)
    assert etree.tostring(e.root) == before


def sales():
    e = TWBEditor("")
    e.add_worksheet("Sales")
    e.configure_chart(
        "Sales", "Bar", rows=["Category"], columns=["SUM(Sales)"], color="Region"
    )
    return e


def test_manual_sort_replaces_same_field_only(tmp_path):
    e = sales()
    e.set_computed_sort("Sales", "Category", "SUM(Sales)")
    e.set_manual_sort("Sales", "Region", ["Central", "East"])
    e.set_manual_sort("Sales", "Category", ["Furniture", "Technology"])
    e.set_manual_sort("Sales", "Category", ["Office Supplies", "", None], "DESC")
    root = saved(e, tmp_path)
    view = root.find("worksheets/worksheet/table/view")
    assert root.find("document-format-change-manifest/SortTagCleanup") is not None
    assert not view.findall("computed-sort")
    first, second = view.findall("manual-sort")
    assert "Region" in first.get("column")
    assert second.get("direction") == "DESC"
    assert second.xpath("dictionary/bucket/text()") == [
        '"Office Supplies"',
        '""',
        "%null%",
    ]
    e.set_computed_sort("Sales", "Category", "SUM(Sales)")
    assert len(e.root.findall(".//view/manual-sort")) == 1
    assert len(e.root.findall(".//view/computed-sort")) == 1


def test_position_preserves_visibility(tmp_path):
    e = sales()
    e.configure_worksheet_style("Sales", show_row_totals=True, show_column_totals=True)
    e.set_total_position("Sales", rows="top", columns="left")
    root = saved(e, tmp_path)
    table = root.find("worksheets/worksheet/table")
    for axis, key in [("rows", "onTop"), ("cols", "onLeft")]:
        assert table.find(axis).get(key) == "true"
        assert table.find(axis).get("total") == "true"
    e.set_total_position("Sales", rows="bottom")
    table = e.root.find("worksheets/worksheet/table")
    assert table.find("rows").get("onTop") == "false"
    assert table.find("cols").get("onLeft") == "true"


@pytest.mark.parametrize(
    "args",
    [
        ("Segment", ["North"]),
        ("Missing", ["a"]),
        ("Category", []),
        ("Category", ["x", "x"]),
        ("Category", [2]),
        ("SUM(Sales)", [4]),
        ("Category", ["x"], "invalid"),
    ],
)
def test_invalid_table_changes_are_atomic(args):
    e = sales()
    before = etree.tostring(e.root)
    with pytest.raises((ValueError, TypeError)):
        e.set_manual_sort("Sales", *args)
    with pytest.raises(ValueError):
        e.set_total_position("Sales", rows="top", columns="bottom")
    assert etree.tostring(e.root) == before


def test_week_truncation_preserves_week_number_and_discrete_variants(tmp_path):
    e = TWBEditor("")
    e.add_worksheet("Trend")
    e.configure_layered_chart(
        "Trend",
        columns=["WEEKTRUNC(Order Date)"],
        rows=["SUM(Sales)", "SUM(Profit)"],
        panes=[
            {"axis": "SUM(Sales)", "mark_type": "Line"},
            {"axis": "SUM(Profit)", "mark_type": "Line"},
        ],
    )
    r = e.field_registry
    assert r.parse_expression("WEEK(Order Date)").instance_name.startswith("[wk:")
    assert r.parse_expression("DISCRETE(WEEKTRUNC(Order Date))").instance_name.endswith(
        ":ok]"
    )
    with pytest.raises(ValueError, match="date or datetime"):
        r.parse_expression("WEEKTRUNC(Sales)")
    root = saved(e, tmp_path)
    table = root.find("worksheets/worksheet/table")
    instance = table.find(".//column-instance[@derivation='Week-Trunc']")
    assert instance.get("type") == "quantitative"
    assert instance.get("name").startswith("[twk:") and instance.get("name").endswith(
        ":qk]"
    )
    assert instance.get("name") in table.findtext("cols")


def action(fields):
    e = sales()
    e.add_worksheet("Target")
    e.configure_chart("Target", "Bar", rows=fields, columns=["SUM(Sales)"])
    e.add_dashboard("Dash", worksheet_names=["Sales", "Target"])
    e.add_dashboard_action(
        "Dash",
        "filter",
        source_sheet="Sales",
        target_sheet="Target",
        fields=fields,
        caption="Choose",
    )
    return e


def target(root):
    return root.find(
        "worksheets/worksheet[@name='Target']/table/view/filter/groupfilter"
    )


def test_all_empty_and_null_are_distinct(tmp_path):
    e = action(["Category"])
    e.initialize_dashboard_filter_action("Dash", "Choose", mode="all")
    selection = target(saved(e, tmp_path))
    field = e.field_registry._find_field("Category").local_name
    assert (
        selection.get("function") == "level-members" and selection.get("level") == field
    )
    assert selection.get(USER + "ui-enumeration") == "all"
    assert USER + "ui-domain" not in selection.attrib
    e.initialize_dashboard_filter_action("Dash", "Choose", mode="empty")
    empty = target(saved(e, tmp_path))
    assert empty.get("function") == "empty-level" and empty.get("member") == field
    assert empty.get(USER + "ui-enumeration") == "inclusive"
    e.initialize_dashboard_filter_action(
        "Dash", "Choose", {"Category": [None, "", "Furniture"]}
    )
    root = saved(e, tmp_path)
    member = target(root)
    assert member.get("function") == "union"
    assert member.xpath("groupfilter/@member") == ["%null%", '""', '"Furniture"']
    assert member.get(USER + "ui-action-filter") == empty.get(USER + "ui-action-filter")
    assert len(root.findall(".//worksheet/table/view/filter")) == 1


def test_multiple_dimensions_share_one_action_group(tmp_path):
    e = action(["Category", "Region"])
    e.initialize_dashboard_filter_action(
        "Dash", "Choose", {"Region": [None], "Category": ["A"]}
    )
    e.initialize_dashboard_filter_action("Dash", "Choose", mode="all")
    selection = target(saved(e, tmp_path))
    assert selection.get("function") == "crossjoin"
    assert selection.xpath("groupfilter/@function") == ["level-members"] * 2
    e.initialize_dashboard_filter_action("Dash", "Choose", mode="empty")
    assert (
        target(saved(e, tmp_path)).xpath("groupfilter/@function") == ["empty-level"] * 2
    )
    assert len(e.root.findall("datasources/datasource/group")) == 1


@pytest.mark.parametrize(
    "args",
    [
        {"mode": "empty", "members": {"Category": ["A"]}},
        {"mode": "bad"},
        {"mode": "all", "members": {}},
        {"mode": "members"},
    ],
)
def test_invalid_mode_does_not_create_action_group(args):
    e = action(["Category"])
    before = etree.tostring(e.root)
    with pytest.raises(ValueError):
        e.initialize_dashboard_filter_action("Dash", "Choose", **args)
    assert etree.tostring(e.root) == before


def test_mcp_and_capability_registry(monkeypatch, tmp_path):
    e = dates()
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: e)
    tools_workbook.add_parameter(
        "Date",
        "date",
        "#2025-01-01#",
        "list",
        source_field="Order Date",
        default_value_field="Last day",
    )
    e.add_worksheet("Sales")
    e.configure_chart("Sales", "Bar", rows=["Category"], columns=["SUM(Sales)"])
    tools_workbook.set_manual_sort("Sales", "Category", ["A", "B"])
    tools_workbook.set_total_position("Sales", rows="top")
    root = saved(e, tmp_path)
    assert (
        root.find(".//manual-sort") is not None
        and root.find(".//rows").get("onTop") == "true"
    )
    assert root.find(".//column[@source-field][@default-value-field]") is not None
    other = action(["Region"])
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: other)
    tools_workbook.initialize_dashboard_filter_action("Dash", "Choose", mode="all")
    assert target(other.root).get("function") == "level-members"
    for feature in [
        "set_manual_sort",
        "set_total_position",
        "WEEKTRUNC",
        "default_value_field",
    ]:
        assert get_capability("feature", feature).level == "advanced"


def test_declarative_worksheet_options(tmp_path):
    e = TWBEditor("")
    run_spec._apply_worksheets(
        e,
        {
            "worksheets": [
                {
                    "name": "Region",
                    "mark": "Bar",
                    "rows": ["Category"],
                    "columns": ["SUM(Sales)"],
                    "manual_sorts": [{"field": "Category", "members": ["A", "B"]}],
                    "total_position": {"columns": "left"},
                }
            ]
        },
    )
    root = saved(e, tmp_path)
    assert root.find(".//manual-sort") is not None
    assert root.find(".//worksheet/table/cols").get("onLeft") == "true"


def test_run_spec_parameter_fields_precede_dynamic_parameter(tmp_path):
    import json
    from types import SimpleNamespace

    spec = tmp_path / "workflow.json"
    output = tmp_path / "workflow.twb"
    spec.write_text(
        json.dumps(
            {
                "parameter_fields": [
                    {
                        "name": "Most recent",
                        "formula": "{ FIXED : MAX([Order Date]) }",
                        "datatype": "date",
                        "role": "dimension",
                        "field_type": "ordinal",
                    }
                ],
                "parameters": [
                    {
                        "name": "Period",
                        "domain_type": "list",
                        "datatype": "date",
                        "default_value": "#2026-01-01#",
                        "source_field": "Order Date",
                        "default_value_field": "Most recent",
                    }
                ],
                "worksheets": [
                    {
                        "name": "Choose",
                        "mark": "Bar",
                        "rows": ["Category"],
                        "columns": ["SUM(Sales)"],
                        "manual_sorts": {
                            "field": "Category",
                            "members": ["Furniture", "Technology"],
                        },
                    },
                    {
                        "name": "Trend",
                        "mark": "Line",
                        "columns": ["WEEKTRUNC(Order Date)"],
                        "rows": ["Category", "SUM(Sales)"],
                        "total_position": {"rows": "top"},
                    },
                ],
                "dashboard": {
                    "name": "Report",
                    "worksheets": ["Choose", "Trend"],
                    "actions": [
                        {
                            "action_type": "filter",
                            "source_sheet": "Choose",
                            "target_sheet": "Trend",
                            "fields": ["Category"],
                            "caption": "Filter",
                        }
                    ],
                    "filter_action_initializations": [
                        {"action_name": "Filter", "mode": "all"}
                    ],
                },
            }
        ),
        encoding="utf8",
    )
    args = SimpleNamespace(
        spec=str(spec),
        out=str(output),
        dry_run=False,
        json=True,
        validate=True,
        force=False,
        no_save_validation=False,
    )
    assert run_spec.run(args) == 0
    root = load_workbook_root(output)
    result = validate_against_schema(root)
    assert result.schema_available and not result.errors
    assert root.find(".//column[@default-value-field][@source-field]") is not None
    assert root.find(".//manual-sort/dictionary/bucket").text == '"Furniture"'
    assert root.find(".//column-instance[@derivation='Week-Trunc']") is not None
    trend = root.find(".//worksheet[@name='Trend']/table")
    assert trend.find("rows").get("onTop") == "true"
    assert trend.find("view/filter/groupfilter").get("function") == "level-members"


def test_null_string_distinct_and_date_member_types(tmp_path):
    e = TWBEditor("")
    e.add_worksheet("Periods")
    e.configure_chart("Periods", "Text", rows=["YEAR(Order Date)"], label="SUM(Sales)")
    e.set_manual_sort("Periods", "YEAR(Order Date)", [2025, None, 2023])
    root = saved(e, tmp_path)
    assert root.xpath(".//manual-sort/dictionary/bucket/text()") == [
        "2025",
        "%null%",
        "2023",
    ]
    e = action(["Category"])
    e.initialize_dashboard_filter_action(
        "Dash", "Choose", {"Category": [None, "%null%", ""]}
    )
    assert target(saved(e, tmp_path)).xpath("groupfilter/@member") == [
        "%null%",
        '"%null%"',
        '""',
    ]
