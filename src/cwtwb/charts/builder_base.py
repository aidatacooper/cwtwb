"""Base chart builder — shared XML mutation helpers for all chart types.

Every concrete builder (BasicChartBuilder, DualAxisChartBuilder, etc.)
inherits from BaseChartBuilder.  The base class does three things:

1. Stores references to editor internals (root lxml tree, field_registry,
   _datasource element, _parameters dict) so subclasses don't have to.

2. Provides shared XML helpers used by all builders:
   - _gather_expressions()          — collects all field expressions from chart args
   - _parse_and_prepare_instances() — resolves each expression via FieldRegistry
                                      into a ColumnInstance (internal TWB name)
   - _setup_datasource_dependencies() — writes <datasource-dependencies> into the
                                        <view> element (required for each worksheet)
   - _setup_pane()                  — writes <mark>, <encodings>, <style> into a pane
   - _add_filters()                 — writes categorical / quantitative / Top-N filters
   - _build_rich_label()            — writes <customized-label> rich-text runs
   - _add_shelf_sort()              — writes <shelf-sorts> for descending sort by measure

3. Declares the abstract build() contract:
   Subclasses must override build() and return the worksheet_name string.
   build() is the only public entry point called by the dispatcher.

XML structure written by builders (inside editor.root):
  <workbook>
    <worksheets>
      <worksheet name="...">
        <table>
          <view>
            <datasource-dependencies datasource="...">...</datasource-dependencies>
            <filter .../>
            <aggregation value="true"/>
          </view>
          <pane id="1">
            <mark class="Bar"/>
            <encodings>
              <color column="[ds].[instance]"/>
              <text  column="..."/>
            </encodings>
            <style>...</style>
          </pane>
          <rows>(dim / SUM(measure))</rows>
          <cols>YEAR(date)</cols>
        </table>
      </worksheet>
    </worksheets>
  </workbook>
"""

from __future__ import annotations

import copy
import logging
import re
from dataclasses import replace as dataclass_replace
from typing import Optional, Union

from lxml import etree

from ..field_registry import (
    ColumnInstance,
    FieldRegistry,
    _AGGREGATE_FUNCTION_RE,
    _DERIVATION_ABBR,
    _EXPR_RE,
    _TEMPORAL_DERIVATIONS,
)
from .helpers import _get_or_create_table_style

logger = logging.getLogger(__name__)


class BaseChartBuilder:
    """Abstract base chart builder class."""

    def __init__(self, editor) -> None:
        """Initialize the builder using the editor context."""
        self.editor = editor
        # Access editor components for ease of use
        self.root = editor.root
        self.field_registry: FieldRegistry = editor.field_registry
        self._datasource = editor._datasource
        self._parameters = editor._parameters

    def build(self) -> str:
        """Orchestrates the chart creation. Must be implemented by subclasses."""
        raise NotImplementedError("Subclasses must implement build().")

    @staticmethod
    def _format_filter_value(value, column_instance=None) -> str:
        """Format a filter member value for Tableau XML.

        Boolean and discrete date-part values are written unquoted. Other
        values retain the existing categorical string serialization.
        """
        if value is None or value == "%null%":
            return "%null%"
        if column_instance is not None and column_instance.derivation in _TEMPORAL_DERIVATIONS:
            # Discrete date parts have numeric domains even when the source
            # column is a date. Quoted years are rejected by Tableau Cloud.
            # MY (month-year, e.g. 202510) is a date part too: quoting it makes
            # Tableau match no members and the view renders empty.
            return str(int(value))
        s = str(value).strip().lower()
        if s in ("true", "false"):
            return s
        return f'"{value}"'

    def _format_palette_value(self, value, column_instance: ColumnInstance) -> str:
        """Serialize palette buckets using the color field's Tableau datatype."""
        if value is None or value == "%null%":
            return "%null%"
        field = self.field_registry._find_field(column_instance.column_local_name)
        if field.datatype == "boolean" or field.calculation_class == "set":
            return str(value).strip().lower()
        if column_instance.derivation in _TEMPORAL_DERIVATIONS or field.datatype in {"integer", "real"}:
            from decimal import Decimal, InvalidOperation
            try:
                number = Decimal(str(value))
            except InvalidOperation as exc:
                raise ValueError(f"Numeric palette member must be a number: {value}") from exc
            if not number.is_finite():
                raise ValueError(f"Numeric palette member must be finite: {value}")
            return str(value).strip()
        return f'"{value}"'

    def _gather_expressions(self, columns, rows, color, size, label, detail, wedge_size, sort_descending, tooltip, filters, geographic_field, measure_values) -> list[str]:
        """Collect all field expressions needed for dependencies and encodings."""
        all_exprs: list[str] = []
        all_exprs.extend(columns or [])
        all_exprs.extend(rows or [])
        for enc in (color, size, label, detail, wedge_size, sort_descending):
            if enc:
                all_exprs.append(enc)
        if tooltip:
            if isinstance(tooltip, str):
                all_exprs.append(tooltip)
            else:
                all_exprs.extend(tooltip)
        if filters:
            for f in filters:
                if "column" in f:
                    all_exprs.append(f["column"])
                if "by" in f:
                    all_exprs.append(f["by"])
        if geographic_field:
            all_exprs.append(geographic_field)
        if measure_values:
            for mv_expr in measure_values:
                if mv_expr not in all_exprs:
                    all_exprs.append(mv_expr)
        return all_exprs

    def _parse_and_prepare_instances(self, all_exprs: list[str], filters: Optional[list[dict]]) -> dict[str, ColumnInstance]:
        """Parse expressions into ColumnInstances and normalize filter-side types."""
        instances: dict[str, ColumnInstance] = {}
        for expr in all_exprs:
            virtual = self._virtual_instance(expr)
            if virtual is not None:
                instances[expr] = virtual
                continue
            normalized_expr = self.field_registry.default_view_expression(expr)
            ci = self.field_registry.parse_expression(normalized_expr)
            instances[expr] = ci
            instances[normalized_expr] = ci
        if filters:
            for f in filters:
                if f.get("type") == "quantitative" and f["column"] in instances:
                    expr = f["column"]
                    ci = instances[expr]
                    # A bounded filter on a bare date field represents an exact
                    # date range. The normal view default for date fields is
                    # MONTH(...), which Tableau rejects when the bounds are
                    # literal dates. Bind the filter to continuous exact dates.
                    has_range = "min" in f or "max" in f
                    is_bare_expression = _EXPR_RE.match(str(expr).strip()) is None
                    if has_range and is_bare_expression and ci.derivation in _TEMPORAL_DERIVATIONS:
                        ci = self.field_registry.parse_expression(f"DAYTRUNC({expr})")
                    new_inst_name = ci.instance_name
                    if new_inst_name.endswith(":nk]"):
                        new_inst_name = new_inst_name[:-4] + ":qk]"
                    instances[expr] = dataclass_replace(ci, ci_type="quantitative", instance_name=new_inst_name)
        return instances

    def _instance_for_expression(
        self,
        instances: dict[str, ColumnInstance],
        expr: Optional[str],
    ) -> ColumnInstance | None:
        """Resolve a field expression using the normalized chart binding rules."""

        text = str(expr or "").strip()
        if not text:
            return None
        ci = instances.get(text)
        if ci is not None:
            return ci
        normalized = self.field_registry.default_view_expression(text)
        if normalized != text:
            return instances.get(normalized)
        return None

    def _virtual_instance(self, expr: Optional[str]) -> ColumnInstance | None:
        """Resolve Tableau's virtual Measure Names / Multiple Values fields.

        These are not physical datasource columns.  Treating them as ordinary
        fields registers a bogus ``[Measure Names]`` column and emits an
        encoding Tableau cannot resolve, which renders the worksheet blank.
        """

        text = str(expr or "").strip().strip("[]")
        if text in {":Measure Names", "Measure Names"}:
            return ColumnInstance(
                column_local_name="[:Measure Names]",
                derivation="None",
                instance_name="[:Measure Names]",
                ci_type="nominal",
                is_direct=True,
            )
        if text in {"Multiple Values", "Measure Values"}:
            return ColumnInstance(
                column_local_name="[Multiple Values]",
                derivation="None",
                instance_name="[Multiple Values]",
                ci_type="quantitative",
                is_direct=True,
            )
        return None

    def _tooltip_instance_for_expression(self, expr: Optional[str]) -> Optional[ColumnInstance]:
        """Resolve a field expression to the ColumnInstance Tableau writes on the
        Tooltip encoding shelf.

        Tooltip encodings always aggregate the field:

        * Dimensions  → ``Attribute`` (``[attr:Field:nk]``)
        * Measures    → ``Sum``       (``[sum:Field:qk]``)

        These differ from ``parse_expression``'s defaults, which keep dimensions
        at ``None`` (``[none:...]``) and promote calculated measures to ``User``
        (``[usr:...]``).  Without this override, a tooltip on a bare dimension
        or calculated measure ends up pointing at an instance Tableau cannot
        resolve, so the tooltip value silently disappears.
        """
        text = str(expr or "").strip()
        if not text:
            return None
        # Honour explicit aggregations (SUM, AVG, ATTR, …) as written.
        if _EXPR_RE.match(text):
            return self.field_registry.parse_expression(text)
        try:
            fi = self.field_registry._find_field(text)
        except KeyError:
            return None
        if fi.calculation_class in {"categorical-bin", "set"}:
            return self.field_registry.parse_expression(text)
        parsed = self.field_registry.parse_expression(text)
        if parsed.derivation == "User":
            return parsed
        if (
            fi.is_calculated
            and fi.formula
            and _AGGREGATE_FUNCTION_RE.search(fi.formula)
        ):
            return self.field_registry.parse_expression(text)
        if fi.role == "dimension":
            target_deriv_xml = "Attribute"     # written into <column-instance derivation="…">
            target_deriv_key = "Attribute"    # key into _DERIVATION_ABBR
            ci_type = "nominal"
        else:
            target_deriv_xml = "Sum"
            target_deriv_key = "Sum"
            ci_type = "quantitative"
        abbr = _DERIVATION_ABBR[target_deriv_key]
        type_suffix = {"nominal": "nk", "quantitative": "qk", "ordinal": "ok"}[ci_type]
        return ColumnInstance(
            column_local_name=fi.local_name,
            derivation=target_deriv_xml,
            instance_name=f"[{abbr}:{fi.local_name.strip('[]')}:{type_suffix}]",
            ci_type=ci_type,
        )

    def _add_tooltip_instances(
        self,
        instances: dict[str, ColumnInstance],
        all_exprs: list[str],
        tooltip: Optional[Union[str, list[str]]],
    ) -> None:
        """Augment ``instances``/``all_exprs`` with tooltip-shelf instances.

        ``_setup_datasource_dependencies`` iterates over ``instances.items()``
        to emit ``<column-instance>`` entries, so any tooltip-specific instance
        must be added here *before* that pass runs.  Bare fields get a fresh
        instance (e.g. ``[attr:day:nk]`` for a dimension, ``[sum:Tip Ratio:qk]``
        for a calculated measure).  Explicit aggregations already produce the
        correct instance via ``parse_expression`` and need no augmentation.
        """
        if not tooltip:
            return
        tooltip_list = [tooltip] if isinstance(tooltip, str) else tooltip
        for tt in tooltip_list:
            tt_ci = self._tooltip_instance_for_expression(tt)
            if tt_ci is None:
                continue
            if tt_ci.instance_name in {ci.instance_name for ci in instances.values()}:
                continue
            key = f"__tooltip__:{tt}"
            if key in instances:
                continue
            instances[key] = tt_ci
            if key not in all_exprs:
                all_exprs.append(key)

    def _setup_datasource_dependencies(self, view: etree._Element, ds_name: str, instances: dict[str, ColumnInstance], all_exprs: list[str]) -> None:
        """Rewrite <datasource-dependencies> to include required columns and instances."""
        for old_dep in view.findall("datasource-dependencies"):
            view.remove(old_dep)
        deps = etree.Element("datasource-dependencies")
        deps.set("datasource", ds_name)
        agg = view.find("aggregation")
        if agg is not None:
            agg.addprevious(deps)
        else:
            view.append(deps)

        seen_columns: set[str] = set()
        seen_instances: set[str] = set()
        column_elements: list[etree._Element] = []
        instance_elements: list[etree._Element] = []

        for expr, ci in instances.items():
            if ci.column_local_name not in seen_columns:
                seen_columns.add(ci.column_local_name)
                if ci.column_local_name in {"[:Measure Names]", "[Multiple Values]"}:
                    # Virtual fields have no physical datasource column; Tableau
                    # resolves them from the view instance alone.
                    col_el = None
                    fi = None
                else:
                    try:
                        fi = self.field_registry._find_field(ci.column_local_name)
                    except (KeyError, ValueError):
                        fi = self.field_registry._find_field(expr.split("(")[-1].rstrip(")").strip() if "(" in expr else expr.strip())
                if fi is None:
                    col_el = None
                elif fi.calculation_class == "set":
                    col_el = None
                elif fi.is_calculated:
                    src_col = self._datasource.find(f"column[@name='{fi.local_name}']")
                    if src_col is not None:
                        col_el = copy.deepcopy(src_col)
                    else:
                        col_el = etree.Element("column")
                        col_el.set("datatype", fi.datatype)
                        col_el.set("name", fi.local_name)
                        col_el.set("role", fi.role)
                        col_el.set("type", fi.field_type)
                else:
                    col_el = etree.Element("column")
                    col_el.set("datatype", fi.datatype)
                    col_el.set("name", fi.local_name)
                    col_el.set("role", fi.role)
                    col_el.set("type", fi.field_type)
                    src_col = self._datasource.find(f"column[@name='{fi.local_name}']")
                    if src_col is not None:
                        for attribute in ("semantic-role", "fiscal-year-start"):
                            if src_col.get(attribute):
                                col_el.set(attribute, src_col.get(attribute))
                if col_el is not None:
                    column_elements.append(col_el)
            if not ci.is_direct and ci.instance_name not in seen_instances:
                seen_instances.add(ci.instance_name)
                ci_el = etree.Element("column-instance")
                ci_el.set("column", ci.column_local_name)
                ci_el.set("derivation", ci.derivation)
                ci_el.set("name", ci.instance_name)
                ci_el.set("pivot", ci.pivot)
                ci_el.set("type", ci.ci_type)
                # Tableau repeats table-calculation metadata on each worksheet
                # column-instance. Preserve the authored direction and nested
                # dependencies instead of guessing a hard-coded direction.
                src_calc = self._datasource.find(f"column[@name='{ci.column_local_name}']/calculation")
                if src_calc is not None and src_calc.find("table-calc") is not None:
                    self._add_table_calculation_metadata(ci_el, src_calc, ds_name)
                if ci.running_percent_order:
                    if not any(other.instance_name == ci.running_percent_order for other in instances.values()):
                        raise ValueError("RUNNINGPERCENT addressing dimension must be bound in the view")
                    order = self.field_registry.resolve_full_reference(ci.running_percent_order)
                    settings = {"ordering-type": "Field", "ordering-field": order}
                    etree.SubElement(ci_el, "table-calc", type="CumTotal", aggregation="Sum", **settings)
                    etree.SubElement(ci_el, "table-calc", type="PctTotal", **settings)
                instance_elements.append(ci_el)

        for el in sorted(column_elements, key=lambda e: e.get("name", "")):
            deps.append(el)
        for el in sorted(instance_elements, key=lambda e: e.get("name", "")):
            deps.append(el)

        _re = re
        dependency_queue = list(column_elements)
        dependency_index = 0
        while dependency_index < len(dependency_queue):
            col_el = dependency_queue[dependency_index]
            dependency_index += 1
            calc_el = col_el.find("calculation")
            if calc_el is None:
                continue
            formula = calc_el.get("formula", "")
            # Parameter references belong to their own datasource, including
            # public custom internal names. Do not invent physical dependencies
            # from the second token of a qualified parameter reference.
            data_formula = _re.sub(r"\[Parameters\]\.\[[^\]]+\]", "", formula)
            referenced_names = _re.findall(r"\[([^\]]+)\]", data_formula)
            source_column = calc_el.get("column", "")
            if source_column.startswith("[") and source_column.endswith("]"):
                referenced_names.append(source_column[1:-1])
            for ref_name in referenced_names:
                local_ref = f"[{ref_name}]"
                if local_ref in seen_columns:
                    continue
                raw_col = self._datasource.find(f"column[@name='{local_ref}']")
                if raw_col is None:
                    for mr in self._datasource.findall(".//metadata-record[@class='column']"):
                        rn = mr.findtext("remote-name", "")
                        ln = mr.findtext("local-name", "")
                        if rn == ref_name or ln == local_ref:
                            raw_col = self._datasource.find(f"column[@name='{ln}']")
                            if raw_col is not None:
                                local_ref = ln
                            break
                dependency_info = next(
                    (
                        field_info
                        for field_info in self.field_registry._fields.values()
                        if field_info.local_name == local_ref
                    ),
                    None,
                )
                if dependency_info is not None and dependency_info.calculation_class == "set":
                    # Set formulas resolve through datasource groups, never a
                    # fabricated physical column in worksheet dependencies.
                    if self._datasource.find(f"group[@name='{local_ref}']") is None:
                        raise ValueError(f"No datasource set group for {local_ref}")
                    seen_columns.add(local_ref)
                    continue
                if (
                    (raw_col is not None or dependency_info is not None)
                    and local_ref not in seen_columns
                ):
                    seen_columns.add(local_ref)
                    if raw_col is not None:
                        dep_col = copy.deepcopy(raw_col)
                    else:
                        dep_col = etree.Element("column")
                        dep_col.set("datatype", dependency_info.datatype)
                        dep_col.set("name", local_ref)
                        dep_col.set("role", dependency_info.role)
                        dep_col.set("type", dependency_info.field_type)
                    first_ci = deps.find("column-instance")
                    if first_ci is not None:
                        first_ci.addprevious(dep_col)
                    else:
                        deps.append(dep_col)
                    dependency_queue.append(dep_col)
                        
        self._add_calculated_field_deps(view, ds_name, all_exprs)
        if self._parameters:
            self.editor._add_parameter_deps(view)

    def _add_table_calculation_metadata(
        self,
        column_instance: etree._Element,
        source_calculation: etree._Element,
        datasource_name: str,
    ) -> None:
        """Copy table-calc metadata and declare nested table-calc dependencies."""

        seen: set[tuple[tuple[str, str], ...]] = set()

        def append(attrs: dict[str, str]) -> None:
            key = tuple(sorted(attrs.items()))
            if key in seen:
                return
            seen.add(key)
            etree.SubElement(column_instance, "table-calc", attrs)

        for table_calc in source_calculation.findall("table-calc"):
            append(dict(table_calc.attrib))

        visited_fields: set[str] = set()

        def add_dependencies(calculation: etree._Element) -> None:
            formula = calculation.get("formula", "")
            for token in re.findall(r"\[([^\]]+)\]", formula):
                local_name = f"[{token}]"
                if local_name in visited_fields:
                    continue
                visited_fields.add(local_name)
                source_column = self._datasource.find(f"column[@name='{local_name}']")
                if source_column is None:
                    continue
                nested_calculation = source_column.find("calculation")
                if nested_calculation is None:
                    continue
                for nested_table_calc in nested_calculation.findall("table-calc"):
                    attrs = dict(nested_table_calc.attrib)
                    attrs["field"] = f"[{datasource_name}].{local_name}"
                    append(attrs)
                add_dependencies(nested_calculation)

        add_dependencies(source_calculation)

    def _apply_table_calc_overrides(
        self,
        view: etree._Element,
        instances: dict[str, ColumnInstance],
        ds_name: str,
        overrides: Optional[dict[str, list[dict]]],
    ) -> None:
        """Apply explicit table-calculation addressing to ordinary charts."""
        if not overrides:
            return
        dependencies = view.find(
            f"datasource-dependencies[@datasource='{ds_name}']"
        )
        if dependencies is None:
            return
        for expression, specifications in overrides.items():
            instance = self._instance_for_expression(instances, expression)
            if instance is None:
                raise ValueError(
                    f"Could not resolve table-calc override field: {expression}"
                )
            column_instance = dependencies.find(
                f"column-instance[@name='{instance.instance_name}']"
            )
            if column_instance is None:
                raise ValueError(
                    f"Missing column instance for table-calc override: {expression}"
                )
            # ``table-calc`` children with a ``field`` attribute are nested
            # dependency metadata auto-generated from the calculated field's
            # referenced fields (e.g. ``field="[ds].[Calculation_...]"``).
            # When the override supplies only the instance's own addressing
            # (no ``field`` entries) the auto nested dependencies must survive;
            # dropping them collapses cumulative/window calculations (observed
            # as a curve pinned to 100%). If the caller does supply explicit
            # ``field`` entries, they are authoritative and replace the
            # auto-generated set.
            caller_provides_nested = any(
                "field" in specification for specification in specifications
            )
            nested_metadata = [
                old
                for old in column_instance.findall("table-calc")
                if old.get("field")
            ]
            if not caller_provides_nested:
                first_nested = nested_metadata[0] if nested_metadata else None
            else:
                first_nested = None
            for old in list(column_instance.findall("table-calc")):
                if old.get("field") and not caller_provides_nested:
                    continue
                column_instance.remove(old)
            def column_reference(expression) -> str:
                if isinstance(expression, dict):
                    parsed = self.field_registry.parse_expression(expression["field"])
                    if expression["reference"] == "instance":
                        bound = self._instance_for_expression(instances, expression["field"])
                        if bound is None:
                            raise ValueError("Table-calc instance reference must identify a bound field")
                        reference = bound.instance_name
                    else:
                        reference = parsed.column_local_name
                    return f"[{ds_name}].{reference}"
                parsed = self.field_registry.parse_expression(expression)
                reference = parsed.instance_name if parsed.derivation in {"InOut", *_TEMPORAL_DERIVATIONS, "Day-Trunc", "Week-Trunc", "Month-Trunc", "Quarter-Trunc", "Year-Trunc"} else parsed.column_local_name
                return f"[{ds_name}].{reference}"

            for specification in specifications:
                attributes: dict[str, str] = {}
                for key, value in specification.items():
                    xml_key = key.replace("_", "-")
                    if xml_key in ("order", "sort"):
                        continue
                    if xml_key in ("field", "level-break", "level-address"):
                        attributes[xml_key] = column_reference(value)
                    elif xml_key == "ordering-field":
                        ordering_instance = self._instance_for_expression(instances, str(value))
                        if ordering_instance is None:
                            raise ValueError(f"Could not resolve table-calc ordering field: {value}")
                        reference = ordering_instance.column_local_name if ordering_instance.derivation == "None" else ordering_instance.instance_name
                        attributes[xml_key] = self.field_registry.resolve_full_reference(reference)
                    else:
                        if isinstance(value, (dict, list)):
                            raise ValueError(f"Table-calc attribute {key} must be a scalar")
                        attributes[xml_key] = str(value)
                order = specification.get("order", [])
                if not isinstance(order, list) or any(not isinstance(field, (str, dict)) for field in order):
                    raise ValueError("Table-calc order must be a list of field expressions")
                sort = specification.get("sort")
                sort_attributes = None
                if sort is not None:
                    if not isinstance(sort, dict) or set(sort) != {"direction", "using"}:
                        raise ValueError("Table-calc sort requires direction and using")
                    direction = str(sort["direction"]).upper()
                    if direction not in ("ASC", "DESC"):
                        raise ValueError("Table-calc sort direction must be ASC or DESC")
                    sort_instance = self._instance_for_expression(instances, sort["using"])
                    if sort_instance is None:
                        raise ValueError(f"Could not resolve table-calc sort field: {sort['using']}")
                    sort_attributes = {"direction": direction, "using": self.field_registry.resolve_full_reference(sort_instance.instance_name)}
                table_calc = etree.Element("table-calc", attributes)
                if first_nested is not None:
                    first_nested.addprevious(table_calc)
                else:
                    column_instance.append(table_calc)
                for field in order:
                    etree.SubElement(table_calc, "order", field=column_reference(field))
                if sort_attributes is not None:
                    etree.SubElement(table_calc, "sort", sort_attributes)

    def _add_calculated_field_deps(self, view: etree._Element, ds_name: str, all_exprs: list[str]) -> None:
        """Ensure calculated fields are present in dependency blocks when needed."""
        deps = view.find(f"datasource-dependencies[@datasource='{ds_name}']")
        if deps is None:
            return
        for fi_name, fi in self.field_registry._fields.items():
            if not fi.is_calculated:
                continue
            existing = deps.find(f"column-instance[@column='{fi.local_name}']")
            if existing is not None:
                existing_col = deps.find(f"column[@name='{fi.local_name}']")
                if existing_col is None:
                    src_col = self._datasource.find(f"column[@name='{fi.local_name}']")
                    if src_col is not None:
                        col_copy = copy.deepcopy(src_col)
                        first_ci = deps.find("column-instance")
                        if first_ci is not None:
                            first_ci.addprevious(col_copy)
                        else:
                            deps.append(col_copy)

    def _get_or_create_pane(self, table: etree._Element, pane_id: Optional[int] = None) -> etree._Element:
        """Return an existing pane (optionally by id) or create one."""
        panes_el = table.find("panes")
        if panes_el is not None:
            if pane_id is not None:
                pane = panes_el.find(f"pane[@id='{pane_id}']")
                if pane is not None:
                    return pane
                pane = etree.SubElement(panes_el, "pane")
                pane.set("id", str(pane_id))
                return pane
            else:
                pane = panes_el.find("pane")
                if pane is not None:
                    return pane
                return etree.SubElement(panes_el, "pane")
        
        pane = table.find("pane")
        if pane is not None:
            return pane
        pane = etree.SubElement(table, "pane")
        return pane

    def _build_rich_label(
        self,
        pane: etree._Element,
        instances: dict[str, "ColumnInstance"],
        label_runs: list[dict],
    ) -> None:
        """Build a <customized-label> element from rich-text run specs.

        Each run dict may contain:
          text      – literal text (mutually exclusive with field)
          field     – field expression; resolves to full reference, wrapped in CDATA <ref>
          prefix    – literal prefix prepended before the CDATA field reference (default "")
          fontname  – font family string
          fontsize  – font size (int or str)
          fontcolor – hex color string, e.g. "#5a6dff"
          bold      – bool
          fontalignment – Tableau fontalignment value (default "2")
        """
        if not label_runs:
            return

        old_cl = pane.find("customized-label")
        if old_cl is not None:
            pane.remove(old_cl)

        cl = etree.Element("customized-label")
        pane_style = pane.find("style")
        if pane_style is not None:
            pane_style.addprevious(cl)
        else:
            pane.append(cl)

        ft = etree.SubElement(cl, "formatted-text")

        def _run_attrs(spec: dict) -> tuple:
            _S = object()
            fa = spec.get("fontalignment", _S)
            fa_val = str(fa) if fa is not _S and fa is not None else None
            return (
                "true" if spec.get("bold") else None,
                spec.get("fontcolor"),
                spec.get("fontname"),
                str(spec["fontsize"]) if spec.get("fontsize") is not None else None,
                fa_val,
            )

        def _resolve_run_text(spec: dict, *, bare_field: bool = False) -> str:
            if "param" in spec:
                param_info = self._parameters.get(spec["param"])
                if param_info:
                    internal = param_info["internal_name"]
                    prefix = spec.get("prefix", "")
                    if bare_field:
                        return f"{prefix}[Parameters].{internal}"
                    return f"{prefix}<[Parameters].{internal}>"
                return ""
            if "field" in spec:
                virtual = {"Measure Names": ":Measure Names", "Multiple Values": "Multiple Values"}
                if spec["field"] in virtual:
                    ref = f"[{self._datasource.get('name')}].[{virtual[spec['field']]}]"
                    return f"{spec.get('prefix', '')}{ref}" if bare_field else f"{spec.get('prefix', '')}<{ref}>"
                ci = self._instance_for_expression(instances, spec["field"])
                if ci:
                    full_ref = self.field_registry.resolve_full_reference(ci.instance_name)
                    prefix = spec.get("prefix", "")
                    if bare_field:
                        return f"{prefix}{full_ref}"
                    return f"{prefix}<{full_ref}>"
                return spec.get("text", "")
            if "text" in spec:
                text = spec["text"]
                return "\u00c6\n" if text == "\n" else text
            return ""

        def _delimited_by_literal_brackets(index: int) -> bool:
            """Return whether a field run is already wrapped by literal runs.

            Callers can spell the delimiters themselves as separate literal
            runs (``{"text": "<"}`` ... ``{"text": "> to goal"}``). In that
            case the generated ``<...>`` around the field reference would
            double-wrap it and render as ``<<value>>``. Detecting the adjacent
            literals lets the field run emit a bare reference so the caller's
            brackets form the native ``<[ref]>`` syntax exactly once.
            """
            if index == 0 or index + 1 >= len(label_runs):
                return False
            previous = label_runs[index - 1]
            following = label_runs[index + 1]
            if "field" in previous or "param" in previous:
                return False
            if "field" in following or "param" in following:
                return False
            before = str(previous.get("text", ""))
            after = str(following.get("text", ""))
            return before.rstrip().endswith("<") and after.lstrip().startswith(">")

        resolved: list[tuple[dict, str]] = []
        for index, spec in enumerate(label_runs):
            bare_field = (
                ("field" in spec or "param" in spec)
                and _delimited_by_literal_brackets(index)
            )
            text = _resolve_run_text(spec, bare_field=bare_field)
            if text:
                resolved.append((spec, text))

        merged: list[tuple[dict, list[str]]] = []
        for spec, text in resolved:
            is_separator = text == "\u00c6\n"
            if merged and not is_separator:
                prev_spec, prev_texts = merged[-1]
                prev_is_sep = len(prev_texts) == 1 and prev_texts[0] == "\u00c6\n"
                if not prev_is_sep and _run_attrs(spec) == _run_attrs(prev_spec):
                    merged[-1] = (prev_spec, prev_texts + [text])
                    continue
            merged.append((spec, [text]))

        for spec, texts in merged:
            r = etree.SubElement(ft, "run")
            _S = object()
            fontalignment = spec.get("fontalignment", _S)
            if fontalignment is not _S and fontalignment is not None:
                r.set("fontalignment", str(fontalignment))
            if spec.get("bold"):
                r.set("bold", "true")
            if spec.get("fontcolor"):
                r.set("fontcolor", spec["fontcolor"])
            if spec.get("fontname"):
                r.set("fontname", spec["fontname"])
            if spec.get("fontsize") is not None:
                r.set("fontsize", str(spec["fontsize"]))
            combined = "".join(texts)
            if "<" in combined:
                r.text = etree.CDATA(combined)
            else:
                r.text = combined
    def _ensure_mark_style(self, pane_style: etree._Element, mark_type: str, original_mark_type: str = None, show_labels: bool = False) -> None:
        """Ensure pane style has a mark rule with required default formats."""
        for sr in pane_style.findall("style-rule"):
            if sr.get("element") == "mark":
                return

        sr = etree.SubElement(pane_style, "style-rule")
        sr.set("element", "mark")
        style_mark_type = original_mark_type or mark_type

        if style_mark_type == "Pie":
            fmt = etree.SubElement(sr, "format")
            fmt.set("attr", "size")
            fmt.set("value", "1.8")
        elif style_mark_type in ("Tree Map", "Bubble Chart"):
            fmt = etree.SubElement(sr, "format")
            fmt.set("attr", "size")
            fmt.set("value", "2")

        fmt = etree.SubElement(sr, "format")
        fmt.set("attr", "mark-labels-show")
        fmt.set("value", "true" if show_labels else "false")
        fmt = etree.SubElement(sr, "format")
        fmt.set("attr", "mark-labels-cull")
        fmt.set("value", "true")

    def _setup_pane(self, pane: etree._Element, mark_type: str, original_mark_type: str, instances: dict[str, ColumnInstance], color: Optional[str], size: Optional[str], label: Optional[str], detail: Optional[str], wedge_size: Optional[str], tooltip: Optional[Union[str, list[str]]], is_map: bool, geographic_field: Optional[str], map_fields: Optional[list[str]], ds_name: str, *, pane_shelf_expressions: Optional[list[str]] = None) -> None:
        """Populate pane mark, encodings, tooltip, style, and map-specific XML."""
        # Validate mark class against the Tableau XSD enumeration before
        # writing it to <mark class="…"/>.  An unknown class would cause
        # Tableau to reject the workbook with a 'value not in enumeration'
        # error.  Aliases are resolved by normalize_chart_pattern in the
        # builder's build() method, so by the time we get here ``mark_type``
        # should already be a primitive class.  The whitelist assertion is a
        # safety net for direct callers of _setup_pane.
        from .dispatcher import TABLEAU_MARK_CLASSES
        if mark_type not in TABLEAU_MARK_CLASSES:
            raise ValueError(
                f"Invalid Tableau mark class {mark_type!r}.  "
                f"Must be one of {sorted(TABLEAU_MARK_CLASSES)}."
            )
        mark_el = pane.find("mark")
        if mark_el is not None:
            mark_el.set("class", mark_type)
        else:
            mark_el = etree.SubElement(pane, "mark")
            mark_el.set("class", mark_type)

        old_enc = pane.find("encodings")
        if old_enc is not None:
            pane.remove(old_enc)

        has_encodings = any(x is not None for x in (color, size, label, detail, wedge_size, tooltip, geographic_field if is_map else None))
        if has_encodings:
            encodings_el = etree.SubElement(pane, "encodings")
            encoded_columns: set[str] = set()

            def add_encoding(kind: str, ci: ColumnInstance) -> None:
                column = self.field_registry.resolve_full_reference(ci.instance_name)
                element = etree.SubElement(encodings_el, kind)
                element.set("column", column)
                encoded_columns.add(column)

            if color:
                color_ci = self._virtual_instance(color) or self._instance_for_expression(instances, color)
                if color_ci is not None:
                    add_encoding("color", color_ci)

            if wedge_size:
                ws_ci = self._instance_for_expression(instances, wedge_size)
                if ws_ci is not None:
                    add_encoding("wedge-size", ws_ci)

            if size:
                size_ci = self._instance_for_expression(instances, size)
                if size_ci is not None:
                    add_encoding("size", size_ci)

            if label:
                label_ci = self._virtual_instance(label) or self._instance_for_expression(instances, label)
                if label_ci is not None:
                    add_encoding("text", label_ci)

            if detail:
                detail_ci = self._instance_for_expression(instances, detail)
                if detail_ci is not None:
                    add_encoding("lod", detail_ci)

            if is_map and geographic_field and geographic_field != detail:
                geo_ci = self._instance_for_expression(instances, geographic_field)
                if geo_ci is not None:
                    geo_lod = etree.SubElement(encodings_el, "lod")
                    geo_lod.set("column", self.field_registry.resolve_full_reference(geo_ci.instance_name))

            if is_map and map_fields:
                for mf_name in map_fields:
                    try:
                        mf_ci = self._instance_for_expression(instances, mf_name)
                        if mf_ci is None:
                            mf_ci = self.field_registry.parse_expression(mf_name)
                        mf_lod = etree.SubElement(encodings_el, "lod")
                        mf_lod.set("column", self.field_registry.resolve_full_reference(mf_ci.instance_name))
                    except (KeyError, ValueError) as e:
                        logger.warning("Map field '%s' not found, skipping: %s", mf_name, e)

            if is_map:
                geom = etree.SubElement(encodings_el, "geometry")
                geom.set("column", f"[{ds_name}].[Geometry (generated)]")

            if tooltip:
                tooltip_list = [tooltip] if isinstance(tooltip, str) else tooltip
                mark_expressions = {
                    expression
                    for expression in (color, size, label, detail, wedge_size)
                    if expression
                }
                if pane_shelf_expressions is None:
                    mark_expressions.update(getattr(self, "columns", None) or [])
                    mark_expressions.update(getattr(self, "rows", None) or [])
                else:
                    mark_expressions.update(pane_shelf_expressions)
                for tt in tooltip_list:
                    if tt in mark_expressions:
                        continue
                    tt_ci = self._tooltip_instance_for_expression(tt)
                    if tt_ci is None:
                        tt_ci = self._instance_for_expression(instances, tt)
                    if tt_ci is not None:
                        column = self.field_registry.resolve_full_reference(tt_ci.instance_name)
                        if column not in encoded_columns:
                            add_encoding("tooltip", tt_ci)

        pane_style = pane.find("style")
        if pane_style is None:
            pane_style = etree.SubElement(pane, "style")
        self._ensure_mark_style(pane_style, mark_type, original_mark_type, label is not None)

    def _add_filters(
        self,
        view: etree._Element,
        instances: dict[str, "ColumnInstance"],
        filters: list[dict],
    ) -> None:
        """Append supported filter XML nodes to the worksheet view."""
        for f in filters:
            expr = f.get("column")
            if not expr:
                continue
            values = f.get("values", [])
            ci = instances.get(expr)
            if not ci:
                continue
            
            filter_el = etree.Element("filter")
            if f.get("kind") is not None:
                if f["kind"] != "hide":
                    raise ValueError("Unsupported filter kind; supported value is hide")
                filter_el.set("kind", "hide")
            if f.get("context"):
                filter_el.set("context", "true")
            if f.get("filter_group") is not None:
                filter_el.set("filter-group", str(f["filter_group"]))
            filter_type = f.get("type")
            if not filter_type:
                if ci.ci_type == "quantitative" or ci.instance_name.endswith(":qk]"):
                    filter_type = "quantitative"
                else:
                    filter_type = "categorical"
            
            USER_NS = "{http://www.tableausoftware.com/xml/user}"
            
            if filter_type == "quantitative":
                filter_el.set("class", "quantitative")
                filter_el.set("column", self.field_registry.resolve_full_reference(ci.instance_name))
                filter_el.set("included-values", "in-range")
                
                if "min" in f:
                    min_el = etree.SubElement(filter_el, "min")
                    min_el.text = f["min"]
                if "max" in f:
                    max_el = etree.SubElement(filter_el, "max")
                    max_el.text = f["max"]
            elif "top" in f:
                # Top N filter
                filter_el.set("class", "categorical")
                filter_el.set("column", self.field_registry.resolve_full_reference(ci.instance_name))
                
                gf_top = etree.SubElement(filter_el, "groupfilter")
                gf_top.set("count", str(f["top"]))
                gf_top.set("end", "top")
                gf_top.set("function", "end")
                gf_top.set("units", "records")
                gf_top.set(f"{USER_NS}ui-marker", "end")
                gf_top.set(f"{USER_NS}ui-top-by-field", "true")
                
                gf_order = etree.SubElement(gf_top, "groupfilter")
                gf_order.set("direction", f.get("direction", "DESC"))
                
                # Resolve the 'by' measure — Tableau requires formula syntax SUM([col]) not instance ref
                by_measure = f.get("by")
                if by_measure:
                    try:
                        by_ci = self._instance_for_expression(instances, by_measure)
                        if by_ci is None:
                            by_ci = self.field_registry.parse_expression(by_measure)
                        by_expr = f"{by_ci.derivation.upper()}({by_ci.column_local_name})"
                        gf_order.set("expression", by_expr)
                    except (KeyError, ValueError):
                        gf_order.set("expression", by_measure)

                gf_order.set("function", "order")
                gf_order.set(f"{USER_NS}ui-marker", "order")

                gf_level = etree.SubElement(gf_order, "groupfilter")
                gf_level.set("function", "level-members")
                gf_level.set("level", ci.instance_name)
                gf_level.set(f"{USER_NS}ui-enumeration", "all")
                gf_level.set(f"{USER_NS}ui-marker", "enumerate")

                # Ordinary Top N filters join slices below; hidden filters do not.
            else:
                filter_el.set("class", "categorical")
                filter_el.set("column", self.field_registry.resolve_full_reference(ci.instance_name))
                if len(values) == 1:
                    gf = etree.SubElement(filter_el, "groupfilter")
                    gf.set("function", "member")
                    gf.set("level", ci.instance_name)
                    gf.set("member", self._format_filter_value(values[0], ci))
                    gf.set(f"{USER_NS}ui-domain", f.get("ui_domain", "relevant"))
                    gf.set(f"{USER_NS}ui-enumeration", "inclusive")
                    gf.set(f"{USER_NS}ui-marker", "enumerate")
                elif len(values) > 1:
                    gf = etree.SubElement(filter_el, "groupfilter")
                    gf.set("function", "union")
                    gf.set(f"{USER_NS}ui-domain", f.get("ui_domain", "relevant"))
                    gf.set(f"{USER_NS}ui-enumeration", "inclusive")
                    gf.set(f"{USER_NS}ui-marker", "enumerate")
                    for v in values:
                        member_el = etree.SubElement(gf, "groupfilter")
                        member_el.set("function", "member")
                        member_el.set("level", ci.instance_name)
                        member_el.set("member", self._format_filter_value(v, ci))
                else:
                    gf = etree.SubElement(filter_el, "groupfilter")
                    gf.set("function", "level-members")
                    gf.set("level", ci.instance_name)
                    gf.set(f"{USER_NS}ui-domain", f.get("ui_domain", "relevant"))
                    gf.set(f"{USER_NS}ui-enumeration", "inclusive")
                    gf.set(f"{USER_NS}ui-marker", "enumerate")
            
            if f.get("exclude"):
                group = filter_el.find("groupfilter")
                if group is None:
                    raise ValueError("exclude is supported only for categorical filters")
                filter_el.remove(group)
                inverse = etree.SubElement(filter_el, "groupfilter", function="except")
                inverse.set(f"{USER_NS}ui-domain", f.get("ui_domain", "relevant"))
                inverse.set(f"{USER_NS}ui-enumeration", "exclusive")
                inverse.set(f"{USER_NS}ui-marker", "enumerate")
                # The outer expression owns the filter selection mode. Keeping
                # inclusive metadata on its operand changes REST overrides.
                for attribute in list(group.attrib):
                    if attribute.startswith(USER_NS):
                        del group.attrib[attribute]
                etree.SubElement(inverse, "groupfilter", function="level-members", level=ci.instance_name)
                inverse.append(group)
            insert_before = None
            for tag in ("sort", "perspectives", "shelf-sorts", "slices", "aggregation"):
                insert_before = view.find(tag)
                if insert_before is not None:
                    break
            if insert_before is not None:
                insert_before.addprevious(filter_el)
            else:
                view.append(filter_el)

            filter_ref = self.field_registry.resolve_full_reference(ci.instance_name)
            if f.get("kind") == "hide":
                continue
            slices_el = view.find("slices")
            if slices_el is None:
                slices_el = etree.Element("slices")
                aggregation = view.find("aggregation")
                if aggregation is not None:
                    aggregation.addprevious(slices_el)
                else:
                    view.append(slices_el)
            if not any(
                (column.text or "").strip() == filter_ref
                for column in slices_el.findall("column")
            ):
                etree.SubElement(slices_el, "column").text = filter_ref

    def _ensure_manifest_entry(self, entry_name: str) -> None:
        """Add a document-format manifest flag if not already present."""
        manifest = self.root.find("document-format-change-manifest")
        if manifest is None:
            manifest = etree.SubElement(self.root, "document-format-change-manifest")
        if manifest.find(entry_name) is None:
            etree.SubElement(manifest, entry_name)

    def _add_shelf_sort(
        self,
        view: etree._Element,
        ds_name: str,
        instances: dict[str, "ColumnInstance"],
        rows: list[str],
        sort_measure_expr: str,
        sort_field: Optional[str] = None,
    ) -> None:
        """Attach descending shelf sort metadata for the innermost row dimension."""
        dimensions = [self._instance_for_expression(instances, expr) for expr in rows]
        dimensions = [ci for ci in dimensions if ci and ci.ci_type in {"nominal", "ordinal"}]
        if sort_field is not None:
            dim_ci = self._instance_for_expression(instances, sort_field)
            if dim_ci is None or not any(ci.instance_name == dim_ci.instance_name for ci in dimensions):
                raise ValueError("sort_field must identify a dimension on the row shelf")
        else:
            dim_ci = next((ci for ci in reversed(dimensions) if ci.ci_type == "nominal"), None)
        if dim_ci is None:
            return

        measure_ci = self._instance_for_expression(instances, sort_measure_expr) or instances.get(sort_measure_expr)
        if measure_ci is None:
            return

        self._ensure_manifest_entry("IntuitiveSorting")
        self._ensure_manifest_entry("IntuitiveSorting_SP2")

        for old_ss in view.findall("shelf-sorts"):
            view.remove(old_ss)

        shelf_sorts = etree.Element("shelf-sorts")

        sort_v2 = etree.SubElement(shelf_sorts, "shelf-sort-v2")
        sort_v2.set("dimension-to-sort",
                     self.field_registry.resolve_full_reference(dim_ci.instance_name))
        sort_v2.set("direction", "DESC")
        sort_v2.set("is-on-innermost-dimension", "true" if dimensions[-1].instance_name == dim_ci.instance_name else "false")
        sort_v2.set("measure-to-sort-by",
                     self.field_registry.resolve_full_reference(measure_ci.instance_name))
        sort_v2.set("shelf", "rows")

        agg = view.find("aggregation")
        if agg is not None:
            agg.addprevious(shelf_sorts)
        else:
            view.append(shelf_sorts)


# --- BasicChartBuilder ---


class BasicChartBuilder(BaseChartBuilder):
    """Builder for basic charts (Bar, Line, Circle, Square)."""

    def __init__(self, editor, worksheet_name: str, mark_type: str,
                 columns: Optional[list[str]] = None,
                 rows: Optional[list[str]] = None,
                 color: Optional[str] = None,
                 size: Optional[str] = None,
                 label: Optional[str] = None,
                 detail: Optional[str] = None,
                 sort_descending: Optional[str] = None,
                 tooltip: Optional[Union[str, list[str]]] = None,
                 filters: Optional[list[dict]] = None,
                 mark_sizing_off: bool = False,
                 axis_fixed_range: Optional[dict] = None,
                 customized_label: Optional[str] = None,
                 color_map: Optional[dict[str, str]] = None,
                 text_format: Optional[dict[str, str]] = None,
                 label_extra: Optional[list[str]] = None,
                 label_runs: Optional[list[dict]] = None,
                 table_calc_overrides: Optional[dict[str, list[dict]]] = None,
                 sort_field: Optional[str] = None,
                 measure_values: Optional[list[str]] = None) -> None:
        """Capture chart configuration for one single-pane worksheet mutation."""
        super().__init__(editor)
        self.worksheet_name = worksheet_name
        self.mark_type = mark_type
        self.columns = columns or []
        self.rows = rows or []
        self.color = color
        self.size = size
        self.label = label
        self.detail = detail
        self.sort_descending = sort_descending
        self.sort_field = sort_field
        self.tooltip = tooltip
        self.filters = filters
        self.mark_sizing_off = mark_sizing_off
        self.axis_fixed_range = axis_fixed_range
        self.customized_label = customized_label
        self.color_map = color_map
        self.text_format = text_format
        self.label_extra = label_extra or []
        self.label_runs = label_runs or []
        self.table_calc_overrides = table_calc_overrides or {}
        self.measure_values = measure_values or []

    def _apply_measure_values_on_shelves(
        self,
        table: etree._Element,
        pane: etree._Element,
        ds_name: str,
        instances: dict[str, ColumnInstance],
        measure_values: list[str],
        mark_type: str,
    ) -> None:
        """Render a measure-values request on a primitive mark.

        Tableau has no single Measure Values shelf for Bar/Line/Circle marks.
        The native equivalent is to place each requested measure on the
        dimension-free shelf and color by the virtual Measure Names, which
        produces one bar per measure.  ``measure_values`` was previously
        accepted and then dropped for these marks, leaving a broken worksheet.
        """

        refs: list[str] = []
        for expression in measure_values:
            ci = self._instance_for_expression(instances, expression)
            if ci is not None:
                refs.append(self.field_registry.resolve_full_reference(ci.instance_name))
        if not refs:
            return

        dimension_shelf = "rows" if self.rows else "cols"
        measure_shelf = "cols" if dimension_shelf == "rows" else "rows"
        shelf_el = table.find(measure_shelf)
        if shelf_el is None:
            shelf_el = etree.SubElement(table, measure_shelf)
        existing = [part.strip() for part in (shelf_el.text or "").split("+") if part.strip()]
        for ref in refs:
            if ref not in existing:
                existing.append(ref)
        shelf_el.text = " + ".join(existing)

        encodings = pane.find("encodings")
        if encodings is None:
            encodings = etree.Element("encodings")
            mark_el = pane.find("mark")
            if mark_el is not None:
                mark_el.addnext(encodings)
            else:
                pane.append(encodings)
        if encodings.find("color") is None:
            etree.SubElement(encodings, "color", column=f"[{ds_name}].[:Measure Names]")

        view = table.find("view")
        if view is None:
            return
        slices = view.find("slices")
        if slices is None:
            slices = etree.Element("slices")
            anchor = view.find("aggregation")
            if anchor is not None:
                anchor.addprevious(slices)
            else:
                view.append(slices)
        measure_names_ref = f"[{ds_name}].[:Measure Names]"
        if not any((column.text or "").strip() == measure_names_ref for column in slices.findall("column")):
            etree.SubElement(slices, "column").text = measure_names_ref

    def build(self) -> str:
        """Create/update worksheet XML for a standard single-pane chart."""
        # Macro processing
        mark_type, columns, rows = self.editor._apply_chart_macros(
            self.mark_type, self.columns, self.rows, self.color
        )

        ws = self.editor._find_worksheet(self.worksheet_name)
        table = ws.find("table")
        if table is None:
            raise ValueError(f"Worksheet '{self.worksheet_name}' is malformed: missing <table>")
        view = table.find("view")
        if view is None:
            raise ValueError("Malformed structure: missing <view>")

        ds_name = self._datasource.get("name", "")

        all_exprs = self._gather_expressions(
            columns, rows, self.color, self.size, self.label, self.detail, None,
            self.sort_descending, self.tooltip, self.filters, None, self.measure_values
        )
        for extra_field in self.label_extra:
            if extra_field not in all_exprs:
                all_exprs.append(extra_field)
        instances = self._parse_and_prepare_instances(all_exprs, self.filters)
        self._add_tooltip_instances(instances, all_exprs, self.tooltip)
        self._setup_datasource_dependencies(view, ds_name, instances, all_exprs)
        self._apply_table_calc_overrides(
            view, instances, ds_name, self.table_calc_overrides
        )

        pane = self._get_or_create_pane(table)
        pane.set("selection-relaxation-option", "selection-relaxation-disallow")
        self._setup_pane(
            pane, mark_type, self.mark_type, instances,
            self.color, self.size, self.label, self.detail, None, self.tooltip,
            False, None, None, ds_name
        )

        # Add extra text encodings for label_extra fields
        if self.label_extra:
            encodings_el = pane.find("encodings")
            if encodings_el is None:
                encodings_el = etree.SubElement(pane, "encodings")
            for extra_field in self.label_extra:
                ci_extra = instances.get(extra_field)
                if ci_extra:
                    extra_ref = self.field_registry.resolve_full_reference(ci_extra.instance_name)
                    text_el = etree.SubElement(encodings_el, "text")
                    text_el.set("column", extra_ref)

        # Mark sizing off
        if self.mark_sizing_off:
            mark_el = pane.find("mark")
            ms_el = etree.Element("mark-sizing")
            ms_el.set("mark-sizing-setting", "marks-scaling-off")
            if mark_el is not None:
                mark_el.addnext(ms_el)
            else:
                pane.append(ms_el)

        # Customized label template (multi-field version)
        if self.customized_label and (self.label or self.label_extra):
            # Build field_map: field name -> full_ref
            field_map = {}
            all_label_fields = ([self.label] if self.label else []) + list(self.label_extra)
            for lf in all_label_fields:
                ci_lf = instances.get(lf)
                if ci_lf:
                    field_map[lf] = self.field_registry.resolve_full_reference(ci_lf.instance_name)

            old_cl = pane.find("customized-label")
            if old_cl is not None:
                pane.remove(old_cl)
            cl = etree.Element("customized-label")

            # Ensure <customized-label> is inserted BEFORE <style> to satisfy DTD
            pane_style = pane.find("style")
            if pane_style is not None:
                pane_style.addprevious(cl)
            else:
                pane.append(cl)

            ft = etree.SubElement(cl, "formatted-text")

            def _add_run(text_value: str) -> None:
                """Append a default-formatted run to customized label text."""
                r = etree.SubElement(ft, "run")
                r.set("fontalignment", "2")
                r.set("fontname", "Tableau Medium")
                r.set("fontsize", "8")
                r.text = text_value

            template = self.customized_label
            segments = re.split(r'(<[^>]+>)', template)
            pending_prefix = ""
            for segment in segments:
                # Check if segment looks like <FieldName> and matches a known field
                m = re.match(r'^<([^>]+)>$', segment)
                if m and m.group(1) in field_map:
                    field_name = m.group(1)
                    # Combine pending prefix with "<"
                    _add_run(pending_prefix + "<")
                    _add_run(field_map[field_name])
                    pending_prefix = ">"
                else:
                    pending_prefix += segment
            if pending_prefix:
                _add_run(pending_prefix)

        # Rich-text label runs (takes precedence over customized_label if both set)
        if self.label_runs:
            self._build_rich_label(pane, instances, self.label_runs)

        rows_el = table.find("rows")
        if rows_el is not None:
            rows_el.text = self.editor._build_dimension_shelf(instances, rows) if rows else None

        cols_el = table.find("cols")
        if cols_el is not None:
            cols_el.text = self.editor._build_dimension_shelf(instances, columns) if columns else None

        # A measure-values request on a primitive mark (Bar/Line/Circle/...) has
        # no Measure Values encoding of its own.  Tableau's native pattern is to
        # bind the requested measures to the dimension-free shelf and color by
        # the virtual Measure Names, producing one mark per measure.  This runs
        # after the shelf text above so the measure shelf is not overwritten.
        if self.measure_values:
            self._apply_measure_values_on_shelves(
                table, pane, ds_name, instances, self.measure_values, mark_type
            )

        if self.sort_descending:
             self._add_shelf_sort(view, ds_name, instances, rows, self.sort_descending, self.sort_field)

        if self.filters:
            self._add_filters(view, instances, self.filters)

        self.editor._setup_table_style(table, self.mark_type)

        # Axis fixed range
        if self.axis_fixed_range:
            table_style = _get_or_create_table_style(table)
            # Find or create axis style-rule
            axis_rule = None
            for sr in table_style.findall("style-rule"):
                if sr.get("element") == "axis":
                    axis_rule = sr
                    break
            if axis_rule is None:
                axis_rule = etree.SubElement(table_style, "style-rule")
                axis_rule.set("element", "axis")

            # Determine which field to apply the range to (first column measure)
            range_field = self.axis_fixed_range.get("field")
            range_scope = self.axis_fixed_range.get("scope", "cols")
            if not range_field and columns:
                ci = instances.get(columns[0])
                if ci:
                    range_field = self.field_registry.resolve_full_reference(ci.instance_name)
            if range_field:
                enc = etree.SubElement(axis_rule, "encoding")
                enc.set("attr", "space")
                enc.set("class", "0")
                enc.set("field", range_field)
                enc.set("field-type", "quantitative")
                if "min" in self.axis_fixed_range:
                    enc.set("min", str(self.axis_fixed_range["min"]))
                if "max" in self.axis_fixed_range:
                    enc.set("max", str(self.axis_fixed_range["max"]))
                enc.set("range-type", "fixed")
                enc.set("scope", range_scope)
                enc.set("type", "space")

        # Text format (e.g. percentage)
        if self.text_format:
            table_style = _get_or_create_table_style(table)
            cell_rule = etree.SubElement(table_style, "style-rule")
            cell_rule.set("element", "cell")
            for field_expr, fmt_str in self.text_format.items():
                ci = instances.get(field_expr)
                if ci:
                    full_ref = self.field_registry.resolve_full_reference(ci.instance_name)
                    fmt = etree.SubElement(cell_rule, "format")
                    fmt.set("attr", "text-format")
                    fmt.set("field", full_ref)
                    fmt.set("value", fmt_str)

        # Color map (datasource-level palette mapping)
        if self.color_map and self.color:
            ci = self._instance_for_expression(instances, self.color)
            if ci:
                palette_instance = self._datasource.find(
                    f"column-instance[@name='{ci.instance_name}']"
                )
                if palette_instance is None:
                    palette_instance = etree.Element("column-instance")
                    palette_instance.set("column", ci.column_local_name)
                    palette_instance.set("derivation", ci.derivation)
                    palette_instance.set("name", ci.instance_name)
                    palette_instance.set("pivot", "key")
                    palette_instance.set("type", ci.ci_type)
                    insert_before = None
                    for tag in ("group", "layout", "style", "semantic-values", "date-options", "object-graph"):
                        insert_before = self._datasource.find(tag)
                        if insert_before is not None:
                            break
                    if insert_before is not None:
                        insert_before.addprevious(palette_instance)
                    else:
                        self._datasource.append(palette_instance)
                # Palette identity includes table-calculation addressing, not
                # just the field name. When the colour field depends on a
                # table calculation, Cloud ignores the datasource palette
                # unless the instance carries the worksheet's nested
                # <table-calc> context. Mirror builder_layered._apply_color_map
                # so a plain configure_chart(color_map=...) palette renders.
                bound_instance = view.find(
                    f"datasource-dependencies/column-instance[@name='{ci.instance_name}']"
                )
                if bound_instance is not None:
                    for old in list(palette_instance.findall("table-calc")):
                        palette_instance.remove(old)
                    for calculation in bound_instance.findall("table-calc"):
                        palette_instance.append(copy.deepcopy(calculation))
                ds_style = self._datasource.find("style")
                if ds_style is None:
                    ds_style = etree.Element("style")
                    # DTD requires <style> before semantic-values, date-options, object-graph
                    insert_before = None
                    for tag in ("semantic-values", "date-options", "default-date-format", "object-graph"):
                        insert_before = self._datasource.find(tag)
                        if insert_before is not None:
                            break
                    if insert_before is not None:
                        insert_before.addprevious(ds_style)
                    else:
                        self._datasource.append(ds_style)
                        
                mark_rule = None
                for sr in ds_style.findall("style-rule"):
                    if sr.get("element") == "mark":
                        mark_rule = sr
                        break
                if mark_rule is None:
                    mark_rule = etree.SubElement(ds_style, "style-rule")
                    mark_rule.set("element", "mark")
                color_enc = etree.SubElement(mark_rule, "encoding")
                color_enc.set("attr", "color")
                # Datasource palette rules address the local column instance.
                # Fully-qualified worksheet references are silently ignored by
                # Tableau Cloud and fall back to the default categorical palette.
                color_enc.set("field", ci.instance_name)
                color_enc.set("type", "palette")
                for bucket_val, hex_color in self.color_map.items():
                    map_el = etree.SubElement(color_enc, "map")
                    map_el.set("to", hex_color)
                    bucket_el = etree.SubElement(map_el, "bucket")
                    bucket_el.text = self._format_palette_value(bucket_val, ci)

        return f"Configured worksheet '{self.worksheet_name}' as {self.mark_type} chart"


# --- PieChartBuilder ---


class PieChartBuilder(BaseChartBuilder):
    """Builder for Pie charts."""

    def __init__(self, editor, worksheet_name: str,
                 color: Optional[str] = None,
                 wedge_size: Optional[str] = None,
                 label: Optional[str] = None,
                 detail: Optional[str] = None,
                 tooltip: Optional[Union[str, list[str]]] = None,
                 filters: Optional[list[dict]] = None) -> None:
        """Capture pie-chart specific encodings for one worksheet."""
        super().__init__(editor)
        self.worksheet_name = worksheet_name
        self.mark_type = "Pie"
        self.color = color
        self.wedge_size = wedge_size
        self.label = label
        self.detail = detail
        self.tooltip = tooltip
        self.filters = filters

    def build(self) -> str:
        """Build pie mark XML including wedge-size, label, and filter wiring."""
        ws = self.editor._find_worksheet(self.worksheet_name)
        table = ws.find("table")
        if table is None:
            raise ValueError(f"Worksheet '{self.worksheet_name}' is malformed: missing <table>")
        view = table.find("view")
        if view is None:
            raise ValueError("Malformed structure: missing <view>")

        ds_name = self._datasource.get("name", "")
        
        all_exprs = self._gather_expressions(
            None, None, self.color, None, self.label, self.detail, self.wedge_size,
            None, self.tooltip, self.filters, None, None
        )
        instances = self._parse_and_prepare_instances(all_exprs, self.filters)
        self._add_tooltip_instances(instances, all_exprs, self.tooltip)
        self._setup_datasource_dependencies(view, ds_name, instances, all_exprs)

        pane = self._get_or_create_pane(table)
        self._setup_pane(
            pane, "Pie", "Pie", instances,
            self.color, None, self.label, self.detail, self.wedge_size, self.tooltip,
            False, None, None, ds_name
        )

        rows_el = table.find("rows")
        if rows_el is not None:
            rows_el.text = None
            
        cols_el = table.find("cols")
        if cols_el is not None:
            cols_el.text = None

        if self.color:
            color_ref = self.field_registry.resolve_full_reference(instances[self.color].instance_name)
            windows = self.editor.root.find("windows")
            if windows is not None:
                for window in windows.findall("window"):
                    if window.get("name") == self.worksheet_name:
                        old_vp = window.find("viewpoint")
                        if old_vp is not None:
                            window.remove(old_vp)
                        
                        vp = etree.Element("viewpoint")
                        highlight = etree.SubElement(vp, "highlight")
                        color_viewpoint = etree.SubElement(highlight, "color-one-way")
                        etree.SubElement(color_viewpoint, "field").text = color_ref
                        
                        simple_id = window.find("simple-id")
                        if simple_id is not None:
                            simple_id.addprevious(vp)
                        else:
                            window.append(vp)
                        break

        if self.filters:
            self._add_filters(view, instances, self.filters)
            
        self.editor._setup_table_style(table, "Pie")

        return f"Configured worksheet '{self.worksheet_name}' as Pie chart"


# --- TextChartBuilder ---


class TextChartBuilder(BaseChartBuilder):
    """Builder for Text marks, including measure-values KPI mode."""

    def __init__(
        self,
        editor,
        worksheet_name: str,
        columns: Optional[list[str]] = None,
        rows: Optional[list[str]] = None,
        color: Optional[str] = None,
        size: Optional[str] = None,
        label: Optional[str] = None,
        detail: Optional[str] = None,
        sort_descending: Optional[str] = None,
        tooltip: Optional[Union[str, list[str]]] = None,
        filters: Optional[list[dict]] = None,
        measure_values: Optional[list[str]] = None,
        label_extra: Optional[list[str]] = None,
        label_runs: Optional[list[dict]] = None,
        label_param: Optional[str] = None,
        sort_field: Optional[str] = None,
        separate_measure_domains: bool = False,
        mark_type: str = "Text",
        color_map: Optional[dict[str, str]] = None,
        table_calc_overrides: Optional[dict[str, list[dict]]] = None,
    ) -> None:
        """Capture text-table/KPI options, including measure-values configuration."""
        super().__init__(editor)
        self.worksheet_name = worksheet_name
        self.mark_type = mark_type
        self.separate_measure_domains = separate_measure_domains
        self.columns = columns or []
        self.rows = rows or []
        self.color = color
        self.size = size
        self.label = label
        self.detail = detail
        self.sort_descending = sort_descending
        self.sort_field = sort_field
        self.tooltip = tooltip
        self.filters = filters
        self.measure_values = measure_values or []
        self.label_extra = label_extra or []
        self.label_runs = label_runs or []
        self.label_param = label_param
        self.color_map = color_map
        self.table_calc_overrides = table_calc_overrides or {}

    def build(self) -> str:
        """Build text mark worksheet XML and optional measure-values overlays."""
        ws = self.editor._find_worksheet(self.worksheet_name)
        table = ws.find("table")
        if table is None:
            raise ValueError(f"Worksheet '{self.worksheet_name}' is malformed: missing <table>")
        view = table.find("view")
        if view is None:
            raise ValueError("Malformed structure: missing <view>")

        ds_name = self._datasource.get("name", "")
        # When label_param is set, the label field is not used as a datasource encoding
        label_for_exprs = None if self.label_param else self.label
        all_exprs = self._gather_expressions(
            self.columns,
            self.rows,
            None if self.color == "Multiple Values" else self.color,
            self.size,
            label_for_exprs,
            self.detail,
            None,
            self.sort_descending,
            self.tooltip,
            self.filters,
            None,
            self.measure_values,
        )
        for extra_field in self.label_extra:
            if extra_field not in all_exprs:
                all_exprs.append(extra_field)
        instances = self._parse_and_prepare_instances(all_exprs, self.filters)
        self._add_tooltip_instances(instances, all_exprs, self.tooltip)
        self._setup_datasource_dependencies(view, ds_name, instances, all_exprs)

        pane = self._get_or_create_pane(table)
        pane.set("selection-relaxation-option", "selection-relaxation-disallow")
        self._setup_pane(
            pane,
            self.mark_type,
            self.mark_type,
            instances,
            None if self.color == "Multiple Values" else self.color,
            self.size,
            label_for_exprs,
            self.detail,
            None,
            self.tooltip,
            False,
            None,
            None,
            ds_name,
        )

        # Add label_extra fields as text encodings so Tableau can resolve
        # field references in the customized-label.
        if self.label_extra:
            encodings_el = pane.find("encodings")
            if encodings_el is None:
                encodings_el = etree.SubElement(pane, "encodings")
            for extra_field in self.label_extra:
                ci = self._instance_for_expression(instances, extra_field)
                if ci is not None:
                    text_el = etree.SubElement(encodings_el, "text")
                    text_el.set("column", self.field_registry.resolve_full_reference(ci.instance_name))

        # If label_param is set, add the parameter as the text encoding directly
        if self.label_param:
            param_info = self._parameters.get(self.label_param)
            if param_info:
                internal = param_info["internal_name"]  # e.g. "[Parameter 1]"
                # Add Parameters datasource to view's <datasources>
                datasources_el = view.find("datasources")
                if datasources_el is not None:
                    if not any(d.get("name") == "Parameters" for d in datasources_el.findall("datasource")):
                        # Get caption from the actual Parameters datasource
                        params_ds = self.editor.root.find(".//datasource[@name='Parameters']")
                        caption = params_ds.get("caption", "Parameters") if params_ds is not None else "Parameters"
                        param_ds_el = etree.SubElement(datasources_el, "datasource")
                        param_ds_el.set("caption", caption)
                        param_ds_el.set("name", "Parameters")
                # Add parameter datasource-dependencies to view
                self.editor._add_parameter_deps(view)
                # Add text encoding pointing to the parameter
                encodings_el = pane.find("encodings")
                if encodings_el is None:
                    encodings_el = etree.Element("encodings")
                    cl = pane.find("customized-label")
                    style_el = pane.find("style")
                    insert_before = cl or style_el
                    if insert_before is not None:
                        insert_before.addprevious(encodings_el)
                    else:
                        pane.append(encodings_el)
                text_enc = etree.SubElement(encodings_el, "text")
                text_enc.set("column", f"[Parameters].{internal}")

        # Rich-text label runs
        if self.label_runs:
            self._build_rich_label(pane, instances, self.label_runs)

        self._apply_table_calc_overrides(
            view, instances, ds_name, self.table_calc_overrides
        )

        if self.measure_values:
            self.editor._apply_measure_values(
                view,
                table,
                pane,
                ds_name,
                instances,
                self.measure_values,
            )
            if self.color == "Multiple Values":
                encodings = pane.find("encodings")
                etree.SubElement(encodings, "color", column=f"[{ds_name}].[Multiple Values]")
                if self.separate_measure_domains:
                    for encoding in encodings:
                        if encoding.get("column") == f"[{ds_name}].[Multiple Values]":
                            encoding.set("separate-domains", "true")
            # Measure Values owns the columns shelf, but row dimensions still
            # need to be emitted for a genuine text table (for example one
            # row per Sub-Category).
            rows_el = table.find("rows")
            if rows_el is None:
                rows_el = etree.SubElement(table, "rows")
            rows_el.text = self.editor._build_dimension_shelf(instances, self.rows) if self.rows else None
        else:
            # Detect if this is a simple KPI card (no dimensions, only measures).
            # In KPI mode, measures should only appear in text encoding, not on shelves.
            has_dimension = False
            for expr in (self.columns or []) + (self.rows or []):
                ci = instances.get(expr)
                if ci is None:
                    normalized = self.editor.field_registry.default_view_expression(expr)
                    ci = instances.get(normalized)
                if ci and ci.ci_type != "quantitative":
                    has_dimension = True
                    break

            is_kpi_mode = not has_dimension and not self.columns

            if not is_kpi_mode:
                rows_el = table.find("rows")
                if rows_el is not None:
                    rows_el.text = self.editor._build_dimension_shelf(instances, self.rows) if self.rows else None

                cols_el = table.find("cols")
                if cols_el is not None:
                    cols_el.text = self.editor._build_dimension_shelf(instances, self.columns) if self.columns else None

        if self.sort_descending:
            self._add_shelf_sort(view, ds_name, instances, self.rows, self.sort_descending, self.sort_field)

        self.editor._setup_table_style(table, "Text")

        if self.filters:
            self._add_filters(view, instances, self.filters)

        if self.color_map and self.color and self.color != "Multiple Values":
            self.editor.set_datasource_color_palette(self.color, self.color_map)

        return f"Configured worksheet '{self.worksheet_name}' as Text chart"


# --- MapChartBuilder ---


class MapChartBuilder(BaseChartBuilder):
    """Builder for Map charts (Automatic mark over geography).

    Supports single-layer (default Multipolygon) and multi-layer maps via
    ``map_layers``.  When *map_layers* is provided the ``<panes>`` element
    receives ``customization-axis='layer'`` and each list entry becomes an
    independent pane / layer.

    Layer dict keys
    ---------------
    datasource      : str   – existing source name or unique caption (native mode)
    mark_type       : str   – e.g. "Automatic", "Multipolygon"
    geometry        : str   – spatial field expression for geometry encoding
    path : str – order marks within a native Line or Polygon layer
    geometry_as_detail : bool – include geometry alongside explicit Detail (native mode)
    color           : str   – field expression for color encoding
    size            : str   – field expression for size encoding
    tooltip         : str | list[str]
    mark_color      : str   – fixed mark colour hex (style format)
    mark_sizing_off : bool  – disable mark size scaling
    has_stroke      : bool  – show stroke on marks
    stroke_color    : str   – stroke colour hex
    mark_size_value : str   – explicit size style value

    ``map_partition`` creates repeated longitude axes grouped by a dimension,
    matching Tableau's small-multiple spatial layer structure.
    """

    def __init__(self, editor, worksheet_name: str,
                 geographic_field: str,
                 color: Optional[str] = None,
                 size: Optional[str] = None,
                 label: Optional[str] = None,
                 detail: Optional[str] = None,
                 tooltip: Optional[Union[str, list[str]]] = None,
                 map_fields: Optional[list[str]] = None,
                 filters: Optional[list[dict]] = None,
                 map_layers: Optional[list[dict]] = None,
                 map_partition: Optional[str] = None,
                 map_layer_mode: str = "overlay") -> None:
        """Capture map-specific encodings and layer settings."""
        super().__init__(editor)
        self.worksheet_name = worksheet_name
        self.mark_type = "Map"
        self.geographic_field = geographic_field
        self.color = color
        self.size = size
        self.label = label
        self.detail = detail
        self.tooltip = tooltip
        self.map_fields = map_fields
        self.filters = filters
        self.map_layers = map_layers
        if map_layer_mode not in {"overlay", "native"}:
            raise ValueError("map_layer_mode must be overlay or native")
        if map_layer_mode == "native" and (not map_layers or map_partition):
            raise ValueError("Native map layers require map_layers and no map_partition")
        self.map_layer_mode = map_layer_mode
        for layer in map_layers or []:
            if not isinstance(layer, dict):
                raise TypeError("Map layers must be dictionaries")
            if "datasource" in layer:
                if map_layer_mode != "native":
                    raise ValueError("Per-layer datasource requires map_layer_mode='native'")
                if not isinstance(layer["datasource"], str) or not layer["datasource"].strip():
                    raise ValueError("Map layer datasource must be a nonempty name or caption")
            if "path" in layer:
                if map_layer_mode != "native" or layer.get("mark_type") not in ("Line", "Polygon"):
                    raise ValueError("Map layer path requires a native Line or Polygon layer")
                if not isinstance(layer["path"], str) or not layer["path"].strip():
                    raise ValueError("Map layer path requires a nonempty field expression")
            if "geometry_as_detail" in layer:
                if map_layer_mode != "native" or not isinstance(layer["geometry_as_detail"], bool):
                    raise ValueError("geometry_as_detail requires native mode and a boolean value")
                geometry = layer.get("geometry")
                if not isinstance(geometry, str) or not geometry.strip():
                    raise ValueError("geometry_as_detail requires an explicit geometry field")
                if layer["geometry_as_detail"] and geometry.strip("[]") == "Geometry (generated)":
                    raise ValueError("geometry_as_detail requires a spatial field, not generated geometry")
            values = layer.get("measure_values", [])
            if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
                raise ValueError("Map layer measure_values must be a list of expressions")
            if layer.get("wedge_size") in {"Multiple Values", "Measure Values"} and not values:
                raise ValueError("Multiple Values wedge_size requires measure_values")
            for option in ("inert",):
                if option in layer and not isinstance(layer[option], bool):
                    raise ValueError(f"Map layer {option} must be boolean")
        self.map_partition = map_partition

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------
    def build(self) -> str:
        """Build map worksheet XML, including optional multi-layer panes."""
        ws = self.editor._find_worksheet(self.worksheet_name)
        table = ws.find("table")
        if table is None:
            raise ValueError(f"Worksheet '{self.worksheet_name}' is malformed: missing <table>")
        view = table.find("view")
        if view is None:
            raise ValueError("Malformed structure: missing <view>")

        ds_name = self._datasource.get("name", "")

        # Gather all field expressions across all layers for dependency setup
        contexts = None
        if any("datasource" in layer for layer in self.map_layers or []):
            contexts = self._prepare_independent_sources(view)
            instances = contexts[ds_name][1]
        else:
            all_exprs = self._collect_all_expressions()
            instances = self._parse_and_prepare_instances(all_exprs, self.filters)
            # Tooltip aggregations must also be declared as dependencies.
            tooltip_for_deps = self._collect_tooltip_expressions()
            self._add_tooltip_instances(instances, all_exprs, tooltip_for_deps)
            self._setup_datasource_dependencies(view, ds_name, instances, all_exprs)
            declarations = view.find("datasources")
            if declarations is not None:
                required = {d.get("datasource") for d in view.findall("datasource-dependencies")}
                for source in list(declarations):
                    if source.get("name") not in required:
                        declarations.remove(source)

        if self.map_layers and self.map_layer_mode == "native":
            self._build_native_layers(table, ds_name, instances, contexts)
        elif self.map_layers:
            self._build_multi_layer(table, ds_name, instances)
        else:
            self._build_single_layer(table, ds_name, instances)

        # rows / cols: Latitude / Longitude
        rows_el = table.find("rows")
        if rows_el is not None:
            rows_el.text = f"[{ds_name}].[Latitude (generated)]"

        cols_el = table.find("cols")
        if cols_el is not None:
            longitude = f"[{ds_name}].[Longitude (generated)]"
            if self.map_layers and self.map_layer_mode == "overlay":
                axes = " + ".join(longitude for _ in self.map_layers)
                if self.map_partition:
                    partition_ci = instances.get(self.map_partition)
                    if partition_ci is not None:
                        partition = self.field_registry.resolve_full_reference(
                            partition_ci.instance_name
                        )
                        cols_el.text = f"({partition} * ({axes}))"
                    else:
                        cols_el.text = f"({axes})"
                else:
                    cols_el.text = f"({axes})"
            else:
                cols_el.text = longitude

        self.editor._setup_mapsources(view)

        if self.filters:
            self._add_filters(view, instances, self.filters)

        self.editor._setup_table_style(table, "Map")
        if self.map_layers and len(self.map_layers) > 1 and self.map_layer_mode == "overlay":
            style = table.find("style")
            rule = etree.SubElement(style, "style-rule", element="axis")
            for index in range(1, len(self.map_layers)):
                etree.SubElement(rule, "encoding", {"attr": "space", "class": str(index), "field": f"[{ds_name}].[Longitude (generated)]", "field-type": "quantitative", "fold": "true", "scope": "cols", "type": "space"})

        return f"Configured worksheet '{self.worksheet_name}' as Map chart"

    def _prepare_independent_sources(self, view):
        """Resolve each source independently before changing worksheet XML."""
        from ..blending import _registry, _source

        primary_name = self._datasource.get("name")
        sources = {primary_name: self._datasource}
        grouped = {primary_name: []}
        for spec in self.map_layers:
            source = _source(self.editor, spec["datasource"]) if "datasource" in spec else self._datasource
            name = source.get("name")
            sources[name] = source
            grouped.setdefault(name, []).append(spec)
        contexts = {}
        prepared_views = {}
        for name, source in sources.items():
            builder = copy.copy(self)
            builder._datasource = source
            builder.field_registry = _registry(self.editor, source)
            builder.field_registry.allow_unknown_fields = False
            builder.map_layers = grouped[name]
            if name != primary_name:
                for attr in ("geographic_field", "color", "size", "label", "detail",
                             "tooltip", "map_fields", "filters", "map_partition"):
                    setattr(builder, attr, None)
            expressions = builder._collect_all_expressions()
            instances = builder._parse_and_prepare_instances(expressions, builder.filters)
            builder._add_tooltip_instances(
                instances, expressions, builder._collect_tooltip_expressions()
            )
            prepared = etree.Element("view")
            builder._setup_datasource_dependencies(prepared, name, instances, expressions)
            prepared_views[name] = prepared
            contexts[name] = (builder, instances)
        for old in view.findall("datasource-dependencies"):
            view.remove(old)
        declarations = view.find("datasources")
        if declarations is None:
            declarations = etree.Element("datasources")
            view.insert(0, declarations)
        for child in list(declarations):
            declarations.remove(child)
        dependency_names = set()
        for name, source in sources.items():
            etree.SubElement(declarations, "datasource", name=name,
                             caption=source.get("caption", name))
            for deps in prepared_views[name].findall("datasource-dependencies"):
                dep_name = deps.get("datasource")
                if dep_name in dependency_names:
                    continue
                dependency_names.add(dep_name)
                aggregation = view.find("aggregation")
                if aggregation is not None:
                    aggregation.addprevious(deps)
                else:
                    view.append(deps)
        if "Parameters" in dependency_names:
            etree.SubElement(declarations, "datasource", name="Parameters")
        self._ensure_manifest_entry("LayersPerPaneSpecPrimaryDS")
        return contexts

    # ------------------------------------------------------------------
    # Field expression collection
    # ------------------------------------------------------------------
    def _collect_tooltip_expressions(self) -> list[str]:
        """Flatten top-level and per-layer tooltip expressions for the map."""
        out: list[str] = []
        if self.tooltip:
            if isinstance(self.tooltip, str):
                out.append(self.tooltip)
            else:
                out.extend(self.tooltip)
        if self.map_layers:
            for layer in self.map_layers:
                tt = layer.get("tooltip")
                if not tt:
                    continue
                if isinstance(tt, str):
                    if tt not in out:
                        out.append(tt)
                else:
                    for t in tt:
                        if t not in out:
                            out.append(t)
        return out

    def _collect_all_expressions(self) -> list[str]:
        """Gather every field expression used across all parameters."""
        if not self.map_layers:
            expressions = self._gather_expressions(
                None, None, self.color, self.size, self.label, self.detail, None,
                None, self.tooltip, self.filters, self.geographic_field, None
            )
            for field in self.map_fields or []:
                if field not in expressions:
                    expressions.append(field)
            return expressions

        exprs: list[str] = []
        if self.geographic_field:
            exprs.append(self.geographic_field)
        if self.map_fields:
            exprs.extend(self.map_fields)
        if self.map_partition and self.map_partition not in exprs:
            exprs.append(self.map_partition)

        for layer in self.map_layers:
            for key in ("geometry", "color", "size", "shape", "label", "detail", "wedge_size", "path"):
                val = layer.get(key)
                if isinstance(val, list):
                    exprs.extend(v for v in val if v not in exprs)
                    continue
                if val and val not in exprs:
                    # Skip numeric literals (e.g. size="0.01") — not field expressions
                    try:
                        float(val)
                    except (ValueError, TypeError):
                        exprs.append(val)
            tt = layer.get("tooltip")
            for expression in layer.get("measure_values", []) + layer.get("map_fields", []):
                if expression not in exprs:
                    exprs.append(expression)
            if tt:
                tt_list = [tt] if isinstance(tt, str) else tt
                for t in tt_list:
                    if t not in exprs:
                        exprs.append(t)

        # Also include top-level fields (they may be shared)
        for val in (self.color, self.size, self.label, self.detail):
            if val and val not in exprs:
                exprs.append(val)
        if self.tooltip:
            tt_list = [self.tooltip] if isinstance(self.tooltip, str) else self.tooltip
            for t in tt_list:
                if t not in exprs:
                    exprs.append(t)
        # filter expressions
        if self.filters:
            for f in self.filters:
                fld = f.get("field") or f.get("column")
                if fld and fld not in exprs:
                    exprs.append(fld)
        specials = {"Measure Names", "Measure Values", "Multiple Values", "Latitude (generated)", "Longitude (generated)", "Geometry (generated)"}
        return [expression for expression in exprs if expression not in specials]

    # ------------------------------------------------------------------
    # Single-layer (legacy behaviour)
    # ------------------------------------------------------------------
    def _build_single_layer(self, table, ds_name, instances):
        """Render the legacy single-layer map pane path."""
        pane = self._get_or_create_pane(table)
        self._setup_pane(
            pane, "Multipolygon", "Map", instances,
            self.color, self.size, self.label, self.detail, None, self.tooltip,
            True, self.geographic_field, self.map_fields, ds_name
        )

    # ------------------------------------------------------------------
    # Multi-layer map
    # ------------------------------------------------------------------
    def _build_native_layers(self, table, ds_name, instances, contexts=None):
        """Build Tableau map layers with independent geographic partitions."""
        from .builder_layered import LayeredChartBuilder

        helper = LayeredChartBuilder(self.editor, self.worksheet_name)
        self._ensure_manifest_entry("MapboxVectorStylesAndLayers")
        self._ensure_manifest_entry("Layers")
        old = table.find("panes")
        panes = etree.Element("panes", {"customization-axis": "layer"})
        if old is not None:
            table.replace(old, panes)
        else:
            rows = table.find("rows")
            if rows is not None:
                rows.addprevious(panes)
            else:
                table.append(panes)
        base = etree.SubElement(
            panes,
            "pane",
            {"selection-relaxation-option": "selection-relaxation-disallow"},
        )
        etree.SubElement(etree.SubElement(base, "view"), "breakdown", value="auto")
        etree.SubElement(base, "mark", {"class": "Multipolygon"})
        base_encodings = etree.SubElement(base, "encodings")
        base_tooltip = (
            [self.tooltip] if isinstance(self.tooltip, str) else self.tooltip or []
        )
        for expression in base_tooltip:
            instance = self._tooltip_instance_for_expression(expression)
            reference = (
                self.field_registry.resolve_full_reference(instance.instance_name)
                if instance is not None
                else helper._field_ref(instances, expression, ds_name)
            )
            etree.SubElement(base_encodings, "tooltip", column=reference)
        etree.SubElement(base, "style")
        primary_name = ds_name
        primary_instances = instances
        measures_by_source = {}
        for index, spec in enumerate(self.map_layers, 1):
            context = self
            ds_name, instances = primary_name, primary_instances
            if contexts is not None:
                from ..blending import _source

                if "datasource" in spec:
                    ds_name = _source(self.editor, spec["datasource"]).get("name")
                context, instances = contexts[ds_name]
            helper.field_registry = context.field_registry
            helper._datasource = context._datasource
            helper.editor = copy.copy(self.editor)
            helper.editor._datasource = context._datasource
            helper.editor.field_registry = context.field_registry
            measures = measures_by_source.setdefault(ds_name, [])
            mark = spec.get("mark_type", "Automatic")
            pane = etree.SubElement(
                panes,
                "pane",
                {
                    "id": str(index),
                    "selection-relaxation-option": "selection-relaxation-disallow"
                    if mark in {"Map", "Multipolygon"}
                    else "selection-relaxation-allow",
                },
            )
            if "inert" in spec:
                pane.set("inert", str(spec["inert"]).lower())
            if spec.get("name"):
                pane.set("generated-title", spec["name"])
            etree.SubElement(etree.SubElement(pane, "view"), "breakdown", value="auto")
            etree.SubElement(
                pane, "mark", {"class": "Multipolygon" if mark == "Map" else mark}
            )
            if spec.get("mark_sizing_off"):
                etree.SubElement(
                    pane, "mark-sizing", {"mark-sizing-setting": "marks-scaling-off"}
                )
            enc = etree.SubElement(pane, "encodings")
            for key, tag in (
                ("color", "color"),
                ("size", "size"),
                ("label", "text"),
                ("shape", "shape"),
                ("wedge_size", "wedge-size"),
                ("path", "path"),
                ("geometry", "geometry"),
            ):
                expression = spec.get(key)
                if expression:
                    if expression == "Measure Values":
                        expression = "Multiple Values"
                    etree.SubElement(
                        enc,
                        tag,
                        column=helper._field_ref(instances, expression, ds_name),
                    )
            details = spec.get("detail", [])
            if isinstance(details, str):
                details = [details]
            detail_fields = details + spec.get("map_fields", [])
            # Keep the legacy geometry fallback for layers without Detail.
            # Opt in when a spatial mark must also retain a business ID.
            if spec.get("geometry") and spec.get("geometry_as_detail", not detail_fields):
                detail_fields = [spec["geometry"], *detail_fields]
            references = dict.fromkeys(
                helper._field_ref(instances, expression, ds_name) for expression in detail_fields
            )
            for ref in references:
                etree.SubElement(enc, "lod", column=ref)
            if mark in {"Map", "Multipolygon"} and not spec.get("geometry"):
                etree.SubElement(
                    enc, "geometry", column=f"[{ds_name}].[Geometry (generated)]"
                )
            tooltip = spec.get("tooltip", [])
            if isinstance(tooltip, str):
                tooltip = [tooltip]
            for expression in tooltip:
                instance = context._tooltip_instance_for_expression(expression)
                ref = (
                    context.field_registry.resolve_full_reference(instance.instance_name)
                    if instance is not None
                    else helper._field_ref(instances, expression, ds_name)
                )
                etree.SubElement(enc, "tooltip", column=ref)
            rule = etree.SubElement(
                etree.SubElement(pane, "style"), "style-rule", element="mark"
            )
            for key, attr in (
                ("mark_size_value", "size"),
                ("mark_color", "mark-color"),
                ("stroke_color", "stroke-color"),
                ("has_stroke", "has-stroke"),
            ):
                if key in spec:
                    value = (
                        str(spec[key]).lower()
                        if isinstance(spec[key], bool)
                        else str(spec[key])
                    )
                    etree.SubElement(rule, "format", attr=attr, value=value)
            etree.SubElement(
                rule,
                "format",
                attr="mark-labels-show",
                value="true" if spec.get("label") else "false",
            )
            for expression in spec.get("measure_values", []):
                if expression not in measures:
                    measures.append(expression)
            helper._apply_color_map(instances, spec, table.find("view"))
        view = table.find("view")
        for old_filter in view.findall("filter"):
            if old_filter.get("column", "").endswith("].[:Measure Names]"):
                view.remove(old_filter)
        for source_name, measures in measures_by_source.items():
            source_context, source_instances = (
                contexts[source_name] if contexts is not None
                else (self, primary_instances)
            )
            helper.field_registry = source_context.field_registry
            helper._datasource = source_context._datasource
            helper._append_measure_names_filter(view, source_instances, source_name, measures)

    def _build_multi_layer(self, table, ds_name, instances):
        """Build multi-layer panes with ``customization-axis='layer'``."""
        # Ensure Tableau knows this workbook uses layers
        # Repeated longitude axes are legacy spatial overlays, not the
        # modern customization-axis="layer" feature.
        self._ensure_manifest_entry("MapboxVectorStylesAndLayers")

        # Remove the existing empty <panes> and create a new one
        old_panes = table.find("panes")
        if old_panes is not None:
            table.remove(old_panes)

        panes_el = etree.SubElement(table, "panes")

        # Tableau spatial layer worksheets retain a base pane for the
        # geographic canvas, followed by one pane per authored geometry.
        base_cfg = self.map_layers[0]
        base_pane = etree.SubElement(panes_el, "pane")
        base_pane.set("selection-relaxation-option", "selection-relaxation-disallow")
        base_view = etree.SubElement(base_pane, "view")
        etree.SubElement(base_view, "breakdown").set("value", "auto")
        etree.SubElement(base_pane, "mark").set("class", "Automatic")
        if base_cfg.get("mark_sizing_off"):
            etree.SubElement(
                base_pane, "mark-sizing",
                {"mark-sizing-setting": "marks-scaling-off"},
            )
        base_enc = etree.SubElement(base_pane, "encodings")
        for tag, field in (
            ("color", base_cfg.get("color")),
            ("lod", base_cfg.get("detail")),
        ):
            if field and field in instances:
                etree.SubElement(
                    base_enc,
                    tag,
                    {
                        "column": self.field_registry.resolve_full_reference(
                            instances[field].instance_name
                        )
                    },
                )
        etree.SubElement(base_pane, "style")

        for idx, layer_cfg in enumerate(self.map_layers):
            mark_type = layer_cfg.get("mark_type", "Automatic")
            is_multipolygon = mark_type == "Multipolygon"
            layer_geometry = layer_cfg.get("geometry")

            pane = etree.SubElement(panes_el, "pane")
            if idx > 0:
                layer_title = layer_geometry or self.geographic_field
                pane.set("generated-title", f"{layer_title} ({idx + 1})" if idx > 1
                         else layer_title)
            pane.set("id", str(idx + 1))
            if "inert" in layer_cfg:
                pane.set("inert", str(layer_cfg["inert"]).lower())
            pane.set("x-axis-name", f"[{ds_name}].[Longitude (generated)]")
            if idx > 0:
                pane.set("x-index", str(idx))
            pane.set("selection-relaxation-option",
                     "selection-relaxation-disallow" if is_multipolygon
                     else "selection-relaxation-allow")

            # <view><breakdown value='auto' /></view>
            pane_view = etree.SubElement(pane, "view")
            etree.SubElement(pane_view, "breakdown").set("value", "auto")

            # <mark class="..."/>
            mark_el = etree.SubElement(pane, "mark")
            mark_el.set("class", mark_type)

            # Optional mark-sizing
            if layer_cfg.get("mark_sizing_off"):
                ms_el = etree.SubElement(pane, "mark-sizing")
                ms_el.set("mark-sizing-setting", "marks-scaling-off")

            # --- Encodings ---
            l_color = layer_cfg.get("color")
            l_size = layer_cfg.get("size")
            l_label = layer_cfg.get("label")
            l_detail = layer_cfg.get("detail")
            l_tooltip = layer_cfg.get("tooltip")

            has_enc = any(
                x is not None
                for x in (
                    layer_geometry,
                    l_color,
                    l_size,
                    l_label,
                    l_detail,
                    l_tooltip,
                )
            ) \
                or is_multipolygon or self.geographic_field or self.map_fields
            if has_enc:
                enc_el = etree.SubElement(pane, "encodings")

                if l_color and l_color in instances:
                    ce = etree.SubElement(enc_el, "color")
                    ce.set("column", self.field_registry.resolve_full_reference(
                        instances[l_color].instance_name))

                if l_size and l_size in instances:
                    se = etree.SubElement(enc_el, "size")
                    se.set("column", self.field_registry.resolve_full_reference(
                        instances[l_size].instance_name))

                if l_label and l_label in instances:
                    text = etree.SubElement(enc_el, "text")
                    text.set("column", self.field_registry.resolve_full_reference(
                        instances[l_label].instance_name))

                if l_detail and l_detail in instances:
                    lod = etree.SubElement(enc_el, "lod")
                    lod.set("column", self.field_registry.resolve_full_reference(
                        instances[l_detail].instance_name))

                if l_tooltip:
                    tt_list = [l_tooltip] if isinstance(l_tooltip, str) else l_tooltip
                    for tt in tt_list:
                        # Prefer the tooltip-correct instance (Attribute for
                        # dim, Sum for measure).  Fall back to the default
                        # lookup for explicit aggregations like SUM(field).
                        tt_ci = self._tooltip_instance_for_expression(tt)
                        if tt_ci is None and tt in instances:
                            tt_ci = instances[tt]
                        if tt_ci is not None:
                            te = etree.SubElement(enc_el, "tooltip")
                            te.set("column", self.field_registry.resolve_full_reference(
                                tt_ci.instance_name))

                # LOD fields (geographic + map_fields) on every layer
                if (
                    not layer_geometry
                    and self.geographic_field
                    and self.geographic_field in instances
                ):
                    lod = etree.SubElement(enc_el, "lod")
                    lod.set("column", self.field_registry.resolve_full_reference(
                        instances[self.geographic_field].instance_name))

                if self.map_fields:
                    for mf in self.map_fields:
                        try:
                            mf_ci = self.field_registry.parse_expression(mf)
                            lod = etree.SubElement(enc_el, "lod")
                            lod.set("column", self.field_registry.resolve_full_reference(
                                mf_ci.instance_name))
                        except (KeyError, ValueError):
                            pass

                if layer_geometry and layer_geometry in instances:
                    geom_lod = etree.SubElement(enc_el, "lod")
                    geom_lod.set("column", self.field_registry.resolve_full_reference(
                        instances[layer_geometry].instance_name))
                    geom = etree.SubElement(enc_el, "geometry")
                    geom.set("column", self.field_registry.resolve_full_reference(
                        instances[layer_geometry].instance_name))
                elif is_multipolygon:
                    geom = etree.SubElement(enc_el, "geometry")
                    geom.set("column", f"[{ds_name}].[Geometry (generated)]")

            # --- Pane style ---
            pane_style = etree.SubElement(pane, "style")
            sr = etree.SubElement(pane_style, "style-rule")
            sr.set("element", "mark")

            mark_color = layer_cfg.get("mark_color")
            mark_size_value = layer_cfg.get("mark_size_value")
            has_stroke = layer_cfg.get("has_stroke", False)
            stroke_color = layer_cfg.get("stroke_color", "#000000")

            if mark_size_value:
                fmt = etree.SubElement(sr, "format")
                fmt.set("attr", "size")
                fmt.set("value", str(mark_size_value))

            fmt_cull = etree.SubElement(sr, "format")
            fmt_cull.set("attr", "mark-labels-cull")
            fmt_cull.set("value", "true")

            if mark_color:
                fmt_mc = etree.SubElement(sr, "format")
                fmt_mc.set("attr", "mark-color")
                fmt_mc.set("value", mark_color)

            if has_stroke:
                fmt_hs = etree.SubElement(sr, "format")
                fmt_hs.set("attr", "has-stroke")
                fmt_hs.set("value", "true")
                fmt_sc = etree.SubElement(sr, "format")
                fmt_sc.set("attr", "stroke-color")
                fmt_sc.set("value", stroke_color)

            fmt_show = etree.SubElement(sr, "format")
            fmt_show.set("attr", "mark-labels-show")
            fmt_show.set("value", "true" if l_label else "false")

        # Ensure <panes> is placed before <rows>/<cols> in the table
        rows_el = table.find("rows")
        if rows_el is not None:
            rows_el.addprevious(panes_el)
