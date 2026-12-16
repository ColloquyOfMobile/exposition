"""HTTP Basic authentication for the installation, including direct commands.

Requests from the server's own machine (loopback) need no password."""
from base64 import b64encode
from hmac import compare_digest
from ipaddress import ip_address
from pathlib import Path
from secrets import token_urlsafe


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


def protected(app, password: str):
    expected = b64encode(f"operator:{password}".encode("utf-8"))

    def request(environ, start_response):
        scheme, _, token = environ.pop("HTTP_AUTHORIZATION", "").partition(" ")
        if is_from_this_computer(environ):
            return app(environ, start_response)
        if scheme.lower() == "basic" and compare_digest(token.encode(), expected):
            return app(environ, start_response)
        start_response("401 Unauthorized", [
            ("WWW-Authenticate", 'Basic realm="Colloquy", charset="UTF-8"'),
            ("Content-Type", "text/plain"),
            ("Cache-Control", "no-store"),
        ])
        return [b"Sign in as operator to use Colloquy."]

    return request
