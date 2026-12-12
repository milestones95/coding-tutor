"""`tutor serve`: the ask page and its small JSON API, on this machine only (architecture §18.2, D-116).

Standard library only. Three routes:

    GET  /            the page (static/index.html)
    GET  /api/health  {"ok": true}
    POST /api/ask     {"question": str, "db": "fixture" | "analysis", "model": "provider:model"} -> ask()'s dict

Every request is checked before any model is called; a bad one gets a 4xx JSON error. Only one ask runs at a
time (`_ASK_LOCK`): the agent is slow and costs money, and a second click shouldn't double the bill.
"""

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from tutor.agent import ask as ask_mod      # looked up at call time, so tests can monkeypatch ask_mod.ask
from tutor.llm import LLMConfigError, ModelRef

PAGE = Path(__file__).parent / "static" / "index.html"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
MAX_BODY = 16 * 1024           # bytes
MAX_QUESTION = 1000            # characters
DBS = ("fixture", "analysis")

_ASK_LOCK = threading.Lock()

ROUTES = {"/": {"GET"}, "/api/health": {"GET"}, "/api/ask": {"POST"}}


class BadRequest(Exception):
    """A request we refuse with a 4xx before doing any work; the message is shown to the caller."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def parse_ask_body(raw: bytes) -> dict[str, Any]:
    """The POST /api/ask body -> keyword arguments for `ask()`, or BadRequest(400)."""
    try:
        body = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise BadRequest(400, "body is not valid JSON") from None
    if not isinstance(body, dict):
        raise BadRequest(400, "body must be a JSON object")

    question = body.get("question")
    if not isinstance(question, str):
        raise BadRequest(400, "question must be a string")
    question = question.strip()
    if not question:
        raise BadRequest(400, "question is blank")
    if len(question) > MAX_QUESTION:
        raise BadRequest(400, f"question is over {MAX_QUESTION} characters")

    db = body.get("db", "analysis")
    if db not in DBS:
        raise BadRequest(400, "db must be 'fixture' or 'analysis'")

    model = body.get("model")
    if model is not None:
        if not isinstance(model, str):
            raise BadRequest(400, "model must be a string like openai:gpt-5.5")
        try:
            ModelRef.parse(model)
        except LLMConfigError as e:
            raise BadRequest(400, str(e)) from None
    return {"question": question, "db": db, "model": model}


class Handler(BaseHTTPRequestHandler):
    server_version = "tutor-ask"

    # ---- routing

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PUT(self) -> None:
        self._dispatch("PUT")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def _dispatch(self, method: str) -> None:
        path = self.path.split("?", 1)[0]
        if path not in ROUTES:
            self._json(404, {"error": f"no such path: {path}"})
        elif method not in ROUTES[path]:
            self._json(405, {"error": f"{method} not allowed on {path}"})
        elif path == "/":
            self._page()
        elif path == "/api/health":
            self._json(200, {"ok": True})
        else:
            self._ask()

    # ---- routes

    def _page(self) -> None:
        if PAGE.exists():
            self._send(200, "text/html; charset=utf-8", PAGE.read_bytes())
        else:
            self._json(404, {"error": "the page (static/index.html) is missing"})

    def _ask(self) -> None:
        try:
            kwargs = parse_ask_body(self._read_body())
            with _ASK_LOCK:
                result = ask_mod.ask(kwargs["question"], db=kwargs["db"], model=kwargs["model"], question_id="web")
        except BadRequest as e:
            self._json(e.status, {"error": str(e)})
        except ask_mod.AskSetupError as e:
            self._json(500, {"error": str(e)})
        except Exception as e:  # never echo the message: it could hold anything, secrets included
            self._json(500, {"error": f"internal error: {type(e).__name__}"})
        else:
            self._json(200, result)

    # ---- helpers

    def _read_body(self) -> bytes:
        """The request body, refusing (413) one over MAX_BODY before reading a byte of it."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise BadRequest(400, "bad Content-Length") from None
        if length > MAX_BODY:
            self.close_connection = True         # we never read the body, so the connection can't be reused
            raise BadRequest(413, f"body is over {MAX_BODY} bytes")
        return self.rfile.read(length) if length > 0 else b""

    def _json(self, status: int, payload: Any) -> None:
        self._send(status, "application/json", json.dumps(payload).encode())

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)


class _IPv6Server(ThreadingHTTPServer):
    address_family = socket.AF_INET6


def make_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """A server bound to a loopback address; any other host is refused (ValueError)."""
    if host not in LOOPBACK:
        raise ValueError(f"host {host!r} is not loopback: use one of {', '.join(sorted(LOOPBACK))}")
    server_class = _IPv6Server if host == "::1" else ThreadingHTTPServer
    return server_class((host, port), Handler)
