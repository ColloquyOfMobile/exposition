from io import BytesIO
from unittest.mock import Mock
from urllib.parse import urlencode

import pytest

from colloquy.server2 import Server2, auth

NOW = 1_800_000_000.0
PAGE = "text/html,application/xhtml+xml"


def test_password_survives_restarts_and_can_be_changed(tmp_path):
    path = tmp_path / "ui-password.txt"
    password = auth.load_password(path)
    assert password and auth.load_password(path) == password
    path.write_text("changed\n", encoding="utf-8")
    assert auth.load_password(path) == "changed"
    path.write_text("  \n", encoding="utf-8")
    with pytest.raises(ValueError):
        auth.load_password(path)


@pytest.fixture
def listener(monkeypatch):
    monkeypatch.setattr(Server2, "run", Mock())
    monkeypatch.setattr(Server2, "wsgi", Mock(return_value=[b"OK"]))
    server = Server2(object(), password="secret")
    server._application = auth.protected(server.wsgi, "secret", clock=lambda: NOW, sleep=Mock())
    return server


def call(listener, path, *, method="GET", address="192.168.1.20", accept=PAGE,
         cookie="", query="", form=None):
    body = urlencode(form or {}).encode()
    environ = {
        "PATH_INFO": path, "QUERY_STRING": query, "REQUEST_METHOD": method,
        "REMOTE_ADDR": address, "HTTP_ACCEPT": accept, "HTTP_COOKIE": cookie,
        "CONTENT_LENGTH": str(len(body)), "wsgi.input": BytesIO(body),
    }
    respond = Mock()
    body = b"".join(listener._application(environ, respond))
    # The stand-in for the app answers without calling start_response.
    status, headers = respond.call_args.args if respond.called else ("app", [])
    return status, headers, body, environ


def header(headers, name):
    return [value for key, value in headers if key == name]


def session(listener, password="secret", username="operator"):
    status, headers, _, _ = call(listener, "/login", method="POST", form={
        "username": username, "password": password, "next": "/app/drivers"})
    return status, headers


def cookie_of(headers):
    return header(headers, "Set-Cookie")[0].split(";")[0]


def test_a_page_without_a_session_goes_to_the_login_page(listener):
    status, headers, _, _ = call(listener, "/app/drivers", query="x=1")
    assert status == "303 See Other"
    assert header(headers, "Location") == ["/login?next=%2Fapp%2Fdrivers%3Fx%3D1"]
    listener.wsgi.assert_not_called()


@pytest.mark.parametrize("accept", ["text/event-stream", "*/*", ""])
def test_a_stream_or_script_without_a_session_is_refused(listener, accept):
    status, headers, _, _ = call(listener, "/emergency-stop", accept=accept)
    assert status == "401 Unauthorized"
    assert not header(headers, "WWW-Authenticate")  # no browser popup
    listener.wsgi.assert_not_called()


def test_the_login_page_offers_the_default_username(listener):
    status, _, body, _ = call(listener, "/login", query="next=%2Fapp")
    assert status == "200 OK"
    page = body.decode()
    assert 'value="operator"' in page and 'type="password"' in page
    assert 'name="next" value="/app"' in page


def test_signing_in_sets_a_cookie_and_goes_on(listener):
    status, headers = session(listener)
    assert status == "303 See Other"
    assert header(headers, "Location") == ["/app/drivers"]
    cookie = header(headers, "Set-Cookie")[0]
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie
    status, _, body, environ = call(listener, "/shutdown", cookie=cookie_of(headers))
    assert body == b"OK"
    assert environ[auth.SIGNED_IN_BY] == "password"


@pytest.mark.parametrize("username, password", [
    ("operator", "wrong"), ("other", "secret"), ("", ""), ("operator", "secret\xff"),
])
def test_a_wrong_pair_stays_on_the_login_page(listener, username, password):
    status, headers = session(listener, password, username)
    assert status == "401 Unauthorized"
    assert not header(headers, "Set-Cookie")


@pytest.mark.parametrize("cookie", [
    "", "colloquy_session=", "colloquy_session=garbage",
    "colloquy_session=99999999999.0000", "colloquy_session=1.abc",
])
def test_a_forged_cookie_is_no_session(listener, cookie):
    status, _, _, _ = call(listener, "/shutdown", cookie=cookie)
    assert status == "303 See Other"
    listener.wsgi.assert_not_called()


def test_a_session_outlives_a_restart_but_not_a_new_password(listener):
    value = auth.session_cookie("secret", NOW)
    assert auth.is_valid_session(value, "secret", NOW + 3600)
    assert not auth.is_valid_session(value, "changed", NOW)
    assert not auth.is_valid_session(value, "secret", NOW + auth.SESSION_SECONDS + 1)


def test_signing_out_clears_the_cookie(listener):
    status, headers, _, _ = call(listener, "/logout")
    assert status == "303 See Other"
    assert header(headers, "Location") == ["/login"]
    assert "Max-Age=0" in header(headers, "Set-Cookie")[0]


@pytest.mark.parametrize("next_path", [
    "https://evil.example/", "//evil.example/", "/\\evil.example", "/login", "javascript:x",
])
def test_signing_in_never_leaves_this_server(listener, next_path):
    status, headers, _, _ = call(listener, "/login", method="POST", form={
        "username": "operator", "password": "secret", "next": next_path})
    assert header(headers, "Location") == ["/"]


@pytest.mark.parametrize("address", ["127.0.0.1", "127.0.0.2", "::1", "::ffff:127.0.0.1"])
def test_this_computer_needs_no_password(listener, address):
    _, _, body, environ = call(listener, "/shutdown", address=address)
    assert body == b"OK"
    assert environ[auth.SIGNED_IN_BY] == "this computer"


@pytest.mark.parametrize("address", ["192.168.1.20", "10.0.0.5", "fe80::1", "::ffff:192.168.1.20", "", "nonsense"])
def test_other_addresses_still_sign_in(listener, address):
    status, _, _, _ = call(listener, "/shutdown", address=address)
    assert status == "303 See Other"
    listener.wsgi.assert_not_called()


def test_a_basic_header_is_never_passed_on(listener):
    environ = {"PATH_INFO": "/live/app", "REMOTE_ADDR": "127.0.0.1", "HTTP_AUTHORIZATION": "Basic x"}
    listener._application(environ, Mock())
    assert "HTTP_AUTHORIZATION" not in listener.wsgi.call_args.args[0]
