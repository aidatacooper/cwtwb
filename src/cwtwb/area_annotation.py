"""Native worksheet area annotations in quantitative axis coordinates."""
from math import isfinite
import re
from lxml import etree


def add_area_annotation(editor, worksheet_name, x_axis, y_axis, bounds, runs, background_color):
    if not (isinstance(bounds, (list, tuple)) and len(bounds) == 4
            and all(type(v) in (int, float) and isfinite(v) for v in bounds)
            and bounds[0] < bounds[2] and bounds[1] > bounds[3]):
        raise ValueError("bounds must be [left, top, right, bottom] with positive area")
    if not isinstance(background_color,str) or not re.fullmatch("#[a-fA-F0-9]{6}([a-fA-F0-9]{2})?", background_color):
        raise ValueError("Expected RGB or RGBA background color")
    if not isinstance(runs, list) or not runs:
        raise ValueError("Provide at least one annotation run")
    table = editor._find_worksheet(worksheet_name).find("table")
    refs = []
    for shelf, expression in (("cols",x_axis),("rows",y_axis)):
        instance = editor.field_registry.parse_expression(expression)
        ref = editor.field_registry.resolve_full_reference(instance.instance_name)
        if instance.ci_type != "quantitative" or ref not in (table.findtext(shelf) or ""):
            raise ValueError(f"{expression} is not a quantitative axis on {shelf}")
        refs.append(ref)
    anns = table.find("annotations")
    numbers = [int(note.get("id")) for note in table.findall("annotations/annotation")]
    key = str(max(numbers, default=-1)+1)
    note = etree.Element("annotation", {"class":"area", "id":key, "text-pinx":"0.5","text-piny":"0.5"})
    text = etree.SubElement(note, "formatted-text")
    for item in runs:
        if not isinstance(item, dict) or not isinstance(item.get("text"), str):
            raise ValueError("Each annotation run needs text")
        run = etree.SubElement(text,"run")
        run.text = item["text"].replace("\n", "\u00c6\n")
        for attr, value in item.items():
            if attr == "text":
                continue
            if attr not in {"bold","italic","fontsize","fontname","fontcolor","fontalignment","underline"}:
                raise ValueError("Unsupported annotation style")
            run.set(attr,str(value).lower() if isinstance(value,bool) else str(value))
    for name, xy in (("top-left",bounds[:2]),("bottom-right",bounds[2:])):
        visual=etree.SubElement(etree.SubElement(note,name),"visual-coordinate",{"class":"axis"})
        for axis, value, ref in zip("xy",xy,refs):
            point = etree.SubElement(visual,axis+"-coord",{"axis-value":str(value)})
            etree.SubElement(etree.SubElement(point,"node-reference"),"axis").text = ref
        etree.SubElement(visual,"page-reference")
    etree.SubElement(note,"text",x="0.5",y="0.5")
    if anns is None:
        anns = etree.Element("annotations")
        anchor = next((x for x in table if x.tag in ("page-trail-options","trail-overrides","tooltip-style")),None)
        if anchor is None:
            table.append(anns)
        else:
            anchor.addprevious(anns)
    anns.append(note)
    style = table.find("style")
    if style is None:
        style = etree.Element("style")
        table.find("panes").addprevious(style)
    rule = style.find("style-rule[@element='annotation']")
    if rule is None:
        rule = etree.SubElement(style,"style-rule",element="annotation")
    etree.SubElement(rule,"format",attr="fill-color",id="annotation_"+key,value=background_color)
    return f"Added area annotation {key} to {worksheet_name}"
