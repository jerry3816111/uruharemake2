"""Build and preview the offline admissions demo, without touching runtime data."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
import os
import secrets
import shutil
import subprocess
from urllib.parse import urlsplit

from PIL import Image


SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
IMAGES = {
    'm34.jpg': ('m34_safari_contradiction_revision_graph_2026-08-25.jpeg', (165, 63, 1182, 689)),
    'm15.jpg': ('m15_safari_overview_2026-08-17.jpeg', (210, 83, 1142, 674)),
    'memory.jpg': ('v2_22_safari_memory_repair_t48.jpeg', (109, 295, 1236, 668)),
}
PUBLIC_NOTES = {
    'm34.md': '# 對話更正｜M34\nSafari 實測：先前確認要方法；同一情境先給方法；使用者明確改為只想被聽見後，回覆轉為傾聽。受控資料 4/4 組同句配對正確分流、3/3 次明確否定後切換。不是人評或相對 LLM 勝率。\n',
    'm15.md': '# 指示語測試｜M15\nACL 2024 PUB T13，300 個與開發樣本不重疊的題目。同一 qwen3.5:9b，通用分析 158/300、語用分解 206/300；配對 +16 個百分點（95% CI +7 至 +25）。Token +9.0%，總耗時 +4.8%。只驗證此題型與此模型條件。\n',
    'memory.md': '# 50 輪記憶診斷｜V2.22\n50 輪腳本、5 個真生成檢查點。嚴格通過：UruhaBrain 4/5、同模型最近 8 輪 1/5、同模型完整對話 4/5。兩個對照沿用前一版本的凍結輸出。仍漏掉朋友的來源、約 23.24 倍等待成本；不是新保留集或預算對等的勝負結論。\n',
    'failure.md': '# 實際失敗｜第一步求助\n新收據整理題，Safari 唯一一次送出。系統辨識要方法但反事實審核逾時，未交付第一步；完整等待 37.2387 秒，超過 20 秒。不能據此判定審核日文是否改善。\n',
}
CONTENT = {'.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript',
           '.jpg': 'image/jpeg', '.md': 'text/plain', '.txt': 'text/plain'}
STATIC = {'index.html', 'story.css', 'story.js', 'avatar.bundle.js', 'avatar.bundle.js.LEGAL.txt', 'capture-config.js'}
MAX_PNG = 6 * 1024 * 1024


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=False)
    evidence = out / 'evidence'
    evidence.mkdir()
    for name in ('index.html', 'story.css', 'story.js'):
        shutil.copyfile(SOURCE / name, out / name)
    for name, (filename, crop) in IMAGES.items():
        with Image.open(ROOT / 'analysis' / filename) as image:
            if image.size != (1346, 768):
                raise ValueError(f'Unexpected source geometry for {name}')
            image.crop(crop).convert('RGB').save(evidence / name, quality=92, optimize=True)
    for name, note in PUBLIC_NOTES.items():
        (evidence / name).write_text(note, encoding='utf-8')
    (out / 'capture-config.js').write_text('// Authoring disabled in the portable demo.\n', encoding='utf-8')
    subprocess.run([str(ROOT / 'node_modules' / '.bin' / 'esbuild'), str(SOURCE / 'avatar.js'),
                    '--bundle', '--format=iife', '--platform=browser', '--target=safari16', '--minify',
                    '--legal-comments=external', f'--outfile={out / "avatar.bundle.js"}'], cwd=ROOT, check=True)


class Preview(BaseHTTPRequestHandler):
    def __init__(self, *args, root: Path, capture: Path | None, token: str, **kwargs):
        self.root, self.capture, self.token = root, capture, token
        super().__init__(*args, **kwargs)

    @property
    def authority(self) -> str:
        return f'127.0.0.1:{self.server.server_port}'

    def send_bytes(self, body: bytes, content_type: str, *, head=False) -> None:
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self' blob: data:; font-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def static(self, *, head=False) -> None:
        if self.headers.get('Host') != self.authority:
            self.send_error(403)
            return
        path = urlsplit(self.path).path.removeprefix('/') or 'index.html'
        if path == 'capture-config.js' and self.capture:
            return self.send_bytes(f'window.uruhaLocalCaptureToken = "{self.token}";\n'.encode(),
                                   'text/javascript; charset=utf-8', head=head)
        if path not in STATIC and path not in {f'evidence/{p}' for p in IMAGES.keys() | PUBLIC_NOTES.keys()}:
            self.send_error(404)
            return
        file = self.root / path
        mime = CONTENT[file.suffix]
        self.send_bytes(file.read_bytes(), mime + ('' if mime.startswith('image/') else '; charset=utf-8'), head=head)

    def do_GET(self) -> None:
        self.static()

    def do_HEAD(self) -> None:
        self.static(head=True)

    def do_POST(self) -> None:
        if self.path != '/local-author-capture' or not self.capture:
            self.send_error(404)
            return
        if (self.headers.get('Host') != self.authority or self.headers.get('Origin') != f'http://{self.authority}'
                or not secrets.compare_digest(self.headers.get('X-Uruha-Capture', ''), self.token)
                or self.headers.get('Content-Type') != 'image/png'):
            self.send_error(403)
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= MAX_PNG:
                raise ValueError('incomplete frame')
            data = self.rfile.read(length)
            with Image.open(BytesIO(data)) as image:
                if image.format != 'PNG' or image.size != (680, 900):
                    raise ValueError('unexpected frame format')
                frame = image.convert('RGBA')
            fd = os.open(self.capture, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'wb') as handle:
                frame.save(handle, format='PNG')
        except (ValueError, OSError, Image.DecompressionBombError):
            self.send_error(422)
            return
        self.send_bytes(b'captured\n', 'text/plain')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    builder = commands.add_parser('build')
    builder.add_argument('directory', type=Path)
    server = commands.add_parser('serve')
    server.add_argument('directory', type=Path)
    server.add_argument('--port', type=int, default=7913)
    server.add_argument('--capture', type=Path, help='Opt-in, one new local 0600 PNG; never accepts a VRM upload')
    args = parser.parse_args()
    root = args.directory.resolve()
    if args.command == 'build':
        build(root)
        return
    if not (root / 'index.html').is_file():
        parser.error('Run build before serve')
    capture = args.capture.absolute() if args.capture else None
    if capture and (capture.suffix != '.png' or capture.exists()):
        parser.error('--capture must identify a new PNG path')
    handler = partial(Preview, root=root, capture=capture, token=secrets.token_hex(24))
    with ThreadingHTTPServer(('127.0.0.1', args.port), handler) as httpd:
        print(f'Local preview: http://127.0.0.1:{httpd.server_port}/', flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
