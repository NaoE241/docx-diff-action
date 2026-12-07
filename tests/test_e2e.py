"""End-to-end test against a fake GitHub API (no network needed).

Run: python tests/test_e2e.py
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import docx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make_docx(paragraphs, table_rows):
    d = docx.Document()
    d.add_heading("設計仕様書", level=1)
    for p in paragraphs:
        d.add_paragraph(p)
    t = d.add_table(rows=0, cols=2)
    for a, b in table_rows:
        cells = t.add_row().cells
        cells[0].text, cells[1].text = a, b
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


OLD = make_docx(["本書はシステムの設計を定める。", "応答時間は3秒以内とする。"],
                [("項目", "値"), ("CPU", "4コア")])
NEW = make_docx(["本書はシステムの設計を定める。", "応答時間は1秒以内とする。", "ログは90日保存する。"],
                [("項目", "値"), ("CPU", "8コア"), ("メモリ", "16GB")])

posted = []


class FakeGitHub(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if "/pulls/1/files" in self.path:
            self._send([{"filename": "docs/spec.docx", "status": "modified"},
                        {"filename": "README.md", "status": "modified"}])
        elif "/contents/" in self.path:
            self._send(OLD if "ref=base" in self.path else NEW, "application/octet-stream")
        elif "/issues/1/comments" in self.path:
            self._send([])
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        n = int(self.headers["Content-Length"])
        posted.append(json.loads(self.rfile.read(n)))
        self._send({"id": 1})


def main():
    server = HTTPServer(("127.0.0.1", 0), FakeGitHub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    tmp = tempfile.mkdtemp()
    event = os.path.join(tmp, "event.json")
    with open(event, "w") as f:
        json.dump({"pull_request": {"number": 1,
                   "base": {"sha": "base", "repo": {"full_name": "o/r"}},
                   "head": {"sha": "head", "repo": {"full_name": "o/r"}}}}, f)
    env = dict(os.environ,
               GITHUB_API_URL=f"http://127.0.0.1:{server.server_port}",
               GITHUB_EVENT_PATH=event,
               GITHUB_STEP_SUMMARY=os.path.join(tmp, "summary.md"),
               GITHUB_OUTPUT=os.path.join(tmp, "out"),
               **{"INPUT_GITHUB-TOKEN": "x", "INPUT_CONTEXT-LINES": "2"})
    r = subprocess.run([sys.executable, os.path.join(ROOT, "src", "main.py")],
                       env=env, capture_output=True, text=True)
    print(r.stdout, r.stderr)
    assert r.returncode == 0
    assert len(posted) == 1, "expected one comment"
    body = posted[0]["body"]
    print(body)
    assert "docs/spec.docx" in body and "README.md" not in body
    assert "+応答時間は1秒以内とする。" in body
    assert "-応答時間は3秒以内とする。" in body
    assert "+| CPU | 8コア |" in body and "+| メモリ | 16GB |" in body
    assert "-| 項目 |" not in body, "unchanged table header should not be diffed"
    print("OK")


if __name__ == "__main__":
    main()
