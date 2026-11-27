"""Private, one-time import of legacy Polaris node/edge drafts.

Only migration imports this converter. New documents retain complete raw XML.
"""
from __future__ import annotations

from html import escape
import math
import re
import xml.etree.ElementTree as ET


SHAPES = {
    "process": {"label": "处理", "width": 140, "height": 64, "fill": "#eef2ff", "stroke": "#6366f1"},
    "decision": {"label": "判断", "width": 128, "height": 88, "fill": "#fff7ed", "stroke": "#f59e0b"},
    "terminator": {"label": "开始 / 结束", "width": 140, "height": 56, "fill": "#ecfdf5", "stroke": "#10b981"},
    "data": {"label": "输入 / 输出", "width": 140, "height": 64, "fill": "#eff6ff", "stroke": "#3b82f6"},
    "text": {"label": "文字", "width": 160, "height": 48, "fill": "none", "stroke": "none"},
    "and": {"label": "与门 AND", "width": 110, "height": 72, "fill": "#eef2ff", "stroke": "#6366f1"},
    "or": {"label": "或门 OR", "width": 110, "height": 72, "fill": "#eef2ff", "stroke": "#6366f1"},
    "not": {"label": "非门 NOT", "width": 104, "height": 68, "fill": "#eef2ff", "stroke": "#6366f1"},
    "xor": {"label": "异或 XOR", "width": 110, "height": 72, "fill": "#eef2ff", "stroke": "#6366f1"},
    "nand": {"label": "与非 NAND", "width": 110, "height": 72, "fill": "#eef2ff", "stroke": "#6366f1"},
    "nor": {"label": "或非 NOR", "width": 110, "height": 72, "fill": "#eef2ff", "stroke": "#6366f1"},
    "input": {"label": "输入", "width": 96, "height": 48, "fill": "#ecfdf5", "stroke": "#10b981"},
    "output": {"label": "输出", "width": 96, "height": 48, "fill": "#fdf2f8", "stroke": "#ec4899"},
}

PORTS = {"left": (0, 0.5), "right": (1, 0.5), "top": (0.5, 0), "bottom": (0.5, 1)}

# Native styles are verified against draw.io's Sidebar-Electrical.js:
# https://github.com/jgraph/drawio/blob/dev/src/main/webapp/js/diagramly/sidebar/Sidebar-Electrical.js
_LOGIC_SHAPE = "mxgraph.electrical.logic_gates.logic_gate"
_SHAPE_STYLES = {
    "process": "rounded=0;",
    "decision": "rhombus;perimeter=rhombusPerimeter;",
    "terminator": "rounded=1;arcSize=50;",
    "data": "shape=parallelogram;perimeter=parallelogramPerimeter;",
    "text": "text;align=center;verticalAlign=middle;",
    "and": f"shape={_LOGIC_SHAPE};operation=and;",
    "or": f"shape={_LOGIC_SHAPE};operation=or;",
    "xor": f"shape={_LOGIC_SHAPE};operation=xor;",
    "nand": f"shape={_LOGIC_SHAPE};operation=and;negating=1;negSize=0.15;",
    "nor": f"shape={_LOGIC_SHAPE};operation=or;negating=1;negSize=0.15;",
    "not": "shape=mxgraph.electrical.logic_gates.inverter_2;",
    "input": "rounded=1;arcSize=20;",
    "output": "rounded=1;arcSize=20;",
}
_COLOR = re.compile(r"(?:#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}|#[0-9a-fA-F]{8}|none)\Z")


def node_defaults(shape_type: str) -> dict:
    """Return fresh palette defaults, without an ID or position."""
    if shape_type not in SHAPES:
        raise ValueError(f"不支持的符号：{shape_type}")
    return {"type": shape_type, **SHAPES[shape_type]}


def new_document(title: str = "未命名逻辑图") -> dict:
    return {"version": 1, "title": str(title), "nodes": [], "edges": []}


def _number(value, name: str, *, positive=False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name}必须是数字")
    if not math.isfinite(value) or (positive and value <= 0):
        raise ValueError(f"{name}必须是{'正的有限数' if positive else '有限数'}")
    return float(value)


def _color(value, name: str) -> str:
    if not isinstance(value, str) or not _COLOR.fullmatch(value):
        raise ValueError(f"{name}必须是十六进制颜色或 none")
    return value


def normalize_document(document: dict) -> dict:
    """Validate one document and return independent, normalized data.

    IDs are shared between nodes and edges, as required by mxGraph. Geometry is
    finite, dimensions are positive, and each edge references existing nodes.
    """
    if not isinstance(document, dict):
        raise ValueError("逻辑图必须是对象")
    if document.get("version", 1) != 1:
        raise ValueError("不支持的逻辑图版本")
    title = document.get("title", "未命名逻辑图")
    if not isinstance(title, str):
        raise ValueError("逻辑图名称必须是文本")
    nodes, edges = document.get("nodes", []), document.get("edges", [])
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("符号和连线必须是数组")
    result = new_document(title)
    identifiers = {"0", "1"}

    def identifier(row, kind):
        if not isinstance(row, dict):
            raise ValueError(f"{kind}必须是对象")
        value = row.get("id")
        if not isinstance(value, str) or not value or value in identifiers:
            raise ValueError(f"{kind} ID 必须是唯一的非空文本，不能使用 0 或 1")
        identifiers.add(value)
        return value

    for node in nodes:
        node_id = identifier(node, "符号")
        shape_type = node.get("type", "process")
        defaults = node_defaults(shape_type)
        label = node.get("label", defaults["label"])
        if not isinstance(label, str):
            raise ValueError("符号文字必须是文本")
        result["nodes"].append({
            "id": node_id, "type": shape_type, "label": label,
            "x": _number(node.get("x", 0), "横坐标"),
            "y": _number(node.get("y", 0), "纵坐标"),
            "width": _number(node.get("width", defaults["width"]), "宽度", positive=True),
            "height": _number(node.get("height", defaults["height"]), "高度", positive=True),
            "fill": _color(node.get("fill", defaults["fill"]), "填充色"),
            "stroke": _color(node.get("stroke", defaults["stroke"]), "边框色"),
        })
    node_ids = {node["id"] for node in result["nodes"]}
    for edge in edges:
        edge_id = identifier(edge, "连线")
        source, target = edge.get("source"), edge.get("target")
        if source not in node_ids or target not in node_ids:
            raise ValueError("连线的起点和终点必须引用现有符号")
        label = edge.get("label", "")
        if not isinstance(label, str):
            raise ValueError("连线文字必须是文本")
        source_port, target_port = edge.get("sourcePort", "right"), edge.get("targetPort", "left")
        if source_port not in PORTS or target_port not in PORTS:
            raise ValueError("连接点必须是 left、right、top 或 bottom")
        arrow = edge.get("arrow", "classic")
        if arrow not in ("classic", "none"):
            raise ValueError("连线箭头必须是 classic 或 none")
        result["edges"].append({
            "id": edge_id, "source": source, "target": target, "label": label,
            "sourcePort": source_port, "targetPort": target_port,
            "stroke": _color(edge.get("stroke", "#94a3b8"), "连线颜色"), "arrow": arrow,
        })
    return result


def _label_html(label: str) -> str:
    # Escape for HTML first; ElementTree independently handles XML escaping.
    return escape(label, quote=False).replace("\n", "<br>")


def legacy_to_drawio(document: dict) -> str:
    """Serialize editable shapes, anchored connectors and labels, not an image."""
    document = normalize_document(document)
    mxfile = ET.Element("mxfile", {"host": "Polaris", "compressed": "false"})
    diagram = ET.SubElement(mxfile, "diagram", {"id": "polaris-logic", "name": document["title"]})
    graph = ET.SubElement(diagram, "mxGraphModel", {
        "adaptiveColors": "auto", "grid": "1", "gridSize": "20", "guides": "1",
        "tooltips": "1", "connect": "1", "arrows": "1", "fold": "1",
        "page": "0", "pageScale": "1", "pageWidth": "1600", "pageHeight": "1000",
    })
    root = ET.SubElement(graph, "root")
    ET.SubElement(root, "mxCell", {"id": "0"})
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})
    for node in document["nodes"]:
        style = (_SHAPE_STYLES[node["type"]] + "whiteSpace=wrap;html=1;fontSize=14;"
                 "fontColor=#1e293b;strokeWidth=2;" +
                 f"fillColor={node['fill']};strokeColor={node['stroke']};")
        cell = ET.SubElement(root, "mxCell", {
            "id": node["id"], "value": _label_html(node["label"]), "style": style,
            "vertex": "1", "parent": "1", "polarisType": node["type"],
        })
        ET.SubElement(cell, "mxGeometry", {
            name: format(node[name], ".15g") for name in ("x", "y", "width", "height")
        } | {"as": "geometry"})
    for edge in document["edges"]:
        sx, sy = PORTS[edge["sourcePort"]]
        tx, ty = PORTS[edge["targetPort"]]
        style = ("edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;"
                 "html=1;fontSize=13;strokeWidth=2;labelBackgroundColor=#ffffff;"
                 f"strokeColor={edge['stroke']};endArrow={edge['arrow']};endFill=1;"
                 f"exitX={sx};exitY={sy};entryX={tx};entryY={ty};exitPerimeter=1;entryPerimeter=1;")
        cell = ET.SubElement(root, "mxCell", {
            "id": edge["id"], "value": _label_html(edge["label"]), "style": style,
            "edge": "1", "source": edge["source"], "target": edge["target"], "parent": "1",
        })
        ET.SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})
    ET.indent(mxfile, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(mxfile, encoding="unicode")
