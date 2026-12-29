"""Declarative dashboard layout tree model, coordinate computation, and XML rendering."""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from lxml import etree

logger = logging.getLogger(__name__)


def decode_dashboard_image(value: Any) -> tuple[str, bytes]:
    """Accept image bytes only. Package names are content addressed."""
    import base64
    import hashlib
    if not isinstance(value, str) or not value:
        raise ValueError("bitmap requires data_base64")
    raw = base64.b64decode(value, validate=True)
    if raw.startswith(b"\x89PNG\r\n\x1a\n") and raw[12:16] == b"IHDR" and raw[-8:-4] == b"IEND":
        ext = "png"
    elif raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9"):
        ext = "jpg"
    else:
        raise ValueError("bitmap supports PNG and JPEG data")
    return f"Image/{hashlib.sha256(raw).hexdigest()}.{ext}", raw


def validate_web_url(url: Any) -> str:
    """Validate a Web Page URL before replacing an existing dashboard."""
    from urllib.parse import urlsplit

    message = "web requires an HTTP or HTTPS url without credentials or whitespace"
    if not isinstance(url, str):
        raise ValueError(message)  # noqa: TRY004 - authoring validation uses ValueError
    parsed = urlsplit(url)
    if (
        parsed.scheme not in {"http", "https"} or not parsed.hostname
        or parsed.username or parsed.password or any(c.isspace() for c in url)
    ):
        raise ValueError(message)
    return url


def _coerce_text_run(run: dict[str, Any]) -> dict[str, Any]:
    """Normalize one declarative text run while preserving Tableau-like keys."""
    res = {
        "text": str(run.get("text", "")),
        "bold": bool(run.get("bold", False)),
        "italic": bool(run.get("italic", False)),
        "font_size": str(run.get("font_size", "12")),
        "font_color": str(run.get("font_color", "#111e29")),
        "font_alignment": str(run.get("font_alignment", "1")),
    }
    if "font_name" in run or "fontname" in run:
        res["font_name"] = str(run.get("font_name") or run.get("fontname"))
    if "parameter" in run:
        res["parameter"] = run["parameter"]
    if "hyperlink" in run:
        res["hyperlink"] = str(run.get("hyperlink"))
    return res


class FlexNode:
    """A node in the declarative dashboard layout tree."""

    def __init__(self, d: dict[str, Any]):
        """Build a layout node from declarative config payload."""
        self.type = d.get("type", "container")
        self.direction = d.get("direction", "vertical")
        self.children = [FlexNode(c) for c in d.get("children", [])]
        self.fixed_size = d.get("fixed_size")
        self.weight = d.get("weight", 1)
        self.style = d.get("style", {})

        self.name = d.get("name")
        self.url = d.get("url")
        if self.type == "web":
            validate_web_url(self.url)
        self.export_format = d.get("format")
        self.tooltip_text = d.get("tooltip_text")
        self.bitmap = None
        if self.type in ("bitmap", "download_button") or (self.type == "navigation_button" and "data_base64" in d):
            self.bitmap = decode_dashboard_image(d.get("data_base64"))
        self.text_content = d.get("text", "")
        self.font_size = d.get("font_size", "12")
        self.font_color = d.get("font_color", "#111e29")
        self.bold = d.get("bold", False)
        self.text_runs = [
            _coerce_text_run(run)
            for run in d.get("runs", [])
            if isinstance(run, dict)
        ]
        self.layout_strategy = d.get("layout_strategy")
        self.fit = d.get("fit")

        self.worksheet = d.get("worksheet")
        if self.type == "currpage":
            self.page_worksheets = d.get("worksheets")
            self.page_loop = d.get("loop", False)
        self.field = d.get("field")
        self.mode = d.get("mode", "")
        self.pane_index = d.get("pane_index")
        if self.pane_index is not None and (isinstance(self.pane_index, bool) or not isinstance(self.pane_index, int) or self.pane_index < 1):
            raise ValueError("pane_index must be a positive integer")
        self.show_title = d.get("show_title", True)
        self.show_caption = d.get("show_caption", False)
        if not isinstance(self.show_caption, bool):
            raise ValueError("show_caption must be a boolean")
        self.show_apply = d.get("show_apply")
        self.values = d.get("values")
        self.show_all = d.get("show_all")
        self.show_slider = d.get("show_slider")
        if "show_slider" in d and not isinstance(self.show_slider, bool):
            raise ValueError("filter show_slider must be boolean")
        self.visibility = d.get("visibility")
        self.corner_radius = d.get("corner_radius")
        self.absolute = d.get("absolute")

        self.parameter = d.get("parameter") or d.get("param")
        self.target_dashboard = d.get("target_dashboard")
        self.caption = d.get("caption", "GO BACK")
        self.control_caption = d.get("caption")
        self.background_color = d.get("background_color", "#1ba3c6")

        self.x = 0
        self.y = 0
        self.w = 0
        self.h = 0

        self.px_x = 0.0
        self.px_y = 0.0
        self.px_w = 0.0
        self.px_h = 0.0

    def compute_layout(
        self,
        px_x: float,
        px_y: float,
        px_w: float,
        px_h: float,
        dash_w: float,
        dash_h: float,
    ) -> None:
        """Recursively compute the pixel bounds and Tableau percentage coordinates."""
        self.px_x = px_x
        self.px_y = px_y
        self.px_w = px_w
        self.px_h = px_h

        if dash_w == 0 or dash_h == 0:
            dash_w = 1200
            dash_h = 800

        self.x = int(round((px_x / dash_w) * 100000))
        self.y = int(round((px_y / dash_h) * 100000))
        self.w = int(round((px_w / dash_w) * 100000))
        self.h = int(round((px_h / dash_h) * 100000))

        if self.type != "container" or not self.children:
            return

        if self.direction == "floating":
            for child in self.children:
                if getattr(child, "absolute", None) and isinstance(child.absolute, dict):
                    c_abs = child.absolute
                    c_px_x = (float(c_abs.get("x", 0)) / 100000.0) * dash_w
                    c_px_y = (float(c_abs.get("y", 0)) / 100000.0) * dash_h
                    c_px_w = (float(c_abs.get("w", 100000)) / 100000.0) * dash_w
                    c_px_h = (float(c_abs.get("h", 100000)) / 100000.0) * dash_h
                    child.compute_layout(c_px_x, c_px_y, c_px_w, c_px_h, dash_w, dash_h)
                else:
                    child.compute_layout(px_x, px_y, px_w, px_h, dash_w, dash_h)
            return

        if self.direction == "horizontal":
            self._compute_horizontal_children(px_x, px_y, px_w, px_h, dash_w, dash_h)
            return

        self._compute_vertical_children(px_x, px_y, px_w, px_h, dash_w, dash_h)

    def render_to_xml(
        self,
        parent_el,
        get_id_fn: Callable[[], str],
        context: Optional[dict[str, Any]] = None,
    ):
        """Compatibility wrapper to render the node into Tableau XML."""
        return render_flex_node(self, parent_el, get_id_fn, context)

    def _compute_horizontal_children(
        self,
        px_x: float,
        px_y: float,
        px_w: float,
        px_h: float,
        dash_w: float,
        dash_h: float,
    ) -> None:
        """Lay out child nodes left-to-right using fixed sizes and weights."""
        total_fixed = sum(c.fixed_size for c in self.children if c.fixed_size is not None)
        total_weight = sum(c.weight for c in self.children if c.fixed_size is None)
        remaining_px = max(0, px_w - total_fixed)

        curr_x = px_x
        for child in self.children:
            child_px_w = (
                float(child.fixed_size)
                if child.fixed_size is not None
                else (remaining_px * child.weight / total_weight if total_weight else 0.0)
            )
            child.compute_layout(curr_x, px_y, child_px_w, px_h, dash_w, dash_h)
            curr_x += child_px_w

    def _compute_vertical_children(
        self,
        px_x: float,
        px_y: float,
        px_w: float,
        px_h: float,
        dash_w: float,
        dash_h: float,
    ) -> None:
        """Lay out child nodes top-to-bottom using fixed sizes and weights."""
        total_fixed = sum(c.fixed_size for c in self.children if c.fixed_size is not None)
        total_weight = sum(c.weight for c in self.children if c.fixed_size is None)
        remaining_px = max(0, px_h - total_fixed)

        curr_y = px_y
        for child in self.children:
            child_px_h = (
                float(child.fixed_size)
                if child.fixed_size is not None
                else (remaining_px * child.weight / total_weight if total_weight else 0.0)
            )
            child.compute_layout(px_x, curr_y, px_w, child_px_h, dash_w, dash_h)
            curr_y += child_px_h


def render_flex_node(
    node: FlexNode,
    parent_el: etree._Element,
    get_id_fn: Callable[[], str],
    context: Optional[dict[str, Any]] = None,
) -> etree._Element:
    """Render a computed layout node into a Tableau <zone> subtree."""
    context = context or {}
    zone = etree.SubElement(parent_el, "zone")
    zone.set("id", str(get_id_fn()))
    if getattr(node, "absolute", None) and isinstance(node.absolute, dict):
        abs_pos = node.absolute
        zone.set("x", str(abs_pos.get("x", node.x)))
        zone.set("y", str(abs_pos.get("y", node.y)))
        zone.set("w", str(abs_pos.get("w", node.w)))
        zone.set("h", str(abs_pos.get("h", node.h)))
    else:
        zone.set("x", str(node.x))
        zone.set("y", str(node.y))
        zone.set("w", str(node.w))
        zone.set("h", str(node.h))

    if node.fixed_size is not None:
        zone.set("fixed-size", str(node.fixed_size))
        zone.set("is-fixed", "true")

    if node.type == "container":
        _render_container(node, zone, get_id_fn, context)
    elif node.type == "worksheet":
        zone.set("type-v2", "NONE")
        if node.name:
            zone.set("name", node.name)
        if not node.show_title:
            zone.set("show-title", "false")
        if node.show_caption:
            zone.set("show-caption", "true")
        
        fit = getattr(node, "fit", None)
        if fit:
            cache = etree.SubElement(zone, "layout-cache")
            if fit == "entire":
                cache.set("type-h", "scalable")
                cache.set("type-w", "scalable")
            elif fit == "width":
                cache.set("type-h", "cell")
                cache.set("type-w", "scalable")
            elif fit == "height":
                cache.set("type-h", "scalable")
                cache.set("type-w", "cell")
            elif fit == "standard":
                cache.set("type-h", "cell")
                cache.set("type-w", "cell")
    elif node.type == "text":
        _render_text(node, zone, context)
    elif node.type == "filter":
        _render_filter(node, zone, context)
    elif node.type == "set_control":
        _render_set_control(node, zone, context)
    elif node.type == "paramctrl":
        _render_paramctrl(node, zone, context)
    elif node.type == "currpage":
        primary, *others = node.page_worksheets
        zone.set("type-v2", "currpage")
        zone.set("name", primary)
        zone.set("count", str(len(others)))
        zone.set("synchronized", str(int(bool(others))))
        zone.set("looped", str(int(node.page_loop)))
        if node.show_slider is not None:
            zone.set("slider", str(int(node.show_slider)))
        for index, worksheet in enumerate(others, start=1):
            zone.set(f"name{index}", worksheet)
    elif node.type in ("color", "size"):
        _render_color(node, zone, context)
    elif node.type == "download_button":
        _render_download_button(node, zone, context)
    elif node.type == "navigation_button":
        _render_navigation_button(node, zone, context)
    elif node.type == "empty":
        _render_empty(node, zone)
    elif node.type == "bitmap":
        editor = context.get("editor")
        if editor is None:
            raise ValueError("A bitmap needs an editor context")
        key, raw = node.bitmap
        if not hasattr(editor, "_dashboard_images"):
            editor._dashboard_images = {}
        editor._dashboard_images[key] = raw
        zone.set("type-v2", "bitmap")
        zone.set("param", key)
        zone.set("is-scaled", "1")
    elif node.type == "web":
        zone.set("type-v2", "web")
        zone.set("param", node.url)
        zone.set("forceUpdate", "")
        if node.name is not None:
            zone.set("name", node.name)

    style_dict = dict(node.style)
    if node.type in ("filter", "paramctrl", "set_control"):
        if "background-color" not in style_dict and "background_color" not in style_dict:
            style_dict["background-color"] = "#ffffff"
    apply_zone_style(zone, style_dict)
    if node.corner_radius is not None:
        from math import isfinite
        radius = node.corner_radius
        if isinstance(radius, bool) or not isinstance(radius, (int, float)) or not isfinite(radius) or radius < 0:
            raise ValueError("corner_radius must be a finite nonnegative number")
        editor = context.get("editor")
        if editor is None:
            raise ValueError("Rounded dashboard corners require editor context")
        feature = "_.fcp.DashboardRoundedCorners.true..."
        manifest = editor.root.find("document-format-change-manifest")
        if manifest is None:
            manifest = etree.Element("document-format-change-manifest")
            editor.root.insert(0, manifest)
        if manifest.find(feature + "DashboardRoundedCorners") is None:
            etree.SubElement(manifest, feature + "DashboardRoundedCorners")
        etree.SubElement(zone.find("zone-style"), feature + "format", attr="corner-radius", value=str(radius))
    if node.visibility is not None:
        visibility = node.visibility
        if not isinstance(visibility, dict) or not isinstance(visibility.get("field"), str) or not visibility["field"].strip():
            raise ValueError("visibility requires a nonempty field expression")
        if "initially_visible" in visibility and not isinstance(visibility["initially_visible"], bool):
            raise ValueError("visibility.initially_visible must be boolean")
        editor = context.get("editor")
        if editor is None:
            raise ValueError("Dynamic zone visibility requires editor context")
        field_info = editor.field_registry._find_field(visibility["field"])
        if field_info.datatype != "boolean":
            raise ValueError("Dynamic zone visibility requires a boolean field")
        if not visibility.get("initially_visible", True):
            for child_zone in zone.iter("zone"):
                child_zone.set("hidden-by-user", "true")
        context.setdefault("visibility_bindings", []).append((zone.get("id"), field_info.local_name))
    return zone


def apply_zone_style(zone: etree._Element, style_dict: dict[str, Any]) -> None:
    """Attach Tableau zone-style formatting to a zone."""
    zone_style = etree.SubElement(zone, "zone-style")

    defaults = {
        "border-color": "#000000",
        "border-style": "none",
        "border-width": "0",
    }

    merged: dict[str, str] = {}
    for key, value in defaults.items():
        if key not in style_dict and key.replace("-", "_") not in style_dict:
            merged[key] = str(value)

    for key, value in style_dict.items():
        attr_name = key.replace("_", "-")
        if attr_name == "bg-color":
            attr_name = "background-color"
        if value is None:
            continue
        merged[attr_name] = str(value)

    for key, value in merged.items():
        fmt = etree.SubElement(zone_style, "format")
        fmt.set("attr", key)
        fmt.set("value", str(value))


def generate_dashboard_zones(
    parent_zones_el: etree._Element,
    layout_config: dict[str, Any],
    width: int,
    height: int,
    get_id_fn: Callable[[], str],
    context: Optional[dict[str, Any]] = None,
) -> None:
    """Compute and render the full dashboard layout tree."""
    wrapper_node = FlexNode(
        {
            "type": "container",
            "direction": "vertical",
            "children": [layout_config],
        }
    )
    wrapper_node.compute_layout(
        0.0,
        0.0,
        float(width),
        float(height),
        float(width),
        float(height),
    )

    if wrapper_node.children:
        render_flex_node(wrapper_node.children[0], parent_zones_el, get_id_fn, context)


def _render_container(
    node: FlexNode,
    zone: etree._Element,
    get_id_fn: Callable[[], str],
    context: dict[str, Any],
) -> None:
    """Render a layout container zone and recursively emit its children."""
    if node.direction == "floating" or node.type == "floating":
        zone.set("type-v2", "layout-basic")
    else:
        zone.set("type-v2", "layout-flow")
        zone.set("param", "horz" if node.direction == "horizontal" else "vert")
    if node.layout_strategy:
        zone.set("layout-strategy-id", node.layout_strategy)
    for child in node.children:
        target_parent = zone
        if (node.direction == "floating" or node.type == "floating") and (
            child.type in ("navigation_button", "download_button") or (child.type == "container" and child.absolute)
        ):
            # Independently positioned floating containers and button objects
            # are dashboard peers; layout-basic nesting clips native control bodies.
            ancestor = zone.getparent()
            while ancestor is not None and ancestor.tag != "zones":
                ancestor = ancestor.getparent()
            if ancestor is not None:
                target_parent = ancestor
        render_flex_node(child, target_parent, get_id_fn, context)


def _render_text(node: FlexNode, zone: etree._Element, context: dict[str, Any]) -> None:
    """Render a text zone with one or more formatted-text runs."""
    zone.set("type-v2", "text")
    zone.set("forceUpdate", "true")
    formatted_text = etree.SubElement(zone, "formatted-text")

    if node.text_runs:
        for text_run in node.text_runs:
            run = etree.SubElement(formatted_text, "run")
            if text_run.get("italic"):
                run.set("italic", "true")
            if text_run.get("bold"):
                run.set("bold", "true")
            run.set("fontalignment", str(text_run.get("font_alignment", "1")))
            run.set("fontcolor", str(text_run.get("font_color", "#111e29")))
            run.set("fontsize", str(text_run.get("font_size", "12")))
            if text_run.get("font_name"):
                run.set("fontname", str(text_run["font_name"]))
            if text_run.get("hyperlink"):
                run.set("hyperlink", str(text_run["hyperlink"]))
            if "parameter" in text_run:
                parameter = text_run["parameter"]
                parameters = context.get("parameters", {})
                if not isinstance(parameter, str) or parameter not in parameters:
                    raise ValueError(f"Unknown text run parameter: {parameter}")
                if text_run.get("text"):
                    raise ValueError("A text run accepts text or parameter, not both")
                run.text = f"<[Parameters].{parameters[parameter]['internal_name']}>"
            else:
                run.text = str(text_run.get("text", ""))
        return

    run = etree.SubElement(formatted_text, "run")
    if node.bold:
        run.set("bold", "true")
    run.set("fontalignment", "1")
    run.set("fontcolor", node.font_color)
    run.set("fontsize", str(node.font_size))
    run.text = node.text_content


def _render_empty(node: FlexNode, zone: etree._Element) -> None:
    """Render an empty spacer zone."""
    zone.set("type-v2", "empty")


def _render_button_image(node: FlexNode, button: etree._Element, editor: Any) -> None:
    """Register a content-addressed icon and link the button to the packaged image."""
    key, raw = node.bitmap
    if not hasattr(editor, "_dashboard_images"):
        editor._dashboard_images = {}
    editor._dashboard_images[key] = raw
    visual_state = etree.SubElement(button, "button-visual-state")
    etree.SubElement(visual_state, "image-path").text = key
    if node.tooltip_text:
        etree.SubElement(visual_state, "tooltip-text").text = node.tooltip_text


def _render_download_button(
    node: FlexNode,
    zone: etree._Element,
    context: dict[str, Any],
) -> None:
    """Export the containing dashboard using Tableau's native download action."""
    editor = context.get("editor")
    dashboard = next(zone.iterancestors("dashboard"), None)
    identifier = dashboard.find("simple-id") if dashboard is not None else None
    if editor is None or identifier is None or not identifier.get("uuid"):
        raise ValueError("download_button requires a dashboard document id and editor")
    for feature in ("BasicButtonObject", "DashboardExportButton"):
        editor._ensure_manifest_entry(feature)
    zone.set("type-v2", "dashboard-object")
    button = etree.SubElement(zone, "button", {"action": "", "button-click-action-metadata": node.export_format})
    etree.SubElement(button, "export-button-action").text = (
        f'tabdoc:abstract-dashboard-button-export-wrapper dashboard-button-export-type="{node.export_format}" '
        f'dashboarddoc-id="{identifier.get("uuid")}"'
    )
    _render_button_image(node, button, editor)


def _render_navigation_button(
    node: FlexNode,
    zone: etree._Element,
    context: dict[str, Any],
) -> None:
    """Render a text or embedded-image navigation button."""

    editor = context.get("editor")
    if editor is None:
        raise ValueError("Navigation button rendering requires editor context.")
    target = str(node.target_dashboard or "").strip()
    if not target:
        raise ValueError("navigation_button requires target_dashboard.")
    target_dashboard = editor.root.find(
        f"./dashboards/dashboard[@name='{target}']"
    )
    if target_dashboard is None:
        raise ValueError(f"Target dashboard '{target}' was not found.")
    target_window = editor.root.find(
        f"./windows/window[@class='dashboard'][@name='{target}']"
    )
    simple_id = target_window.find("simple-id") if target_window is not None else None
    if simple_id is None or not simple_id.get("uuid"):
        raise ValueError(f"Target dashboard '{target}' has no dashboard window id.")

    manifest = editor.root.find("document-format-change-manifest")
    if manifest is None:
        manifest = etree.Element("document-format-change-manifest")
        editor.root.insert(0, manifest)
    for feature in ("BasicButtonObject", "BasicButtonObjectTextSupport", "NavigationAction"):
        if manifest.find(feature) is None:
            attributes = {"ignorable": "true", "predowngraded": "true"} if feature == "BasicButtonObjectTextSupport" else {}
            etree.SubElement(manifest, feature, **attributes)

    zone.set("type", "dashboard-object")
    button = etree.SubElement(zone, "button")
    button.set(
        "action",
        f'tabdoc:goto-sheet window-id="{simple_id.get("uuid")}"',
    )
    if node.bitmap is not None:
        _render_button_image(node, button, editor)
        return
    button.set("button-type", "text")
    visual_state = etree.SubElement(button, "button-visual-state")
    caption = etree.SubElement(visual_state, "caption")
    caption.text = str(node.caption)
    font = etree.SubElement(visual_state, "button-caption-font-style")
    font.set("bold", "true" if node.bold else "false")
    font.set("fontcolor", str(node.font_color or "#ffffff"))
    font.set("fontname", "Tableau Medium")
    background = etree.SubElement(visual_state, "format")
    background.set("attr", "background-color")
    background.set("value", str(node.background_color))


def _render_control_caption(node: FlexNode, zone: etree._Element) -> None:
    """Override a control title without changing its field/parameter identity."""
    if node.control_caption is not None:
        zone.set("custom-title", "true")
        formatted = etree.SubElement(zone, "formatted-text")
        etree.SubElement(formatted, "run").text = str(node.control_caption)


def _render_filter(
    node: FlexNode,
    zone: etree._Element,
    context: dict[str, Any],
) -> None:
    """Render a filter control zone and resolve its backing field reference."""
    zone.set("type-v2", "filter")
    _render_control_caption(node, zone)
    if node.worksheet:
        zone.set("name", node.worksheet)
    if node.mode:
        zone.set("mode", node.mode)
    if node.values is not None:
        if node.values not in ("relevant", "all", "database"):
            raise ValueError("filter values must be relevant, all, or database")
        zone.set("values", node.values)
    if node.show_all is not None:
        if not isinstance(node.show_all, bool):
            raise ValueError("filter show_all must be boolean")
        zone.set("show-all", str(node.show_all).lower())
    if node.show_slider is not None:
        zone.set("show-slider", str(node.show_slider).lower())
    if not node.show_title:
        zone.set("show-title", "false")
    if getattr(node, "show_apply", None):
        zone.set("show-apply", "true")

    found_param = _find_filter_param(node, context)
    if found_param:
        zone.set("param", found_param)
    elif node.field and context.get("field_registry"):
        field_registry = context["field_registry"]
        try:
            ci = field_registry.parse_expression(node.field)
            zone.set("param", field_registry.resolve_full_reference(ci.instance_name))
        except (KeyError, ValueError) as exc:
            logger.warning("Failed to resolve filter field '%s': %s", node.field, exc)
            zone.set("param", node.field)
    elif node.field:
        zone.set("param", node.field)


def _set_control_binding(node: FlexNode, editor) -> tuple[str, str]:
    """Resolve a real set and worksheet, without changing workbook state."""
    if not node.field or not node.worksheet:
        raise ValueError("set_control requires field and worksheet")
    if node.show_apply is not None and not isinstance(node.show_apply, bool):
        raise ValueError("set_control show_apply must be boolean")
    if node.mode not in ("", "dropdown", "checkdropdown"):
        raise ValueError("set_control supports dropdown or checkdropdown mode")
    worksheet = editor._find_worksheet(node.worksheet)
    datasource = editor._datasource
    matches = [g for g in datasource.findall("group")
               if node.field in (g.get("name"), g.get("caption"),
                                 g.get("name", "")[1:-1])
               and g.get("{http://www.tableausoftware.com/xml/user}ui-builder") == "filter-group"]
    if len(matches) != 1:
        raise ValueError("set_control field must identify one existing set")
    ds_name = datasource.get("name")
    deps = worksheet.find("table/view/datasource-dependencies[@datasource='" + ds_name + "']")
    if deps is None:
        raise ValueError("set_control worksheet must use the set datasource")
    return f"[{ds_name}].{matches[0].get('name')}", node.mode or "dropdown"


_PARAMETER_MODES = frozenset({
    "", "compact", "slider", "type_in", "typein", "datetime", "list", "dropdown",
})


def validate_dashboard_controls(layout: dict[str, Any], parameters: dict) -> None:
    """Check parameter and text references before replacing a dashboard."""
    nodes = [layout]
    for node in nodes:
        nodes.extend(node.get("children", []))
        if node.get("type") == "paramctrl":
            name = node.get("parameter") or node.get("param")
            if not isinstance(name, str) or name not in parameters:
                raise ValueError(f"Unknown parameter control: {name!r}")
            mode = node.get("mode", "")
            if not isinstance(mode, str) or mode not in _PARAMETER_MODES:
                raise ValueError(f"Unsupported parameter control mode: {mode!r}")
        if node.get("type") == "text":
            for run in node.get("runs", []):
                if not isinstance(run, dict) or "field" in run:
                    raise ValueError("Use set_worksheet_rich_title for a field bound to a worksheet")
                if "parameter" in run:
                    parameter = run["parameter"]
                    if not isinstance(parameter, str) or parameter not in parameters:
                        raise ValueError(f"Unknown text run parameter: {parameter}")
                    if run.get("text"):
                        raise ValueError("A text run accepts text or parameter, not both")


def validate_page_controls(layout: dict[str, Any], editor) -> dict[str, int]:
    """Validate dashboard Pages bindings and collect requested initial pages."""
    initial_pages = {}
    nodes = [layout]
    for node in nodes:
        nodes.extend(node.get("children", []))
    dashboard_sheets = {node.get("name") for node in nodes if node["type"] == "worksheet"}
    for node in nodes:
        if node["type"] != "currpage":
            continue
        worksheets = node.get("worksheets")
        if (not isinstance(worksheets, list) or not worksheets
                or any(not isinstance(name, str) or not name.strip() for name in worksheets)):
            raise ValueError("currpage worksheets must be a nonempty list of worksheet names")
        if len(set(worksheets)) != len(worksheets) or not set(worksheets) <= dashboard_sheets:
            raise ValueError("currpage worksheets must be distinct worksheets in the dashboard layout")
        if not isinstance(node.get("loop", False), bool):
            raise ValueError("currpage loop must be boolean")
        if "show_slider" in node and not isinstance(node["show_slider"], bool):
            raise ValueError("currpage show_slider must be boolean")
        shelves = [
            tuple(editor._find_worksheet(name).xpath("./table/pages/column/text()"))
            for name in worksheets
        ]
        if not shelves[0] or any(shelf != shelves[0] for shelf in shelves[1:]):
            raise ValueError("currpage worksheets must share the same nonempty Pages shelf")
        if "initial_page" in node:
            initial = node["initial_page"]
            if type(initial) is not int:
                raise ValueError("currpage initial_page must be an integer")
            for name in worksheets:
                if initial_pages.setdefault(name, initial) != initial:
                    raise ValueError(f"Conflicting initial pages for worksheet '{name}'")
    return initial_pages


def validate_set_controls(layout: dict[str, Any], editor) -> None:
    """Reject invalid set controls before replacing an existing dashboard."""
    if layout.get("type") == "set_control":
        _set_control_binding(FlexNode(layout), editor)
    if "show_slider" in layout and not isinstance(layout["show_slider"], bool):
        raise ValueError("filter show_slider must be boolean")
    for child in layout.get("children", []):
        validate_set_controls(child, editor)


def _render_set_control(node: FlexNode, zone: etree._Element,
                        context: dict[str, Any]) -> None:
    editor = context["editor"]
    reference, mode = _set_control_binding(node, editor)
    zone.set("type-v2", "setMembership")
    if node.show_apply is not None:
        zone.set("show-apply", str(node.show_apply).lower())
    zone.set("name", node.worksheet)
    zone.set("param", reference)
    zone.set("mode", mode)
    if not node.show_title:
        zone.set("show-title", "false")
    _render_control_caption(node, zone)
    manifest = editor.root.find("document-format-change-manifest")
    if manifest is None:
        manifest = etree.Element("document-format-change-manifest")
        editor.root.insert(0, manifest)
    if manifest.find("SetMembershipControl") is None:
        etree.SubElement(manifest, "SetMembershipControl")
    window = editor._find_window(node.worksheet, window_class="worksheet")
    edge = window.find("cards/edge[@name='right']")
    existing = edge.find("strip/card[@type='setMembership'][@param='" + reference + "']")
    if existing is None:
        strip = edge.find("strip")
        if strip is None:
            strip = etree.SubElement(edge, "strip", size="160")
        existing = etree.SubElement(strip, "card", type="setMembership", param=reference)
    existing.set("mode", mode)


def _render_paramctrl(
    node: FlexNode,
    zone: etree._Element,
    context: dict[str, Any],
) -> None:
    """Render a parameter control zone using workbook parameter metadata."""
    zone.set("type-v2", "paramctrl")
    if not node.show_title:
        zone.set("show-title", "false")
    _render_control_caption(node, zone)
    if node.mode:
        zone.set("mode", node.mode)
    if node.parameter and context.get("parameters"):
        params = context["parameters"]
        param_info = params.get(node.parameter)
        if param_info:
            zone.set("param", f"[Parameters].{param_info['internal_name']}")
        else:
            zone.set("param", f"[Parameters].[{node.parameter}]")
    elif node.parameter:
        zone.set("param", f"[Parameters].[{node.parameter}]")


def _render_color(
    node: FlexNode,
    zone: etree._Element,
    context: dict[str, Any],
) -> None:
    """Render a native color/size legend bound to a worksheet encoding."""
    zone.set("type-v2", node.type)
    _render_control_caption(node, zone)
    if node.pane_index is not None:
        zone.set("pane-specification-id", str(node.pane_index))
    if node.worksheet:
        zone.set("name", node.worksheet)
    if not node.show_title:
        zone.set("show-title", "false")
    if node.mode:
        zone.set("leg-item-layout", node.mode)
    if node.field and context.get("field_registry"):
        field_registry = context["field_registry"]
        try:
            ci = field_registry.parse_expression(node.field)
            reference = field_registry.resolve_full_reference(ci.instance_name)
            editor = context.get("editor")
            if editor is not None and node.worksheet:
                worksheet = editor._find_worksheet(node.worksheet)
                panes = worksheet.findall("table/panes/pane")
                if node.pane_index is not None:
                    panes = [pane for pane in panes if pane.get("id") == str(node.pane_index)]
                for pane in panes:
                    for encoding in pane.findall(f"encodings/{node.type}"):
                        candidate = encoding.get("column", "")
                        if candidate == reference or candidate.startswith(reference[:-1] + ":"):
                            reference = candidate
                            break
            zone.set("param", reference)
        except (KeyError, ValueError) as exc:
            logger.warning("Failed to resolve color field '%s': %s", node.field, exc)
            zone.set("param", node.field)


def _find_filter_param(node: FlexNode, context: dict[str, Any]) -> str | None:
    """Try reusing an existing worksheet filter column reference when available."""
    if not (node.field and context.get("editor") and node.worksheet):
        return None

    editor = context["editor"]
    try:
        worksheet_el = editor._find_worksheet(node.worksheet)
    except ValueError:
        return None

    if worksheet_el is None:
        return None

    for filter_el in worksheet_el.findall(".//filter"):
        column = filter_el.get("column", "")
        if node.field in column:
            return column
    return None
