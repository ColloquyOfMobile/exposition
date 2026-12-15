from base64 import b64encode
from unittest.mock import Mock

import pytest

from colloquy.server2 import Server2, auth


def test_password_survives_restarts_and_can_be_changed(tmp_path):
    path = tmp_path / "ui-password.txt"
    password = auth.load_password(path)
    assert password and auth.load_password(path) == password
    path.write_text("changed\n", encoding="utf-8")
    assert auth.load_password(path) == "changed"
    path.write_text("  \n", encoding="utf-8")
    with pytest.raises(ValueError):
        auth.load_password(path)


def basic(credentials):
    return "Basic " + b64encode(credentials.encode()).decode()


@pytest.fixture
def listener(monkeypatch):
    monkeypatch.setattr(Server2, "run", Mock())
    monkeypatch.setattr(Server2, "wsgi", Mock(return_value=[b"OK"]))
    return Server2(object(), password="secret")


@pytest.mark.parametrize("header", [
    "", "Basic invalid!", "Basic \xff", "Bearer token",
    basic("operator:wrong"), basic("other:secret"),
])
def test_bad_login_never_reaches_a_command(listener, header):
    respond = Mock()
    environ = {"PATH_INFO": "/shutdown", "HTTP_AUTHORIZATION": header}
    listener._application(environ, respond)
    listener.wsgi.assert_not_called()
    status, headers = respond.call_args.args
    assert status == "401 Unauthorized"
    assert dict(headers)["WWW-Authenticate"].startswith("Basic ")


def test_authenticated_live_request_passes_through(listener):
    environ = {"PATH_INFO": "/live/app", "HTTP_AUTHORIZATION": basic("operator:secret")}
    respond = Mock()
    assert listener._application(environ, respond) == [b"OK"]
    listener.wsgi.assert_called_once_with({"PATH_INFO": "/live/app"}, respond)
