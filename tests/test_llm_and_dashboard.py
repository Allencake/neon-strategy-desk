import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from neon_desk.agents import get_agent
from neon_desk.dashboard.server import STATIC_DIR, make_server
from neon_desk.llm import ModelClient, ModelError, client_from_env, parse_proposals


class _FakeModel(BaseHTTPRequestHandler):
    seen = {}

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length))
        type(self).seen = {
            "auth": self.headers.get("Authorization"),
            "model": body.get("model"),
        }
        content = json.dumps(
            {"proposals": [{"lookback": 12, "threshold": 0.0, "positions": [1, 0, 1], "note": "ignore"}]}
        )
        raw = json.dumps({"choices": [{"message": {"content": content}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, fmt, *args):
        return


def test_parser_keeps_only_in_range_parameters():
    text = json.dumps(
        {
            "proposals": [
                {"lookback": 999, "threshold": 0.0},
                {"lookback": 10, "threshold": 0.01, "positions": [1, 1, 1]},
            ]
        }
    )
    kept, notes = parse_proposals("momentum", "说明\n" + text)
    assert kept == [{"lookback": 10, "threshold": 0.01}]
    assert notes
    with pytest.raises(ModelError):
        parse_proposals("momentum", "请买入，不给 JSON")


def test_client_reads_a_local_openai_compatible_response():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeModel)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    try:
        client = ModelClient(f"http://127.0.0.1:{port}/v1", "test-key", "demo-model", timeout=5)
        params, _notes = client.propose(get_agent("momentum_hunter"))
        assert params == [{"lookback": 12, "threshold": 0.0}]
        assert _FakeModel.seen["auth"] == "Bearer test-key"
        assert _FakeModel.seen["model"] == "demo-model"
        assert "test-key" not in repr(client)
    finally:
        server.shutdown()
        server.server_close()


def test_missing_key_does_not_invent_one(monkeypatch, tmp_path):
    monkeypatch.delenv("NEON_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("NEON_MODEL_NAME", raising=False)
    with pytest.raises(ModelError) as caught:
        client_from_env(tmp_path / "missing.env")
    assert "密钥" in str(caught.value)


def test_dashboard_serves_the_disclaimer_and_only_local_files(tmp_path):
    assert (STATIC_DIR / "index.html").is_file()
    server = make_server(tmp_path, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    try:
        with urlopen(f"http://127.0.0.1:{port}/") as response:
            html = response.read().decode()
        assert "不是投资建议" in html
        assert "不会自动下单" in html
        assert "演示" in html
        with urlopen(f"http://127.0.0.1:{port}/api/snapshot") as response:
            empty = json.loads(response.read().decode())
        assert empty["empty"] is True
        assert len(empty["agents"]) == 7
        assert empty["funnel"]
        (tmp_path / "latest.json").write_text(
            json.dumps({"schema": 1, "demo": True, "label": "演示", "empty": False, "disclaimer": "不是投资建议"}),
            encoding="utf-8",
        )
        with urlopen(f"http://127.0.0.1:{port}/api/snapshot") as response:
            filled = json.loads(response.read().decode())
        assert filled["demo"] is True
        assert filled["label"] == "演示"
        with pytest.raises(HTTPError) as caught:
            urlopen(f"http://127.0.0.1:{port}/static/%2e%2e/server.py")
        assert caught.value.code == 404
    finally:
        server.shutdown()
        server.server_close()


def test_static_path_constant_points_at_the_page():
    assert Path(STATIC_DIR / "app.js").is_file()
    assert Path(STATIC_DIR / "style.css").is_file()
