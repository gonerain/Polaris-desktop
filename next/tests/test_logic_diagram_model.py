"""Native draw.io validation preserves every representation and editor feature."""
import base64
from html import escape
from pathlib import Path
import sys
import unittest
from urllib.parse import quote
import xml.etree.ElementTree as ET
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'components' / 'logic_diagram'))
from polaris_logic_diagram.document import blank_xml, validate_xml


MODEL = """<mxGraphModel customModelFlag="keep" page="0"><root>
  <mxCell id="0"/><mxCell id="1" parent="0"/>
  <mxCell id="layer-extra" value="第二图层" parent="0" visible="0"/>
  <object id="group" label="分组" customObject="原样"><mxCell vertex="1" parent="1" style="group;"><mxGeometry x="-50000" y="100000" width="420" height="260" as="geometry"/></mxCell></object>
  <mxCell id="picture" vertex="1" parent="group" value="&lt;b&gt;图片&lt;/b&gt;" style="shape=image;image=data:image/png;base64,AAECAw==;customStyle=untouched;"><mxGeometry x="12.25" y="30.75" width="200" height="120" as="geometry"/></mxCell>
  <UserObject id="custom-shape" label="自定义" other="metadata"><mxCell vertex="1" parent="layer-extra" style="shape=unknown.plugin.custom;gradientColor=#abcdef;"><mxGeometry x="90000" y="-50000" width="180" height="96" as="geometry"/></mxCell></UserObject>
  <mxCell id="wire" edge="1" parent="1" source="picture" target="custom-shape" style="edgeStyle=orthogonalEdgeStyle;dashed=1;customEdge=retain;"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="12.5" y="-27.75"/></Array></mxGeometry></mxCell>
</root></mxGraphModel>"""

WRAPPED_MODEL = """<mxGraphModel><root>
  <RootMetadata id="custom-root" note="root &amp; metadata"><mxCell/></RootMetadata>
  <UserObject id="custom-layer" label="有数据的图层" custom="keep"><mxCell parent="custom-root"/></UserObject>
  <object id="shape" label="未知形状" value="原样"><mxCell vertex="1" parent="custom-layer" style="shape=unknown.custom;"><mxGeometry x="-50000" y="100000" width="180" height="96" as="geometry"/></mxCell></object>
</root></mxGraphModel>"""


def compressed_page(xml=MODEL):
    compressor = zlib.compressobj(wbits=-15)
    raw = quote(xml, safe="~()*!.'").encode('utf-8')
    return base64.b64encode(compressor.compress(raw) + compressor.flush()).decode('ascii')


def native_document():
    return ('\ufeff<?xml version="1.0" encoding="UTF-8"?>\r\n'
            '<mxfile host="official.drawio" customFile="preserve &amp; metadata">\r\n'
            '  <!-- imported comments and original whitespace are retained -->\r\n'
            '  <diagram id="p1" name="分组、图层与图片">' + MODEL.replace('\n', '\r\n') + '</diagram>\r\n'
            '  <diagram id="p2" name="压缩页面" customPage="keep">\r\n    ' + compressed_page() + '\r\n  </diagram>\r\n'
            '</mxfile>\r\n')


class NativeDrawioDocumentTests(unittest.TestCase):
    def test_accepts_multi_page_groups_layers_images_and_unknown_metadata(self):
        xml = native_document()
        before = xml.encode('utf-8')
        self.assertIsNone(validate_xml(xml))
        self.assertEqual(xml.encode('utf-8'), before)
        root = ET.fromstring(xml)
        self.assertEqual(len(root.findall('diagram')), 2)
        self.assertIsNotNone(root.find('diagram/mxGraphModel/root/object/mxCell'))

    def test_accepts_bare_graph_and_escaped_uncompressed_page(self):
        validate_xml(MODEL)
        validate_xml('<mxfile><diagram name="转义页面">' + escape(MODEL) + '</diagram></mxfile>')

    def test_accepts_compressed_model_without_restricting_shapes_or_geometry(self):
        payload = compressed_page()
        validate_xml('<mxfile compressed="true"><diagram>' + payload + '</diagram></mxfile>')
        self.assertEqual(payload, compressed_page())

    def test_accepts_metadata_wrapped_root_and_layer_cells_with_native_ids(self):
        validate_xml(WRAPPED_MODEL)
        validate_xml('<mxfile><diagram>' + WRAPPED_MODEL + '</diagram><diagram>' +
                     compressed_page(WRAPPED_MODEL) + '</diagram></mxfile>')

    def test_blank_document_has_native_root_and_escaped_title(self):
        xml = blank_xml('新图 & <项目> "测试"')
        validate_xml(xml)
        root = ET.fromstring(xml)
        self.assertEqual(root.find('diagram').get('name'), '新图 & <项目> "测试"')
        self.assertEqual(root.find('diagram/mxGraphModel').get('page'), '0')
        self.assertEqual(len(root.findall('diagram/mxGraphModel/root/mxCell')), 2)

    def test_rejects_malformed_xml_or_pages_instead_of_replacing_work(self):
        for xml in ('', None, {}, '<html/>', '<mxfile/>', '<mxfile><diagram/></mxfile>',
                    '<mxGraphModel/>', '<mxGraphModel><root/></mxGraphModel>',
                    '<mxfile><diagram>%%%bad-base64%%%</diagram></mxfile>',
                    '<mxfile><diagram>' + compressed_page('<html/>') + '</diagram></mxfile>',
                    '<mxfile><diagram><mxGraphModel><root><mxCell id="0"/></root></mxGraphModel></diagram></mxfile>'):
            with self.subTest(xml=xml), self.assertRaises(ValueError):
                validate_xml(xml)

    def test_every_page_is_validated_even_after_valid_first_page(self):
        xml = '<mxfile><diagram>' + MODEL + '</diagram><diagram>broken</diagram></mxfile>'
        with self.assertRaises(ValueError):
            validate_xml(xml)


if __name__ == '__main__':
    unittest.main()
