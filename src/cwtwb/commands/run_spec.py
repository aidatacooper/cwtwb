from __future__ import annotations

from pathlib import Path
from typing import Any

from ..dashboards import write_dashboard_layout_file
from ..validator import load_workbook_root, validate_against_schema
from .common import emit, ensure_output_allowed, load_data_file, new_editor, open_editor


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _load_editor(spec: dict[str, Any]):
    if spec.get("input"):
        return open_editor(spec["input"])
    return new_editor(spec.get("template", ""))


def _apply_connection(editor, connection: dict[str, Any] | None) -> list[str]:
    if not connection:
        return []
    kind = connection.get("type")
    if kind == "excel":
        if "union_sheets" in connection:
            return [editor.set_excel_connection(
                connection["path"], sheet_name=connection.get("sheet", ""),
                fields=connection.get("fields"), union_sheets=connection["union_sheets"],
            )]
        return [editor.set_excel_connection(connection["path"], sheet_name=connection.get("sheet", ""), fields=connection.get("fields"))]
    if kind == "csv":
        return [editor.set_csv_connection(connection["path"], delimiter=connection.get("delimiter", ""), charset=connection.get("charset", "utf-8-sig"), fields=connection.get("fields"))]
    if kind == "hyper_join":
        options = {k: v for k, v in connection.items() if k not in ("type", "path")}
        unknown = set(options) - {
            "left", "right", "conditions", "join_type",
            "left_alias", "right_alias", "field_overrides",
        }
        if unknown:
            raise ValueError(f"Unsupported Hyper join options: {sorted(unknown)}")
        return [editor.set_hyper_join_connection(connection["path"], **options)]
    if kind == "hyper":
        unknown = set(connection) - {
            "type", "path", "table", "tables", "relationships", "field_overrides",
        }
        if unknown:
            raise ValueError(f"Unsupported Hyper connection options: {sorted(unknown)}")
        return [
            editor.set_hyper_connection(
                connection["path"],
                table_name=connection.get("table", "Extract"),
                tables=connection.get("tables"),
                relationships=connection.get("relationships"),
                field_overrides=connection.get("field_overrides"),
            )
        ]
    if kind == "mysql":
        return [editor.set_mysql_connection(server=connection["server"], dbname=connection["dbname"], username=connection["username"], table_name=connection["table"], port=str(connection.get("port", "3306")))]
    if kind == "tableauserver":
        return [editor.set_tableauserver_connection(server=connection["server"], dbname=connection["dbname"], username=connection["username"], table_name=connection["table"], directory=connection.get("directory", "/dataserver"), port=str(connection.get("port", "82")))]
    raise ValueError(f"Unsupported connection type: {kind}")


def _apply_parameters(editor, spec: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for item in _as_list(spec.get("parameters")):
        messages.append(editor.add_parameter(**item))
    return messages


def _apply_field_properties(editor, spec: dict[str, Any]) -> list[str]:
    messages = []
    for item in _as_list(spec.get("field_properties")):
        if "fiscal_year_start" in item:
            messages.append(editor.set_field_fiscal_year_start(item["field"], item["fiscal_year_start"]))
        if "image_role" in item:
            messages.append(editor.set_field_image_role(item["field"], item["image_role"]))
    for item in _as_list(spec.get("shape_palettes")):
        messages.append(editor.set_shape_palette(**item))
    for item in _as_list(spec.get("compound_color_palettes")):
        messages.append(editor.set_compound_color_palette(**item))
    return messages


def _apply_calculated_fields(editor, spec: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for item in _as_list(spec.get("calculated_fields")):
        field_name = item.get("name") or item.get("field_name")
        if not field_name:
            raise ValueError("calculated_fields entries require `name`.")
        messages.append(
            editor.add_calculated_field(
                field_name,
                item["formula"],
                item.get("datatype", "real"),
                role=item.get("role"),
                field_type=item.get("field_type"),
                table_calc=item.get("table_calc"),
                default_format=item.get("default_format", ""),
                internal_name=item.get("internal_name"),
            )
        )
    return messages


def _apply_sets(editor, spec: dict[str, Any]) -> list[str]:
    return [editor.add_set(**item) for item in _as_list(spec.get("sets"))]


def _apply_hierarchies(editor, spec: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for item in _as_list(spec.get("hierarchies")):
        name = item.get("name")
        fields = item.get("fields")
        if not name or not fields:
            raise ValueError("hierarchies entries require `name` and `fields`.")
        messages.append(editor.add_hierarchy(name, fields))
    return messages


def _apply_worksheets(editor, spec: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for item in _as_list(spec.get("worksheets")):
        name = item["name"]
        if name not in editor.list_worksheets():
            messages.append(editor.add_worksheet(name))
        if item.get("recipe"):
            from ..charts.showcase_recipes import configure_chart_recipe

            messages.append(
                configure_chart_recipe(
                    editor,
                    name,
                    item["recipe"],
                    recipe_args=item.get("recipe_args"),
                    auto_ensure_prerequisites=item.get("auto_ensure_prerequisites", True),
                )
            )
        elif item.get("layered"):
            messages.append(editor.configure_layered_chart(worksheet_name=name, **item["layered"]))
        elif item.get("dual_axis"):
            dual = item["dual_axis"]
            messages.append(editor.configure_dual_axis(worksheet_name=name, **dual))
        else:
            chart_kwargs = {
                key: value
                for key, value in item.items()
                if key
                in {
                    "columns",
                    "rows",
                    "color",
                    "size",
                    "label",
                    "label_extra",
                    "table_calc_overrides",
                    "detail",
                    "wedge_size",
                    "sort_descending",
                    "tooltip",
                    "filters",
                    "geographic_field",
                    "measure_values",
                    "separate_measure_domains",
                    "map_fields",
                    "mark_sizing_off",
                    "axis_fixed_range",
                    "customized_label",
                    "color_map",
                    "text_format",
                    "map_layers",
                    "map_layer_mode",
                    "map_partition",
                    "label_runs",
                    "label_param",
                }
            }
            messages.append(
                editor.configure_chart(
                    worksheet_name=name,
                    mark_type=item.get("mark", item.get("mark_type", "Automatic")),
                    **chart_kwargs,
                )
            )
        if item.get("style"):
            messages.append(editor.configure_worksheet_style(name, **item["style"]))
        if item.get("time_series"):
            messages.append(editor.configure_worksheet_time_series(name, **item["time_series"]))
        if item.get("measure_name_aliases"):
            messages.append(editor.set_measure_name_aliases(name, item["measure_name_aliases"]))
        if item.get("domain_completion"):
            options = item["domain_completion"]
            if options is True:
                options = {}
            messages.append(editor.enable_domain_completion(name, **options))
        if "domain_range" in item:
            messages.append(editor.configure_worksheet_domain_range(name, item["domain_range"]))
        if item.get("subtotals"):
            messages.append(editor.configure_subtotals(name, **item["subtotals"]))
        for sort in _as_list(item.get("manual_sorts")):
            messages.append(editor.set_manual_sort(name, **sort))
        if "total_position" in item:
            messages.append(editor.set_total_position(name, **item["total_position"]))
        for blend in _as_list(item.get("blends")):
            messages.append(editor.configure_datasource_blend(name, **blend))
        for label in _as_list(item.get("custom_labels")):
            messages.append(editor.configure_custom_label(name, **label))
        if "title_runs" in item:
            messages.append(editor.set_worksheet_rich_title(name, item["title_runs"]))
        if "viz_extension" in item:
            messages.append(editor.add_worksheet_extension(name, **item["viz_extension"]))
        for band in _as_list(item.get("reference_bands")):
            messages.append(editor.add_reference_band(name, **band))
        for band in _as_list(item.get("percentage_bands")):
            messages.append(editor.add_percentage_band(name, **band))
    return messages


def _apply_dashboards(editor, spec: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    dashboard_specs = []
    if spec.get("dashboard"):
        dashboard_specs.append(spec["dashboard"])
    dashboard_specs.extend(_as_list(spec.get("dashboards")))
    for item in dashboard_specs:
        layout = item.get("layout", "auto")
        if isinstance(layout, dict) and item.get("layout_output"):
            layout = str(write_dashboard_layout_file(item["layout_output"], layout, item.get("ascii_preview", "")))
        messages.append(
            editor.add_dashboard(
                dashboard_name=item["name"],
                worksheet_names=item["worksheets"],
                width=item.get("width", 1200),
                height=item.get("height", 800),
                layout=layout,
            )
        )
        for action in _as_list(item.get("actions")):
            messages.append(editor.add_dashboard_action(dashboard_name=item["name"], **action))
        for selection in _as_list(item.get("mark_selections")):
            messages.append(editor.set_dashboard_mark_selection(item["name"], **selection))
        for viewport in _as_list(item.get("map_viewports")):
            messages.append(editor.bind_map_viewport_parameter(item["name"], **viewport))
        for extension in _as_list(item.get("extensions")):
            messages.append(editor.add_dashboard_extension(item["name"], **extension))
        for initial in _as_list(item.get("filter_action_initializations")):
            messages.append(editor.initialize_dashboard_filter_action(item["name"], **initial))
        if item.get("automatic_phone_layout"):
            options = item["automatic_phone_layout"]
            messages.append(editor.enable_automatic_phone_layout(
                item["name"], **(options if isinstance(options, dict) else {})))
        for device_name in _as_list(item.get("copy_default_device_layouts")):
            messages.append(editor.copy_default_device_layout(item["name"], device_name))
    return messages


def run(args: Any) -> int:
    spec = load_data_file(args.spec)
    if not isinstance(spec, dict):
        raise ValueError("Spec root must be an object.")
    if "format" in spec or "format_version" in spec:
        from ..conversion import convert_workbook, read_workbook

        if args.validate:
            raise ValueError("Native conversion does not run Tableau validation. Run `cwtwb validate` on the output separately.")
        if args.dry_run:
            read_workbook(args.spec)
            emit({"spec": str(args.spec), "status": "dry-run-ok"}, as_json=args.json)
            return 0
        if not args.out:
            raise ValueError("Native workbook definitions require --out.")
        emit(convert_workbook(args.spec, args.out, force=args.force), as_json=args.json)
        return 0
    if args.dry_run:
        emit({"spec": str(args.spec), "status": "dry-run-ok", "planned_output": spec.get("output")}, as_json=args.json)
        return 0
    output = args.out or spec.get("output")
    if not output:
        raise ValueError("Spec requires `output`, or pass --out.")
    output_path = ensure_output_allowed(output, force=args.force)
    editor = _load_editor(spec)
    messages: list[str] = []
    if spec.get("clear_worksheets"):
        editor.clear_worksheets()
        messages.append("Cleared worksheets")
    messages.extend(_apply_connection(editor, spec.get("connection")))
    if spec.get("parameter_fields"):
        messages.extend(_apply_calculated_fields(editor, {"calculated_fields": spec["parameter_fields"]}))
    messages.extend(_apply_parameters(editor, spec))
    messages.extend(_apply_calculated_fields(editor, spec))
    messages.extend(_apply_sets(editor, spec))
    messages.extend(_apply_field_properties(editor, spec))
    messages.extend(_apply_hierarchies(editor, spec))
    messages.extend(_apply_worksheets(editor, spec))
    messages.extend(_apply_dashboards(editor, spec))
    messages.append(
        editor.save(
            output_path,
            validate=False if args.no_save_validation else spec.get("save_validate", True),
        )
    )
    validation_payload = None
    if spec.get("validate", False) or args.validate:
        root = load_workbook_root(output_path)
        result = validate_against_schema(root)
        validation_payload = {
            "valid": result.valid,
            "schema_available": result.schema_available,
            "schema_version": result.schema_version,
            "errors": result.errors,
            "compatibility_warnings": result.compatibility_warnings,
        }
        messages.append(result.to_text())
    payload = {
        "spec": str(Path(args.spec)),
        "output": str(output_path),
        "messages": messages,
        "validation": validation_payload,
    }
    emit(payload if args.json else "\n".join(messages), as_json=args.json)
    return 0
