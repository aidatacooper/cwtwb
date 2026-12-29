"""Structured native extension authoring, independent of templates."""

# Input validation consistently raises ValueError, matching other authoring APIs.
# ruff: noqa: TRY004

from __future__ import annotations

import base64
import copy
import json
import re
from urllib.parse import urlparse
from uuid import uuid4

from lxml import etree

_ENCODING_IDS = "_.fcp.VizExtensionsDupEncodingUUID.true..."


def _text(value, name, *, empty=False):
    if not isinstance(value, str) or (not empty and not value.strip()):
        raise ValueError(f"{name} must be a string")
    return value


def _url(value, name):
    value = _text(value, name)
    parsed = urlparse(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise ValueError(f"{name} must be an HTTPS URL without credentials")
    return value


def _manifest(config, kind="dashboard"):
    if not isinstance(config, dict):
        raise ValueError("manifest must be a structured mapping")
    allowed = {
        "id",
        "version",
        "url",
        "name",
        "description",
        "author",
        "min_api_version",
        "manifest_version",
        "locale",
        "icon",
        "name_resource_id",
        "resources",
        "configure_menu",
        "permissions",
    }
    if kind == "worksheet":
        allowed.update({"encodings", "disable_sorting_ui"})
    if set(config) - allowed:
        raise ValueError("Unknown extension manifest keys")
    extension_id = _text(config.get("id"), "id")
    version = _text(config.get("version"), "version")
    url = _url(config.get("url"), "url")
    for value in (extension_id, version):
        if any(char in value for char in "[]"):
            raise ValueError("Extension identity cannot contain brackets")
    author = config.get("author")
    if not isinstance(author, dict) or set(author) - {
        "name",
        "email",
        "website",
        "organization",
    }:
        raise ValueError("author must contain structured author metadata")
    author_values = {
        key: _text(author.get(key), f"author.{key}", empty=key == "email")
        for key in ("name", "email", "website")
    }
    _url(author_values["website"], "author.website")
    if "organization" in author:
        author_values["organization"] = _text(
            author["organization"], "organization", empty=True
        )
    versions = {
        key: config.get(key, default)
        for key, default in (("manifest_version", "0.1"), ("min_api_version", "1.0"))
    }
    if any(
        not isinstance(v, str) or re.fullmatch(r"[0-9]+\.[0-9]+", v) is None
        for v in versions.values()
    ):
        raise ValueError("Manifest and minimum API versions require major.minor")
    icon = config.get("icon", "")
    if not isinstance(icon, str):
        raise ValueError("icon must be base64 text")
    try:
        base64.b64decode(icon, validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("icon must be valid base64") from exc
    permissions = config.get("permissions", [])
    if (
        not isinstance(permissions, list)
        or any(not isinstance(p, str) or p != "full data" for p in permissions)
        or len(set(permissions)) != len(permissions)
    ):
        raise ValueError("Invalid extension permissions")
    configure = config.get("configure_menu", True)
    if not isinstance(configure, bool):
        raise ValueError("configure_menu must be boolean")
    element = etree.Element(
        "manifest", {"manifest-version": versions["manifest_version"]}
    )
    dashboard = etree.SubElement(
        element,
        f"{kind}-extension",
        {"id": extension_id, "extension-version": version},
    )
    etree.SubElement(dashboard, "default-locale").text = _text(
        config.get("locale", "en_US"), "locale"
    )
    name = etree.SubElement(dashboard, "name")
    name.text = _text(
        config.get("name", ""), "name", empty="name_resource_id" in config
    )
    if "name_resource_id" in config:
        name.set("resource-id", _text(config["name_resource_id"], "name_resource_id"))
    etree.SubElement(dashboard, "description").text = _text(
        config.get("description", ""), "description", empty=True
    )
    etree.SubElement(dashboard, "author", author_values)
    etree.SubElement(dashboard, "min-api-version").text = versions["min_api_version"]
    etree.SubElement(etree.SubElement(dashboard, "source-location"), "url").text = url
    etree.SubElement(dashboard, "icon").text = icon
    if permissions:
        permission_element = etree.SubElement(dashboard, "permissions")
        for permission in permissions:
            etree.SubElement(permission_element, "permission").text = permission
    if configure:
        etree.SubElement(
            etree.SubElement(dashboard, "context-menu"), "configure-context-menu-item"
        )
    slots = {}
    if kind == "worksheet":
        if "disable_sorting_ui" in config:
            disable_sorting = config["disable_sorting_ui"]
            if not isinstance(disable_sorting, bool):
                raise ValueError("disable_sorting_ui must be boolean")
            etree.SubElement(dashboard, "disable-sorting-ui").text = str(disable_sorting).lower()
        slots = _manifest_encodings(dashboard, config.get("encodings", []))
    resources = config.get("resources", {})
    if not isinstance(resources, dict):
        raise ValueError("resources must map resource identifiers to locale strings")
    if "name_resource_id" in config and config["name_resource_id"] not in resources:
        raise ValueError("Localized name resource is missing")
    if resources:
        resources_element = etree.SubElement(element, "resources")
        for resource_id, locales in resources.items():
            resource = etree.SubElement(
                resources_element, "resource", {"id": _text(resource_id, "resource id")}
            )
            if not isinstance(locales, dict) or not locales:
                raise ValueError("Each resource requires locale strings")
            for locale, value in locales.items():
                etree.SubElement(
                    resource, "text", {"locale": _text(locale, "resource locale")}
                ).text = _text(value, "resource text", empty=True)
    return element, extension_id, version, url, slots


def _manifest_encodings(parent, encodings):
    if not isinstance(encodings, list) or len(encodings) > 4:
        raise ValueError("encodings must be a list of up to four custom slots")
    slots = {}
    for spec in encodings:
        if not isinstance(spec, dict) or set(spec) - {
            "id", "display_name", "max_count", "data_types", "role_types",
        }:
            raise ValueError("Invalid custom slot declaration")
        slot = _text(spec.get("id"), "encoding.id")
        if slot in slots:
            raise ValueError(f"Duplicate custom slot '{slot}'")
        encoding = etree.SubElement(parent, "encoding", id=slot)
        etree.SubElement(encoding, "display-name").text = _text(
            spec.get("display_name"), "encoding.display_name"
        )
        for key, tag, child, allowed in (
            ("data_types", "data-spec", "data-type", {"numeric", "temporal", "string", "boolean"}),
            ("role_types", "role-spec", "role-type", {
                "discrete-dimension", "discrete-measure", "continuous-dimension", "continuous-measure",
            }),
        ):
            if key in spec:
                items = spec[key]
                if (
                    not isinstance(items, list) or not items or len(items) > len(allowed)
                    or any(not isinstance(item, str) or item not in allowed for item in items)
                    or len(set(items)) != len(items)
                ):
                    raise ValueError(f"Invalid {key} for '{slot}'")
                container = etree.SubElement(encoding, tag)
                for item in items:
                    etree.SubElement(container, child).text = item
        limit = spec.get("max_count")
        if "max_count" in spec:
            if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
                raise ValueError("max_count must be a positive integer")
            etree.SubElement(encoding, "fields", {"max-count": str(limit)})
        slots[slot] = spec
    return slots


def _add_in(kind, extension_id, version, url, settings):
    settings = {} if settings is None else settings
    if not isinstance(settings, dict):
        raise ValueError("settings must be a mapping")
    serialized = {}
    for key, value in settings.items():
        _text(key, "setting key")
        try:
            serialized[key] = (
                value
                if isinstance(value, str)
                else json.dumps(
                    value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
                )
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("Settings must contain JSON-compatible values") from exc
    addon = etree.Element("add-in", {
        "add-in-id": extension_id, "extension-version": version,
        "extension-url": url, "instance-id": uuid4().hex.upper(),
    })
    values = etree.SubElement(addon, "instance-settings")
    for key, value in serialized.items():
        etree.SubElement(values, "setting", {"key": key, "value": value})
    etree.SubElement(etree.SubElement(addon, "type-settings"), kind)
    return addon


def _registered_views(editor, view_name, manifest_element, extension_id):
    referenced = editor.root.find("referenced-extensions")
    refs = (
        copy.deepcopy(referenced)
        if referenced is not None
        else etree.Element("referenced-extensions")
    )
    reference = None
    for item in refs.findall("referenced-extension"):
        definition = item.find("manifest/*[@id]")
        if definition is not None and definition.get("id") == extension_id:
            if etree.tostring(item.find("manifest"), method="c14n") != etree.tostring(
                manifest_element, method="c14n"
            ):
                raise ValueError("Extension identity already has a different manifest")
            reference = item
    if reference is None:
        reference = etree.SubElement(refs, "referenced-extension")
        reference.append(manifest_element)
        etree.SubElement(reference, "referenced-views")
    views = reference.find("referenced-views")
    view = next((v for v in views if v.get("viewId") == view_name), None)
    if view is None:
        view = etree.SubElement(
            views, "referenced-view", {"instances": "0", "viewId": view_name}
        )
    view.set("instances", str(int(view.get("instances")) + 1))
    return referenced, refs


def add_dashboard_extension(
    editor, dashboard_name, manifest, settings=None, *,
    x=0, y=0, width=100000, height=100000,
):
    """Add a native extension zone and its manifest using normalized bounds.

    Settings are strings or JSON-compatible values, serialized as native strings.
    This declares an extension contract; it does not execute the web application.
    """
    manifest_element, extension_id, version, url, _ = _manifest(manifest)
    addon = _add_in("dashboard", extension_id, version, url, settings)
    coordinates = (x, y, width, height)
    if (
        any(isinstance(v, bool) or not isinstance(v, int) for v in coordinates)
        or x < 0 or y < 0 or width <= 0 or height <= 0
        or x + width > 100000 or y + height > 100000
    ):
        raise ValueError(
            "Bounds must be integers within normalized 0..100000 coordinates"
        )
    dashboards = [
        dashboard for dashboard in editor.root.findall("dashboards/dashboard")
        if dashboard.get("name") == dashboard_name
    ]
    if len(dashboards) != 1:
        raise ValueError("Dashboard must exist exactly once")
    referenced, refs = _registered_views(editor, dashboard_name, manifest_element, extension_id)
    dashboard = copy.deepcopy(dashboards[0])
    zones = dashboard.find("zones")
    if zones is None:
        raise ValueError("Dashboard requires zones")
    zone_id = (
        max(
            editor._zone_id_counter,
            max(
                (
                    int(z.get("id"))
                    for z in editor.root.findall(".//zone")
                    if str(z.get("id", "")).isdigit()
                ),
                default=0,
            ),
        )
        + 1
    )
    zone = etree.SubElement(
        zones,
        "zone",
        {
            "id": str(zone_id),
            "type-v2": "dashboard-object",
            "forceUpdate": "true",
            "x": str(x),
            "y": str(y),
            "w": str(width),
            "h": str(height),
            "param": f"[{extension_id}].[{version}].[{url}]",
        },
    )
    zone.append(addon)
    style = etree.SubElement(zone, "zone-style")
    for key, value in (("border-style", "none"), ("margin", "0"), ("padding", "0")):
        etree.SubElement(style, "format", {"attr": key, "value": value})
    # Commit only after all validation and detached construction succeed.
    dashboards[0].getparent().replace(dashboards[0], dashboard)
    _replace_referenced_extensions(editor, referenced, refs)
    editor._zone_id_counter = zone_id
    return f"Added dashboard extension '{extension_id}' to '{dashboard_name}'"


def _replace_referenced_extensions(editor, referenced, refs):
    if referenced is not None:
        editor.root.replace(referenced, refs)
    else:
        following = next(
            (
                child
                for child in editor.root
                if child.tag
                in {
                    "explain-data",
                    "data-orientation",
                    "tab-agent-config",
                    "accelerator-details",
                    "workbook-optimizer",
                }
            ),
            None,
        )
        if following is None:
            editor.root.append(refs)
        else:
            following.addprevious(refs)


def add_worksheet_extension(editor, worksheet_name, manifest, bindings, settings=None):
    """Bind custom extension slots to field expressions in a configured worksheet."""
    manifest_element, extension_id, version, url, slots = _manifest(manifest, "worksheet")
    if not isinstance(bindings, dict) or set(bindings) - slots.keys():
        raise ValueError("bindings must map declared encoding IDs to field expressions")
    addon = _add_in("worksheet", extension_id, version, url, settings)
    original = editor._find_worksheet(worksheet_name)
    worksheet = copy.deepcopy(original)
    panes = worksheet.findall("table/panes/pane")
    if len(panes) != 1 or panes[0].find("mark") is None:
        raise ValueError("A worksheet extension requires a configured single-pane worksheet")
    pane = panes[0]
    if pane.find("add-in") is not None:
        raise ValueError("Worksheet already has an extension")
    registry = copy.deepcopy(editor.field_registry)
    registry.set_unknown_field_policy(allow_unknown_fields=False)
    view = worksheet.find("table/view")
    dependencies = next(
        (node for node in view.findall("datasource-dependencies")
         if node.get("datasource") == registry.datasource_name),
        None,
    ) if view is not None else None
    if dependencies is None:
        raise ValueError("Worksheet must use the active datasource")
    instances = {node.get("name") for node in dependencies.findall("column-instance")}
    measure_names = registry.resolve_full_reference("[:Measure Names]")
    has_measure_values = any(
        node.get("column") == measure_names and node.find("groupfilter") is not None
        for node in view.findall("filter")
    )
    custom = []
    for slot, expressions in bindings.items():
        if not isinstance(expressions, list) or not expressions:
            raise ValueError(f"'{slot}' requires a list of field expressions")
        slot_spec = slots[slot]
        limit = slot_spec.get("max_count")
        if limit is not None and len(expressions) > limit:
            raise ValueError(f"'{slot}' exceeds its max_count")
        for expression in expressions:
            expression = _text(expression, f"{slot} field")
            virtual = expression.strip().strip("[]")
            if virtual in {"Measure Names", ":Measure Names", "Measure Values", "Multiple Values"}:
                if not has_measure_values:
                    raise ValueError("Virtual extension fields require configured measure_values")
                names = virtual.endswith("Names")
                name = "[:Measure Names]" if names else "[Multiple Values]"
                datatype = "string" if names else "numeric"
                role = "discrete-dimension" if names else "continuous-measure"
            else:
                ci = registry.parse_expression(registry.default_view_expression(expression))
                name = ci.instance_name
                if name not in instances:
                    raise ValueError(f"Field '{expression}' must already be used by the worksheet")
                column = next((col for col in dependencies.findall("column")
                               if col.get("name") == ci.column_local_name), None)
                datatype = column.get("datatype") if column is not None else None
                category = column.get("role") if column is not None else None
                if ci.derivation in {"Count", "CountD", "CountDistinct", "Sum", "Avg", "Average"}:
                    datatype, category = "numeric", "measure"
                elif datatype in ("integer", "real"):
                    datatype = "numeric"
                elif datatype in ("date", "datetime"):
                    datatype = "temporal"
                axis = "continuous" if ci.ci_type == "quantitative" else "discrete"
                role = f"{axis}-{category}" if category else None
            if "data_types" in slot_spec and datatype not in slot_spec["data_types"]:
                raise ValueError(f"{expression} does not match data_types for {slot}")
            if "role_types" in slot_spec and role not in slot_spec["role_types"]:
                raise ValueError(f"{expression} does not match role_types for {slot}")
            custom.append(etree.Element("custom", {
                "custom-type-name": slot,
                "column": registry.resolve_full_reference(name),
                _ENCODING_IDS + "encoding-id": uuid4().hex.upper(),
            }))
    encodings = pane.find("encodings")
    if encodings is None:
        encodings = etree.Element("encodings")
        anchor = next((child for child in pane if child.tag in {
            "label-data", "dropline", "trendline", "reference-line",
            "customized-tooltip", "customized-label", "style",
        }), None)
        if anchor is None:
            pane.append(encodings)
        else:
            anchor.addprevious(encodings)
    encodings.addprevious(addon)
    encoding_id = _ENCODING_IDS + "encoding-id"
    for detail in encodings.findall("lod"):
        if detail.get(encoding_id) is None:
            detail.set(encoding_id, uuid4().hex.upper())
    encodings.extend(custom)
    pane.find("mark").set("class", "VizExtension")
    referenced, refs = _registered_views(editor, worksheet_name, manifest_element, extension_id)
    original.getparent().replace(original, worksheet)
    _replace_referenced_extensions(editor, referenced, refs)
    for flag in ("Extensions", "VizExtensions", _ENCODING_IDS + "VizExtensionsDupEncodingUUID"):
        editor._ensure_manifest_entry(flag)
    return f"Added worksheet extension '{extension_id}' to '{worksheet_name}'"
