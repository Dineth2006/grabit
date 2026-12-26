"""Serve one generated text attachment on loopback for the Fedora smoke test."""
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re
from threading import Lock
from time import sleep

NAME = "grabit-sample.txt"
DATA = b"GrabIt sample. \n" * (12 * 65536)
DIGEST = hashlib.sha256(DATA).hexdigest()
PACE = Lock()


class Sample(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.respond(False)

    def do_GET(self):
        try:
            self.respond(True)
        except (BrokenPipeError, ConnectionResetError):
            pass  # Pausing a transfer closes its connections.

    def respond(self, body):
        if self.path != "/" + NAME:
            return self.send_error(404)
        size = len(DATA)
        start, end = 0, size - 1
        requested = self.headers.get("Range")
        if requested:
            match = re.fullmatch(r"bytes=(\d{1,16})-(\d{0,16})", requested)
            if match:
                start = int(match[1])
                end = min(int(match[2] or end), end)
            if not match or start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
        self.send_response(206 if requested else 200)
        if requested:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Disposition", f'attachment; filename="{NAME}"')
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("ETag", f'"{DIGEST}"')
        self.end_headers()
        if body:
            for pos in range(start, end + 1, 65536):
                chunk = DATA[pos:min(pos + 65536, end + 1)]
                # Share the speed cap so even parallel transfers allow time to pause.
                with PACE:
                    sleep(len(chunk) / 1048576)
                self.wfile.write(chunk)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Sample) as server:
        print(f"http://127.0.0.1:{server.server_port}/{NAME}")
        print(f"Expected SHA-256  {DIGEST}")
        print("Leave this terminal open. Press Ctrl+C to stop.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
