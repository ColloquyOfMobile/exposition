"""HTTP Basic authentication for the installation, including direct commands."""
from base64 import b64encode
from hmac import compare_digest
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


def protected(app, password: str):
    expected = b64encode(f"operator:{password}".encode("utf-8"))

    def request(environ, start_response):
        scheme, _, token = environ.pop("HTTP_AUTHORIZATION", "").partition(" ")
        if scheme.lower() == "basic" and compare_digest(token.encode(), expected):
            return app(environ, start_response)
        start_response("401 Unauthorized", [
            ("WWW-Authenticate", 'Basic realm="Colloquy", charset="UTF-8"'),
            ("Content-Type", "text/plain"),
            ("Cache-Control", "no-store"),
        ])
        return [b"Sign in as operator to use Colloquy."]

    return request
