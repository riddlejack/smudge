"""Look at a build on this computer: python3 tools/browser/serve.py FOLDER [port]. Sends index.html for an address with no file, as a web host would."""
import functools
import http.server
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


class Files(http.server.SimpleHTTPRequestHandler):
    def send_head(self):
        if not (ROOT / self.path.split("?")[0].lstrip("/")).is_file():
            self.path = "/index.html"
        return super().send_head()

    def log_message(self, *a):
        pass


http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2]) if len(sys.argv) > 2 else 8805), functools.partial(Files, directory=str(ROOT))).serve_forever()
