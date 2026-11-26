import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from polaris_schedule.google_calendar import request_json


class RequestTests(unittest.TestCase):
    def test_json_post_patch_and_empty_delete(self):
        calls = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def handle_write(self):
                body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
                calls.append((self.command, dict(self.headers), body))
                self.send_response(204 if self.command == 'DELETE' else 200)
                self.end_headers()
                if self.command != 'DELETE':
                    self.wfile.write(json.dumps({'id': 'event'}).encode())

            do_POST = do_PATCH = do_DELETE = handle_write

        with HTTPServer(('127.0.0.1', 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                url = 'http://127.0.0.1:' + str(server.server_port)
                for method in ('POST', 'PATCH'):
                    self.assertEqual(request_json(url, method=method, token='access', body={'summary': '会议'}), {'id': 'event'})
                self.assertIsNone(request_json(url, method='DELETE', token='access'))
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual([call[0] for call in calls], ['POST', 'PATCH', 'DELETE'])
        self.assertEqual(calls[0][1]['Authorization'], 'Bearer access')
        self.assertEqual(calls[0][1]['Content-Type'], 'application/json')
        self.assertEqual(json.loads(calls[0][2]), {'summary': '会议'})
        self.assertEqual(calls[2][2], b'')
