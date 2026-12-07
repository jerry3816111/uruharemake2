"""Opt-in loopback studio backed by the existing isolated Web text handler."""
import argparse
from functools import partial
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import stat
import subprocess
import threading
from urllib.parse import urlsplit

from admissions_demo.live_projection import project_turn
from uruha_web_log_codec import decode_conversation_log_line

ROOT = Path(__file__).resolve().parents[1]
ASSETS = {
    '/': ('live.html', 'text/html; charset=utf-8'),
    '/live.js': ('live.js', 'text/javascript; charset=utf-8'),
    '/live.css': ('live.css', 'text/css; charset=utf-8'),
}


class Engine:
    def __init__(self, web, recording_root):
        self.web, self.recording_root = web, recording_root
        self.history, self.last = [], None
        self.lock = threading.Lock()
        self.log = Path(web.WEB_LOG_JSONL)
        self.session = None

    def turn(self, value):
        if not self.lock.acquire(blocking=False):
            raise RuntimeError('turn_already_running')
        try:
            offset = self.log.stat().st_size if self.log.exists() else 0
            update = None
            for update in self.web.submit_text(value, self.history, False):
                pass
            if not update or not isinstance(update[10], dict) or 'turn_index' not in update[10]:
                raise RuntimeError('turn_did_not_commit')
            with self.log.open('rb') as handle:
                handle.seek(offset)
                raw = handle.readline(20 * 1024 * 1024)
            if not raw.endswith(b'\n'):
                raise RuntimeError('incomplete_turn_receipt')
            row = decode_conversation_log_line(raw)
            if (row.get('session_id') != update[10]['session_id'] or row.get('turn_index') != update[10]['turn_index']
                    or row.get('user_text') != value or row.get('assistant_reply') != update[0][-1].get('content')
                    or (self.session and row.get('session_id') != self.session)):
                raise RuntimeError('turn_receipt_mismatch')
            rendered = project_turn(row, self.last, digest=sha256(raw).hexdigest())
            self.history, self.last, self.session = update[0], rendered, row['session_id']
            return rendered
        finally:
            self.lock.release()


class Studio(BaseHTTPRequestHandler):
    def __init__(self, *args, engine, token, recording_hd=False, **kwargs):
        self.engine, self.token = engine, token
        self.recording_hd = recording_hd
        super().__init__(*args, **kwargs)

    @property
    def address(self):
        return f'127.0.0.1:{self.server.server_port}'

    def send(self, body, mime, status=200):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self' blob: data:; img-src blob: data:; media-src blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def json(self, data, status=200):
        self.send(json.dumps(data, ensure_ascii=False).encode(), 'application/json', status)

    def do_GET(self):
        if self.headers.get('Host') != self.address:
            return self.json({'error': 'loopback_only'}, 403)
        path = urlsplit(self.path).path
        if path in ASSETS:
            name, kind = ASSETS[path]
            return self.send((ROOT / 'admissions_demo' / name).read_bytes(), kind)
        if path == '/config.js':
            config = f'window.uruhaLiveToken="{self.token}";window.uruhaRecordingHD={json.dumps(self.recording_hd)};'
            return self.send(config.encode(), 'text/javascript')
        if path == '/avatar.js':
            return self.send((self.engine.recording_root / 'avatar.js').read_bytes(), 'text/javascript')
        return self.json({'error': 'not_found'}, 404)

    def do_POST(self):
        self.connection.settimeout(15)
        if (self.headers.get('Host') != self.address or self.headers.get('Origin') != f'http://{self.address}'
                or not secrets.compare_digest(self.headers.get('X-Uruha-Live', ''), self.token)):
            return self.json({'error': 'not_authorized'}, 403)
        mime = self.headers.get_content_type()
        try:
            n = int(self.headers.get('Content-Length', '0'))
            if self.path == '/api/interpret' and mime == 'application/json' and 0 < n <= 4096:
                data = json.loads(self.rfile.read(n))
                value = data.get('text') if isinstance(data, dict) else None
                if not isinstance(value, str) or not 0 < len(value.strip()) <= 220:
                    return self.json({'error': 'input_bounds'}, 400)
                return self.json({'turn': self.engine.turn(value.strip())})
            if self.path == '/api/recording' and mime in ('video/mp4', 'video/webm') and 128 < n <= 96 * 1024 ** 2:
                data = self.rfile.read(n)
                suffix = '.mp4' if mime == 'video/mp4' else '.webm'
                if len(data) != n or (data[4:8] != b'ftyp' if suffix == '.mp4' else not data.startswith(b'\x1aE\xdf\xa3')):
                    return self.json({'error': 'recording_format'}, 400)
                name = f'live-capture-{secrets.token_hex(6)}{suffix}'
                fd = os.open(self.engine.recording_root / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(fd, 'wb') as handle:
                    handle.write(data)
                return self.json({'ok': True, 'name': name})
            return self.json({'error': 'request_bounds'}, 400)
        except Exception as exc:
            print('Studio request failed:', type(exc).__name__, flush=True)
            return self.json({'error': 'runtime_not_completed'}, 409)


def launch(port, recording_hd=False):
    import p4_first_step_route_safe_isolated_product_launcher as isolated
    import p4_b_safe_isolated_product_launcher_v2 as sandbox
    summary, env, layout, _, profile = isolated.preflight_first_step(
        python_arg=None, runtime_root_arg=None, reuse_runtime=False, port=port, prewarm=True,
    )
    run = layout['runtime_root']
    subprocess.run([str(ROOT / 'node_modules/.bin/esbuild'), str(ROOT / 'admissions_demo/avatar.js'),
                    '--bundle', '--format=iife', '--target=safari16', '--minify',
                    '--legal-comments=external', f'--outfile={run / "avatar.js"}'], check=True, cwd=ROOT)
    print(f'AUDIT_ROOT={run}', flush=True)
    argv = [summary['python'], '-m', 'admissions_demo.live_server', '--port', str(port), '--child-root', str(run)]
    if recording_hd:
        argv.append('--recording-hd')
    child = sandbox.sandbox_command(profile, argv)
    process = subprocess.Popen(child, cwd=ROOT, env=env)
    try:
        return process.wait()
    except KeyboardInterrupt:
        if process.poll() is None:
            process.terminate()
        return process.wait(timeout=12)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port', type=int, default=7914)
    p.add_argument('--child-root', type=Path)
    p.add_argument('--recording-hd', action='store_true', help='Render the capture canvas at native 1920×1080.')
    args = p.parse_args()
    if not args.child_root:
        return launch(args.port, args.recording_hd)
    run = args.child_root.resolve(strict=True)
    if (stat.S_IMODE(run.stat().st_mode) != 0o700 or os.getenv('URUHA_PRODUCT_WRITE_SANDBOX') != '1'
            or os.getenv('URUHA_WEB_LOG_JSONL_PATH') != str(run / 'web_logs/conversation.jsonl')
            or os.getenv('URUHA_MEMORY_DB_PATH') != str(run / 'memory_db')):
        p.error('Start through the isolated launcher, never against production data.')
    import uruha_web_ui_product_p4_first_step_route as product
    engine = Engine(product._base, run)
    product.RUNTIME.start_brain_prewarm()
    handler = partial(Studio, engine=engine, token=secrets.token_hex(24), recording_hd=args.recording_hd)
    with ThreadingHTTPServer(('127.0.0.1', args.port), handler) as server:
        print(f'LIVE_STUDIO_READY=http://127.0.0.1:{server.server_port}/', flush=True)
        server.serve_forever()


if __name__ == '__main__':
    raise SystemExit(main())
