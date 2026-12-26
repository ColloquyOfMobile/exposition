# Chatbot

Answers questions about the project in a web page: installation, maintenance, behaviour,
mechanics, electronics, code. It runs entirely on your computer: no account, no key, no cost, and
no internet connection once it is installed.

It is independent of the installation: it does not use `main.py`, and it reads files only, never
the hardware. The installation is on port 8087, the chatbot on port 8010.

## Install

You need Python 3.10 or newer, about 4 GB of free disk space, and 8 GB of memory (16 GB is better).

1. Install Ollama, the program that runs the language model: https://ollama.com/download
2. Download the two models, once:

   ```
   ollama pull qwen3.5:4b
   ollama pull embeddinggemma
   ```
3. From the project folder:

   ```
   pip install -r chatbot/requirements.txt
   ```

## Start

```
python chatbot/app.py
```

Ollama must be running. On Windows and macOS it starts with the computer. The first start reads the
whole project, which takes several minutes. The next ones only read what changed.

| Option | Effect |
|--------|--------|
| `--port 8010` | port of the page |
| `--host 0.0.0.0` | opens the page to the local network, for a phone next to the machine for example. There is no password |
| `--no-browser` | does not open the page |

## Speed and quality

The speed depends on the computer. Without a graphics card, expect to wait about half a minute
before the answer starts, then a minute or more for it to be written, up to four for a long table
(measured on four processor cores).
Ollama uses a graphics card by itself when there is a suitable one, which is much faster.

The model is small. It answers well what the files say clearly. During testing it also swapped two
pins of a wide table, and invented a rewiring procedure when two files disagreed. The notes and
instructions were corrected for these cases, but others will come up. Check before you wire, cut or
move anything.

Two environment variables, to set before starting:

| Variable | Default | Effect |
|----------|---------|--------|
| `CHATBOT_MODEL` | `qwen3.5:4b` | another Ollama model. `qwen3.5:9b` is larger, takes about 6 GB more disk space and nearly twice as long. Its answers were not tested. Download it first with `ollama pull` |
| `CHATBOT_OLLAMA` | `http://127.0.0.1:11434` | address of Ollama, if it runs on another computer. Questions and project passages are then sent to that computer |

Settings that trade speed for thoroughness, such as how much text the model reads per question, are at
the top of `app.py`.

## What it knows

For each question, the chatbot searches the project files for the passages that fit best, and the
model answers from those. **Open "Check in the source" under an answer to read these passages.** Restart
the chatbot after changing files.

* Read: the code of the installation, the Arduino and Teensy sketches in use, the documents about the
  electronics and the bench tests, the steps of the new board's installation, the README files of the
  boards in use, the PDFs in `docs` and `Source code/Thomas`, the BOMs, the connections of the old
  electronic box, the shields backplane and the Teensy adapter, the FreeCAD drawings (DXF) and
  `chatbot/notes`.
* Not read: the code of the hardware tests and of the web page, old versions, the documents about
  boards that were not chosen, Blender and FreeCAD files, Gerbers, datasheets, pictures, and the
  settings and logs of the machine (`local/`).
* Not read on purpose, because parts of them describe the code before it was corrected, which would
  confuse a small model: `CODE_DOCUMENTATION.md` and the scenarios.

The list is at the top of `knowledge.py`.

**To teach it something**, write it in a Markdown file in `chatbot/notes/`. This is the best way to
improve it: a small model answers much better from a clear page than from code. Use lists rather than
wide tables, and make sure two notes do not contradict each other. The notes there now
were written from the code, the board file and the drawings. **Correct them when the installation
changes**, because the chatbot trusts them. Nothing in the project covers mechanical assembly or past
repairs, so notes on these would help the most.

`prompt.md` holds its instructions, including which files describe the current installation. Update
it when the program of the Teensy adapter ("firmware 5") is written, or when other boards are used.

## Files

| File | Role |
|------|------|
| `app.py` | web server and calls to Ollama |
| `knowledge.py` | reads the project files and searches them |
| `prompt.md` | instructions given to the model |
| `notes/` | explanations written for the chatbot |
| `cache/` | search index, not in git, rebuilt when missing |
| `static/index.html` | the page |
| `static/marked.umd.js` | [marked](https://github.com/markedjs/marked) 18.4.4 (MIT), formats the answers |
