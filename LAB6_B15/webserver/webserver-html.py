from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from os import getenv

PORT = int(getenv("LAB6_PORT", "8080"))
BASE = Path(__file__).resolve().parent
PAGES = {"/": "index.html", "/admin": "admin.html"}


class LabHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in PAGES:
            body = (BASE / PAGES[self.path]).read_bytes()
            status = 200
            content_type = "text/html; charset=utf-8"
        else:
            body = b"Page not found"
            status = 404
            content_type = "text/plain; charset=utf-8"

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", PORT), LabHandler) as server:
        print(f"Server listening: http://127.0.0.1:{PORT}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Server stopped.")