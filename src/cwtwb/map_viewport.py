"""Author Tableau's native viewport-to-parameter datagraph binding."""

from uuid import uuid4

from lxml import etree

from .config import SPATIAL_PARAMETER_COLUMN


_VIEWPORT_PREFIX = "_.fcp.DynamicViewportParameter.true..."
_MAP_VIEWPORT = _VIEWPORT_PREFIX + "map-viewport-node"
_PARAMETER_SINK = _VIEWPORT_PREFIX + "parameter-sink-node"
_DEFAULT_SUBGRAPH = "properties/default-execution-subgraph-guid"


def bind_map_viewport_parameter(editor, dashboard_name, worksheet_name, parameter_name):
    dashboards = editor.root.xpath("dashboards/dashboard[@name=$name]", name=dashboard_name)
    if len(dashboards) != 1:
        raise ValueError("A single existing dashboard is required")
    dashboard = dashboards[0]
    worksheet = editor._find_worksheet(worksheet_name)
    if not dashboard.xpath("zones//zone[@name=$name and not(@type-v2='web')]", name=worksheet_name):
        raise ValueError("The source map must be on the dashboard")
    if worksheet.find("table/view/mapsources/mapsource") is None:
        raise ValueError("A configured source map is required")
    dashboard_id = dashboard.find("simple-id")
    sheet_id = worksheet.find("simple-id")
    if dashboard_id is None or not dashboard_id.get("uuid") or sheet_id is None or not sheet_id.get("uuid"):
        raise ValueError("The dashboard and source map must have simple-id UUIDs")
    dashboard_uuid = dashboard_id.get("uuid")
    sheet_uuid = sheet_id.get("uuid")

    parameter = editor._parameters.get(parameter_name)
    if parameter is None or parameter["datatype"] != "spatial":
        raise ValueError("An existing spatial parameter is required")
    internal_name = parameter["internal_name"]
    declarations = editor.root.xpath(
        "datasources/datasource[@name='Parameters']/*[@name=$name]", name=internal_name,
    )
    if len(declarations) != 1 or declarations[0].tag != SPATIAL_PARAMETER_COLUMN:
        raise ValueError("The parameter requires a native spatial declaration")
    parameter_ref = f"[Parameters].{internal_name}"

    datagraph = editor.root.find("datagraph")
    graph = datagraph.find("graph") if datagraph is not None else None
    if graph is not None:
        default = graph.find(_DEFAULT_SUBGRAPH)
        nodes, edges, pairs = (graph.find(tag) for tag in ("nodes", "edges", "node-execution-subgraphs"))
        if any(part is None for part in (default, nodes, edges, pairs)) or not default.get("value"):
            raise ValueError("Workbook datagraph has no valid default execution structure")
        subgraph = default.get("value")
    else:
        graph = etree.Element("graph")
        subgraph = str(uuid4())
        properties = etree.SubElement(graph, "properties")
        etree.SubElement(properties, "default-execution-subgraph-guid", value=subgraph)
        pairs = etree.SubElement(graph, "node-execution-subgraphs")
        nodes = etree.SubElement(graph, "nodes")
        edges = etree.SubElement(graph, "edges")
        etree.SubElement(graph, "pin-values")

    sources = [node for node in nodes.iterchildren(_MAP_VIEWPORT) if
               (node.get("dashboard-identifier"), node.get("sheet-identifier")) == (dashboard_uuid, sheet_uuid)]
    if len(sources) > 1:
        raise ValueError("Workbook has multiple viewport nodes for this map")
    source = sources[0] if sources else None
    if source is not None and (
        not source.get("viewport-output-guid") or not _has_execution_pair(pairs, source, subgraph)
    ):
        raise ValueError("Existing map viewport has no valid default execution assignment")
    sinks = [node for node in nodes.iterchildren(_PARAMETER_SINK, "parameter-sink-node")
             if node.get("parameter-name") == parameter_ref]
    if sinks:
        if len(sinks) == 1 and source is not None:
            sink = sinks[0]
            input_pin = sink.get("input-guid")
            incoming = [edge.get("from") for edge in edges.findall("edge") if edge.get("to") == input_pin]
            if input_pin and incoming == [source.get("viewport-output-guid")] and _has_execution_pair(pairs, sink, subgraph):
                return f"Map viewport already bound to '{parameter_name}'"
        raise ValueError("The spatial parameter already has a datagraph sink")

    if source is None:
        source = etree.SubElement(nodes, _MAP_VIEWPORT, {
            "dashboard-identifier": dashboard_uuid, "sheet-identifier": sheet_uuid,
            "node-guid": str(uuid4()), "viewport-output-guid": str(uuid4()),
        })
        etree.SubElement(pairs, "pair", {"execution-subgraph-guid": subgraph, "node-guid": source.get("node-guid")})
    sink = etree.SubElement(nodes, _PARAMETER_SINK, {
        "parameter-name": parameter_ref, "node-guid": str(uuid4()), "input-guid": str(uuid4()),
    })
    etree.SubElement(pairs, "pair", {"execution-subgraph-guid": subgraph, "node-guid": sink.get("node-guid")})
    etree.SubElement(edges, "edge", {"from": source.get("viewport-output-guid"), "to": sink.get("input-guid")})
    if graph.getparent() is None:
        if datagraph is None:
            datagraph = etree.SubElement(editor.root, "datagraph")
        datagraph.append(graph)
    editor._ensure_manifest_entry("DatagraphCoreV1")
    editor._ensure_manifest_entry(_VIEWPORT_PREFIX + "DynamicViewportParameter")
    return f"Bound map viewport '{worksheet_name}' to '{parameter_name}'"


def _has_execution_pair(pairs, node, subgraph):
    node_guid = node.get("node-guid")
    return bool(node_guid) and any(
        pair.get("node-guid") == node_guid and pair.get("execution-subgraph-guid") == subgraph
        for pair in pairs.findall("pair")
    )


def remove_map_viewport_bindings(root, dashboard_uuid=None):
    graph = root.find("datagraph/graph")
    if graph is None:
        return
    nodes = graph.find("nodes")
    edges = graph.find("edges")
    pairs = graph.find("node-execution-subgraphs")
    if any(part is None for part in (nodes, edges, pairs)):
        return
    removed = [node for node in nodes.iterchildren(_MAP_VIEWPORT) if
               dashboard_uuid is None or node.get("dashboard-identifier") == dashboard_uuid]
    outputs = {node.get("viewport-output-guid") for node in removed} - {None}
    disconnected = set()
    for edge in list(edges.findall("edge")):
        if edge.get("from") in outputs:
            disconnected.add(edge.get("to"))
            edges.remove(edge)
    unbound_inputs = disconnected - {edge.get("to") for edge in edges.findall("edge")} - {None}
    removed.extend(node for node in nodes.iterchildren(_PARAMETER_SINK) if node.get("input-guid") in unbound_inputs)
    node_guids = {node.get("node-guid") for node in removed}
    for node in removed:
        nodes.remove(node)
    for pair in list(pairs.findall("pair")):
        if pair.get("node-guid") in node_guids:
            pairs.remove(pair)
