"""Local chatbot answering questions about the Colloquy of Mobiles project.

    pip install -r chatbot/requirements.txt
    python chatbot/app.py

The answers are written by a language model running on this computer with
Ollama (https://ollama.com). Nothing is sent to the internet. It is
independent of the installation's own server (main.py): it only reads the
project files, never the hardware.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from knowledge import Knowledge

HERE = Path(__file__).resolve().parent
OLLAMA = os.environ.get("CHATBOT_OLLAMA", "http://127.0.0.1:11434")
MODEL = os.environ.get("CHATBOT_MODEL", "qwen3.5:4b")
SEARCH_MODEL = "embeddinggemma"  # finds passages by meaning, in any language

# What the model reads for each question. More is more thorough but slower.
CONTEXT_TOKENS = 8192
PASSAGES_SIZE = 6000  # characters
REMEMBERED_MESSAGES = 4  # of the conversation so far
ANSWER_TOKENS = 1200

MAX_REQUEST_BYTES = 5_000_000
LOOPBACK = {"127.0.0.1", "localhost"}

PAGES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/marked.umd.js": ("marked.umd.js", "text/javascript; charset=utf-8"),
}


class OllamaError(Exception):
    """A problem with Ollama, explained to the person asking."""


class Ollama:

    def __init__(self):
        # Without this, a proxy set on the computer would receive the requests.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _open(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(OLLAMA + path, data, {"Content-Type": "application/json"})
        try:
            return self._opener.open(request, timeout=600)
        except urllib.error.HTTPError as error:
            raise OllamaError(f"Ollama returned an error: {error.read().decode(errors='replace')}")
        except OSError:
            raise OllamaError(f"Cannot reach Ollama at {OLLAMA}. Is it running?")

    def missing_models(self):
        with self._open("/api/tags") as response:
            installed = {model["name"] for model in json.load(response)["models"]}
        return [name for name in (MODEL, SEARCH_MODEL) if not {name, f"{name}:latest"} & installed]

    def embed(self, texts):
        with self._open("/api/embed", {"model": SEARCH_MODEL, "input": texts, "keep_alive": "1h"}) as response:
            return json.load(response)["embeddings"]

    def chat(self, messages):
        """Yield the pieces of the reply. Closing the generator stops the model."""
        body = {
            "model": MODEL,
            "messages": messages,
            "think": False,
            "keep_alive": "1h",
            "options": {"num_ctx": CONTEXT_TOKENS, "num_predict": ANSWER_TOKENS, "temperature": 0},
        }
        with self._open("/api/chat", body) as response:
            for line in response:
                piece = json.loads(line)
                if "error" in piece:
                    raise OllamaError(f"Ollama returned an error: {piece['error']}")
                yield piece


class Bot:

    def __init__(self, ollama):
        self._ollama = ollama
        self._instructions = (HERE / "prompt.md").read_text(encoding="utf-8")
        self.knowledge = Knowledge(ollama.embed)

    def answer(self, conversation):
        """Yield the events of the answer: passages found, text pieces, then why it ended."""
        *past, question = conversation
        # A follow-up such as "and for the males?" only makes sense with the question before it.
        questions = [message["content"] for message in conversation if message["role"] == "user"]
        passages = self.knowledge.search("\n".join(questions[-2:]), PASSAGES_SIZE)
        yield {"type": "sources", "passages": [{"file": name, "text": text} for name, text in passages]}

        found = "\n\n".join(f'<passage file="{name}">\n{text}\n</passage>' for name, text in passages)
        messages = [
            {"role": "system", "content": self._instructions},
            *past[-REMEMBERED_MESSAGES:],
            {"role": "user", "content": f"{found}\n\nQuestion: {question['content']}"},
        ]
        for piece in self._ollama.chat(messages):
            if piece["message"]["content"]:
                yield {"type": "text", "text": piece["message"]["content"]}
            if piece["done"]:
                yield {"type": "end", "reason": piece.get("done_reason")}


def is_conversation(value):
    """Whether this is a list of messages alternating from user to user."""
    return (
        isinstance(value, list)
        and len(value) % 2 == 1
        and all(
            isinstance(message, dict)
            and message.keys() == {"role", "content"}
            and message["role"] == ("assistant" if index % 2 else "user")
            and isinstance(message["content"], str)
            and message["content"].strip()
            for index, message in enumerate(value)
        )
    )


class Handler(BaseHTTPRequestHandler):

    def log_message(self, *args):
        pass

    def _is_allowed(self):
        """Refuse other web sites that would use the visitor's browser to reach us."""
        host = self.headers.get("Host", "").rsplit(":", 1)[0]
        return self.server.server_address[0] not in LOOPBACK or host in LOOPBACK

    def do_GET(self):
        if not self._is_allowed():
            return self.send_error(403)
        if self.path == "/info":
            info = {"model": MODEL, "files": self.server.bot.knowledge.files}
            return self._send(json.dumps(info).encode(), "application/json")
        if self.path not in PAGES:
            return self.send_error(404)
        name, content_type = PAGES[self.path]
        self._send((HERE / "static" / name).read_bytes(), content_type)

    def do_POST(self):
        # Browsers do not let other sites send JSON here.
        if not self._is_allowed() or self.headers.get("Content-Type") != "application/json":
            return self.send_error(403)
        if self.path != "/ask":
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > MAX_REQUEST_BYTES:
                return self.send_error(413)
            conversation = json.loads(self.rfile.read(length))
        except ValueError:
            return self.send_error(400)
        if not is_conversation(conversation):
            return self.send_error(400)

        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        try:
            try:
                for event in self.server.bot.answer(conversation):
                    self._send_event(event)
            except OllamaError as error:
                self._send_event({"type": "error", "message": str(error)})
        except ConnectionError:
            pass  # The answer was stopped or the page closed. This also stops the model.

    def _send(self, body, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def _send_event(self, event):
        self.wfile.write(json.dumps(event).encode() + b"\n")
        self.wfile.flush()


def main():
    parser = argparse.ArgumentParser(description="Local chatbot about the Colloquy of Mobiles project.")
    parser.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to open it to the local network")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--no-browser", action="store_true", help="do not open the page")
    args = parser.parse_args()

    ollama = Ollama()
    try:
        missing = ollama.missing_models()
        if missing:
            commands = "\n".join(f"  ollama pull {name}" for name in missing)
            sys.exit(f"The chatbot needs a model that is not on this computer. Run once:\n{commands}")
        bot = Bot(ollama)
    except OllamaError as error:
        sys.exit(f"{error}\nInstall it from https://ollama.com and start it (see chatbot/README.md).")

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.bot = bot
    url = f"http://127.0.0.1:{args.port}"
    print(f"Chatbot on {url}, knowing {len(bot.knowledge.files)} project files, with {MODEL}. Ctrl+C to stop.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
