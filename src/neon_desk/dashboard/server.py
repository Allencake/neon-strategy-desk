"""Read-only local dashboard. It serves the latest report and nothing else."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from neon_desk.research import empty_snapshot

STATIC_DIR = Path(__file__).resolve().parent / "static"
_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}
_CSP = "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data:; base-uri 'none'"


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, server_address: tuple[str, int], runs_dir: Path) -> None:
        self.runs_dir = Path(runs_dir)
        super().__init__(server_address, DashboardHandler)


class DashboardHandler(BaseHTTPRequestHandler):
    server: DashboardServer

    def log_message(self, fmt: str, *args) -> None:
        message = fmt % args if args else fmt
        print(f"[dashboard] {message}")

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in {"/", "/index.html"}:
            self._send_file(STATIC_DIR / "index.html")
            return
        if path.startswith("/static/"):
            self._send_static(unquote(path[len("/static/") :]))
            return
        if path == "/api/snapshot":
            self._send_json(self._snapshot())
            return
        self.send_error(404)

    def _snapshot(self) -> dict:
        latest = self.server.runs_dir / "latest.json"
        if not latest.is_file():
            return empty_snapshot()
        try:
            data = json.loads(latest.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            payload = empty_snapshot()
            payload["banner"] = "最新结果文件无法解析。请重新跑一轮研究。"
            return payload
        if not isinstance(data, dict):
            return empty_snapshot()
        return data

    def _send_static(self, relative: str) -> None:
        parts = [part for part in relative.replace("\\", "/").split("/") if part]
        if not parts or any(part == ".." for part in parts):
            self.send_error(404)
            return
        root = STATIC_DIR.resolve()
        path = root.joinpath(*parts).resolve()
        if path != root and root not in path.parents:
            self.send_error(404)
            return
        self._send_file(path)

    def _send_file(self, path: Path) -> None:
        if not path.is_file():
            self.send_error(404)
            return
        payload = path.read_bytes()
        self._send_bytes(payload, _TYPES.get(path.suffix, "application/octet-stream"))

    def _send_json(self, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(body, "application/json; charset=utf-8", no_store=True)

    def _send_bytes(self, payload: bytes, content_type: str, no_store: bool = False) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Content-Security-Policy", _CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        if no_store:
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)


def make_server(runs_dir: str | Path, host: str = "127.0.0.1", port: int = 8765) -> DashboardServer:
    if not STATIC_DIR.is_dir():
        raise FileNotFoundError(f"看板静态文件不在 {STATIC_DIR}")
    return DashboardServer((host, port), Path(runs_dir))


def serve(runs_dir: str | Path, host: str = "127.0.0.1", port: int = 8765) -> None:
    try:
        server = make_server(runs_dir, host, port)
    except OSError as exc:
        raise OSError(f"无法在 {host}:{port} 启动看板：{exc}") from exc
    bound_host, bound_port = server.server_address[:2]
    print(f"看板地址 http://{bound_host}:{bound_port}")
    print("只读取本机研究结果，没有登录。默认请保持在 127.0.0.1。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止看板")
    finally:
        server.server_close()
