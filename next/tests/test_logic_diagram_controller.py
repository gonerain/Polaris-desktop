"""Deterministic tests of the official embed protocol and native file queue."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest


CONTROLLER = Path(__file__).resolve().parents[1] / 'applications' / 'logic-diagram' / 'Controller.qml'


def xml_document(label):
    return ('<mxfile compressed="false"><diagram id="page" name="Page-1"><mxGraphModel><root>'
            '<mxCell id="0"/><mxCell id="1" parent="0"/>'
            f'<mxCell id="node" value="{label}" vertex="1" parent="1">'
            '<mxGeometry x="-120" y="80" width="140" height="70" as="geometry"/>'
            '</mxCell></root></mxGraphModel></diagram></mxfile>')


if __name__ != '__main__':
    class OfficialDrawioControllerProcessTests(unittest.TestCase):
        def test_embed_handshake_autosave_serialization_and_file_state(self):
            if importlib.util.find_spec('PySide6') is None:
                self.skipTest('Optional PySide6 is not installed')
            command = [sys.executable]
            if getattr(sys, 'frozen', False):
                command.append('--component-python')
            result = subprocess.run(command + [str(Path(__file__).resolve())],
                env=dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software',
                         PYTHONIOENCODING='utf-8'), capture_output=True, text=True,
                encoding='utf-8', timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
else:
    from copy import deepcopy
    import json
    from urllib.parse import unquote
    from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlComponent, QQmlEngine, QQmlExpression


    class ControlledCapabilities(QObject):
        changed = Signal()
        completed = Signal(str, str)
        failed = Signal(str, str)

        def __init__(self):
            super().__init__()
            self.enabled = True
            self.pending, self.calls = [], []
            self.value = dict(xml=xml_document('original'), title='原图',
                              location='file:///C:/existing.drawio', revision=1)
            self.files = {}

        @Property(bool, notify=changed)
        def active(self):
            return self.enabled

        def set_active(self, value):
            self.enabled = value
            self.changed.emit()

        @Slot(str, 'QVariantMap', str)
        def call(self, alias, params, request_id):
            request = dict(alias=alias, params=deepcopy(params), id=request_id)
            self.pending.append(request)
            self.calls.append(request)

        def take(self, alias, index=0):
            request = self.pending.pop(index)
            if request['alias'] != alias:
                raise AssertionError(f'Expected {alias}, got {request}')
            return request

        def succeed(self, alias, index=0):
            request = self.take(alias, index)
            params = request['params']
            result = None
            if alias == 'replace':
                self.value.update(xml=params['xml'], title=params.get('title', self.value['title']),
                                  revision=self.value['revision'] + 1)
            elif alias == 'new':
                self.value.update(xml=xml_document('blank'), title='未命名逻辑图', location='',
                                  revision=self.value['revision'] + 1)
            elif alias == 'open':
                self.value.update(xml=self.files[params['location']], location=params['location'],
                                  revision=self.value['revision'] + 1)
            elif alias == 'save':
                location = params.get('location') or self.value['location']
                self.value.update(xml=params.get('xml', self.value['xml']), location=location,
                                  revision=self.value['revision'] + 1)
                self.files[location] = self.value['xml']
            elif alias == 'export':
                self.files[params['location']] = params['data']
                result = dict(location=params['location'])
            elif alias != 'get':
                raise AssertionError(f'Unexpected native alias {alias}')
            self.completed.emit(request['id'], json.dumps(self.value if result is None else result, ensure_ascii=False))
            return request

        def reject(self, alias, message='测试写入失败'):
            request = self.take(alias)
            self.failed.emit(request['id'], message)
            return request


    class OfficialControllerTests(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            cls.qt = QGuiApplication.instance() or QGuiApplication([])

        def setUp(self):
            self.engine = QQmlEngine()
            self.capabilities = ControlledCapabilities()
            self.engine.rootContext().setContextProperty('appCapabilities', self.capabilities)
            self.definition = QQmlComponent(self.engine, QUrl.fromLocalFile(str(CONTROLLER)))
            self.controller = self.definition.create()
            self.assertIsNotNone(self.controller, '\n'.join(error.toString() for error in self.definition.errors()))
            self.actions, self.saves, self.opens, self.errors, self.exports, self.assets = [], [], [], [], [], []
            self.controller.editorAction.connect(lambda message: self.actions.append(json.loads(message)))
            self.controller.saveRequested.connect(self.saves.append)
            self.controller.openRequested.connect(lambda: self.opens.append(True))
            self.controller.errorOccurred.connect(self.errors.append)
            self.controller.exportFinished.connect(lambda message: self.exports.append(json.loads(message)))
            self.controller.assetSaveRequested.connect(self.assets.append)
            self.invoke('refresh')
            self.assertEqual([request['alias'] for request in self.capabilities.pending], ['get'])

        def tearDown(self):
            self.controller.deleteLater()
            self.definition.deleteLater()
            self.engine.deleteLater()
            self.qt.processEvents()

        def drain(self):
            for _ in range(3):
                self.qt.processEvents()

        def invoke(self, name, *arguments):
            source = name + '(' + ','.join(json.dumps(argument, ensure_ascii=False) for argument in arguments) + ')'
            expression = QQmlExpression(self.engine.rootContext(), self.controller, source)
            expression.evaluate()
            self.assertFalse(expression.hasError(), expression.error().toString())
            self.drain()

        def receive(self, event, **data):
            self.invoke('receive', json.dumps(dict(event=event, **data), ensure_ascii=False))

        def finish(self, alias, index=0):
            result = self.capabilities.succeed(alias, index)
            self.drain()
            return result

        def snapshot(self):
            value = self.controller.property('snapshot')
            return value.toVariant() if hasattr(value, 'toVariant') else value

        def ready_editor(self):
            self.receive('host-ready')
            self.receive('configure')
            self.receive('init')
            self.finish('get')
            self.receive('load')
            self.assertTrue(self.controller.property('ready'))
            self.assertTrue(self.controller.property('editorReady'))

        def count(self, alias):
            return sum(request['alias'] == alias for request in self.capabilities.calls)

        def test_handshake_waits_for_native_state_then_loads_raw_xml(self):
            self.receive('host-ready')
            self.receive('configure')
            configure = [action for action in self.actions if action.get('action') == 'configure']
            self.assertEqual(len(configure), 1)
            self.assertTrue(configure[0]['config']['passThroughKeys'])
            self.receive('init')
            self.assertFalse(any(action.get('action') == 'load' for action in self.actions))
            self.finish('get')
            load = next(action for action in self.actions if action.get('action') == 'load')
            self.assertEqual(load['xml'], self.capabilities.value['xml'])
            self.assertEqual(load['autosave'], 1)
            self.assertFalse(self.controller.property('editorReady'))
            self.receive('load')
            self.assertTrue(self.controller.property('ready'))
            self.assertEqual(self.snapshot(), self.capabilities.value)

        def test_native_state_can_arrive_before_the_official_editor_init(self):
            self.finish('get')
            self.assertFalse(any(action.get('action') == 'load' for action in self.actions))
            self.receive('host-ready')
            self.receive('configure')
            self.receive('init')
            self.assertEqual(len([action for action in self.actions if action.get('action') == 'load']), 1)
            self.receive('load')
            self.assertTrue(self.controller.property('ready'))

        def test_serial_autosaves_coalesce_only_unsent_intermediate_xml(self):
            self.ready_editor()
            self.receive('autosave', xml=xml_document('A'))
            self.receive('autosave', xml=xml_document('B'))
            self.receive('autosave', xml=xml_document('C'))
            self.assertEqual(len(self.capabilities.pending), 1)
            self.assertEqual(self.capabilities.pending[0]['params']['xml'], xml_document('A'))
            self.finish('replace')
            self.assertEqual(len(self.capabilities.pending), 1)
            self.assertEqual(self.capabilities.pending[0]['params']['xml'], xml_document('C'))
            self.finish('replace')
            self.assertEqual(self.count('replace'), 2)
            self.assertEqual(self.snapshot()['xml'], xml_document('C'))
            self.assertFalse(self.controller.property('busy'))
            self.assertFalse(self.saves)

        def test_failed_autosave_and_file_operations_preserve_confirmed_state(self):
            self.ready_editor()
            confirmed = self.snapshot()
            self.receive('autosave', xml=xml_document('unsaved'))
            self.capabilities.reject('replace', '草稿磁盘已满')
            self.drain()
            self.assertEqual(self.snapshot(), confirmed)
            self.assertIn('草稿磁盘已满', self.errors)
            self.assertFalse(self.controller.property('busy'))

            self.invoke('saveFile', 'file:///C:/unwritable.drawio')
            self.receive('save', xml=confirmed['xml'])
            self.capabilities.reject('save', '目标文件不可写')
            self.drain()
            self.assertEqual(self.snapshot(), confirmed)
            self.invoke('openFile', 'file:///C:/missing.drawio')
            self.capabilities.reject('open', '文件不存在')
            self.drain()
            self.assertEqual(self.snapshot(), confirmed)

        def test_editor_save_keeps_latest_xml_for_the_first_file(self):
            self.capabilities.value['location'] = ''
            self.ready_editor()
            self.receive('save', xml=xml_document('editor-save'))
            self.assertEqual(len(self.saves), 1)
            self.finish('replace')
            self.assertEqual(self.snapshot()['xml'], xml_document('editor-save'))
            self.assertEqual(len(self.saves), 1)
            self.assertTrue(self.saves[0].endswith('.drawio'))
            self.assertEqual(self.count('save'), 0)
            destination = 'file:///C:/chosen.drawio'
            self.invoke('saveFile', destination)
            self.receive('save', xml=xml_document('editor-save'))
            self.finish('save')
            self.assertEqual(self.snapshot()['location'], destination)
            self.assertEqual(self.capabilities.files[destination], xml_document('editor-save'))

        def test_ui_image_export_does_not_replace_the_active_drawio_document(self):
            self.ready_editor()
            confirmed = self.snapshot()
            data = 'data:image/png;base64,aW1hZ2U='
            self.receive('export', format='png', filename='diagram.png', data=data)
            self.assertEqual(self.assets, ['diagram.png'])
            self.assertEqual(self.snapshot(), confirmed)
            self.invoke('saveAsset', 'file:///C:/diagram.png')
            self.assertEqual(self.capabilities.pending[0]['params']['data'], data)
            self.finish('export')
            self.assertEqual(self.snapshot(), confirmed)
            self.assertEqual(self.capabilities.files['file:///C:/diagram.png'], data)

        def test_raw_svg_html_and_selected_xml_exports_preserve_exact_asset_content(self):
            self.ready_editor()
            confirmed = self.snapshot()
            cases = (
                ('svg', 'image/svg+xml', '<svg xmlns="http://www.w3.org/2000/svg"><text>图形 &amp; 标签</text></svg>'),
                ('html', 'text/html', '<html><body>选中内容 &amp; 中文</body></html>'),
                ('xml', 'application/xml', xml_document('selection-only')),
            )
            for format_name, mime, raw in cases:
                with self.subTest(format=format_name):
                    before_actions = len(self.actions)
                    self.receive('export', format=format_name, filename='selection.' + format_name,
                                 data=raw, xml=xml_document('full-document-must-not-replace-selection'))
                    self.assertEqual(self.assets[-1], 'selection.' + format_name)
                    self.assertEqual(self.snapshot(), confirmed)
                    destination = 'file:///C:/selection.' + format_name
                    self.invoke('saveAsset', destination)
                    request = self.capabilities.pending[0]
                    self.assertEqual(request['alias'], 'export')
                    header, encoded = request['params']['data'].split(',', 1)
                    self.assertEqual(header, 'data:' + mime + ';charset=utf-8')
                    self.assertEqual(unquote(encoded), raw)
                    self.finish('export')
                    self.assertEqual(self.snapshot(), confirmed)
                    self.assertEqual(len(self.actions), before_actions,
                                     'Saving a selected export must not ask the editor for a fresh full-document export')

        def test_selected_xml_export_does_not_consume_a_pending_full_document_save(self):
            self.ready_editor()
            self.invoke('saveFile', 'file:///C:/full.drawio')
            self.receive('export', format='xml', filename='selection.xml',
                         data=xml_document('selection'), xml=xml_document('selection'))
            self.assertEqual(self.assets[-1], 'selection.xml')
            self.assertFalse(self.capabilities.pending)
            self.receive('save', xml=xml_document('full'))
            self.assertEqual(self.capabilities.pending[0]['alias'], 'save')
            self.assertEqual(self.capabilities.pending[0]['params']['xml'], xml_document('full'))
            self.finish('save')
            self.assertEqual(self.snapshot()['xml'], xml_document('full'))

        def test_save_as_invokes_official_save_then_uses_committed_xml(self):
            self.ready_editor()
            self.invoke('requestSave', True)
            self.assertEqual(len(self.saves), 1)
            self.assertEqual(self.count('save'), 0)
            self.invoke('saveFile', 'file:///C:/save-as.drawio')
            export = self.actions[-1]
            self.assertEqual((export['action'], export['actionName']), ('invokeAction', 'save'))
            self.receive('save', xml=xml_document('export-without-data'))
            self.assertEqual(self.capabilities.pending[0]['params']['xml'], xml_document('export-without-data'))
            self.finish('save')
            self.assertEqual(self.snapshot()['xml'], xml_document('export-without-data'))
            self.assertEqual(self.snapshot()['location'], 'file:///C:/save-as.drawio')
            self.receive('export', format='xml', xml=xml_document('external-export'))
            self.assertEqual(self.exports[-1]['xml'], xml_document('external-export'))

        def test_existing_save_and_new_document_use_the_confirmed_file_identity(self):
            self.ready_editor()
            old_location = self.snapshot()['location']
            self.receive('save', xml=xml_document('existing-file'))
            self.assertEqual(self.capabilities.pending[0]['alias'], 'save')
            self.assertEqual(self.capabilities.pending[0]['params'].get('location') or old_location, old_location)
            self.finish('save')
            self.assertFalse(self.saves)
            self.assertEqual(self.capabilities.files[old_location], xml_document('existing-file'))
            self.invoke('newDocument')
            self.finish('new')
            self.assertEqual(self.snapshot()['location'], '')
            loads = [action for action in self.actions if action.get('action') == 'load']
            self.assertEqual(loads[-1]['xml'], self.snapshot()['xml'])

        def test_stale_completion_cannot_replace_a_fresh_lifecycle_request(self):
            self.ready_editor()
            destination = 'file:///C:/saved-during-hide.drawio'
            self.invoke('saveFile', destination)
            self.receive('save', xml=self.snapshot()['xml'])
            old_id = self.capabilities.pending[0]['id']
            self.capabilities.set_active(False)
            self.drain()
            self.assertFalse(self.controller.property('ready'))
            self.capabilities.set_active(True)
            self.invoke('refresh')
            new_get = next(request for request in self.capabilities.pending if request['alias'] == 'get')
            self.assertNotEqual(new_get['id'], old_id)
            self.finish('save')
            self.assertEqual(self.controller.property('requestId'), new_get['id'])
            self.finish('get')
            self.receive('host-ready')
            self.receive('configure')
            self.receive('init')
            self.receive('load')
            self.assertTrue(self.controller.property('ready'))
            self.assertEqual(self.snapshot()['location'], destination)
            self.assertFalse(self.controller.property('busy'))


    unittest.main()
