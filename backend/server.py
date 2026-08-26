from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import asyncio
import json
import mimetypes

from messages import chat


ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            file_path = FRONTEND_DIR / "index.html"
        else:
            file_path = FRONTEND_DIR / path.lstrip("/")

        if not file_path.exists() or not file_path.is_file():
            self._send(404, json.dumps({"error": "Not found"}))
            return

        content_type = mimetypes.guess_type(file_path.name)[0] or "text/plain"
        self._send(200, file_path.read_bytes(), content_type)

    def do_POST(self):
        if self.path != "/chat":
            self._send(404, json.dumps({"error": "Not found"}))
            return

        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length) or b"{}")
        prompt = (payload.get("message") or "").strip()

        if not prompt:
            self._send(400, json.dumps({"error": "Message is required"}))
            return

        try:
            reply = asyncio.run(chat(prompt, stream=False))
            self._send(200, json.dumps({"reply": reply}))
        except Exception as exc:
            self._send(500, json.dumps({"error": str(exc)}))


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("Serving on http://127.0.0.1:8000")
    server.serve_forever()


if __name__ == "__main__":
    main()
