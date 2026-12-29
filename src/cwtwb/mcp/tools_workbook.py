"""Workbook-oriented MCP tools — the primary entry points for AI agents.

STATEFUL SESSION MODEL
----------------------
The MCP server holds a single TWBEditor instance in mcp.state._editor.
Tools must be called in this order within each session:

  1. create_workbook(template_path)  OR  open_workbook(file_path)
       → Loads/creates a TWBEditor, stores it in state via set_editor().
  2. list_fields()
       → Inspect which datasource fields are available.
  3. add_worksheet(name)  [repeat as needed]
  4. configure_chart(name, ...) / configure_dual_axis(name, ...)
       / configure_layered_chart(name, ...)
  5. configure_worksheet_style(name, ...)  [optional per sheet]
  6. add_dashboard(name, worksheet_names=[...])
  7. save_workbook(output_path)

Any tool that calls get_editor() will raise RuntimeError if step 1 was skipped.

TOOL INVENTORY
--------------
  create_workbook    — load a TWB/TWBX template into the active session
  open_workbook      — alias for create_workbook that also shows workbook state
  list_fields        — return datasource field list from the active editor
  list_worksheets    — return worksheet names in the active workbook
  list_dashboards    — return dashboard names and their zone worksheet lists
  add_worksheet      — append a blank worksheet to the workbook
  configure_chart    — set mark type, shelves, encodings, filters for a worksheet
  configure_dual_axis — set up a two-pane overlaid chart
  configure_layered_chart — build an explicit multi-pane composition
  configure_chart_recipe — apply a named showcase recipe (e.g. "lollipop")
  configure_worksheet_style — apply background, axis, grid, cell formatting
  add_dashboard      — create a dashboard from a list of worksheet names
  add_dashboard_action — wire filter/highlight interactions between sheets
  set_excel_connection / set_csv_connection — replace the datasource connection with a local tabular file
  set_mysql_connection / set_tableauserver_connection / set_hyper_connection / set_hyper_join_connection
                     — replace the datasource connection in the workbook
  save_workbook      — serialize and write the current editor to a .twb/.twbx file
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Optional

# Skill reference mapping: tool_name -> skill_name
_SKILL_REFERENCES = {
    "add_calculated_field": "calculation_builder",
    "configure_chart": "chart_builder",
    "configure_dual_axis": "chart_builder",
    "configure_layered_chart": "chart_builder",
    "configure_chart_recipe": "chart_builder",
    "configure_worksheet_style": "formatting",
    "add_dashboard": "dashboard_designer",
}


def _skill_hint(tool_name: str) -> str:
    """Generate a skill reference hint for a tool."""
    skill = _SKILL_REFERENCES.get(tool_name)
    if not skill:
        return ""
    return f"\n\n📖 For best practices, read: read_resource('cwtwb://skills/{skill}')"

from ..capability_registry import format_capability_catalog, format_capability_detail
from ..charts.showcase_recipes import configure_chart_recipe as configure_chart_recipe_impl
from ..connections import (
    _column_values_from_rows,
    _excel_grid_origin,
    _infer_external_field_type,
    _infer_external_role,
    _infer_excel_datatype,
    _list_excel_sheet_names,
    _read_excel_sheet_rows,
    _sanitize_headers,
    infer_tableau_semantic_role,
)
from ..dashboards import write_dashboard_layout_file
from ..formula_validator import validate_formula_functions
from ..gallery import (
    DashboardRequirements,
    list_gallery_templates as list_gallery_templates_impl,
    materialize_gallery_layout,
    recommend_gallery_templates as recommend_gallery_templates_impl,
)
from ..migration import (
    apply_twb_migration_json,
    inspect_target_schema as inspect_target_schema_impl,
    migrate_twb_guided_json,
    profile_twb_for_migration_json,
    propose_field_mapping_json,
    preview_twb_migration_json,
)
from ..twb_analyzer import analyze_workbook
from ..twb_editor import TWBEditor
from ..validator import TWBValidationError, load_workbook_root, validate_against_schema
from .app import get_editor, server, set_editor


def _format_worksheets(editor: TWBEditor) -> str:
    """Render worksheet names as a compact human-readable section."""
    worksheets = editor.list_worksheets()
    if not worksheets:
        return "=== Worksheets ===\n  (none)"
    lines = ["=== Worksheets ==="]
    lines.extend(f"  {name}" for name in worksheets)
    return "\n".join(lines)


def _format_dashboards(editor: TWBEditor) -> str:
    """Render dashboard names with worksheet-zone membership details."""
    dashboards = editor.list_dashboards()
    if not dashboards:
        return "=== Dashboards ===\n  (none)"

    lines = ["=== Dashboards ==="]
    for dashboard in dashboards:
        name = dashboard["name"]
        worksheet_names = dashboard["worksheets"]
        joined = ", ".join(worksheet_names) if worksheet_names else "(no worksheet zones)"
        lines.append(f"  {name}: {joined}")
    return "\n".join(lines)


@server.tool()
def create_workbook(template_path: str = "", workbook_name: str = "") -> str:
    """Create a new workbook from a TWB or TWBX template file."""

    editor = TWBEditor(template_path)
    set_editor(editor)

    lines = []
    if workbook_name:
        lines.append(f"Workbook created: {workbook_name}")
    else:
        lines.append("Workbook created from template")
    lines.append("")
    lines.append(editor.list_fields())
    return "\n".join(lines)


@server.tool()
def open_workbook(file_path: str) -> str:
    """Open an existing workbook (.twb or .twbx) for in-place worksheet editing."""

    editor = TWBEditor.open_existing(file_path)
    set_editor(editor)

    lines = [f"Workbook opened: {file_path}", "", _format_worksheets(editor), "", _format_dashboards(editor)]
    return "\n".join(lines)


@server.tool()
def list_fields() -> str:
    """List all available fields in the current workbook datasource."""

    editor = get_editor()
    return editor.list_fields()


@server.tool()
def list_worksheets() -> str:
    """List worksheet names in the current workbook."""

    editor = get_editor()
    return _format_worksheets(editor)


@server.tool()
def list_dashboards() -> str:
    """List dashboards and their worksheet zones in the current workbook."""

    editor = get_editor()
    return _format_dashboards(editor)


@server.tool()
def add_calculated_field(
    field_name: str,
    formula: str,
    datatype: str = "real",
    role: str = "",
    field_type: str = "",
    table_calc: str | dict[str, str] | None = None,
    default_format: str = "",
    internal_name: str = "",
    validate_formula: bool = True,
) -> str:
    """Add a calculated field to the datasource.

    For formula syntax and best practices, read: read_resource('cwtwb://skills/calculation_builder')
    """

    editor = get_editor()
    result = editor.add_calculated_field(
        field_name,
        formula,
        datatype,
        role=role or None,
        field_type=field_type or None,
        table_calc=table_calc,
        default_format=default_format,
        internal_name=internal_name or None,
        validate_formula=validate_formula,
    )
    return result + _skill_hint("add_calculated_field")


@server.tool()
def validate_formula(formula: str, field_name: str = "") -> str:
    """Check Tableau function names without mutating the active workbook."""

    payload = validate_formula_functions(formula).to_dict()
    if field_name:
        payload["field_name"] = field_name
    return json.dumps(payload, ensure_ascii=False, indent=2)


@server.tool()
def audit_calculated_fields() -> str:
    """Report calculated-field datatype/role contradictions without mutation."""

    issues = get_editor().audit_calculated_fields()
    return json.dumps(
        {
            "issue_count": len(issues),
            "mutated": False,
            "issues": [issue.to_dict() for issue in issues],
        },
        ensure_ascii=False,
        indent=2,
    )


@server.tool()
def repair_calculated_field_issues(
    issue_codes: list[str] | None = None,
    field_names: list[str] | None = None,
    datasource_names: list[str] | None = None,
    dry_run: bool = True,
) -> str:
    """Preview or explicitly apply selected calculated-field metadata repairs."""

    result = get_editor().repair_calculated_field_issues(
        issue_codes=issue_codes,
        field_names=field_names,
        datasource_names=datasource_names,
        dry_run=dry_run,
    )
    payload = result.to_dict()
    if dry_run and result.changes:
        payload["next_step"] = "Re-run with dry_run=false to apply these exact changes."
    return json.dumps(payload, ensure_ascii=False, indent=2)


@server.tool()
def remove_calculated_field(field_name: str) -> str:
    """Remove a previously added calculated field."""

    editor = get_editor()
    return editor.remove_calculated_field(field_name)


@server.tool()
def add_group(
    field_name: str,
    source_field: str,
    groups: dict[str, list[str]],
    default_value: str | None = "Other",
    internal_name: str = "",
) -> str:
    """Create a categorical dimension by grouping source-field members."""

    return get_editor().add_group(
        field_name=field_name,
        source_field=source_field,
        groups=groups,
        default_value=default_value,
        internal_name=internal_name or None,
    )


@server.tool()
def add_set(
    set_name: str,
    dimension_field: str,
    basis_field: str = "",
    aggregation: str = "Sum",
    top_n: int | str = 0,
    direction: str = "DESC",
    internal_name: str = "",
    members: Optional[list] = None,
    use_all: bool = False,
) -> str:
    """Create a Tableau set (datasource filter-group) for membership logic.

    Use basis_field + top_n to build a top-N set (e.g. Top Central ranked by
    SUM(Central - Qty)); omit both to create an empty set used as a Set Action
    target (e.g. Highlighted Manufacturer).
    """

    return get_editor().add_set(
        set_name=set_name,
        dimension_field=dimension_field,
        basis_field=basis_field,
        aggregation=aggregation,
        top_n=top_n or None,
        direction=direction,
        internal_name=internal_name or None,
        members=members,
        use_all=use_all,
    )


@server.tool()
def set_geocoding_context(country: str, state: Optional[str] = None) -> str:
    """Set geographic lookup context for generated map coordinates."""
    return get_editor().set_geocoding_context(country=country, state=state)


@server.tool()
def set_field_geographic_role(field: str, geographic_role: str) -> str:
    """Assign or clear a field's geographic role."""
    return get_editor().set_field_geographic_role(field, geographic_role)


@server.tool()
def set_field_image_role(field: str, image_role: str) -> str:
    """Set Image Role to 'url' on a string dimension, or pass an empty string to clear it."""
    return get_editor().set_field_image_role(field, image_role)


@server.tool()
def set_field_aggregate_role_from(field: str, source_field: str) -> str:
    """Derive a custom geographic role for a field from another field."""
    return get_editor().set_field_aggregate_role_from(field, source_field)


@server.tool()
def set_field_format(field: str, default_format: str) -> str:
    """Set or clear a field's default Tableau display format."""
    return get_editor().set_field_format(field, default_format)


@server.tool()
def set_named_color_palette(field: str, palette: str) -> str:
    """Use a built-in categorical palette without individual color overrides."""
    return get_editor().set_named_color_palette(field, palette)


@server.tool()
def add_shared_filter(field: str, values: list[str] | None = None, all_members: bool = False,
                      year: int | None = None, view_name: str | None = None, exclude: bool = False) -> str:
    """Filter the source on selected members, integer values or MY(date) in YYYYMM format. Supports exclusion."""
    return get_editor().add_shared_filter(field, values, all_members, year, view_name, exclude=exclude)


@server.tool()
def set_field_label_style(worksheet_name: str, font_family: str | None = None,
                          font_size: int | None = None, color: str | None = None,
                          alignment: str | None = None) -> str:
    """Style worksheet field labels separately from member names and mark labels."""
    return get_editor().set_field_label_style(worksheet_name, font_family=font_family,
        font_size=font_size, color=color, alignment=alignment)


@server.tool()
def add_area_annotation(worksheet_name: str, x_axis: str, y_axis: str, bounds: list[float],
                        runs: list[dict], background_color: str = "#ffffff") -> str:
    """Add a native area annotation between two points in axis units."""
    return get_editor().add_area_annotation(worksheet_name, x_axis, y_axis, bounds, runs, background_color)


@server.tool()
def set_computed_sort(worksheet_name: str, field: str, using: str, direction: str = "DESC") -> str:
    """Set an independent sort on a dimension by a measure in the same view."""
    return get_editor().set_computed_sort(worksheet_name, field, using, direction)


@server.tool()
def set_shape_palette(field: str, shapes: dict[str, str], palette: str = "Custom", *, null_shape: str | None = None) -> str:
    """Map categories to PNG assets. Measure Names accepts measure expressions and PNG paths or native shapes."""
    options = {} if null_shape is None else {"null_shape": null_shape}
    return get_editor().set_shape_palette(field, shapes, palette=palette, **options)


@server.tool()
def initialize_dashboard_filter_action(
    dashboard_name: str, action_name: str, members: dict[str, list] | None = None,
    mode: str = "members",
) -> str:
    """Initialize filter targets. Use mode all, empty or members (null selects NULL)."""
    return get_editor().initialize_dashboard_filter_action(
        dashboard_name, action_name, members, mode=mode
    )


@server.tool()
def set_manual_sort(
    worksheet_name: str, field: str, members: list, direction: str = "ASC"
) -> str:
    """Use a typed member order for a discrete field on a configured sheet."""
    return get_editor().set_manual_sort(worksheet_name, field, members, direction)


@server.tool()
def set_dashboard_mark_selection(
    dashboard_name: str, worksheet_name: str, x_fields: list[str], y_fields: list[str],
    columns: list[str], values: list[list],
) -> str:
    """Select initial marks by shelf expressions, bound columns and ordered scalar rows."""
    return get_editor().set_dashboard_mark_selection(
        dashboard_name, worksheet_name, x_fields=x_fields, y_fields=y_fields,
        columns=columns, values=values,
    )


@server.tool()
def set_total_position(
    worksheet_name: str, rows: str | None = None, columns: str | None = None
) -> str:
    """Position totals at top or bottom and left or right independently."""
    return get_editor().set_total_position(worksheet_name, rows=rows, columns=columns)


@server.tool()
def set_field_fiscal_year_start(field: str, month: int) -> str:
    """Set the native fiscal year starting month on a date field and dependencies."""
    return get_editor().set_field_fiscal_year_start(field, month)


@server.tool()
def set_date_options(start_of_week: str = "sunday") -> str:
    """Set datasource weekday origin for date-part headers and week calculations."""
    return get_editor().set_date_options(start_of_week=start_of_week)


@server.tool()
def add_hierarchy(name: str, fields: list[str]) -> str:
    """Create an ordered Tableau drill hierarchy from bare dimension fields."""

    return get_editor().add_hierarchy(name=name, fields=fields)


@server.tool()
def enable_domain_completion(
    worksheet_name: str,
    field_name: str = "Domain Completion Index",
    ordering_type: str = "Rows",
) -> str:
    """Add an INDEX() detail table calculation to trigger Tableau densification."""

    return get_editor().enable_domain_completion(
        worksheet_name,
        field_name=field_name,
        ordering_type=ordering_type,
    )


@server.tool()
def configure_worksheet_domain_range(worksheet_name: str, fields: list[str]) -> str:
    """Complete missing dates for discrete exact-date fields; [] disables completion."""
    return get_editor().configure_worksheet_domain_range(worksheet_name, fields)


@server.tool()
def configure_subtotals(
    worksheet_name: str,
    measure_fields: list[str],
    aggregation: str = "Average",
    subtotal_fields: list[str] | None = None,
    label: str = "Avg.",
) -> str:
    """Configure visual subtotals and per-dimension subtotal labels."""

    return get_editor().configure_subtotals(
        worksheet_name,
        measure_fields=measure_fields,
        aggregation=aggregation,
        subtotal_fields=subtotal_fields,
        label=label,
    )


@server.tool()
def set_pages_shelf(worksheet_name: str, fields: list[str]) -> str:
    """Bind discrete fields to a worksheet's native Pages shelf (empty clears)."""

    return get_editor().set_pages_shelf(worksheet_name, fields)


@server.tool()
def add_reference_line(
    worksheet_name: str,
    axis_field: str,
    value_field: str,
    scope: str = "per-pane",
    formula: str = "average",
    label_type: str = "value",
    label: str = "",
    probability: str | None = "95",
    tooltip: str = "Average = <Value>",
    pane_index: int = 0,
    boxplot: bool = False,
    constant: float | None = None,
    boxplot_whiskers: str | None = None,
    date_constant: str | None = None,
    shared: bool = False,
) -> str:
    """Add a reference line, box plot, numeric or YYYY-MM-DD constant. Use shared across layers."""

    result = get_editor().add_reference_line(
        worksheet_name,
        axis_field=axis_field,
        value_field=value_field,
        scope=scope,
        formula=formula,
        label_type=label_type,
        label=label,
        probability=probability,
        tooltip=tooltip,
        pane_index=pane_index,
        **({"boxplot": boxplot} if boxplot else {}),
        **({"constant": constant} if constant is not None else {}),
        **({"boxplot_whiskers": boxplot_whiskers} if boxplot_whiskers is not None else {}),
        **({"date_constant": date_constant} if date_constant is not None else {}),
        **({"shared": shared} if shared else {}),
    )
    return result + _skill_hint("configure_chart")


@server.tool()
def set_compound_color_palette(fields: list[str], mappings: list[dict]) -> str:
    """Map ordered categorical tuples to colors, including Measure Names."""
    return get_editor().set_compound_color_palette(fields, mappings)


@server.tool()
def add_reference_band(
    worksheet_name: str, axis_field: str, lower_value: int | float | None = None,
    upper_value: int | float | None = None, scope: str = "per-pane", pane_index: int = 0,
    fill_color: str = "#f5f5f5", lower_label: str = "", upper_label: str = "",
    lower_field: str | None = None, upper_field: str | None = None,
    lower_formula: str = "min", upper_formula: str = "max",
) -> str:
    """Add a constant or field-backed native filled band on an existing axis."""
    return get_editor().add_reference_band(
        worksheet_name, axis_field=axis_field, lower_value=lower_value,
        upper_value=upper_value, scope=scope, pane_index=pane_index,
        fill_color=fill_color, lower_label=lower_label, upper_label=upper_label,
        lower_field=lower_field, upper_field=upper_field,
        lower_formula=lower_formula, upper_formula=upper_formula,
    )


@server.tool()
def add_percentage_band(
    worksheet_name: str, axis_field: str, value_field: str | None = None,
    percentage: int | float = 150, formula: str = "average",
    scope: str = "per-pane", pane_index: int = 0,
    probability: str | int | None = "95", fill_color: str = "#00000000",
    symmetric: bool = False, reverse_palette: bool = False,
) -> str:
    """Add a native percentage distribution band on an existing axis."""
    return get_editor().add_percentage_band(
        worksheet_name, axis_field=axis_field, value_field=value_field,
        percentage=percentage, formula=formula, scope=scope,
        pane_index=pane_index, probability=probability, fill_color=fill_color,
        symmetric=symmetric, reverse_palette=reverse_palette,
    )


@server.tool()
def add_parameter(
    name: str,
    datatype: str = "real",
    default_value: str = "0",
    domain_type: str = "range",
    min_value: str = "",
    max_value: str = "",
    granularity: str = "",
    allowed_values: list[str] | None = None,
    default_format: str = "",
    internal_name: str = "",
    alias: str = "",
    allowed_aliases: dict[str, str] | None = None,
    period_type: str | None = None,
    source_field: str | None = None,
    default_value_field: str | None = None,
) -> str:
    """Use source_field and default_value_field to refresh a parameter on open, or period_type for fixed calendars."""

    editor = get_editor()
    return editor.add_parameter(
        name=name,
        datatype=datatype,
        default_value=default_value,
        domain_type=domain_type,
        min_value=min_value,
        max_value=max_value,
        granularity=granularity,
        allowed_values=allowed_values,
        default_format=default_format,
        internal_name=internal_name or None,
        alias=alias or None,
        allowed_aliases=allowed_aliases,
        **({"source_field": source_field} if source_field is not None else {}),
        **({"default_value_field": default_value_field} if default_value_field is not None else {}),
        **({"period_type": period_type} if period_type is not None else {}),
    )


@server.tool()
def add_worksheet(worksheet_name: str) -> str:
    """Add a new blank worksheet to the workbook."""

    editor = get_editor()
    return editor.add_worksheet(worksheet_name)


@server.tool()
def clone_worksheet(source_worksheet: str, target_worksheet: str) -> str:
    """Clone an existing worksheet and its worksheet window."""

    editor = get_editor()
    return editor.clone_worksheet(source_worksheet, target_worksheet)


@server.tool()
def preview_worksheet_refactor(
    worksheet_name: str,
    replacements: dict[str, str],
) -> str:
    """Preview worksheet-scoped field rewrites without mutating the workbook."""

    import json

    editor = get_editor()
    return json.dumps(
        editor.preview_worksheet_refactor(worksheet_name, replacements),
        ensure_ascii=False,
        indent=2,
    )


@server.tool()
def apply_worksheet_refactor(
    worksheet_name: str,
    replacements: dict[str, str],
) -> str:
    """Rewrite one worksheet to use replacement fields without touching others."""

    import json

    editor = get_editor()
    return json.dumps(
        editor.apply_worksheet_refactor(worksheet_name, replacements),
        ensure_ascii=False,
        indent=2,
    )


@server.tool()
def set_worksheet_caption(
    worksheet_name: str, caption: str = "", runs: list[dict] | None = None,
) -> str:
    """Set plain text or formatted literal runs. Use show_caption on a worksheet layout node."""
    editor = get_editor()
    if runs is not None:
        return editor.set_worksheet_caption(worksheet_name, caption, runs=runs)
    return editor.set_worksheet_caption(worksheet_name, caption)


@server.tool()
def set_worksheet_rich_title(worksheet_name: str, runs: list[dict]) -> str:
    """Use formatted text runs or field runs for aggregates already on this worksheet."""
    return get_editor().set_worksheet_rich_title(worksheet_name, runs)


@server.tool()
def set_worksheet_title(worksheet_name: str, title: str) -> str:
    """Set or clear the visible plain-text worksheet title."""

    return get_editor().set_worksheet_title(worksheet_name, title)


@server.tool()
def set_worksheet_hidden(worksheet_name: str, hidden: bool = True) -> str:
    """Hide or unhide a worksheet tab by updating worksheet window metadata."""

    editor = get_editor()
    return editor.set_worksheet_hidden(worksheet_name, hidden=hidden)


@server.tool()
def configure_map_selection(
    worksheet_name: str, tool: str = "drive_time", show_toolbar: bool = True,
    lock_navigation: bool | None = None,
) -> str:
    """Select drive_time or rectangle. Optionally lock navigation and map search."""
    return get_editor().configure_map_selection(
        worksheet_name, tool=tool, show_toolbar=show_toolbar,
        lock_navigation=lock_navigation,
    )


@server.tool()
def bind_map_viewport_parameter(dashboard_name: str, worksheet_name: str, parameter_name: str) -> str:
    """Write a dashboard map's changing viewport to an existing spatial parameter."""
    return get_editor().bind_map_viewport_parameter(dashboard_name, worksheet_name, parameter_name)


@server.tool()
def configure_chart(
    worksheet_name: str,
    mark_type: str = "Automatic",
    columns: list[str] | None = None,
    rows: list[str] | None = None,
    color: str | None = None,
    size: str | None = None,
    label: str | None = None,
    detail: str | None = None,
    wedge_size: str | None = None,
    sort_descending: str | None = None,
    tooltip: str | list[str] | None = None,
    filters: list[dict] | None = None,
    geographic_field: str | None = None,
    measure_values: list[str] | None = None,
    map_fields: list[str] | None = None,
    mark_sizing_off: bool = False,
    axis_fixed_range: dict | None = None,
    customized_label: str | None = None,
    color_map: dict[str, str] | None = None,
    text_format: dict[str, str] | None = None,
    map_layers: list[dict] | None = None,
    map_partition: str | None = None,
    label_runs: list[dict] | None = None,
    label_param: str | None = None,
    sort_field: Optional[str] = None,
    separate_measure_domains: bool = False,
    map_layer_mode: str = "overlay",
    label_extra: list[str] | None = None,
    table_calc_overrides: dict[str, list[dict]] | None = None,
) -> str:
    """Configure chart type and field mappings for a worksheet.

    Native map layers (map_layer_mode="native") accept a per-layer datasource
    name or unique caption. Layer fields resolve independently within that source.
    Use path on a native Line or Polygon layer to define its mark order.
    Set geometry_as_detail=true on a native layer to keep its spatial field on
    Detail alongside a separate mark identifier.

    For chart type selection and encoding best practices, read: read_resource('cwtwb://skills/chart_builder')
    """

    editor = get_editor()
    result = editor.configure_chart(
        worksheet_name=worksheet_name,
        mark_type=mark_type,
        columns=columns,
        rows=rows,
        color=color,
        size=size,
        label=label,
        detail=detail,
        wedge_size=wedge_size,
        sort_descending=sort_descending,
        sort_field=sort_field,
        tooltip=tooltip,
        filters=filters,
        geographic_field=geographic_field,
        measure_values=measure_values,
        separate_measure_domains=separate_measure_domains,
        map_fields=map_fields,
        mark_sizing_off=mark_sizing_off,
        axis_fixed_range=axis_fixed_range,
        customized_label=customized_label,
        color_map=color_map,
        text_format=text_format,
        map_layers=map_layers,
        map_partition=map_partition,
        map_layer_mode=map_layer_mode,
        label_runs=label_runs,
        label_param=label_param,
        label_extra=label_extra,
        table_calc_overrides=table_calc_overrides,
    )
    return result + _skill_hint("configure_chart")


@server.tool()
def configure_dual_axis(
    worksheet_name: str,
    mark_type_1: str = "Bar",
    mark_type_2: str = "Line",
    columns: Optional[list[str]] = None,
    rows: Optional[list[str]] = None,
    dual_axis_shelf: str = "rows",
    color_1: Optional[str] = None,
    size_1: Optional[str] = None,
    label_1: Optional[str] = None,
    detail_1: Optional[str] = None,
    color_2: Optional[str] = None,
    size_2: Optional[str] = None,
    label_2: Optional[str] = None,
    detail_2: Optional[str] = None,
    synchronized: bool = True,
    sort_descending: Optional[str] = None,
    filters: Optional[list[dict]] = None,
    wedge_size_1: Optional[str] = None,
    wedge_size_2: Optional[str] = None,
    show_labels: bool = True,
    hide_axes: bool = False,
    hide_zeroline: bool = False,
    mark_sizing_off: bool = False,
    size_value_1: Optional[str] = None,
    size_value_2: Optional[str] = None,
    mark_color_2: Optional[str] = None,
    mark_color_1: Optional[str] = None,
    reverse_axis_1: bool = False,
    color_map_1: Optional[dict[str, str]] = None,
    table_calc_overrides: Optional[dict[str, list[dict]]] = None,
    sort_field: Optional[str] = None,
) -> str:
    """Configure a dual-axis chart composition.

    For dual-axis chart patterns and best practices, read: read_resource('cwtwb://skills/chart_builder')
    """

    editor = get_editor()
    result = editor.configure_dual_axis(
        worksheet_name=worksheet_name,
        mark_type_1=mark_type_1,
        mark_type_2=mark_type_2,
        columns=columns,
        rows=rows,
        dual_axis_shelf=dual_axis_shelf,
        color_1=color_1,
        size_1=size_1,
        label_1=label_1,
        detail_1=detail_1,
        color_2=color_2,
        size_2=size_2,
        label_2=label_2,
        detail_2=detail_2,
        synchronized=synchronized,
        sort_descending=sort_descending,
        sort_field=sort_field,
        filters=filters,
        wedge_size_1=wedge_size_1,
        wedge_size_2=wedge_size_2,
        show_labels=show_labels,
        hide_axes=hide_axes,
        hide_zeroline=hide_zeroline,
        mark_sizing_off=mark_sizing_off,
        size_value_1=size_value_1,
        size_value_2=size_value_2,
        mark_color_2=mark_color_2,
        mark_color_1=mark_color_1,
        reverse_axis_1=reverse_axis_1,
        color_map_1=color_map_1,
        table_calc_overrides=table_calc_overrides,
    )
    return result + _skill_hint("configure_dual_axis")


@server.tool()
def configure_layered_chart(
    worksheet_name: str,
    columns: list[str] | None = None,
    rows: list[str] | None = None,
    panes: list[dict] | None = None,
    axis_shelf: str = "rows",
    synchronized: bool = True,
    fold_axes: bool = True,
    measure_names_order: Optional[list[str]] = None,
    hide_axes: bool = False,
    sort_descending: str | None = None,
    table_calc_overrides: dict[str, list[dict]] | None = None,
    table_calc_context: bool = False,
    sort_field: Optional[str] = None,
    sort_mode: str = "auto",
    filters: Optional[list[dict]] = None,
) -> str:
    """Build layered panes with encodings, ordered values and native styles.

    sort_mode='computed' orders dimension members before table calculations;
    'shelf' explicitly selects shelf sorting, and 'auto' retains default routing.
    RUNNINGPERCENT(SUM(Sales), Category) applies running sum and percent of
    total over an explicitly bound dimension. COUNTD and COUNT are also supported.
    table_calc_context gives explicit overrides a local native instance identity,
    including map calculations whose dimensions live on mark detail shelves.
    """

    result = get_editor().configure_layered_chart(
        worksheet_name=worksheet_name,
        columns=columns,
        rows=rows,
        panes=panes,
        axis_shelf=axis_shelf,
        synchronized=synchronized,
        fold_axes=fold_axes,
        measure_names_order=measure_names_order,
        hide_axes=hide_axes,
        sort_descending=sort_descending,
        sort_field=sort_field,
        sort_mode=sort_mode,
        filters=filters,
        table_calc_overrides=table_calc_overrides,
        table_calc_context=table_calc_context,
    )
    return result + _skill_hint("configure_layered_chart")


@server.tool()
def configure_worksheet_style(
    worksheet_name: str,
    background_color: str | None = None,
    hide_axes: bool = False,
    hide_gridlines: bool = False,
    hide_zeroline: bool = False,
    hide_borders: bool = False,
    hide_band_color: bool = False,
    hide_col_field_labels: bool = False,
    hide_row_field_labels: bool = False,
    hide_droplines: bool = False,
    hide_reflines: bool = False,
    hide_table_dividers: bool = False,
    disable_tooltip: bool = False,
    pane_cell_style: dict | None = None,
    pane_datalabel_style: dict | None = None,
    pane_mark_style: dict | None = None,
    pane_trendline_hidden: bool = False,
    label_formats: list[dict] | None = None,
    cell_formats: list[dict] | None = None,
    header_formats: list[dict] | None = None,
    table_formats: list[dict] | None = None,
    legend_style: dict | None = None,
    axis_style: dict | None = None,
    map_style: dict | None = None,
    color_style: dict | None = None,
    pane_formats: list[dict] | None = None,
    size_style: dict | None = None,
    gridline_style: dict | None = None,
    hide_sort_controls: bool | None = None,
    animation_enabled: bool | None = None,
    animation_duration: float | None = None,
) -> str:
    """Apply worksheet styling including animation state and duration in seconds.

    axis_style encodings can bind min_parameter and max_parameter to numeric
    parameters. Use scope rows or cols and a fixed range with min and max.
    color_style accepts a boolean symmetric and, for custom colors,
    palette_type ordered-sequential or ordered-diverging.

    map_style accepts map_style, washout, layers and declare_vector_style.
    Set declare_vector_style to false to preserve the workbook's existing
    map rendering features when applying styles to an older map.

    pane_mark_style accepts mark-labels-range-field as a public field expression
    and resolves its native qualified reference for min/max labels.

    For formatting best practices, read: read_resource('cwtwb://skills/formatting')
    """

    editor = get_editor()
    result = editor.configure_worksheet_style(
        worksheet_name=worksheet_name,
        background_color=background_color,
        hide_axes=hide_axes,
        hide_gridlines=hide_gridlines,
        hide_zeroline=hide_zeroline,
        hide_borders=hide_borders,
        hide_band_color=hide_band_color,
        hide_col_field_labels=hide_col_field_labels,
        hide_row_field_labels=hide_row_field_labels,
        hide_droplines=hide_droplines,
        hide_reflines=hide_reflines,
        hide_table_dividers=hide_table_dividers,
        disable_tooltip=disable_tooltip,
        pane_cell_style=pane_cell_style,
        pane_datalabel_style=pane_datalabel_style,
        pane_mark_style=pane_mark_style,
        pane_trendline_hidden=pane_trendline_hidden,
        label_formats=label_formats,
        cell_formats=cell_formats,
        header_formats=header_formats,
        table_formats=table_formats,
        legend_style=legend_style,
        axis_style=axis_style,
        map_style=map_style,
        color_style=color_style,
        pane_formats=pane_formats,
        size_style=size_style,
        gridline_style=gridline_style,
        hide_sort_controls=hide_sort_controls,
        animation_enabled=animation_enabled,
        animation_duration=animation_duration,
    )
    return result + _skill_hint("configure_worksheet_style")


@server.tool()
def configure_chart_recipe(
    worksheet_name: str,
    recipe_name: str,
    recipe_args: dict[str, str] | None = None,
    auto_ensure_prerequisites: bool = True,
) -> str:
    """Configure a showcase recipe chart through the shared recipe registry.

    For recipe chart patterns, read: read_resource('cwtwb://skills/chart_builder')
    """

    editor = get_editor()
    result = configure_chart_recipe_impl(
        editor,
        worksheet_name,
        recipe_name,
        recipe_args=recipe_args,
        auto_ensure_prerequisites=auto_ensure_prerequisites,
    )
    return result + _skill_hint("configure_chart_recipe")


@server.tool()
def set_mysql_connection(
    server: str,
    dbname: str,
    username: str,
    table_name: str,
    port: str = "3306",
) -> str:
    """Configure the workbook datasource to use a local MySQL connection."""

    editor = get_editor()
    return editor.set_mysql_connection(
        server=server,
        dbname=dbname,
        username=username,
        table_name=table_name,
        port=port,
    )


@server.tool()
def set_tableauserver_connection(
    server: str,
    dbname: str,
    username: str,
    table_name: str,
    directory: str = "/dataserver",
    port: str = "82",
) -> str:
    """Configure the workbook datasource to use a Tableau Server connection.

    This edits the workbook datasource connection only. It does not configure
    Tableau REST API/PAT credentials for validate_workbook_api, upload_workbook,
    or screenshot_workbook; pass env_path to those validation tools instead.
    """

    editor = get_editor()
    return editor.set_tableauserver_connection(
        server=server,
        dbname=dbname,
        username=username,
        table_name=table_name,
        directory=directory,
        port=port,
    )


@server.tool()
def set_excel_connection(
    filepath: str,
    sheet_name: str = "",
    fields: list[dict] | None = None,
    union_sheets: list[str] | None = None,
) -> str:
    """Connect one Excel sheet, or union_sheets with matching ordered headers."""

    editor = get_editor()
    if union_sheets is not None:
        return editor.set_excel_connection(
            filepath, sheet_name, fields, union_sheets=union_sheets
        )
    return editor.set_excel_connection(
        filepath=filepath,
        sheet_name=sheet_name,
        fields=fields,
    )


@server.tool()
def set_csv_connection(
    filepath: str,
    delimiter: str = "",
    charset: str = "utf-8-sig",
    fields: list[dict] | None = None,
) -> str:
    """Configure the workbook datasource to use a local CSV connection."""

    editor = get_editor()
    return editor.set_csv_connection(
        filepath=filepath,
        delimiter=delimiter,
        charset=charset,
        fields=fields,
    )


@server.tool()
def set_hyper_join_connection(
    filepath: str,
    left: str,
    right: str,
    conditions: list[dict],
    join_type: str = "inner",
    left_alias: str | None = None,
    right_alias: str | None = None,
    field_overrides: dict[str, dict[str, str]] | None = None,
) -> str:
    """Physically join two Extract tables in one Hyper file (inner or left).

    Supply conditions as {left, op, right} field comparisons, ANDed together.
    Operators: =, <>, >, >=, <, <=. For date fields left_if_null or
    right_if_null may be "today". Use distinct aliases for self-joins.
    """
    return get_editor().set_hyper_join_connection(
        filepath, left, right, conditions, join_type=join_type,
        left_alias=left_alias, right_alias=right_alias, field_overrides=field_overrides,
    )


@server.tool()
def set_hyper_connection(
    filepath: str,
    table_name: str = "Extract",
    tables: list[dict] | None = None,
    relationships: list[dict] | None = None,
    field_overrides: dict[str, dict[str, str]] | None = None,
) -> str:
    """Configure Hyper with optional field overrides and equality-only logical relationships."""

    editor = get_editor()
    return editor.set_hyper_connection(
        filepath=filepath,
        table_name=table_name,
        tables=tables,
        relationships=relationships,
        field_overrides=field_overrides,
    )


@server.tool()
def add_dashboard(
    dashboard_name: str,
    worksheet_names: list[str],
    width: int = 1200,
    height: int = 800,
    layout: str | dict = "auto",
) -> str:
    """Create a dashboard combining multiple worksheets. For ranges, add sizing_mode=range, min_width and min_height to layout. Width and height are upper bounds.

    Recommended workflow for complex dashboards:
    1. Call list_worksheets to lock worksheet names
    2. Design layout with the user (KPI row, main chart, detail views, filters)
    3. Call generate_layout_json to save the layout as a JSON or YAML file
    4. Call add_dashboard with layout=<layout_file_path>

    Layout options:
    - str (file path): Path to JSON or YAML layout file (recommended for complex layouts)
    - dict: Custom declarative layout tree passed inline
      Native set control (mode dropdown or checkdropdown): {"type": "set_control", "field": "Set name", "worksheet": "View", "mode": "dropdown"}
      Native Web Page: {"type": "web", "url": "https://example.org"}
      Packaged PNG/JPEG: {"type": "bitmap", "data_base64": "..."} (save .twbx)
        Image navigation: {"type": "navigation_button", "target_dashboard": "Home", "data_base64": "...", "tooltip_text": "Home"} (.twbx)
    - "auto" (default): Simple vertical fallback — use layout dict or layout file for mixed layouts
    - "vertical": All worksheets stacked vertically
    - "horizontal": All worksheets side-by-side
    - "grid-2x2": 2x2 grid layout

    For dashboard design best practices, read: read_resource('cwtwb://skills/dashboard_designer')
    """

    editor = get_editor()
    result = editor.add_dashboard(
        dashboard_name=dashboard_name,
        width=width,
        height=height,
        layout=layout,
        worksheet_names=worksheet_names,
    )
    return result + _skill_hint("add_dashboard")


@server.tool()
def add_worksheet_extension(
    worksheet_name: str, manifest: dict, bindings: dict[str, list[str]], settings: dict | None = None,
) -> str:
    """Bind custom Viz Extension slots to fields already configured on a worksheet."""
    return get_editor().add_worksheet_extension(worksheet_name, manifest, bindings, settings)


@server.tool()
def add_dashboard_extension(
    dashboard_name: str, manifest: dict, settings: dict | None = None,
    x: int = 0, y: int = 0, width: int = 100000, height: int = 100000,
) -> str:
    """Add a native dashboard extension with structured manifest and settings."""
    return get_editor().add_dashboard_extension(
        dashboard_name, manifest, settings, x=x, y=y, width=width, height=height,
    )


@server.tool()
def configure_worksheet_time_series(
    worksheet_name: str, field: str, periods: int, period_type: str = "year",
    calculations_on_densified_marks: bool = True,
) -> str:
    """Extend a continuous date domain and allow calculations on added periods."""
    return get_editor().configure_worksheet_time_series(
        worksheet_name, field, periods, period_type, calculations_on_densified_marks,
    )


@server.tool()
def add_dashboard_action(
    dashboard_name: str,
    action_type: str,
    source_sheet: str = "",
    target_sheet: str = "",
    fields: list[str] | None = None,
    event_type: str = "on-select",
    caption: str = "",
    url: str = "",
    source_field: str = "",
    target_parameter: str = "",
    aggregation: str = "attr",
    clear_behavior: str = "keep-current",
    clear_value: str = "",
    field_mappings: dict[str, str] | None = None,
    source_sheets: list[str] | None = None,
    target_sheets: list[str] | None = None,
    target_dashboard: str = "",
    target_web_zone: str | None = None,
    single_select: bool = False,
    action_scope: str = "dashboard",
) -> str:
    """Add a filter, highlight, URL, navigation, or parameter dashboard action.

    For ``action_type="parameter"``, provide ``source_field``,
    ``target_parameter``, and a Tableau-serialized ``clear_value`` such as
    ``d:2026-02-12``, ``i:0``, or ``s:LROOT:All``.
    Filter actions support single_select and dashboard, worksheet, or
    datasource action_scope. Non-dashboard scope uses a single target sheet.
    For URL actions, ``target_web_zone`` selects an existing web layout node
    by its ``name`` on this dashboard, using Tableau's specific-zone routing.
    """

    editor = get_editor()
    return editor.add_dashboard_action(
        dashboard_name=dashboard_name,
        action_type=action_type,
        source_sheet=source_sheet,
        target_sheet=target_sheet,
        fields=fields,
        event_type=event_type,
        caption=caption,
        url=url,
        source_field=source_field,
        target_parameter=target_parameter,
        aggregation=aggregation,
        clear_behavior=clear_behavior,
        clear_value=clear_value,
        field_mappings=field_mappings,
        source_sheets=source_sheets,
        target_sheets=target_sheets,
        target_dashboard=target_dashboard,
        target_web_zone=target_web_zone,
        single_select=single_select,
        action_scope=action_scope,
    )


@server.tool()
def add_dashboard_set_action(
    dashboard_name: str,
    source_sheet: str,
    target_set: str,
    event_type: str = "on-hover",
    caption: str = "",
    clear_option: str = "exclude-all",
    single_select: Optional[bool] = None,
    selection_mode: Optional[str] = None,
) -> str:
    """Add a Set Action (edit-group-action) to a dashboard.

    The set fills with the marks under the pointer and clears when it leaves,
    enabling hover-driven labels and calculations.
    """

    editor = get_editor()
    return editor.add_dashboard_set_action(
        dashboard_name=dashboard_name,
        source_sheet=source_sheet,
        target_set=target_set,
        event_type=event_type,
        caption=caption,
        clear_option=clear_option,
        single_select=single_select,
        selection_mode=selection_mode,
    )


@server.tool()
def save_workbook(output_path: str) -> str:
    """Save the active workbook as a .twb or .twbx file. Use a .twbx extension to produce a
    packaged workbook (ZIP) that bundles the XML with any data extracts and
    images carried over from the source .twbx.

    This is the only default MCP tool that writes the active in-memory workbook
    to disk. After create_workbook/open_workbook plus worksheet/chart/dashboard
    edits, call save_workbook with the desired output_path to create the final
    .twb or .twbx file. validate_workbook and analyze_twb do not save files.
    """

    editor = get_editor()
    return editor.save(output_path)


# --- Layout tools ---


@server.tool()
def list_gallery_templates() -> str:
    """List packaged Gallery layouts and their explicit worksheet slots."""

    return json.dumps(
        [template.to_dict() for template in list_gallery_templates_impl()],
        ensure_ascii=False,
        indent=2,
    )


@server.tool()
def recommend_gallery_templates(
    kpi_count: int = 0,
    chart_count: int = 0,
    filter_count: int = 0,
    chart_types: list[str] | None = None,
    has_temporal_data: bool = False,
    has_geographic_data: bool = False,
    primary_intent: str = "",
    limit: int = 3,
) -> str:
    """Recommend compatible Gallery templates with scores and reasons."""

    requirements = DashboardRequirements(
        kpi_count=kpi_count,
        chart_count=chart_count,
        filter_count=filter_count,
        chart_types=tuple(chart_types or ()),
        has_temporal_data=has_temporal_data,
        has_geographic_data=has_geographic_data,
        primary_intent=primary_intent or None,
    )
    recommendations = recommend_gallery_templates_impl(requirements, limit=limit)
    return json.dumps(
        [recommendation.to_dict() for recommendation in recommendations],
        ensure_ascii=False,
        indent=2,
    )


@server.tool()
def generate_gallery_layout(
    template_name: str,
    worksheet_slots: dict[str, str | list[str]],
    output_path: str = "",
) -> str:
    """Bind exact worksheet names to a Gallery template and validate the layout DSL."""

    result = materialize_gallery_layout(
        template_name,
        worksheet_slots=worksheet_slots,
        output_path=output_path or None,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


@server.tool()
def generate_layout_json(
    output_path: str,
    layout_tree: dict,
    ascii_preview: str,
) -> str:
    """Generate and save a dashboard layout file.

    Recommended workflow:
    1. Call list_worksheets to get available worksheet names
    2. Design the layout with the user (show ASCII preview for confirmation)
    3. Call this tool to save the layout as a JSON or YAML file
    4. Call add_dashboard with layout=<this_file_path>

    The layout_tree uses the declarative container DSL:
    - {"type": "container", "direction": "vertical"|"horizontal", "children": [...]}
    - {"type": "worksheet", "name": "<worksheet_name>"}
    - Use "fixed_size" (int, pixels) for KPI rows and filter sidebars
    - Use "weight" (int, relative) for main analytical areas
    """

    try:
        if not isinstance(layout_tree, dict):
            return "Failed to generate layout JSON: layout_tree must be an object."

        path = write_dashboard_layout_file(
            output_path=output_path,
            layout_tree=layout_tree,
            ascii_preview=ascii_preview,
        )

        return (
            f"Layout file successfully written to: {path.absolute()}\n"
            f"You can now call `add_dashboard` and set the `layout` parameter to exactly this file path."
        )
    except ValueError as e:
        return (
            "Failed to generate layout JSON: layout_tree is not a supported add_dashboard layout DSL. "
            f"{str(e)}"
        )
    except Exception as e:
        return f"Failed to generate layout JSON: {str(e)}"


@server.tool()
def generate_layout_yaml(
    output_path: str,
    layout_tree: dict,
    ascii_preview: str,
) -> str:
    """Generate and save a dashboard layout YAML file.

    Recommended workflow:
    1. Call list_worksheets to get available worksheet names
    2. Design the layout with the user (show ASCII preview for confirmation)
    3. Call this tool to save the layout as a YAML file
    4. Call add_dashboard with layout=<this_file_path>

    The layout_tree uses the same declarative container DSL as generate_layout_json.
    """

    path = Path(output_path)
    if path.suffix.lower() not in {".yaml", ".yml"}:
        path = path.with_suffix(".yaml")
    return generate_layout_json(
        output_path=str(path),
        layout_tree=layout_tree,
        ascii_preview=ascii_preview,
    )


@server.tool()
def convert_workbook(input_path: str, output_path: str, force: bool = False) -> dict:
    """Convert TWB, TWBX, YAML or JSON by output suffix without an editor session.

    YAML/JSON contain an editable native XML tree, not a simplified chart DSL.
    Assets are copied alongside definitions; keep these files together. Unknown
    XML is retained. Only XML syntax is checked, not Tableau runtime behavior.
    The current editor session is not modified. Existing output requires force.
    """
    from ..conversion import convert_workbook as convert_file

    return convert_file(input_path, output_path, force=force)


# --- Migration tools ---


@server.tool()
def inspect_target_schema(target_source: str) -> str:
    """Inspect the first-sheet schema of a target Excel datasource."""

    path = Path(target_source)
    suffix = path.suffix.lower()
    if suffix not in (".xls", ".xlsx", ".xlsm", ".xlsb"):
        return f"Unsupported file type '{suffix}'. Only Excel files (.xls, .xlsx, .xlsm, .xlsb) are supported."

    try:
        return json.dumps(inspect_target_schema_impl(target_source), ensure_ascii=False, indent=2)
    except Exception as exc:
        return f"Unsupported or unreadable file: {exc}"


@server.tool()
def profile_twb_for_migration(
    file_path: str,
    scope: str = "workbook",
    target_source: str = "",
) -> str:
    """Profile workbook datasources and worksheet scope before migration."""

    return profile_twb_for_migration_json(
        file_path=file_path,
        scope=scope,
        target_source=target_source or None,
    )


@server.tool()
def propose_field_mapping(
    file_path: str,
    target_source: str,
    scope: str = "workbook",
    mapping_overrides: dict[str, str] | None = None,
) -> str:
    """Scan source and target schema and propose a field mapping."""

    return propose_field_mapping_json(
        file_path=file_path,
        target_source=target_source,
        scope=scope,
        mapping_overrides=mapping_overrides,
    )


@server.tool()
def preview_twb_migration(
    file_path: str,
    target_source: str,
    scope: str = "workbook",
    mapping_overrides: dict[str, str] | None = None,
) -> str:
    """Preview a workbook migration onto a target datasource."""

    return preview_twb_migration_json(
        file_path=file_path,
        target_source=target_source,
        scope=scope,
        mapping_overrides=mapping_overrides,
    )


@server.tool()
def apply_twb_migration(
    file_path: str,
    target_source: str,
    output_path: str,
    scope: str = "workbook",
    mapping_overrides: dict[str, str] | None = None,
) -> str:
    """Apply a workbook migration and write a migrated TWB plus reports."""

    return apply_twb_migration_json(
        file_path=file_path,
        target_source=target_source,
        scope=scope,
        mapping_overrides=mapping_overrides,
        output_path=output_path,
    )


def migrate_twb_guided(
    file_path: str,
    target_source: str,
    output_path: str = "",
    scope: str = "workbook",
    mapping_overrides: dict[str, str] | None = None,
    apply_if_no_blockers: bool = True,
) -> str:
    """Run the built-in migration workflow and pause for warning confirmation when needed."""

    return migrate_twb_guided_json(
        file_path=file_path,
        target_source=target_source,
        output_path=output_path or None,
        scope=scope,
        mapping_overrides=mapping_overrides,
        apply_if_no_blockers=apply_if_no_blockers,
    )


# --- Support tools ---


@server.tool()
def list_capabilities() -> str:
    """List cwtwb's declared capability boundary.

    This reports what workbook features/charts are supported by cwtwb. It does
    not enumerate callable MCP tools and should not be used to infer whether a
    tool like add_dashboard or save_workbook exists.
    """

    guardrails = [
        "Workflow guardrails:",
        "- This output is a capability catalog, not a list of callable MCP tools.",
        "- Recommended workbook flow: create_workbook/open_workbook -> list_fields -> add_worksheet/configure_chart -> add_dashboard -> save_workbook.",
        "- add_dashboard and save_workbook are default MCP tools. If they seem missing, refresh the MCP client session and uvx cache.",
        "- inspect_excel_connection is the read-only preview helper for multi-table Excel workbooks.",
    ]
    return "\n".join(guardrails) + "\n\n" + format_capability_catalog()


@server.tool()
def describe_capability(kind: str, name: str) -> str:
    """Describe one declared capability and its support tier."""

    return format_capability_detail(kind, name)


@server.tool()
def analyze_twb(file_path: str) -> str:
    """Analyze an existing TWB/TWBX file against cwtwb's declared capabilities.

    This tool requires a file_path that already exists on disk. It cannot
    analyze the active in-memory workbook directly and it does not save the
    current workbook. For a newly generated workbook, call save_workbook first,
    then pass that saved path to analyze_twb.
    """

    schema_note = (
        "Schema check: SKIPPED (analysis only). "
        "Important: analyze_twb reports capability fit, not loadability."
    )
    try:
        root = load_workbook_root(file_path)
        schema_result = validate_against_schema(root)
        if schema_result.valid:
            schema_note = "Schema check: PASS."
        else:
            schema_note = (
                f"Schema check: FAIL ({len(schema_result.errors)} error(s)). "
                "Important: capability analysis can still run on invalid workbooks."
            )
    except TWBValidationError as exc:
        schema_note = (
            "Schema check: FAIL (unable to parse workbook structure). "
            f"Details: {exc}"
        )

    report = analyze_workbook(file_path)
    return schema_note + "\n\n" + report.to_text() + "\n\n" + report.to_gap_text()


@server.tool()
def diff_template_gap(file_path: str) -> str:
    """Summarize the non-core capability gap of a TWB template."""

    report = analyze_workbook(file_path)
    return report.to_gap_text()


@server.tool()
def validate_workbook(file_path: Optional[str] = None) -> str:
    """Validate a workbook against the official Tableau TWB XSD schema.

    Checks whether the generated XML conforms to Tableau's published schema.
    This tool does not save or export the active workbook. If file_path is
    omitted, it validates the current in-memory workbook before save; if
    file_path is provided, it validates an existing .twb/.twbx file on disk.
    Call save_workbook when you need to write the workbook to a file.

    Args:
        file_path: Path to a .twb or .twbx file to validate. If omitted,
                   validates the currently open workbook (in memory, before save).

    Returns:
        PASS/FAIL summary with error details.
    """

    if file_path:
        p = Path(file_path)
        if not p.exists():
            return f"ERROR  File not found: {file_path}"

        try:
            root = load_workbook_root(p)
        except TWBValidationError as exc:
            return f"ERROR  {exc}"
        result = validate_against_schema(root)
    else:
        editor = get_editor()
        result = validate_against_schema(editor.root)

    result_text = result.to_text()
    if file_path:
        return result_text
    return (
        result_text
        + "\n\n"
        + "Note: validate_workbook only validates the in-memory workbook; it does not save files. "
        + "Use save_workbook(output_path=...) to write a .twb/.twbx file."
    )


@server.tool()
def inspect_excel_connection(file_path: str, sheet_name: str = "") -> str:
    """Preview how an Excel workbook will be interpreted before connection setup."""

    sheet_names = _list_excel_sheet_names(file_path)
    if not sheet_names:
        return json.dumps(
            {
                "file_path": file_path,
                "multi_table": False,
                "tables": [],
                "relationships": [],
                "note": "No readable sheets were found.",
            },
            ensure_ascii=False,
            indent=2,
        )

    ordered_sheet_names = sheet_names
    if sheet_name and sheet_name in sheet_names:
        ordered_sheet_names = [sheet_name] + [name for name in sheet_names if name != sheet_name]

    tables: list[dict] = []
    for index, candidate_sheet in enumerate(ordered_sheet_names):
        actual_sheet_name, rows = _read_excel_sheet_rows(file_path, sheet_name=candidate_sheet)
        if not rows:
            continue

        headers = _sanitize_headers(rows[0])
        value_rows = rows[1:]
        fields: list[dict] = []
        for ordinal, header in enumerate(headers):
            values = _column_values_from_rows(value_rows, ordinal)
            datatype = _infer_excel_datatype(header, values)
            role = _infer_external_role(header, datatype)
            fields.append(
                {
                    "name": header,
                    "ordinal": ordinal,
                    "datatype": datatype,
                    "role": role,
                    "field_type": _infer_external_field_type(role, datatype),
                    "semantic_role": infer_tableau_semantic_role(header),
                }
            )

        tables.append(
            {
                "name": actual_sheet_name,
                "grid_origin": _excel_grid_origin(rows),
                "outcome": "6" if len(rows) > 1 else "2",
                "row_count": max(len(rows) - 1, 0),
                "column_count": len(headers),
                "fields": fields,
            }
        )

    shared_name_counts = Counter(
        field["name"]
        for table in tables
        for field in table["fields"]
    )
    relationships: list[dict] = []
    if tables:
        primary = tables[0]
        primary_field_names = {field["name"] for field in primary["fields"]}
        for secondary in tables[1:]:
            shared_fields = [
                field["name"]
                for field in secondary["fields"]
                if field["name"] in primary_field_names and shared_name_counts[field["name"]] > 1
            ]
            if shared_fields:
                relationships.append(
                    {
                        "from_table": primary["name"],
                        "to_table": secondary["name"],
                        "shared_fields": shared_fields,
                    }
                )

    preview = {
        "file_path": file_path,
        "sheet_name_hint": sheet_name,
        "sheet_count": len(sheet_names),
        "multi_table": len(tables) > 1,
        "tables": tables,
        "relationships": relationships,
    }
    return json.dumps(preview, ensure_ascii=False, indent=2)



@server.tool()
def link_worksheet_filters(field: str, worksheet_names: list[str]) -> str:
    """Link matching categorical filters so one control filters all given sheets."""
    return get_editor().link_worksheet_filters(field, worksheet_names)


@server.tool()
def add_hyper_datasource(name: str, filepath: str, table_name: str = "Extract") -> str:
    """Add and activate another independent extracted data source."""
    return get_editor().add_hyper_datasource(name, filepath, table_name)


@server.tool()
def select_datasource(name: str) -> str:
    """Select the source for subsequent field and worksheet authoring."""
    return get_editor().select_datasource(name)


@server.tool()
def import_blended_field(alias: str, secondary_datasource: str, field: str) -> str:
    """Define a primary aggregate proxy for a secondary source field."""
    return get_editor().import_blended_field(alias, secondary_datasource, field)


@server.tool()
def configure_datasource_blend(worksheet_name: str, secondary_datasource: str,
                               link_fields: dict[str, str], secondary_fields: list) -> str:
    """Link independently aggregated sources in a worksheet without a join."""
    return get_editor().configure_datasource_blend(
        worksheet_name, secondary_datasource, link_fields, secondary_fields)


@server.tool()
def add_combined_set(
    set_name: str,
    set_names: list[str],
    operator: str = "union",
) -> str:
    """Combine same-grain native sets using union or intersection."""
    return get_editor().add_combined_set(set_name, set_names, operator=operator)


@server.tool()
def set_measure_name_aliases(worksheet_name: str, mapping: dict[str, str]) -> str:
    """Alias actual Measure Names members, including table calculation measures."""
    return get_editor().set_measure_name_aliases(worksheet_name, mapping)


@server.tool()
def enable_automatic_phone_layout(
    dashboard_name: str,
    worksheet_height: int = 280,
    worksheet_heights: dict[str, int | None] | None = None,
    *, text_replacements: dict[str, str] | None = None,
    titled_worksheets: list[str] | None = None,
) -> str:
    """Set phone-only text replacements, worksheet titles and heights. A null height omits the sheet."""
    options = {} if worksheet_heights is None else {"worksheet_heights": worksheet_heights}
    if text_replacements is not None:
        options["text_replacements"] = text_replacements
    if titled_worksheets is not None:
        options["titled_worksheets"] = titled_worksheets
    return get_editor().enable_automatic_phone_layout(dashboard_name, worksheet_height, **options)


@server.tool()
def copy_default_device_layout(dashboard_name: str, device_name: str = "Phone") -> str:
    """Preserve default geometry in a custom Phone/Tablet layout with shared IDs."""
    return get_editor().copy_default_device_layout(dashboard_name, device_name)


@server.tool()
def configure_custom_label(worksheet_name: str, runs: list[dict], pane_index: int = 0) -> str:
    """Set rich literal/field mark labels while preserving pane calculation context."""
    return get_editor().configure_custom_label(worksheet_name, runs, pane_index=pane_index)


@server.tool()
def add_background_image(
    x_field: str, y_field: str, data_base64: str, left: float, right: float,
    bottom: float, top: float, show_entire_image: bool = True,
) -> str:
    """Map inline image bytes to numeric fields and fixed coordinates with unlocked aspect ratio."""
    return get_editor().add_background_image(x_field, y_field, data_base64, left=left, right=right,
        bottom=bottom, top=top, show_entire_image=show_entire_image)


@server.tool()
def configure_density_palette(worksheet_name: str, palette: str, pane_index: int = 0) -> str:
    """Set a native density palette for a Heatmap pane in a layered chart."""
    return get_editor().configure_density_palette(worksheet_name, palette, pane_index=pane_index)


@server.tool()
def configure_custom_tooltip(worksheet_name: str, runs: list[dict], pane_index: int | None = None,
                             show_buttons: bool | None = None, layer_name: str | None = None) -> str:
    """Set text or embedded sheets on a pane (default 0) or a named native map layer."""
    opts = {} if show_buttons is None else {"show_buttons": show_buttons}
    if layer_name is not None:
        opts["layer_name"] = layer_name
    if pane_index is not None or layer_name is None:
        opts["pane_index"] = 0 if pane_index is None else pane_index
    return get_editor().configure_custom_tooltip(worksheet_name, runs, **opts)


@server.tool()
def add_dashboard_toggle_button(
    dashboard_name: str, target_worksheets: list[str] | None = None, caption_shown: str = "Hide",
    caption_hidden: str = "Show", initially_hidden: bool = False, position: dict | None = None,
    target_parameters: list[str] | None = None, use_default_icons: bool = False,
) -> str:
    """Show/hide a floating panel with Tableau icons or text captions."""
    opts = {} if use_default_icons is False else {"use_default_icons": use_default_icons}
    return get_editor().add_dashboard_toggle_button(dashboard_name, target_worksheets,
        caption_shown=caption_shown, caption_hidden=caption_hidden,
        initially_hidden=initially_hidden, position=position, target_parameters=target_parameters, **opts)
