"""Raw draw.io document storage and file capabilities, with no UI dependency."""
from copy import deepcopy
import base64
import binascii
import json
import os
from pathlib import Path
import re
import tempfile
import threading
from urllib.parse import urlsplit, unquote_to_bytes
from urllib.request import url2pathname

from polaris_platform.sdk import Component
from polaris_platform.protocol import PlatformError
from polaris_platform.persistence import write_json
from .document import blank_xml, validate_xml


def atomic_write(path, data):
    """Replace one selected file only after its complete contents are durable."""
    path = Path(path)
    descriptor, temporary = tempfile.mkstemp(prefix=path.name + '.', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class LogicDiagram(Component):
    def __init__(self, data_dir=None):
        super().__init__()
        self.path = Path(data_dir) / 'draft.json' if data_dir is not None else None
        self.lock = threading.RLock()
        self._state = self._restore()
        for name, access, revision in (
            ('get_state', 'read', 2), ('replace_xml', 'write', 1),
            ('new_document', 'write', 1), ('save_drawio', 'write', 2),
            ('load_drawio', 'write', 2), ('export_drawio', 'read', 1),
            ('save_export', 'write', 1)):
            self.operation(name, access=access, revision=revision,
                           applicationBinding='instance')(getattr(self, name))

    def _restore(self):
        empty = dict(xml=blank_xml(), title='未命名逻辑图', location='', revision=0)
        if self.path is None or not self.path.exists():
            return empty
        original = self.path.read_bytes()
        record = json.loads(original.decode('utf-8-sig'))
        if isinstance(record, dict) and record.get('schemaVersion') == 2:
            if not {'xml', 'title', 'location', 'revision'} <= record.keys():
                raise ValueError('草稿缺少文档、名称、位置或版本号')
            state = {name: record[name] for name in ('xml', 'title', 'location', 'revision')}
            validate_xml(state['xml'])
            if not isinstance(state['title'], str) or not isinstance(state['location'], str):
                raise ValueError('草稿名称和文件位置必须是文本')
            if type(state['revision']) is not int or state['revision'] < 0:
                raise ValueError('草稿版本号必须是非负整数')
            if state['location']:
                self._local_path(state['location'])
            return state
        if isinstance(record, dict) and record.get('version') == 1 and 'nodes' in record and 'edges' in record:
            from .migration import legacy_to_drawio
            state = dict(xml=legacy_to_drawio(record), title=record.get('title', '未命名逻辑图'),
                         location='', revision=1)
            validate_xml(state['xml'])
            backup = self.path.with_name('draft.legacy.json')
            if backup.exists():
                if backup.read_bytes() != original:
                    raise ValueError('已有旧版草稿备份与当前草稿不同，原文件均已保留')
            else:
                with backup.open('xb') as stream:
                    stream.write(original)
                    stream.flush()
                    os.fsync(stream.fileno())
            write_json(self.path, dict(schemaVersion=2, **state))
            return state
        raise ValueError('不支持的逻辑图草稿格式；原文件已保留')

    def get_state(self):
        with self.lock:
            return deepcopy(self._state)

    def _commit(self, xml, title, location):
        state = dict(xml=xml, title=title, location=location, revision=self._state['revision'] + 1)
        if self.path:
            write_json(self.path, dict(schemaVersion=2, **state))
        self._state = state
        return self.get_state()

    @staticmethod
    def _checked_xml(xml):
        try:
            validate_xml(xml)
        except ValueError as error:
            raise PlatformError('invalid_drawio', str(error)) from error
        return xml

    def replace_xml(self, xml, title=None):
        xml = self._checked_xml(xml)
        if title is not None and not isinstance(title, str):
            raise PlatformError('invalid_title', '文档名称必须是文本')
        with self.lock:
            title = self._state['title'] if title is None else title
            if xml == self._state['xml'] and title == self._state['title']:
                return self.get_state()
            return self._commit(xml, title, self._state['location'])

    def new_document(self, title='未命名逻辑图'):
        if not isinstance(title, str):
            raise PlatformError('invalid_title', '文档名称必须是文本')
        with self.lock:
            return self._commit(blank_xml(title), title, '')

    def export_drawio(self):
        with self.lock:
            return dict(xml=self._state['xml'])

    @staticmethod
    def _local_path(location):
        if not isinstance(location, str):
            raise PlatformError('invalid_location', '文件位置必须是本机文件 URL')
        parsed = urlsplit(location)
        if parsed.scheme != 'file' or parsed.netloc not in ('', 'localhost') or parsed.query or parsed.fragment:
            raise PlatformError('invalid_location', '请选择本机文件')
        path = Path(url2pathname(parsed.path))
        if not path.is_absolute():
            raise PlatformError('invalid_location', '请选择本机文件的绝对路径')
        return path

    def save_drawio(self, location=None, xml=None):
        with self.lock:
            selected = self._state['location'] if location is None else location
            if not selected:
                raise PlatformError('location_required', '请先选择 .drawio 文件的保存位置')
            path = self._local_path(selected)
            xml = self._state['xml'] if xml is None else self._checked_xml(xml)
            atomic_write(path, xml.encode('utf-8'))
            try:
                return self._commit(xml, path.stem, path.as_uri())
            except OSError as error:
                raise PlatformError('draft_save_failed', '文件已保存，但草稿元数据写入失败：' + str(error),
                                    dict(location=path.as_uri())) from error

    def load_drawio(self, location):
        path = self._local_path(location)
        with self.lock:
            xml = self._checked_xml(path.read_bytes().decode('utf-8'))
            return self._commit(xml, path.stem, path.as_uri())

    def save_export(self, location, data):
        path = self._local_path(location)
        if not isinstance(data, str) or not data.startswith('data:') or ',' not in data:
            raise PlatformError('invalid_export', '导出内容必须是 data URI')
        header, payload = data[5:].split(',', 1)
        parts = header.split(';')
        if parts[0].lower() not in {
            'image/png', 'image/jpeg', 'image/webp', 'image/svg+xml',
            'text/html', 'application/pdf', 'application/xml', 'text/xml',
        }:
            raise PlatformError('invalid_export', '不支持此导出文件类型')
        try:
            if parts[-1].lower() == 'base64':
                decoded = base64.b64decode(payload, validate=True)
            else:
                if any('=' not in parameter for parameter in parts[1:]):
                    raise ValueError('无效的 data URI 参数')
                if re.search(r'%(?![0-9a-fA-F]{2})', payload):
                    raise ValueError('无效的 URL 转义')
                decoded = unquote_to_bytes(payload)
        except (ValueError, binascii.Error) as error:
            raise PlatformError('invalid_export', '无法解码导出内容：' + str(error)) from error
        atomic_write(path, decoded)
        return dict(location=path.as_uri())


def create(instance_context=None, data_dir=None):
    return LogicDiagram(instance_context['dataDir'] if instance_context is not None else data_dir)
