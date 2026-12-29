"""Validate physical Hyper joins and build their native Tableau predicates."""

from __future__ import annotations

from typing import Any

from lxml import etree

from .connections import (
    _apply_external_field_overrides,
    _excel_local_name,
    _inspect_hyper_fields,
)

_OPERATORS = ("=", "<>", "<", "<=", ">", ">=")
_OPTIONS = {"left", "right", "op", "left_if_null", "right_if_null"}


def _identifier(name: str) -> str:
    # Every field is bracket-qualified before it enters a Tableau expression.
    if (
        not isinstance(name, str)
        or not name
        or name != name.strip()
        or any(ch in name for ch in "[]")
        or not name.isprintable()
    ):
        raise ValueError(f"Invalid Hyper join identifier: {name!r}")
    return name


def _side(
    condition: dict[str, Any], side: str, alias: str, fields: dict[str, str]
) -> tuple[str, str]:
    column = _identifier(condition.get(side))
    if column not in fields:
        raise ValueError(f"Missing {side} join field: {column}")
    expression = f"[{alias}].[{column}]"
    datatype = fields[column]
    fallback = f"{side}_if_null"
    if fallback in condition:
        if condition[fallback] != "today" or datatype != "date":
            raise ValueError(f"{fallback} supports only 'today' on date fields")
        expression = f"IFNULL({expression}, TODAY())"
    return expression, datatype


def prepare_physical_join(
    filepath: str,
    left: str,
    right: str,
    conditions: list[dict],
    *,
    join_type: str,
    left_alias: str | None,
    right_alias: str | None,
    field_overrides: dict[str, dict[str, str]] | None,
) -> tuple[list[dict], etree._Element]:
    """Validate before replacing any connection or field in the editor."""
    if join_type not in ("inner", "left"):
        raise ValueError("Hyper physical join_type must be 'inner' or 'left'")
    if not isinstance(conditions, (list, tuple)) or not conditions:
        raise ValueError("Provide at least one Hyper join condition")
    names = [_identifier(left), _identifier(right)]
    aliases = [
        _identifier(left if left_alias is None else left_alias),
        _identifier(right if right_alias is None else right_alias),
    ]
    if aliases[0].casefold() == aliases[1].casefold():
        raise ValueError("Use distinct aliases for the two sides of a Hyper join")

    tables = []
    field_types = []
    inspected = {}
    for name, alias in zip(names, aliases):
        if name not in inspected:
            inspected[name] = _inspect_hyper_fields(filepath, name)
        fields = inspected[name]
        if not fields:
            raise ValueError(f"Cannot inspect Hyper table: {name}")
        field_types.append({_identifier(f["name"]): f["datatype"] for f in fields})
        # Self-joins require independent field metadata on either side.
        tables.append(
            {
                "name": alias,
                "physical_table": f"[Extract].[{name}]",
                "fields": [dict(f) for f in fields],
            }
        )
    tables = _apply_external_field_overrides(tables, field_overrides)
    # Detect collisions with generated "Key (alias)" names and user captions.
    seen = set()
    for index, table in enumerate(tables):
        for field in table["fields"]:
            local = _excel_local_name(
                field["name"],
                table["name"],
                is_primary=index == 0,
                is_shared=field["name"] in field_types[1 - index],
            )[1:-1]
            labels = {local.casefold(), field.get("caption", local).casefold()}
            if seen & labels:
                raise ValueError(f"Ambiguous Hyper join column or caption: {local}")
            seen.update(labels)

    relation = etree.Element("relation", type="join", join=join_type)
    clause = etree.SubElement(relation, "clause", type="join")
    parent = (
        etree.SubElement(clause, "expression", op="AND")
        if len(conditions) > 1
        else clause
    )
    for condition in conditions:
        if not isinstance(condition, dict) or set(condition) - _OPTIONS:
            raise ValueError(f"Unsupported Hyper join condition options: {condition!r}")
        op = condition.get("op")
        if op not in _OPERATORS:
            raise ValueError(f"Unsupported Hyper join operator: {op!r}")
        lhs, a = _side(condition, "left", aliases[0], field_types[0])
        rhs, b = _side(condition, "right", aliases[1], field_types[1])
        if a != b or a == "spatial" or (a == "boolean" and op not in ("=", "<>")):
            raise ValueError(f"Incompatible Hyper join datatypes: {a} {op} {b}")
        predicate = etree.SubElement(parent, "expression", op=op)
        etree.SubElement(predicate, "expression", op=lhs)
        etree.SubElement(predicate, "expression", op=rhs)
    return tables, relation
