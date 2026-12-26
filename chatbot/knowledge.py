"""Reads the project files and finds the passages that help with a question."""
import csv
import hashlib
import io
import json
import math
import re
from collections import Counter
from pathlib import Path

from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = HERE / "cache" / "index.json"

# The files the chatbot knows, and how each kind is turned into text (see READERS).
FILES = [
    "README.md",
    "CLAUDE.md",
    "main.py",
    "Source code/Python/colloquy/*.py",
    "Source code/Python/colloquy/drivers/**/*.py",
    "Source code/Python/colloquy/exposition/**/*.py",
    "Source code/Python/colloquy/hardware/main_pcb/**/*.py",
    "Source code/Python/colloquy/hardware/motors/*.py",
    "Source code/Python/colloquy/repository/*.py",
    "Source code/Python/colloquy/startup/*.py",
    "Source code/Python/colloquy/hardware/electronics/AS_BUILT.md",
    "Source code/Python/colloquy/hardware/electronics/DIRTY_REWORK.md",
    "Source code/Python/colloquy/hardware/electronics/SHIELDS.md",
    "Source code/Python/colloquy/tests/installation_sol2/steps.py",
    "Source code/Python/colloquy/tests/**/*.md",
    "Source code/Arduino/colloquy_of_mobiles/*.ino",
    "Source code/Arduino/teensy_check/*.ino",
    "Source code/Teensy/**/*.ino",
    "Source code/Teensy/**/*.h",
    "Source code/Thomas/*.h",
    "Source code/Thomas/*.cpp",
    "Source code/Thomas/*.pdf",
    "docs/*.pdf",
    "CAD/KiCad/README.md",
    "CAD/KiCad/tj_*/README.md",
    "CAD/KiCad/proposed-solutions/*base v2/README.md",
    "CAD/KiCad/proposed-solutions/*static v2/README.md",
    "CAD/KiCad/proposed-solutions/shields/**/README.md",
    "CAD/microphone-bracket/README.md",
    "CAD/KiCad/generator/brain.py",
    "CAD/KiCad/generator/backplane.py",
    "CAD/KiCad/*/fab/*-bom.csv",
    "CAD/KiCad/production/assembly/*/BOM.csv",
    "CAD/KiCad/old-reference/electronic box/electronic box.kicad_pcb",
    "CAD/KiCad/proposed-solutions/shields/backplane/backplane.kicad_pcb",
    "CAD/KiCad/proposed-solutions/shields/teensy-adapter/teensy-adapter.kicad_pcb",
    "CAD/Freecad/*.dxf",
    "chatbot/notes/**/*.md",
    "chatbot/notes/**/*.pdf",
]

PASSAGE_SIZE = 1500  # characters
WORD = re.compile(r"[^\W_]+")


def read_text(path):
    return path.read_text(encoding="utf-8", errors="replace")


def read_markdown(path):
    """The text without the drawings some documents contain."""
    return re.sub(r"<svg\b.*?</svg>", "", read_text(path), flags=re.DOTALL)


def read_pdf(path):
    pages = []
    for number, page in enumerate(PdfReader(path).pages, 1):
        text = page.extract_text(extraction_mode="layout")
        text = re.sub(r"[ \t]{3,}", "  ", re.sub(r"\n\s*\n+", "\n\n", text)).strip()
        pages.append(f"[page {number}]\n{text}")
    return "\n\n".join(pages)


def read_bom(path):
    rows = csv.reader(io.StringIO(read_text(path)))
    return "\n".join(" | ".join(row) for row in rows)


def read_pcb(path):
    """List each part of a KiCad board with the net on each of its pads."""
    lines = []
    for part in re.split(r"\n\s*\(footprint ", read_text(path))[1:]:
        reference = re.search(r'\(property "Reference" "([^"]*)"', part)
        value = re.search(r'\(property "Value" "([^"]*)"', part)
        pads = []
        for pad in re.split(r"\n\s*\(pad ", part)[1:]:
            net = re.search(r'\(net \d+ "([^"]*)"\)', pad)
            if not net:
                continue
            number = re.match(r'"([^"]*)"', pad)[1]
            function = re.search(r'\(pinfunction "([^"]*)"', pad)
            label = f"{number}({function[1]})" if function else number
            pads.append(f"{label}={net[1].replace('{slash}', '/')}")
        name = reference[1] if reference else "?"
        lines.append(f"Part {name} ({value[1] if value else ''}), pin(name)=connected to: {', '.join(pads)}\n")
    return "\n".join(lines)


def read_dxf(path):
    """List the lines, arcs and circles of a DXF drawing."""
    rows = [row.strip() for row in read_text(path).splitlines()]
    pairs = list(zip(rows[0::2], rows[1::2]))
    start = pairs.index(("2", "ENTITIES")) + 1
    lines = ["Geometry extracted from the DXF (FreeCAD, assumed millimetres):"]
    kind, values = None, {}
    for code, value in pairs[start:]:
        if code != "0":
            values.setdefault(code, value)
            continue
        number = {key: f"{float(values[key]):g}" for key in ("10", "20", "11", "21", "40", "50", "51") if key in values}
        if kind == "LINE":
            lines.append(f"line ({number['10']}, {number['20']}) to ({number['11']}, {number['21']})")
        elif kind == "CIRCLE":
            lines.append(f"circle centre ({number['10']}, {number['20']}) radius {number['40']}")
        elif kind == "ARC":
            lines.append(f"arc centre ({number['10']}, {number['20']}) radius {number['40']} from {number['50']} to {number['51']} deg")
        elif kind is not None:
            lines.append(f"{kind} (not extracted)")
        if value == "ENDSEC":
            break
        kind, values = value, {}
    return "\n".join(lines)


READERS = {".md": read_markdown, ".pdf": read_pdf, ".csv": read_bom, ".kicad_pcb": read_pcb, ".dxf": read_dxf}


def split(text, is_markdown=False):
    """Cut a text into passages of up to PASSAGE_SIZE, at headings, functions or blank lines.

    A Markdown passage starts with the headings it is under: a table of pins is
    useless, or dangerous, without the name of its connector.
    """
    lines = [line[start:start + PASSAGE_SIZE] for line in text.splitlines()
             for start in range(0, len(line) or 1, PASSAGE_SIZE)]
    headings, in_code = {}, False
    blocks, block, block_headings = [], "", ""
    for line in lines:
        if line.startswith("```"):
            in_code = not in_code
        heading = re.match(r"(#+) (.+)", line) if is_markdown and not in_code else None
        ends_paragraph = block and not block.splitlines()[-1].strip()
        starts_part = heading or re.match(r"class |\s*def |\[page ", line)
        if ends_paragraph or starts_part or len(block) + len(line) > PASSAGE_SIZE:
            blocks.append((block, block_headings))
            block, block_headings = "", " > ".join(headings.values())
        if heading:
            level = len(heading[1])
            headings = {key: value for key, value in headings.items() if key < level}
            headings[level] = heading[2]
        block += line + "\n"
    blocks.append((block, block_headings))

    passage = ""
    for block, block_headings in blocks:
        if passage and len(passage) + len(block) > PASSAGE_SIZE:
            yield passage.strip("\n")
            passage = f"[{block_headings}]\n" if block_headings else ""
        passage += block
    if passage.strip():
        yield passage.strip("\n")


def words(text):
    """The words of a text, also splitting names such as is_moving or FemaleDriver."""
    text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    return [word.lower() for word in WORD.findall(text)]


class Knowledge:
    """The passages of the project, searched by meaning and by words.

    `embed` turns a list of texts into vectors. Vectors are kept in a cache
    file, so only passages that changed are computed when the chatbot starts.
    """

    def __init__(self, embed):
        self._embed = embed
        self.files = []
        self.passages = []  # (file, text)
        for path in sorted({path for pattern in FILES for path in ROOT.glob(pattern)}):
            name = path.relative_to(ROOT).as_posix()
            if "/#" in name:  # an old version, kept for reference
                continue
            text = READERS.get(path.suffix, read_text)(path)
            passages = [(name, passage) for passage in split(text, path.suffix == ".md") if len(passage) > 40]
            if passages:
                self.files.append(name)
                self.passages.extend(passages)
        self._vectors = self._load_vectors()

        self._counts = [Counter(words(f"{name} {text}")) for name, text in self.passages]
        self._lengths = [sum(counts.values()) for counts in self._counts]
        self._frequency = Counter(word for counts in self._counts for word in counts)

    def _load_vectors(self):
        texts = [f"title: {name} | text: {text}" for name, text in self.passages]
        keys = [hashlib.sha256(text.encode()).hexdigest() for text in texts]
        try:
            cache = json.loads(CACHE.read_text())
        except (OSError, ValueError):
            cache = {}
        missing = [(key, text) for key, text in zip(keys, texts) if key not in cache]
        for start in range(0, len(missing), 16):
            print(f"\rReading the project: {start}/{len(missing)} new passages", end="", flush=True)
            batch = missing[start:start + 16]
            for (key, _), vector in zip(batch, self._embed([text for _, text in batch])):
                cache[key] = [round(value, 5) for value in vector]
        if missing:
            print(f"\rReading the project: {len(missing)}/{len(missing)} new passages")
            CACHE.parent.mkdir(exist_ok=True)
            CACHE.write_text(json.dumps({key: cache[key] for key in keys}))
        return [cache[key] for key in keys]

    def _rank_by_meaning(self, question):
        [query] = self._embed([f"task: search result | query: {question}"])
        return self._rank(sum(a * b for a, b in zip(query, vector)) for vector in self._vectors)

    def _rank_by_words(self, question):
        """BM25, the usual formula for searching by words."""
        total, average = len(self.passages), sum(self._lengths) / len(self._lengths)
        scores = [0.0] * total
        for word in set(words(question)):
            found = self._frequency[word]
            weight = math.log(1 + (total - found + 0.5) / (found + 0.5))
            for index, counts in enumerate(self._counts):
                if word in counts:
                    count = counts[word]
                    scores[index] += weight * count * 2.2 / (count + 1.2 * (0.25 + 0.75 * self._lengths[index] / average))
        return self._rank(scores)

    @staticmethod
    def _rank(scores):
        scores = list(scores)
        order = sorted(range(len(scores)), key=lambda index: -scores[index])
        return {index: rank for rank, index in enumerate(order)}

    def search(self, question, size):
        """The best passages for a question, up to `size` characters in all."""
        meaning, by_words = self._rank_by_meaning(question), self._rank_by_words(question)
        order = sorted(meaning, key=lambda index: -(2 / (30 + meaning[index]) + 1 / (30 + by_words[index])))
        chosen = []
        for index in order:
            size -= len(self.passages[index][1])
            if size < 0:
                break
            chosen.append(index)
        return [self.passages[index] for index in chosen]
