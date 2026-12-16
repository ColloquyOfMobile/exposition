"""The installation's sign-in: a login page, then a cookie, in front of every route.

Requests from the server's own machine (loopback) need no password.

Everything else meets `/login` first: a page asking for the username
(filled in as `operator`) and the password in the machine's
`ui-password.txt`. A right pair sets a cookie and goes on to the address
that was asked for.

The cookie is an expiry time signed with the password (HMAC), so nothing is
kept on the server: a restart - the laptop's own update included - leaves
everyone signed in, and changing the password signs everyone out. It is
`SameSite=Strict` because the tree's presses are plain GET links: a page on
another site must not be able to press them with this cookie.

A browser asking for a page (`Accept: text/html`) is sent to the login page;
anything else (the live stream, the log poll, the update banner, scripts)
is answered 401, since a redirect to a form means nothing to it.

Nothing here may raise: this sits outside `Server2.wsgi`, in front of the
one page that can stop the piece.
"""
import hmac
import time
from hashlib import sha256
from ipaddress import ip_address
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import parse_qs, quote, urlencode

from yattag import Doc

USERNAME = "operator"
COOKIE = "colloquy_session"
SESSION_SECONDS = 30 * 24 * 3600
WRONG_PASSWORD_DELAY = 1.0
LOGIN = "/login"
LOGOUT = "/logout"
SIGNED_IN_BY = "colloquy.signed_in_by"
_MAX_FORM_BYTES = 4096


def load_password(path: Path) -> str:
    # Keep this outside local/, which the UI offers for download.
    if not path.exists():
        with path.open("x", encoding="utf-8") as file:
            file.write(token_urlsafe(6) + "\n")
    password = path.read_text(encoding="utf-8-sig").strip()
    if not password or not password.isprintable():
        raise ValueError(f"Enter a password on one line in {path}")
    return password


def is_from_this_computer(environ) -> bool:
    """A loopback source address: the browser is on the server's own machine.

    Only `localhost`/`127.0.0.1` counts. The laptop opened at its own network
    address arrives from that address and is asked like any other device."""
    try:
        address = ip_address(environ.get("REMOTE_ADDR", ""))
    except ValueError:
        return False
    mapped = getattr(address, "ipv4_mapped", None)
    return (mapped or address).is_loopback


def _signature(password: str, expires: int) -> str:
    return hmac.new(password.encode("utf-8"), f"session {expires}".encode(), sha256).hexdigest()


def session_cookie(password: str, now: float) -> str:
    expires = int(now) + SESSION_SECONDS
    return f"{expires}.{_signature(password, expires)}"


def is_valid_session(value: str, password: str, now: float) -> bool:
    expires, _, signature = value.partition(".")
    if not expires.isdigit() or int(expires) < now:
        return False
    return hmac.compare_digest(signature.encode(), _signature(password, int(expires)).encode())


def _cookie_from(environ) -> str:
    for part in environ.get("HTTP_COOKIE", "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == COOKIE:
            return value.strip()
    return ""


def safe_next(value) -> str:
    """Only a path on this server, never another site or the login itself."""
    if (not isinstance(value, str) or not value.startswith("/")
            or value.startswith("//") or "\\" in value
            or not value.isprintable()
            or value.split("?")[0] in (LOGIN, LOGOUT)):
        return "/"
    return value


def _asked_for(environ) -> str:
    path = quote(environ.get("PATH_INFO", "") or "/", safe="/:@-._~!$&'()*+,;=")
    query = environ.get("QUERY_STRING", "")
    return path + ("?" + query if query else "")


def _redirect(start_response, location, *cookie):
    start_response("303 See Other", [
        ("Location", location),
        ("Cache-Control", "no-store"),
        *(("Set-Cookie", value) for value in cookie),
    ])
    return [b""]


def _read_form(environ) -> dict:
    try:
        length = min(int(environ.get("CONTENT_LENGTH") or 0), _MAX_FORM_BYTES)
        body = environ["wsgi.input"].read(length) if length > 0 else b""
        fields = parse_qs(body.decode("utf-8", "replace"), keep_blank_values=True)
    except (ValueError, KeyError, OSError):
        return {}
    return {name: values[0] for name, values in fields.items()}


STYLE = """
:root { color-scheme: light; font: 16px/1.5 "Segoe UI", system-ui, sans-serif;
  color: #202a2a; background: #f5f5ee; }
* { box-sizing: border-box; }
body { margin: 0; min-height: 100vh; display: flex; flex-direction: column; }
header { background: #172624; color: #fff; padding: .85rem clamp(1rem, 4vw, 4.5rem);
  font-weight: 650; font-size: 1.15rem; letter-spacing: -.035em; }
main { flex: 1; display: flex; align-items: center; justify-content: center; padding: 2rem 1rem 6rem; }
form { width: min(22rem, 100%); background: #fff; border: 1px solid #cfd5cd;
  border-radius: 8px; padding: 1.6rem 1.5rem 1.5rem; box-shadow: 0 6px 16px #0001; }
h1 { margin: 0 0 1.2rem; font-size: 1.3rem; letter-spacing: -.02em; }
label { display: block; margin: 0 0 .25rem; font-size: .9rem; color: #566561; }
input { display: block; width: 100%; font: inherit; padding: .55rem .7rem; margin: 0 0 1rem;
  border: 1px solid #a9b3ab; border-radius: 4px; background: #fff; color: inherit; }
button { width: 100%; font: inherit; font-weight: 600; padding: .6rem; margin-top: .4rem;
  border: 0; border-radius: 4px; background: #275d4c; color: #fff; cursor: pointer; }
:focus-visible { outline: 3px solid #337fca; outline-offset: 2px; }
.problem { margin: 0 0 1rem; padding: .5rem .7rem; border-radius: 4px;
  background: #fbeaea; color: #a93138; font-size: .9rem; }
.hint { margin: 1rem 0 0; font-size: .82rem; color: #566561; }
code { font-family: ui-monospace, "Cascadia Mono", Consolas, monospace; font-size: .9em; }
"""


def login_page(*, next_path="/", username=USERNAME, problem="") -> bytes:
    doc, tag, text = Doc().tagtext()
    doc.asis("<!DOCTYPE html>")
    with tag("html", lang="en"):
        with tag("head"):
            doc.stag("meta", charset="utf-8")
            doc.stag("meta", name="viewport", content="width=device-width, initial-scale=1")
            with tag("title"):
                text("Sign in · Colloquy of Mobiles")
            with tag("style"):
                doc.asis(STYLE)
        with tag("body"):
            with tag("header"):
                text("Colloquy of Mobiles")
            with tag("main"):
                with tag("form", method="post", action=LOGIN):
                    with tag("h1"):
                        text("Sign in")
                    if problem:
                        with tag("p", klass="problem", role="alert"):
                            text(problem)
                    doc.stag("input", type="hidden", name="next", value=next_path)
                    with tag("label", **{"for": "username"}):
                        text("Username")
                    doc.stag("input", id="username", name="username", value=username,
                             autocomplete="username", autocapitalize="none",
                             spellcheck="false", required="required")
                    with tag("label", **{"for": "password"}):
                        text("Password")
                    doc.stag("input", id="password", name="password", type="password",
                             autocomplete="current-password", required="required", autofocus="autofocus")
                    with tag("button", type="submit"):
                        text("Sign in")
                    with tag("p", klass="hint"):
                        text("The password is in ")
                        with tag("code"):
                            text("ui-password.txt")
                        text(" beside main.py on the installation's computer.")
    return doc.getvalue().encode("utf-8")


def protected(app, password: str, *, clock=time.time, sleep=time.sleep):

    def page(start_response, status, body):
        start_response(status, [
            ("Content-Type", "text/html; charset=utf-8"),
            ("Cache-Control", "no-store"),
        ])
        return [body]

    def signed_in(environ):
        if is_from_this_computer(environ):
            return "this computer"
        if is_valid_session(_cookie_from(environ), password, clock()):
            return "password"
        return ""

    def login(environ, start_response, by):
        if environ.get("REQUEST_METHOD") == "POST":
            form = _read_form(environ)
            next_path = safe_next(form.get("next"))
            username = form.get("username", "").strip()
            if (hmac.compare_digest(username.encode("utf-8"), USERNAME.encode())
                    & hmac.compare_digest(form.get("password", "").encode("utf-8"), password.encode("utf-8"))):
                cookie = (f"{COOKIE}={session_cookie(password, clock())}; Path=/; "
                          f"Max-Age={SESSION_SECONDS}; HttpOnly; SameSite=Strict")
                return _redirect(start_response, next_path, cookie)
            sleep(WRONG_PASSWORD_DELAY)
            return page(start_response, "401 Unauthorized", login_page(
                next_path=next_path, username=username or USERNAME,
                problem="That username and password do not match."))
        query = parse_qs(environ.get("QUERY_STRING", ""))
        next_path = safe_next(query.get("next", ["/"])[0])
        if by:
            return _redirect(start_response, next_path)
        return page(start_response, "200 OK", login_page(next_path=next_path))

    def request(environ, start_response):
        environ.pop("HTTP_AUTHORIZATION", None)
        path = environ.get("PATH_INFO", "")
        by = signed_in(environ)
        if path == LOGIN:
            return login(environ, start_response, by)
        if path == LOGOUT:
            return _redirect(start_response, LOGIN,
                             f"{COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")
        if by:
            environ[SIGNED_IN_BY] = by
            return app(environ, start_response)
        if "text/html" in environ.get("HTTP_ACCEPT", ""):
            return _redirect(start_response, LOGIN + "?" + urlencode({"next": _asked_for(environ)}))
        start_response("401 Unauthorized", [
            ("Content-Type", "text/plain"),
            ("Cache-Control", "no-store"),
        ])
        return [b"Sign in at /login to use Colloquy."]

    return request
