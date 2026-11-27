"""Authorized raw XML storage, migration, exact file IO and instance isolation."""
from copy import deepcopy
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import quote
import xml.etree.ElementTree as ET

from polaris_platform.bootstrap import build, default_config
from polaris_platform.component import Component
from polaris_platform.protocol import PlatformError
from next.tests.test_logic_diagram_model import native_document, MODEL, WRAPPED_MODEL

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / 'components' / 'logic_diagram'
sys.path.insert(0, str(PLUGIN))
from polaris_logic_diagram import LogicDiagram, create
from polaris_logic_diagram.document import blank_xml, validate_xml

IDENTITY = 'org.polaris.logic-diagram'
USER = 'logic-diagram-test-user'
OPERATIONS = ('get_state', 'replace_xml', 'new_document', 'export_drawio',
              'save_drawio', 'load_drawio', 'save_export')


class LogicDiagramComponentTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.state = Path(self.temporary.name) / 'state'
        self.runtime = build(default_config(), state_dir=self.state)
        self.runtime.install(dict(id=USER, name='Diagram test user', version='1', platformApi=1,
                                  entry=dict(mode='inprocess', factory='polaris_platform.component:Component')),
                             Component)
        self.runtime.start_component(USER)
        self.runtime.install_directory(PLUGIN)
        self.runtime.start_component(IDENTITY)
        self.authorize(IDENTITY)

    def tearDown(self):
        self.stop_runtime()
        self.temporary.cleanup()

    def stop_runtime(self):
        for row in reversed(self.runtime.snapshot()):
            if row['state'] == 'running':
                self.runtime.stop_component(row['id'], persist=False)

    def authorize(self, target):
        for operation in OPERATIONS:
            self.runtime.grant(USER, target, operation)

    def call(self, operation, params=None, *, target=IDENTITY, context=None):
        return self.runtime.client(USER).call(target, operation, params,
            context=context or self.runtime.user_context(USER))

    def assert_code(self, code, function):
        with self.assertRaises(PlatformError) as caught:
            function()
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    def saved(self, target=IDENTITY):
        path = self.runtime.component_data_directory(target) / 'draft.json'
        return json.loads(path.read_text(encoding='utf-8'))

    def test_raw_multi_page_xml_and_file_bytes_roundtrip_without_loss(self):
        xml = native_document()
        state = self.call('replace_xml', dict(xml=xml, title='多页原稿'))
        self.assertEqual(state['xml'], xml)
        self.assertEqual(self.call('export_drawio'), dict(xml=xml))
        self.assertEqual(self.saved(), dict(schemaVersion=2, **state))
        returned = self.call('get_state')
        returned['xml'] = '<html/>'
        self.assertEqual(self.call('get_state'), state)

        path = Path(self.temporary.name) / '中文 带图层.drawio'
        saved = self.call('save_drawio', dict(location=path.as_uri()))
        self.assertEqual(path.read_bytes(), xml.encode('utf-8'))
        self.assertEqual(saved['location'], path.as_uri())
        self.assertEqual(saved['title'], path.stem)
        self.assertGreater(saved['revision'], state['revision'])
        self.call('new_document')
        loaded = self.call('load_drawio', dict(location=path.as_uri()))
        self.assertEqual(loaded['xml'], xml)
        self.assertEqual(loaded['location'], path.as_uri())
        self.assertEqual(self.saved(), dict(schemaVersion=2, **loaded))

    def test_replace_preserves_current_location_and_save_uses_it_after_restart(self):
        path = Path(self.temporary.name) / '当前文件.drawio'
        first = self.call('save_drawio', dict(location=path.as_uri(), xml=MODEL))
        revised = self.call('replace_xml', dict(xml=native_document(), title='编辑中'))
        self.assertEqual(revised['location'], first['location'])
        self.assertEqual(path.read_bytes(), MODEL.encode('utf-8'))
        same = self.call('replace_xml', dict(xml=native_document(), title='编辑中'))
        self.assertEqual(same['revision'], revised['revision'])
        self.runtime.stop_component(IDENTITY, persist=False)
        self.runtime.start_component(IDENTITY)
        self.assertEqual(self.call('get_state'), revised)
        saved = self.call('save_drawio')
        self.assertEqual(path.read_bytes(), native_document().encode('utf-8'))
        self.assertEqual(saved['location'], path.as_uri())
        blank = self.call('new_document', dict(title='新图'))
        self.assertEqual(blank['location'], '')
        validate_xml(blank['xml'])
        self.assert_code('location_required', lambda: self.call('save_drawio'))

    def test_wrapped_root_and_layer_metadata_survive_raw_storage_and_export(self):
        xml = '<mxfile custom="retain"><diagram name="图层数据">' + WRAPPED_MODEL + '</diagram></mxfile>'
        state = self.call('replace_xml', dict(xml=xml))
        self.assertEqual(state['xml'], xml)
        self.assertEqual(self.call('export_drawio')['xml'], xml)
        self.assertEqual(self.saved()['xml'], xml)

    def test_capability_only_public_api_and_semantic_revisions(self):
        component = self.runtime.component_instance(IDENTITY)
        description = component.describe()
        self.assertEqual(description.get('views', []), [])
        self.assertEqual(set(description['operations']), set(OPERATIONS))
        for name, metadata in description['operations'].items():
            with self.subTest(operation=name):
                self.assertEqual(metadata['applicationBinding'], 'instance')
                self.assertEqual(metadata['access'], 'read' if name in ('get_state', 'export_drawio') else 'write')
                self.assertEqual(metadata['revision'], 2 if name in ('get_state', 'save_drawio', 'load_drawio') else 1)
                self.assertNotEqual(metadata.get('profile'), 'qt-native')
        self.assertFalse(any(hasattr(component, name) for name in ('history', 'future', 'create_view', 'replace', 'undo')))
        self.assertEqual(set(self.call('get_state')), {'xml', 'title', 'location', 'revision'})

    def test_semantic_revision_change_requires_new_authority(self):
        class OldComponent(Component):
            def __init__(self, instance_context=None):
                super().__init__()
                self.operation('get_state', access='read', revision=1,
                    applicationBinding='instance')(lambda params, context: dict(document={}))
        manifest = json.loads((PLUGIN / 'manifest.json').read_text(encoding='utf-8'))
        self.runtime.revoke(USER, IDENTITY, 'get_state')
        self.runtime.replace_component(IDENTITY, manifest, OldComponent)
        self.runtime.grant(USER, IDENTITY, 'get_state')
        old_context = self.runtime.user_context(USER)
        self.assertEqual(self.call('get_state', context=old_context), dict(document={}))
        self.runtime.replace_component(IDENTITY, manifest, create)
        self.assert_code('permission_required', lambda: self.call('get_state', context=old_context))
        self.runtime.grant(USER, IDENTITY, 'get_state')
        self.assert_code('permission_required', lambda: self.call('get_state', context=old_context))
        self.assertIn('xml', self.call('get_state'))

    def test_import_and_run_without_ui_or_legacy_model_dependency(self):
        script = """
import importlib.abc, sys
class NoUI(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'PySide6' or fullname.startswith('PySide6.') or fullname == 'shiboken6' or fullname.startswith('polaris_platform.desktop'):
            raise AssertionError('UI dependency imported: ' + fullname)
sys.meta_path.insert(0, NoUI())
from polaris_logic_diagram import create
component = create()
assert component.describe().get('views', []) == []
assert '<mxfile' in component.get_state()['xml']
assert not any(name.endswith('.migration') for name in sys.modules)
"""
        process = subprocess.run([sys.executable, '-c', script], cwd=PLUGIN,
            env={**os.environ, 'PYTHONPATH': os.pathsep.join((str(ROOT), str(PLUGIN)))},
            capture_output=True, text=True, encoding='utf-8', timeout=20)
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertFalse(list(PLUGIN.rglob('*.qml')))
        self.assertFalse((PLUGIN / 'polaris_logic_diagram' / 'model.py').exists())

    def test_invalid_xml_or_nonlocal_files_preserve_existing_state_and_file(self):
        expected = self.call('replace_xml', dict(xml=native_document()))
        path = Path(self.temporary.name) / '保留.drawio'
        path.write_bytes(b'previous file')
        for operation, params in (
            ('replace_xml', dict(xml='<html/>')),
            ('save_drawio', dict(location=path.as_uri(), xml='<mxfile>')),
            ('load_drawio', dict(location='https://example.com/diagram.drawio')),
            ('save_drawio', dict(location='data:text/xml,<mxfile/>')),
        ):
            code = 'invalid_drawio' if 'xml' in params else 'invalid_location'
            self.assert_code(code, lambda: self.call(operation, params))
            self.assertEqual(self.call('get_state'), expected)
            self.assertEqual(path.read_bytes(), b'previous file')

    def test_failed_draft_writes_leave_memory_and_durable_state_unchanged(self):
        expected = self.call('replace_xml', dict(xml=MODEL))
        component = self.runtime.component_instance(IDENTITY)
        module = sys.modules[type(component).__module__]
        disk = component.path.read_bytes()
        imported = Path(self.temporary.name) / '加载.drawio'
        imported.write_bytes(native_document().encode('utf-8'))
        for operation, params in (
            ('replace_xml', dict(xml=native_document())), ('new_document', {}),
            ('load_drawio', dict(location=imported.as_uri())),
        ):
            with self.subTest(operation=operation), patch.object(module, 'write_json', side_effect=OSError('fixture disk full')):
                self.assert_code('component_error', lambda: self.call(operation, params))
            self.assertEqual(self.call('get_state'), expected)
            self.assertEqual(component.path.read_bytes(), disk)

    def test_atomic_file_failure_preserves_previous_file_and_active_state(self):
        expected = self.call('replace_xml', dict(xml=MODEL))
        component = self.runtime.component_instance(IDENTITY)
        module = sys.modules[type(component).__module__]
        path = Path(self.temporary.name) / '原有文件.drawio'
        path.write_bytes(b'old data')
        with patch.object(module.os, 'replace', side_effect=OSError('fixture replace denied')):
            self.assert_code('component_error', lambda: self.call('save_drawio',
                dict(location=path.as_uri(), xml=native_document())))
        self.assertEqual(path.read_bytes(), b'old data')
        self.assertEqual(self.call('get_state'), expected)
        self.assertEqual(list(path.parent.glob(path.name + '.*')), [])

    def test_saved_file_followed_by_draft_failure_reports_actual_saved_location(self):
        expected = self.call('replace_xml', dict(xml=MODEL))
        component = self.runtime.component_instance(IDENTITY)
        module = sys.modules[type(component).__module__]
        disk = component.path.read_bytes()
        path = Path(self.temporary.name) / '已保存.drawio'
        with patch.object(module, 'write_json', side_effect=OSError('fixture draft full')):
            error = self.assert_code('draft_save_failed', lambda: self.call('save_drawio',
                dict(location=path.as_uri(), xml=native_document())))
        self.assertEqual(error.details['location'], path.as_uri())
        self.assertEqual(path.read_bytes(), native_document().encode('utf-8'))
        self.assertEqual(self.call('get_state'), expected)
        self.assertEqual(component.path.read_bytes(), disk)

    def test_native_exports_preserve_decoded_bytes_and_do_not_change_document(self):
        expected = self.call('replace_xml', dict(xml=native_document()))
        svg = '<svg xmlns="http://www.w3.org/2000/svg"><text>中文 &amp; SVG</text></svg>'.encode('utf-8')
        png = b'\x89PNG\r\n\x1a\n\x00\xff\x00\x01'
        for filename, data, content in (
            ('图形.svg', 'data:image/svg+xml;charset=utf-8,' + quote(svg.decode('utf-8')), svg),
            ('图形.png', 'data:image/png;base64,' + base64.b64encode(png).decode('ascii'), png),
        ):
            path = Path(self.temporary.name) / filename
            self.assertEqual(self.call('save_export', dict(location=path.as_uri(), data=data)), dict(location=path.as_uri()))
            self.assertEqual(path.read_bytes(), content)
            self.assertEqual(self.call('get_state'), expected)
        path.write_bytes(b'keep existing export')
        for invalid in ('not-a-data-uri', 'data:image/png;base64,!!!', 'data:image/svg+xml,%QQ', 'data:text/plain,unsupported'):
            self.assert_code('invalid_export', lambda: self.call('save_export', dict(location=path.as_uri(), data=invalid)))
            self.assertEqual(path.read_bytes(), b'keep existing export')
            self.assertEqual(self.call('get_state'), expected)

    def test_legacy_migration_backs_up_original_bytes_once_and_preserves_editability(self):
        directory = Path(self.temporary.name) / 'legacy'
        directory.mkdir()
        legacy = dict(version=1, title='旧稿 & <逻辑>', nodes=[
            dict(id='a', type='and', label='旧与门', x=-50000, y=100000),
            dict(id='b', type='process', label='处理', x=100000, y=-50000),
        ], edges=[dict(id='edge', source='a', target='b', sourcePort='top', targetPort='bottom')])
        original = (json.dumps(legacy, ensure_ascii=False, indent=2) + '\r\n').encode('utf-8')
        draft = directory / 'draft.json'
        draft.write_bytes(original)
        migrated = LogicDiagram(directory).get_state()
        self.assertEqual((directory / 'draft.legacy.json').read_bytes(), original)
        self.assertEqual(json.loads(draft.read_text(encoding='utf-8')), dict(schemaVersion=2, **migrated))
        self.assertEqual(migrated['title'], legacy['title'])
        cells = {cell.get('id'): cell for cell in ET.fromstring(migrated['xml']).find('diagram/mxGraphModel/root')}
        self.assertEqual(cells['a'].get('value'), '旧与门')
        self.assertEqual(cells['a'].find('mxGeometry').get('x'), '-50000')
        self.assertEqual((cells['edge'].get('source'), cells['edge'].get('target')), ('a', 'b'))
        with patch('polaris_logic_diagram.migration.legacy_to_drawio', side_effect=AssertionError('migration repeated')):
            self.assertEqual(LogicDiagram(directory).get_state(), migrated)
        self.assertEqual((directory / 'draft.legacy.json').read_bytes(), original)

    def test_interrupted_migration_keeps_source_backup_and_can_finish_once(self):
        directory = Path(self.temporary.name) / 'interrupted'
        directory.mkdir()
        original = b'{"version":1,"title":"legacy","nodes":[],"edges":[]}\r\n'
        draft = directory / 'draft.json'
        draft.write_bytes(original)
        implementation = type(self.runtime.component_instance(IDENTITY))
        module = sys.modules[implementation.__module__]
        with patch.object(module, 'write_json', side_effect=OSError('migration disk full')):
            with self.assertRaises(OSError):
                implementation(directory)
        self.assertEqual(draft.read_bytes(), original)
        self.assertEqual((directory / 'draft.legacy.json').read_bytes(), original)
        migrated = implementation(directory).get_state()
        validate_xml(migrated['xml'])
        self.assertEqual((directory / 'draft.legacy.json').read_bytes(), original)

    def test_multiple_instances_and_runtime_restart_preserve_separate_raw_documents(self):
        first = self.call('replace_xml', dict(xml=native_document(), title='默认实例'))
        second_id = self.runtime.create_instance(IDENTITY)
        self.runtime.start_instance(second_id)
        self.assert_code('permission_required', lambda: self.call('get_state', target=second_id))
        self.authorize(second_id)
        second = self.call('replace_xml', dict(xml=MODEL, title='另一个实例'), target=second_id)
        self.assertEqual(self.call('get_state'), first)
        self.assertEqual(self.call('get_state', target=second_id), second)
        self.assertNotEqual(self.runtime.component_data_directory(IDENTITY), self.runtime.component_data_directory(second_id))
        self.stop_runtime()
        self.runtime = build(default_config(), state_dir=self.state)
        self.runtime.start_component(IDENTITY)
        self.runtime.start_instance(second_id)
        self.assertEqual(self.call('get_state'), first)
        self.assertEqual(self.call('get_state', target=second_id), second)


if __name__ == '__main__':
    unittest.main()
