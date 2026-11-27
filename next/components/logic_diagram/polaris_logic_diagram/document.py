"""Validate native draw.io documents without rewriting their XML representation."""
from __future__ import annotations

import base64
import binascii
from urllib.parse import unquote
import xml.etree.ElementTree as ET
import zlib


def blank_xml(title: str = '未命名逻辑图') -> str:
    if not isinstance(title, str):
        raise ValueError('文档名称必须是文本')
    mxfile = ET.Element('mxfile', {'host': 'Polaris', 'compressed': 'false'})
    diagram = ET.SubElement(mxfile, 'diagram', {'id': 'page-1', 'name': title})
    model = ET.SubElement(diagram, 'mxGraphModel', {'grid': '1', 'gridSize': '10', 'page': '0'})
    root = ET.SubElement(model, 'root')
    ET.SubElement(root, 'mxCell', {'id': '0'})
    ET.SubElement(root, 'mxCell', {'id': '1', 'parent': '0'})
    return ET.tostring(mxfile, encoding='unicode')


def _validate_graph(model: ET.Element) -> None:
    if model.tag != 'mxGraphModel':
        raise ValueError('draw.io 页面必须包含 mxGraphModel')
    root = model.find('root')
    if root is None:
        raise ValueError('draw.io 页面缺少 root 图层')
    # mxCellCodec moves a cell's ID onto its XML user-object wrapper.
    # The graph codec identifies its root by absent parent, not a fixed ID.
    cells = []
    for entry in root:
        cell = entry if entry.tag == 'mxCell' else entry.find('mxCell')
        if cell is not None:
            cells.append((entry.get('id', cell.get('id')), cell))
    root_ids = {identity for identity, cell in cells if identity and not cell.get('parent')}
    if not root_ids:
        raise ValueError('draw.io 页面缺少根单元')
    if not any(cell.get('parent') in root_ids for _, cell in cells):
        raise ValueError('draw.io 页面缺少默认图层')


def validate_xml(xml: str) -> None:
    """Check document/page structure; retain the caller's exact XML string.

    Page contents may be native XML, escaped XML text, or the base64/raw-deflate
    representation used by draw.io. Shapes, styles, layers, groups, images and
    custom metadata are owned by the official editor, not interpreted here.
    """
    if not isinstance(xml, str) or not xml.strip():
        raise ValueError('draw.io 文档必须是非空 XML 文本')
    try:
        element = ET.fromstring(xml)
        if element.tag == 'mxGraphModel':
            _validate_graph(element)
            return
        if element.tag != 'mxfile':
            raise ValueError('文件根元素必须是 mxfile 或 mxGraphModel')
        pages = element.findall('diagram')
        if not pages:
            raise ValueError('draw.io 文件至少需要一个页面')
        for page in pages:
            model = page.find('mxGraphModel')
            if model is None:
                payload = (page.text or '').strip()
                if not payload:
                    raise ValueError('draw.io 页面没有图形数据')
                if not payload.startswith('<'):
                    compressed = base64.b64decode(''.join(payload.split()), validate=True)
                    payload = unquote(zlib.decompress(compressed, -15).decode('utf-8'), errors='strict')
                model = ET.fromstring(payload)
            _validate_graph(model)
    except (ET.ParseError, binascii.Error, zlib.error, UnicodeError) as error:
        raise ValueError(f'无法读取 draw.io 文件：{error}') from error
