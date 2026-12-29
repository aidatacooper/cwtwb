"""Field registry and reference name mapping.

Maps user-friendly field names (e.g. Sales) to TWB internal references
(e.g. [Sales (Orders)]), and parses field expressions
(e.g. SUM(Sales) -> [sum:Sales (Orders):qk]).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, replace
from typing import Iterable, Optional


# ---------- Aggregation function detection ----------

# Regex to detect if a formula already contains aggregation functions.
# Used to decide derivation for calculated fields:
# - If formula has aggregation (e.g. SUM(...)) -> derivation="User" (don't aggregate again)
# - If formula has no aggregation (e.g. [Profit] / [Sales]) -> derivation="Sum"
_AGGREGATE_FUNCTION_RE = re.compile(
    r"\b(SUM|AVG|COUNT|COUNTD|MIN|MAX|MEDIAN|PERCENTILE|ATTR|COLLECT)\s*\(",
    re.IGNORECASE,
)


# ---------- Aggregation / Date-part -> TWB derivation mapping ----------

_DERIVATION_MAP: dict[str, str] = {
    "SUM": "Sum",
    "AVG": "Avg",
    "COUNT": "Count",
    "COUNTD": "CountD",
    "MIN": "Min",
    "MAX": "Max",
    "MEDIAN": "Median",
    # PERCENTILE(expr, number) is an aggregate; Tableau stores its
    # column-instance derivation as ``User`` (there is no dedicated
    # percentile derivation enum).
    "PERCENTILE": "User",
    # Tableau's column-instance derivation enum is ``Attribute``.  The
    # historical ``Attr`` shorthand is only an internal abbreviation and is
    # rejected by Tableau's workbook semantic validator.
    "ATTR": "Attribute",
    "COLLECT": "Collect",
    "AGG": "User",
    "YEAR": "Year",
    "QUARTER": "Quarter",
    "MONTH": "Month",
    "DAY": "Day",
    "WEEK": "Week",
    "WEEKDAY": "Weekday",
    "MY": "MY",
    "DAYTRUNC": "Day-Trunc",
    "WEEKTRUNC": "Week-Trunc",
    "MONTHTRUNC": "Month-Trunc",
    "QUARTERTRUNC": "Quarter-Trunc",
    "YEARTRUNC": "Year-Trunc",
    # Continuous exact-date axis. Tableau stores this as derivation=None with
    # a quantitative key, unlike the discrete date-part derivations above.
    "EXACTDATE": "None",
}

# Derivation abbreviations (used for column-instance name generation)
_DERIVATION_ABBR: dict[str, str] = {
    "None": "none",
    "User": "usr",
    "Sum": "sum",
    "Avg": "avg",
    "Count": "cnt",
    "CountD": "cntd",
    "Min": "min",
    "Max": "max",
    "Median": "med",
    "Attr": "attr",
    "Attribute": "attr",
    "Collect": "clct",
    "Year": "yr",
    "Quarter": "qr",
    "Month": "mn",
    "Day": "day",
    "Week": "wk",
    "Weekday": "wd",
    "MY": "my",
    "Day-Trunc": "tdy",
    "Week-Trunc": "twk",
    "Month-Trunc": "tmn",
    "Quarter-Trunc": "tqr",
    "Year-Trunc": "tyr",
}

# Temporal derivations (result type is ordinal key)
_TEMPORAL_DERIVATIONS = {"Year", "Quarter", "Month", "Day", "Week", "Weekday", "MY"}

# Derivations Tableau can expose as discrete aggregate headers while preserving
# the aggregate operation in the column instance (for example [sum:Sales:ok]).
_DISCRETE_AGGREGATE_DERIVATIONS = {
    "Sum",
    "Avg",
    "Count",
    "CountD",
    "Min",
    "Max",
    "Median",
    "Attribute",
}

# Aggregate functions whose trailing arguments are not field references
# (e.g. the numeric constant in ``PERCENTILE(expr, 0.25)``). Only the first
# top-level argument names the field being aggregated.
_MULTI_ARG_AGGREGATE_FUNCTIONS = {"PERCENTILE"}


def _first_argument(argument_text: str) -> str:
    """Return the first top-level comma-separated argument of an expression."""

    depth = 0
    for index, char in enumerate(argument_text):
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif char == "," and depth == 0:
            return argument_text[:index].strip()
    return argument_text.strip()

# Expression regex: FUNC(field) or bare field
_EXPR_RE = re.compile(
    r"^([A-Z]+)\((.+)\)$"  # FUNC(field)
)

# Tableau column-instance names are generated output, not valid user input.
# Example: [sum:Sales:qk] is the internal reference for SUM(Sales).
_COLUMN_INSTANCE_RE = re.compile(
    r"^(?:\[[^\]]+\]\.)?\[?"
    r"(sum|avg|cnt|cntd|min|max|med|attr|clct|none|usr|yr|qr|mn|day|wk|wd|my|tdy|tmn|tqr|tyr)"
    r":.+:(nk|qk|ok)(?::\d+)?\]?$",
    re.IGNORECASE,
)

logger = logging.getLogger(__name__)


# --- Measure intent helpers ---

AGGREGATE_FUNCTION_PREFIXES = (
    "runningpercent(",
    "sum(",
    "avg(",
    "count(",
    "countd(",
    "min(",
    "max(",
    "median(",
    "percentile(",
    "attr(",
    "month(",
    "quarter(",
    "year(",
    "week(",
    "weekday(",
    "day(",
    "hour(",
    "minute(",
    "second(",
    "date(",
    "datetime(",
    "dateadd(",
    "datediff(",
    "datetrunc(",
    "dateparse(",
    "my(",
    "daytrunc(",
    "weektrunc(",
    "monthtrunc(",
    "quartertrunc(",
    "yeartrunc(",
    "exactdate(",
    "discrete(",
)

DATE_FIELD_HINTS = (
    # English
    "date",
    "time",
    "year",
    "month",
    "quarter",
    "week",
    "weekday",
    "day",
    "hour",
    "minute",
    "second",
    # Chinese
    "日期",
    "时间",
    "年",
    "月",
    "季度",
    "周",
    "星期",
    "日",
    "天",
    "小时",
    "分钟",
    "秒",
)


def is_expression(value: str) -> bool:
    """Return whether a string already looks like a Tableau expression."""

    text = str(value).strip()
    if not text:
        return False
    if text.startswith("["):
        return True
    lower = text.casefold()
    return any(lower.startswith(prefix) for prefix in AGGREGATE_FUNCTION_PREFIXES)


def looks_like_column_instance_name(value: str) -> bool:
    """Return whether a string looks like a generated Tableau column-instance."""

    text = str(value).strip()
    if not text:
        return False
    return bool(_COLUMN_INSTANCE_RE.match(text))


def looks_like_date_field_name(field_name: str) -> bool:
    """Return whether a bare field name looks like a date or time field."""

    text = str(field_name).strip()
    if not text:
        return False
    normalized = " ".join(text.casefold().replace("_", " ").replace("-", " ").split())
    return any(token in normalized for token in DATE_FIELD_HINTS)


def default_date_expression(field_name: str) -> str:
    """Return the default Tableau date binding for a bare field name."""

    text = str(field_name).strip()
    if not text:
        return ""
    if is_expression(text):
        return text
    return f"MONTH({text})"


def default_measure_expression(
    field_name: str,
    *,
    known_calculated_name: str = "",
    calculated_field_names: set[str] | None = None,
) -> str:
    """Return the canonical view expression for a measure-like field."""

    text = str(field_name).strip()
    if not text:
        return ""
    if is_expression(text):
        return text
    known_text = str(known_calculated_name).strip()
    if known_text:
        return known_text
    if calculated_field_names is None:
        calculated_field_names = set()
    if text in calculated_field_names:
        return text
    if looks_like_date_field_name(text):
        return default_date_expression(text)
    normalized = " ".join(text.casefold().replace("_", " ").replace("-", " ").split())
    if normalized == "discount":
        return f"AVG({text})"
    return f"SUM({text})"


def default_view_expression(
    field_name: str,
    *,
    role: str = "",
    is_calculated: bool = False,
    calculated_field_names: set[str] | None = None,
) -> str:
    """Return the canonical view binding for a field.

    Non-calculated measures are promoted to SUM(...). Dimensions and explicit
    expressions are preserved.
    """

    text = str(field_name).strip()
    if not text:
        return ""
    if is_expression(text):
        return text
    if role == "measure" and not is_calculated:
        if looks_like_date_field_name(text):
            return default_date_expression(text)
        return default_measure_expression(text, calculated_field_names=calculated_field_names)
    return text


def normalize_measure_args(
    measure_args: dict[str, str],
    *,
    keys: Iterable[str],
    calculated_field_names: set[str] | None = None,
) -> dict[str, str]:
    """Return a copy of measure-like recipe args with default expressions applied."""

    normalized = dict(measure_args)
    for key in keys:
        value = str(normalized.get(key, "")).strip()
        if value:
            normalized[key] = default_measure_expression(
                value,
                calculated_field_names=calculated_field_names,
            )
    return normalized


@dataclass
class FieldInfo:
    """Complete metadata for a single field."""

    display_name: str       # User-visible name, e.g. Sales
    local_name: str         # TWB internal name, e.g. [Sales (Orders)]
    datatype: str           # real / string / integer / date / boolean
    role: str               # dimension / measure
    field_type: str         # nominal / quantitative / ordinal
    is_calculated: bool = False
    formula: str = ""       # Calculation formula (only for calculated fields)
    is_table_calculation: bool = False
    calculation_class: str = ""


@dataclass
class ColumnInstance:
    """All attributes of a column-instance, used for XML generation."""

    column_local_name: str   # e.g. [Sales (Orders)]
    derivation: str          # e.g. Sum / None
    instance_name: str       # e.g. [sum:Sales (Orders):qk]
    pivot: str = "key"
    ci_type: str = ""        # nominal / quantitative / ordinal
    is_direct: bool = False  # categorical groups bind to the column itself
    running_percent_order: str = ""  # Tableau cumulative total, then percent of total


class FieldRegistry:
    """Field name -> TWB internal reference mapping table."""

    def __init__(self, datasource_name: str, allow_unknown_fields: bool = False):
        """Initialize registry state for one datasource namespace."""
        self.datasource_name = datasource_name
        self.allow_unknown_fields = allow_unknown_fields
        self._fields: dict[str, FieldInfo] = {}

    def set_unknown_field_policy(self, *, allow_unknown_fields: bool) -> None:
        """Control whether unknown fields can be auto-registered."""

        self.allow_unknown_fields = allow_unknown_fields

    # ---- Registration ----

    def register(
        self,
        display_name: str,
        local_name: str,
        datatype: str,
        role: str,
        field_type: str,
        is_calculated: bool = False,
        formula: str = "",
        is_table_calculation: bool = False,
        calculation_class: str = "",
    ) -> None:
        """Register one field and its Tableau metadata in the lookup table."""
        info = FieldInfo(
            display_name=display_name,
            local_name=local_name,
            datatype=datatype,
            role=role,
            field_type=field_type,
            is_calculated=is_calculated,
            formula=formula,
            is_table_calculation=is_table_calculation,
            calculation_class=calculation_class,
        )
        self._fields[display_name] = info
        # Also register under local_name (stripped of brackets) so that
        # formula resolution can find fields by their internal TWB name.
        # This is critical for calculated fields whose formulas reference
        # other calculated fields by source-side names.
        clean_local = local_name.strip("[]")
        # An explicit column definition may follow auto-detected database
        # metadata. Keep both spellings bound to the same column definition
        # without overwriting a caption owned by a different field.
        previous = self._fields.get(clean_local)
        if clean_local != display_name and (
            previous is None or previous.local_name == local_name
        ):
            self._fields[clean_local] = info

    def unregister(self, display_name: str) -> None:
        """Remove a field mapping if it exists."""
        info = self._fields.pop(display_name, None)
        if info is None:
            return
        stale_keys = [key for key, value in self._fields.items() if value is info]
        for key in stale_keys:
            self._fields.pop(key, None)

    def remove(self, display_name: str) -> None:
        """Alias of unregister() kept for API readability."""
        self.unregister(display_name)

    # ---- Queries ----

    def get(self, display_name: str) -> Optional[FieldInfo]:
        """Return field metadata by display name, or None when unknown."""
        return self._fields.get(display_name)

    def all_fields(self) -> list[FieldInfo]:
        """Return all registered fields in insertion order."""
        return list(self._fields.values())

    def dimensions(self) -> list[FieldInfo]:
        """Return only fields declared as dimensions."""
        return [f for f in self._fields.values() if f.role == "dimension"]

    def measures(self) -> list[FieldInfo]:
        """Return only fields declared as measures."""
        return [f for f in self._fields.values() if f.role == "measure"]

    # ---- Expression parsing ----

    def parse_expression(self, expr: str) -> ColumnInstance:
        """Parse a user expression into a ColumnInstance.

        Supported formats:
          - "SUM(Sales)"        -> derivation=Sum, field=Sales
          - "Category"          -> derivation=None, field=Category
          - "YEAR(Order Date)"  -> derivation=Year, field=Order Date
        """
        raw_expr = str(expr).strip()
        if raw_expr.startswith('RUNNINGPERCENT('):
            match = re.fullmatch(r"RUNNINGPERCENT\(\s*((?:SUM|COUNTD|COUNT)\(.+\))\s*,\s*([^,]+?)\s*\)", raw_expr)
            if not match:
                raise ValueError("RUNNINGPERCENT needs an aggregate and one addressing dimension")
            inner = self.parse_expression(match.group(1))
            order = self.parse_expression(match.group(2))
            if inner.ci_type != "quantitative" or order.ci_type not in {"nominal","ordinal"} or order.derivation != "None":
                raise ValueError("RUNNINGPERCENT requires a numeric measure and a discrete dimension")
            prefix = {"Sum":"sum","CountD":"ctd","Count":"cnt"}[inner.derivation]
            return replace(inner, running_percent_order=order.instance_name,
                           instance_name=f"[pcto:cum:{prefix}:{inner.column_local_name[1:-1]}:qk:1]")
        discrete = re.fullmatch(r"DISCRETE\((.+)\)", raw_expr)
        if discrete:
            inner = self.parse_expression(discrete.group(1).strip())
            if inner.derivation not in {
                "Day-Trunc",
                "Week-Trunc",
                "Month-Trunc",
                "Quarter-Trunc",
                "Year-Trunc",
                *_DISCRETE_AGGREGATE_DERIVATIONS,
            }:
                raise ValueError(
                    "DISCRETE requires a date truncation or aggregate expression"
                )
            return replace(
                inner,
                ci_type="ordinal",
                instance_name=re.sub(r":(?:qk|nk)\]$", ":ok]", inner.instance_name),
            )
        if looks_like_column_instance_name(raw_expr):
            raise ValueError(
                f"Invalid field expression '{expr}': this looks like a generated "
                "Tableau column-instance name. Pass a user-facing field expression "
                "such as 'Number of Tasks' or 'SUM(Number of Tasks)' instead."
            )

        clean_expr = raw_expr.split(".")[-1].strip("[]")
        if raw_expr in self._fields or clean_expr in self._fields:
            m = None
            field_name = raw_expr
            derivation = "None"
        else:
            m = _EXPR_RE.match(raw_expr)
            if m:
                func_name = m.group(1).upper()
                field_name = m.group(2).strip()
                if func_name in _MULTI_ARG_AGGREGATE_FUNCTIONS:
                    field_name = _first_argument(field_name)
                if looks_like_column_instance_name(field_name):
                    raise ValueError(
                        f"Invalid field expression '{expr}': aggregation functions must "
                        "wrap user-facing field names, not generated Tableau "
                        "column-instance names."
                    )
                derivation = _DERIVATION_MAP.get(func_name)
                if derivation is None:
                    raise ValueError(
                        f"Unsupported aggregation function: {func_name}. "
                        f"Supported: {', '.join(_DERIVATION_MAP.keys())}"
                    )
            else:
                field_name = raw_expr
                derivation = "None"

        # Look up the field
        fi = self._find_field(field_name)
        if derivation in {"Week-Trunc", "Month-Trunc", "Quarter-Trunc", "Year-Trunc"} and fi.datatype not in {"date", "datetime"}:
            raise ValueError("Continuous date truncation requires a date or datetime field")

        def _is_aggregated_formula(formula_text: str, depth: int = 0) -> bool:
            if depth > 10 or not formula_text:
                return False
            # Scoped and table-scoped LOD expressions return row-level values. Their
            # inner SUM/AVG/etc. must not promote the outer field to AGG.
            outer_formula = re.sub(r"//[^\r\n]*", "", formula_text)
            outer_formula = re.sub(
                r"\{.*?\}",
                "",
                outer_formula,
                flags=re.IGNORECASE | re.DOTALL,
            )
            if _AGGREGATE_FUNCTION_RE.search(outer_formula):
                return True
            if any(name not in {self.datasource_name, "Parameters"}
                   for name in re.findall(r"\[([^\]]+)\]\.\[[^\]]+\]", outer_formula)):
                return True
            refs = re.findall(r"\[([^\]]+)\]", outer_formula)
            for ref in refs:
                if ref in self._fields:
                    ref_fi = self._fields[ref]
                    if ref_fi.is_calculated and _is_aggregated_formula(ref_fi.formula, depth + 1):
                        return True
            return False

        if fi.datatype == "spatial" and derivation == "None":
            derivation = "Collect"
        elif fi.is_calculated and derivation == "None":
            if fi.is_table_calculation:
                derivation = "User"
            elif fi.formula and _is_aggregated_formula(fi.formula):
                derivation = "User"
            elif fi.role == "measure" and fi.field_type == "quantitative":
                derivation = "Sum"

        # Determine type suffix
        if m and m.group(1).upper() == "EXACTDATE":
            ci_type = "quantitative"
        elif derivation in ("None", "User", "Collect", "Attribute"):
            ci_type = fi.field_type   # nominal / quantitative — preserve field's own type
        elif derivation in _TEMPORAL_DERIVATIONS:
            ci_type = "ordinal"
        elif derivation in {"Day-Trunc", "Week-Trunc", "Month-Trunc", "Quarter-Trunc", "Year-Trunc"}:
            ci_type = "quantitative"
        else:
            ci_type = "quantitative"

        # Type suffix abbreviation
        type_suffix = {"nominal": "nk", "quantitative": "qk", "ordinal": "ok"}[
            ci_type
        ]

        if fi.calculation_class == "categorical-bin" and derivation == "None":
            return ColumnInstance(
                column_local_name=fi.local_name,
                derivation="None",
                instance_name=fi.local_name,
                ci_type=ci_type,
                is_direct=True,
            )

        if fi.calculation_class == "set" and derivation == "None":
            return ColumnInstance(
                column_local_name=fi.local_name,
                derivation="InOut",
                instance_name=f"[io:{fi.local_name.strip('[]')}:nk]",
                ci_type="nominal",
            )

        # Derivation abbreviation
        deriv_abbr = _DERIVATION_ABBR[derivation]

        instance_name = f"[{deriv_abbr}:{fi.local_name.strip('[]')}:{type_suffix}]"

        return ColumnInstance(
            column_local_name=fi.local_name,
            derivation=derivation if derivation != "None" else "None",
            instance_name=instance_name,
            ci_type=ci_type,
        )

    def default_view_expression(self, expr: str) -> str:
        """Return the default Tableau view binding for a field expression.

        Bare, non-calculated measures are promoted to SUM(...) so chart builders
        can treat raw measures as aggregated values without the caller having to
        spell out the aggregation every time.

        Date/datetime fields are automatically wrapped with MONTH() to produce
        a proper temporal dimension binding.
        """
        text = str(expr).strip()
        if not text:
            return ""
        # If already an explicit expression (contains parentheses or starts with [),
        # return as-is.
        if is_expression(text):
            return text
        ci = self.parse_expression(text)
        if ci.derivation != "None":
            return text
        fi = self._find_field(text)
        # Auto-wrap date/datetime fields with MONTH() when used as a bare field name.
        if fi.datatype in ("date", "datetime") and looks_like_date_field_name(text):
            return f"MONTH({text})"
        return default_view_expression(
            text,
            role=fi.role,
            is_calculated=fi.is_calculated,
        )

    def resolve_full_reference(self, instance_name: str) -> str:
        """Generate a fully-qualified reference with datasource prefix.

        e.g. [federated.xxx].[sum:Sales (Orders):qk]
        """
        return f"[{self.datasource_name}].{instance_name}"

    # ---- Internal methods ----

    def _find_field(self, name: str, *, allow_unknown: bool = True) -> FieldInfo:
        """Find a field by display name, with exact and fuzzy matching.
        Unknown fields raise by default to avoid silent mapping mistakes.
        Set ``allow_unknown_fields=True`` to keep legacy auto-registration behavior.
        """
        # Exact match
        if name in self._fields:
            return self._fields[name]

        # Cleaned match (strip brackets and optional table/datasource prefix like [Orders].[Sales])
        clean_name = name.split(".")[-1].strip("[]")
        if clean_name in self._fields:
            return self._fields[clean_name]

        # Case-insensitive match
        name_lower = name.lower()
        for k, v in self._fields.items():
            if k.lower() == name_lower or k.strip("[]").lower() == clean_name.lower():
                return v

        if not allow_unknown or not self.allow_unknown_fields:
            examples = ", ".join(sorted(self._fields.keys())[:10])
            if len(self._fields) > 10:
                examples += ", ..."
            raise KeyError(
                f"Unknown field '{name}'. Register the field before use, "
                f"or enable allow_unknown_fields for compatibility. "
                f"Known fields: {examples or '(none)'}."
            )

        # Legacy compatibility mode: dynamic registration with heuristics.
        guessed_role = "dimension"
        guessed_datatype = "string"
        guessed_type = "nominal"

        lower_name = name.lower()
        if any(kw in lower_name for kw in ["sales", "profit", "discount", "quantity", "amount", "cost", "id"]):
            guessed_role = "measure"
            guessed_datatype = "real"
            guessed_type = "quantitative"

        self.register(
            display_name=name,
            local_name=f"[{name}]",
            datatype=guessed_datatype,
            role=guessed_role,
            field_type=guessed_type,
            is_calculated=False,
        )
        logger.warning(
            "Auto-registered unknown field '%s' (role=%s, datatype=%s, type=%s).",
            name,
            guessed_role,
            guessed_datatype,
            guessed_type,
        )
        return self._fields[name]
