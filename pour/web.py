"""The demo page with a live agent behind it:   python -m pour.web    then open http://localhost:8010"""
import json
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from make_demo import TABLES, trim  # noqa: E402

from .ask import ask  # noqa: E402


class Page(SimpleHTTPRequestHandler):
    def send(self, body, status=200):
        b = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self.send({"live": True}) if self.path == "/api/ready" else super().do_GET()

    def do_POST(self):
        # JSON only, so another website open in the same browser can't ask questions on your account
        if self.path != "/api/ask" or self.headers.get("Content-Type") != "application/json":
            return self.send({"error": "not here"}, 404)
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if q["file"] not in [t[0] for t in TABLES]:
            return self.send({"error": "unknown table"}, 400)
        self.send(trim({**ask(q["file"], q["question"][:1000]), "id": 0}))

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("http://localhost:8010")
    ThreadingHTTPServer(("127.0.0.1", 8010), partial(Page, directory=str(ROOT / "docs"))).serve_forever()
