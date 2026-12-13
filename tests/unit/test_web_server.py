"""Builder unit tests: `tutor.web.server` internals (T-080). Loopback only; `ask` is monkeypatched, no LLM."""

import json
import socket
import threading
import time
import urllib.error
import urllib.request

import pytest

from tutor.agent import ask as ask_mod
from tutor.web import server
from tutor.web.server import BadRequest, make_server, parse_ask_body


@pytest.fixture
def app():
    httpd = make_server(host="127.0.0.1", port=0)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


def post(port, body: bytes):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/ask", data=body, method="POST")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


# ---------------------------------------------------------------- request validation

@pytest.mark.parametrize("raw, message", [
    (b"", "not valid JSON"),
    (b"\xff\xfe", "not valid JSON"),
    (b"[1]", "JSON object"),
    (b'{"question": null}', "must be a string"),
    (b'{"question": "\\n\\t "}', "blank"),
    (b'{"question": "q", "db": "test"}', "db must be"),
    (b'{"question": "q", "db": null}', "db must be"),
    (b'{"question": "q", "model": ["x"]}', "model must be a string"),
    (b'{"question": "q", "model": "gpt-5.5"}', "expected provider:model"),
    (b'{"question": "q", "model": "acme:x"}', "unknown provider"),
])
def test_bad_bodies_name_the_problem(raw, message):
    with pytest.raises(BadRequest) as e:
        parse_ask_body(raw)
    assert e.value.status == 400 and message in str(e.value)


def test_question_is_stripped_and_the_limit_counts_the_stripped_text():
    q = "  " + "x" * server.MAX_QUESTION + "  "
    assert parse_ask_body(json.dumps({"question": q}).encode()) == {
        "question": "x" * server.MAX_QUESTION, "db": "analysis", "model": None}
    with pytest.raises(BadRequest):
        parse_ask_body(json.dumps({"question": "x" * (server.MAX_QUESTION + 1)}).encode())


def test_a_good_body_reaches_ask_with_question_id_web(app, monkeypatch):
    seen = {}

    def fake_ask(question, *, db, model, question_id):
        seen.update(question=question, db=db, model=model, question_id=question_id)
        return {"stop_reason": "answered"}

    monkeypatch.setattr(ask_mod, "ask", fake_ask)
    status, body = post(app, b'{"question": " hi ", "db": "fixture", "model": "openai:gpt-5.5"}')
    assert (status, body) == (200, {"stop_reason": "answered"})
    assert seen == {"question": "hi", "db": "fixture", "model": "openai:gpt-5.5", "question_id": "web"}


# ---------------------------------------------------------------- errors from ask()

def test_setup_error_is_500_with_its_message(app, monkeypatch):
    def fake_ask(*a, **k):
        raise ask_mod.AskSetupError("analysis.db not found")

    monkeypatch.setattr(ask_mod, "ask", fake_ask)
    assert post(app, b'{"question": "q"}') == (500, {"error": "analysis.db not found"})


def test_unexpected_error_hides_its_message(app, monkeypatch):
    def fake_ask(*a, **k):
        raise RuntimeError("sk-SECRET leaked")

    monkeypatch.setattr(ask_mod, "ask", fake_ask)
    assert post(app, b'{"question": "q"}') == (500, {"error": "internal error: RuntimeError"})


# ---------------------------------------------------------------- one ask at a time

def test_the_lock_serializes_asks(app, monkeypatch):
    running = 0
    most = 0
    guard = threading.Lock()

    def slow_ask(*a, **k):
        nonlocal running, most
        with guard:
            running += 1
            most = max(most, running)
        time.sleep(0.1)
        with guard:
            running -= 1
        return {}

    monkeypatch.setattr(ask_mod, "ask", slow_ask)
    threads = [threading.Thread(target=post, args=(app, b'{"question": "q"}')) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert most == 1


# ---------------------------------------------------------------- 413 without reading the body

def test_oversized_body_is_refused_before_it_is_sent(app, monkeypatch):
    monkeypatch.setattr(ask_mod, "ask", lambda *a, **k: pytest.fail("ask must not run"))
    with socket.create_connection(("127.0.0.1", app), timeout=5) as s:
        # Promise a huge body but send none of it: a server that tried to read it would hang.
        s.sendall(b"POST /api/ask HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\n"
                  b"Content-Length: 99999999\r\n\r\n")
        reply = b""
        while chunk := s.recv(4096):
            reply += chunk
    head, _, body = reply.partition(b"\r\n\r\n")
    assert head.startswith(b"HTTP/1.0 413") or head.startswith(b"HTTP/1.1 413")
    assert "error" in json.loads(body)


def test_bad_content_length_is_400(app):
    with socket.create_connection(("127.0.0.1", app), timeout=5) as s:
        s.sendall(b"POST /api/ask HTTP/1.1\r\nHost: x\r\nContent-Length: lots\r\nConnection: close\r\n\r\n")
        reply = b""
        while chunk := s.recv(4096):
            reply += chunk
    assert b" 400 " in reply.split(b"\r\n", 1)[0]


# ---------------------------------------------------------------- routing and binding

def test_query_string_is_ignored_for_routing(app):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f"http://127.0.0.1:{app}/api/health?x=1", timeout=5) as r:
        assert json.loads(r.read()) == {"ok": True}


def test_missing_page_is_a_json_404(app, monkeypatch, tmp_path):
    monkeypatch.setattr(server, "PAGE", tmp_path / "nope.html")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with pytest.raises(urllib.error.HTTPError) as e:
        opener.open(f"http://127.0.0.1:{app}/", timeout=5)
    assert e.value.code == 404 and e.value.headers["Content-Type"] == "application/json"


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost"])
def test_loopback_hosts_bind(host):
    httpd = make_server(host=host, port=0)
    httpd.server_close()
