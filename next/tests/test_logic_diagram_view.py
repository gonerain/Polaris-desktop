"""Opt-in live roundtrip through the official draw.io iframe and Qt WebChannel.

Run outside the restricted network sandbox with POLARIS_DRAWIO_LIVE=1. Ordinary
test discovery exercises the deterministic controller tests without networking.
"""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / 'components' / 'logic_diagram'
PACKAGE = ROOT / 'applications' / 'logic-diagram'
TARGET = 'org.polaris.logic-diagram'
USER = 'official-drawio-test-inspector'

MULTIPAGE_XML = '''<mxfile host="Polaris" compressed="false">
  <diagram id="first-page" name="分组流程">
    <mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>
      <mxCell id="group" value="" style="group" vertex="1" connectable="0" parent="1">
        <mxGeometry x="40" y="30" width="420" height="260" as="geometry"/>
      </mxCell>
      <mxCell id="child-a" value="处理与复核" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#dae8fc;customMarker=retained;" vertex="1" parent="group">
        <mxGeometry x="20" y="40" width="120" height="60" as="geometry"/>
      </mxCell>
      <mxCell id="child-b" value="通过？" style="rhombus;whiteSpace=wrap;html=1;" vertex="1" parent="group">
        <mxGeometry x="240" y="30" width="120" height="80" as="geometry"/>
      </mxCell>
      <mxCell id="internal-wire" value="是" style="edgeStyle=orthogonalEdgeStyle;html=1;" edge="1" parent="group" source="child-a" target="child-b">
        <mxGeometry relative="1" as="geometry"/>
      </mxCell>
    </root></mxGraphModel>
  </diagram>
  <diagram id="second-page" name="第二页">
    <mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>
      <mxCell id="second-node" value="另一页 &amp; 逻辑" style="ellipse;whiteSpace=wrap;html=1;" vertex="1" parent="1">
        <mxGeometry x="-240" y="-180" width="140" height="70" as="geometry"/>
      </mxCell>
    </root></mxGraphModel>
  </diagram>
</mxfile>'''


if __name__ != '__main__':
    @unittest.skipUnless(os.environ.get('POLARIS_DRAWIO_LIVE') == '1',
                         'Set POLARIS_DRAWIO_LIVE=1 for the official online editor roundtrip')
    class OfficialDrawioLiveProcessTests(unittest.TestCase):
        def test_official_editor_pages_groups_autosave_and_file(self):
            if importlib.util.find_spec('PySide6.QtWebEngineQuick') is None:
                self.skipTest('Qt WebEngine is not installed')
            command = [sys.executable]
            if getattr(sys, 'frozen', False):
                command.append('--component-python')
            environment = dict(os.environ, PYTHONIOENCODING='utf-8')
            environment.pop('QT_QPA_PLATFORM', None)
            environment.pop('QT_QUICK_BACKEND', None)
            result = subprocess.run(command + [str(Path(__file__).resolve())],
                env=environment, capture_output=True, text=True, encoding='utf-8', timeout=180)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
else:
    import base64
    import json
    import tempfile
    import time
    from urllib.parse import unquote
    from unittest.mock import patch
    import xml.etree.ElementTree as ET
    import zlib
    from PySide6.QtCore import QObject, QPoint, Qt, QUrl, QCoreApplication, QEvent
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlExpression
    from PySide6.QtQuick import QQuickView
    from PySide6.QtTest import QTest
    from polaris_platform.bootstrap import build, default_config
    from polaris_platform.component import Component
    from polaris_platform.desktop.application_host import ApplicationHost
    from polaris_platform.desktop.manager import ManagerBridge
    from polaris_platform.desktop.qt_runtime import prepare_qt_application


    def expanded_file(xml):
        root = ET.fromstring(xml)
        if root.tag != 'mxfile':
            raise AssertionError('The editor returned a single page instead of the full draw.io file')
        for diagram in root.findall('diagram'):
            if diagram.find('mxGraphModel') is None:
                raw = zlib.decompress(base64.b64decode((diagram.text or '').strip()), -15)
                diagram.text = None
                diagram.append(ET.fromstring(unquote(raw.decode('utf-8'))))
        return root


    class OfficialEditorLiveTests(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            prepare_qt_application()
            cls.qt = QGuiApplication.instance() or QGuiApplication([])

        def setUp(self):
            self.temp = tempfile.TemporaryDirectory()
            self.runtime = build(default_config(), state_dir=Path(self.temp.name) / 'state')
            self.runtime.install(dict(id=USER, name='Draw.io test inspector', version='1', platformApi=1,
                                      entry=dict(mode='inprocess')), Component)
            self.runtime.start_component(USER)
            self.runtime.install_directory(PLUGIN)
            self.runtime.start_component(TARGET)
            for operation in ('get_state', 'replace_xml'):
                self.runtime.grant(USER, TARGET, operation)
            self.call('replace_xml', dict(xml=MULTIPAGE_XML, title='官方编辑器验收'))
            self.manager = ManagerBridge(self.runtime)
            def request(port, definition, flow, on_finished=None, validate=None):
                return self.manager.request_application(definition, flow, on_finished, validate)
            self.approvals = patch('polaris_platform.desktop.management_control.ManagementControlPort.request_application', request)
            self.approvals.start()
            self.host = ApplicationHost(self.runtime)
            self.host.configure(Path(self.temp.name) / 'canvas')
            self.application_id = self.host.installPackage(str(PACKAGE))
            self.assertTrue(self.application_id, self.host.error)
            self.host.select(self.application_id)
            verified = self.host.packages.load_verified(self.host.store.load(self.application_id))
            self.assertIsNone(verified['backend'])
            self.assertTrue((Path(verified['entry']).parent / 'web' / 'editor.html').is_file())
            stable = self.runtime.status(TARGET)['instanceId']
            for alias, requirement in verified['requires'].items():
                self.host.bindInstance(alias, stable, requirement['operation'])
                self.assertFalse(self.host.error, self.host.error)
            for requirement in verified['requires'].values():
                self.runtime.grant(self.application_id, stable, requirement['operation'])

            source = Path(self.temp.name) / 'Root.qml'
            source.write_text('import QtQuick\nRectangle { width: 1240; height: 800; color: "white" }', encoding='utf-8')
            self.window = QQuickView()
            self.window.setSource(QUrl.fromLocalFile(str(source)))
            self.window.show()
            self.host.attachView(self.window.rootObject())
            self.assertFalse(self.host.error, self.host.error)
            self.view = self.host._views[self.application_id]
            self.editor = self.view.root
            self.controller = self.editor.findChild(QObject, 'logicDiagramController')
            self.assertIsNotNone(self.controller)
            self.web = self.editor.findChild(QObject, 'officialWebEngineView')
            self.assertIsNotNone(self.web)
            self.actions, self.exports = [], []
            self.controller.editorAction.connect(lambda message: self.actions.append(json.loads(message)))
            self.controller.exportFinished.connect(lambda message: self.exports.append(json.loads(message)))
            self.host.set_presentation_active(True)

        def tearDown(self):
            self.host.close()
            self.manager.cancel_all()
            self.manager._closed = True
            for row in reversed(self.runtime.snapshot()):
                if row['state'] == 'running':
                    self.runtime.stop_component(row['id'], persist=False)
            self.approvals.stop()
            for _ in range(5):
                self.qt.processEvents()
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.window.close()
            self.window.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.qt.processEvents()
            self.temp.cleanup()

        def call(self, operation, params=None):
            return self.runtime.client(USER).call(TARGET, operation, params,
                context=self.runtime.user_context(USER))

        def wait(self, predicate, timeout=30):
            deadline = time.monotonic() + timeout
            while not predicate() and time.monotonic() < deadline:
                self.qt.processEvents()
                QTest.qWait(10)
            if not predicate():
                capture = os.environ.get('POLARIS_DRAWIO_CAPTURE')
                if capture:
                    destination = Path(capture).with_stem(Path(capture).stem + '-failed')
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    self.window.grabWindow().save(str(destination))
            self.assertTrue(predicate(), self.host.error or self.controller.property('status'))

        def invoke(self, method, *arguments):
            expression = QQmlExpression(self.view.context, self.controller,
                method + '(' + ','.join(json.dumps(argument, ensure_ascii=False) for argument in arguments) + ')')
            expression.evaluate()
            self.assertFalse(expression.hasError(), expression.error().toString())

        def send(self, action):
            self.controller.editorAction.emit(json.dumps(action, ensure_ascii=False))

        def test_live_official_export_and_autosave_keep_pages_and_groups(self):
            self.wait(lambda: self.controller.property('ready') and self.controller.property('editorReady'), timeout=90)
            self.assertTrue(self.controller.property('bridgeReady'))
            self.assertTrue(any(action.get('action') == 'configure' for action in self.actions))
            loads = [action for action in self.actions if action.get('action') == 'load']
            self.assertTrue(loads)
            self.assertEqual(loads[-1]['xml'], MULTIPAGE_XML)
            self.assertEqual(loads[-1]['autosave'], 1)
            self.assertGreater(self.web.property('renderProcessPid'), 0)

            self.send(dict(action='export', format='xml'))
            self.wait(lambda: bool(self.exports))
            exported = self.exports[-1]
            self.assertEqual(exported.get('event'), 'export')
            root = expanded_file(exported['xml'])
            self.assertEqual([page.get('id') for page in root.findall('diagram')], ['first-page', 'second-page'])
            first = root.find('diagram/mxGraphModel/root')
            cells = {cell.get('id'): cell for cell in first.findall('mxCell')}
            self.assertEqual(cells['group'].get('vertex'), '1')
            self.assertEqual(cells['child-a'].get('parent'), 'group')
            self.assertIn('customMarker=retained', cells['child-a'].get('style'))
            self.assertEqual((cells['internal-wire'].get('source'), cells['internal-wire'].get('target')),
                             ('child-a', 'child-b'))
            self.assertEqual(cells['internal-wire'].get('parent'), 'group')

            # A documented editor merge changes its real model. The official
            # editor must produce autosave; the host never synthesizes that event.
            cells['child-a'].set('value', '官方自动保存')
            modified = ET.tostring(root, encoding='unicode')
            revision = self.call('get_state')['revision']
            self.send(dict(action='merge', xml=modified))
            def persisted_label():
                state = self.call('get_state')
                if state['revision'] <= revision:
                    return False
                stored = expanded_file(state['xml'])
                return any(cell.get('id') == 'child-a' and cell.get('value') == '官方自动保存'
                           for cell in stored.findall('diagram/mxGraphModel/root/mxCell'))
            self.wait(persisted_label)
            state = self.call('get_state')
            self.assertEqual(len(expanded_file(state['xml']).findall('diagram')), 2)
            target = Path(self.temp.name) / 'official-roundtrip.drawio'
            self.invoke('saveFile', QUrl.fromLocalFile(str(target)).toString())
            self.wait(lambda: target.is_file() and not self.controller.property('busy'))
            self.assertEqual(target.read_text(encoding='utf-8'), self.call('get_state')['xml'])
            self.assertEqual(Path(QUrl(self.call('get_state')['location']).toLocalFile()), target)
            saved_revision = self.call('get_state')['revision']
            self.web.forceActiveFocus()
            QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier,
                             QPoint(round(self.editor.width()*.62), round(self.editor.height()*.58)))
            QTest.keyClick(self.window, Qt.Key_S, Qt.ControlModifier)
            self.wait(lambda: self.call('get_state')['revision'] > saved_revision and not self.controller.property('busy'))
            self.assertEqual(target.read_text(encoding='utf-8'), self.call('get_state')['xml'])

            capture = os.environ.get('POLARIS_DRAWIO_CAPTURE')
            if capture:
                destination = Path(capture)
                destination.parent.mkdir(parents=True, exist_ok=True)
                self.assertTrue(self.window.grabWindow().save(str(destination)))
            print(json.dumps(dict(officialEditorReady=True, pages=2, groupPreserved=True,
                                  autosaveRevision=state['revision'], fileRoundtrip=True,
                                  keyboardSave=True)), flush=True)


    unittest.main()
