from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

BACKEND = "http://127.0.0.1:5001"
PREVIEW = "http://127.0.0.1:8000"
READ_PATH = re.compile(r"/api/(options|items(?:/\d+(?:/messages)?)?|auth/me|me/(?:items|transactions))")
WRITE_PATH = re.compile(r"/api/(items(?:/\d+/(?:messages|reservation))?|auth/(register|login|logout))")


class MarketplaceHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if READ_PATH.fullmatch(urlsplit(self.path).path):
            return self.forward()
        return super().do_GET()

    def do_POST(self):
        return self.write_request(WRITE_PATH)

    def do_PATCH(self):
        return self.write_request(re.compile(r"/api/(?:transactions|items)/\d+/status"))

    def write_request(self, allowed_path):
        if not allowed_path.fullmatch(urlsplit(self.path).path):
            return self.send_error(404)
        if self.headers.get("Origin") != PREVIEW:
            return self.send_error(403)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or not 0 < int(length) <= 131072:
            return self.send_error(400)
        return self.forward(self.rfile.read(int(length)))

    def forward(self, payload=None):
        headers = {}
        if self.headers.get("Cookie"):
            headers["Cookie"] = self.headers["Cookie"]
        if payload is not None:
            headers.update({"Content-Type": "application/json", "Origin": BACKEND})
        request = Request(BACKEND + self.path, data=payload, headers=headers, method=self.command)
        try:
            with urlopen(request, timeout=5) as response:
                status, body = response.status, response.read()
                cookies = response.headers.get_all("Set-Cookie", [])
        except HTTPError as error:
            with error:
                status, body = error.code, error.read()
                cookies = error.headers.get_all("Set-Cookie", [])
        except (URLError, TimeoutError):
            status, cookies = 502, []
            body = b'{"success":false,"message":"Start the Flask backend on port 5001."}'

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for cookie in cookies:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    static_dir = Path(__file__).resolve().parent
    handler = partial(MarketplaceHandler, directory=static_dir)
    with ThreadingHTTPServer(("127.0.0.1", 8000), handler) as server:
        server.serve_forever()

