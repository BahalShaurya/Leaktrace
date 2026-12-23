"""The best-quality reader, with a stand-in for the model so no large file is needed."""
import os
import sys

import numpy as np
import pytest

from decode import handwriting as hw, vision
from tests.test_handwriting_speed import mock_page

STUB = """#!%s
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, d):
        b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.send({})
    def do_POST(self):
        ask = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert self.headers["Authorization"] == "Bearer " + os.environ["LLAMA_API_KEY"] and "OMP_THREAD_LIMIT" not in os.environ
        assert ask["messages"][0]["content"][0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
        parts = [("Name two", 0), ("\\n\\n", 0), ("in ", 0), ("bridges", -2.3), ("\\nCaf\u00e9", 0)]
        self.send(dict(choices=[dict(finish_reason="stop", message=dict(content="".join(p for p, _ in parts)), logprobs=dict(content=[dict(token=p, bytes=list(p.encode()), logprob=l) for p, l in parts]))]))
open(os.environ["STUB_PID"], "w").write(str(os.getpid()))
HTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--port") + 1])), H).serve_forever()
"""


def test_a_line_is_as_sure_as_its_least_sure_word():
    rows = vision.split([("Name ", .99), ("two\nin ", .9), ("bridges", .1), (".", .2), ("\n\n", .1), ("end", .95), (".", .1)])
    assert [(r["text"], r["uncertain"]) for r in rows] == [("Name two", False), ("in bridges.", True), ("end.", False)]


@pytest.mark.skipif(os.name == "nt", reason="the stand-in is a script with a #! line")
def test_model_runs_only_for_one_page(tmp_path, monkeypatch):
    runner = tmp_path / "llama-server"
    runner.write_text(STUB % sys.executable, "utf8"); runner.chmod(0o755)
    monkeypatch.setenv("STUB_PID", str(tmp_path / "pid")); monkeypatch.setenv("OMP_THREAD_LIMIT", "1")
    monkeypatch.setattr(vision, "installed", lambda: (runner, tmp_path / "m", tmp_path / "i"))
    monkeypatch.setattr(vision, "_free_memory", lambda: vision.MEMORY)
    rows, angle, reader = hw.read_oriented(np.rot90(mock_page(), 1).copy(), mode="best")
    assert [(r["text"], r["uncertain"]) for r, _ in rows] == [("Name two", False), ("in bridges", True), ("Caf\u00e9", False)] and angle == 90 and reader == "best"
    with pytest.raises(ProcessLookupError): os.kill(int((tmp_path / "pid").read_text()), 0)
    runner.write_text("#!/bin/sh\nexit 1\n")
    with pytest.raises(ValueError, match="could not start"): vision.read(mock_page())
    monkeypatch.setattr(vision, "_free_memory", lambda: vision.MEMORY - 1)
    with pytest.raises(ValueError, match="8 GB"): vision.read(mock_page())


def test_blank_page_and_missing_model(monkeypatch, tmp_path):
    monkeypatch.setattr(vision, "read", lambda image: pytest.fail("a blank page must not start the model"))
    assert hw.read_oriented(np.full((100, 180, 3), 255, np.uint8), mode="best")[0] == []
    monkeypatch.setattr(vision, "FOLDER", tmp_path); vision.installed.cache_clear()
    with pytest.raises(FileNotFoundError): vision.installed()
