"""Check the display build and local-only preview boundaries, not model quality."""

from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from contextlib import closing
from functools import partial
from io import BytesIO
from pathlib import Path
import tempfile
import threading
import unittest

from PIL import Image

from admissions_demo.prepare_demo import Preview, build
from admissions_demo.render_frames import verify_evidence
from admissions_demo.render_video import phrases, subtitle_wrap


class DemoTests(unittest.TestCase):
    def test_display_values_match_archived_sources(self):
        verify_evidence()
        self.assertEqual(phrases('這是第一句。這是第二句。'), ['這是第一句。', '這是第二句。'])
        self.assertEqual(subtitle_wrap('甲' * 40).replace('\n', ''), '甲' * 40)

    def test_preview_serves_only_packaged_assets_and_capture_is_opt_in(self):
        with tempfile.TemporaryDirectory(prefix='uruha-admissions-test-') as private:
            target = Path(private) / 'web'
            build(target)
            capture = Path(private) / 'canvas.png'
            token = '1' * 48
            with ThreadingHTTPServer(('127.0.0.1', 0), partial(Preview, root=target, capture=capture, token=token)) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                port = server.server_port

                def request(method, path, body=None, **kwargs):
                    with closing(HTTPConnection('127.0.0.1', port, timeout=3)) as conn:
                        conn.request(method, path, body, headers=kwargs)
                        result = conn.getresponse()
                        return result.status, result.read()

                try:
                    status, html = request('GET', '/')
                    self.assertEqual(status, 200)
                    self.assertIn(b'href="evidence/m15.jpg"', html)
                    self.assertEqual(request('GET', '/evidence/m34.jpg')[0], 200)
                    self.assertEqual(request('GET', '/uruha.vrm')[0], 404)
                    self.assertEqual(request('GET', '/%2e%2e/uruha.vrm')[0], 404)
                    self.assertEqual(request('GET', '/', Host='other.test')[0], 403)
                    self.assertEqual(request('POST', '/local-author-capture', b'bad')[0], 403)
                    img = BytesIO()
                    Image.new('RGBA', (680, 900), 'purple').save(img, format='PNG')
                    headers = {'X-Uruha-Capture': token, 'Origin': f'http://127.0.0.1:{port}', 'Content-Type': 'image/png'}
                    self.assertEqual(request('POST', '/local-author-capture', img.getvalue(), **headers)[0], 200)
                    self.assertEqual(capture.stat().st_mode & 0o777, 0o600)
                    self.assertEqual(request('POST', '/local-author-capture', img.getvalue(), **headers)[0], 422)
                finally:
                    server.shutdown()
                    thread.join(timeout=2)


if __name__ == '__main__':
    unittest.main()
