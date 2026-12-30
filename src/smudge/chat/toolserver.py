"""A tiny MCP server on 127.0.0.1 for the command line tools that call our tools over HTTP (Claude Code and Antigravity).

Its own port, so the package drops into any app. Every address holds a secret and answers for one chat only.
"""
from __future__ import annotations

import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable

Call = Callable[[str, dict[str, Any]], tuple[str, bool]]         # name, arguments -> text, failed


class ToolServer:
    def __init__(self) -> None:
        self._routes: dict[str, tuple[list[dict[str, Any]], Call]] = {}
        self._server: ThreadingHTTPServer | None = None
        self._lock = threading.Lock()

    def add(self, tools: list[dict[str, Any]], call: Call) -> str:
        """The address to give the command line tool."""
        with self._lock:
            if not self._server:
                self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
                self._server.daemon_threads = True
                threading.Thread(target=self._server.serve_forever, daemon=True, name="chat-tools").start()
            token = secrets.token_urlsafe(24)
            self._routes[token] = (tools, call)
            return f"http://127.0.0.1:{self._server.server_address[1]}/{token}"

    def drop(self, url: str) -> None:
        self._routes.pop(url.rsplit("/", 1)[-1], None)

    def close(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        routes = self._routes

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a: Any) -> None:
                pass

            def out(self, status: int, value: Any = None) -> None:
                body = b"" if value is None else json.dumps(value, ensure_ascii=False).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                self.out(405)

            do_DELETE = do_GET

            def do_POST(self) -> None:
                raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                found = routes.get(self.path.strip("/"))
                if not found or self.headers.get("Origin"):         # no web page may call this
                    return self.out(404)
                try:
                    m = json.loads(raw)
                except ValueError:
                    return self.out(400)
                if "id" not in m:
                    return self.out(202)
                tools, call = found
                method, params = m.get("method"), m.get("params") or {}
                if method == "initialize":
                    result: Any = {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "app", "version": "1"}}
                elif method == "tools/list":
                    result = {"tools": [{"name": t["name"], "description": t["description"], "inputSchema": t["schema"],
                                         "_meta": {"antigravity/alwaysLoad": True, "anthropic/alwaysLoad": True}} for t in tools]}
                elif method == "tools/call":
                    text, failed = call(str(params.get("name")), params.get("arguments") or {})
                    result = {"content": [{"type": "text", "text": text}], "isError": failed}
                elif method == "ping":
                    result = {}
                else:
                    return self.out(200, {"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "Not here."}})
                self.out(200, {"jsonrpc": "2.0", "id": m["id"], "result": result})

        return H
