"""Shared helpers: paths, metadata, in-memory HTML stripping, database."""
import csv
import os
import re
import sqlite3
from pathlib import Path

from dotenv import load_dotenv
from lxml import html as lxml_html

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

CORPUS_DIR = Path(os.path.expanduser(os.environ.get("CORPUS_DIR") or "~/Downloads/archive"))
DOCS_DIR = CORPUS_DIR / "documents"
METADATA_CSV = CORPUS_DIR / "metadata.csv"
DB_PATH = ROOT / "data" / "corpus.db"

YEARS = range(2022, 2027)
CHARS_PER_TOKEN = 4

BLOCK_TAGS = {
    "p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6",
    "table", "section", "article", "blockquote", "pre", "hr", "title",
    "ul", "ol", "dd", "dt", "center", "page",
}
CELL_TAGS = {"td", "th"}

# Redaction markers. The bracketed/asterisk forms are counted after the
# standard SEC legend ("CERTAIN INFORMATION IDENTIFIED WITH [***] ...") is removed,
# so the legend itself does not count as a redaction.
REDACTION_RE = re.compile(
    r"\[\s*\*+\s*\]|\*{3,}|\[\s*redacted\s*\]|\[\s*omitted\s*\]",
    re.IGNORECASE,
)
LEGEND_RE = re.compile(
    r"(certain (confidential )?(information|portions)[^.]{0,200}?"
    r"(identified|indicated|marked)[^.]{0,80}?(\[\*+\]|\*{3,})[^.]*\.)",
    re.IGNORECASE | re.DOTALL,
)

SEC_WRAPPER_RE = re.compile(r"^.*?<TEXT>", re.DOTALL)


def in_scope_metadata():
    """Yield metadata rows for filing years 2022-2026."""
    with open(METADATA_CSV, newline="") as f:
        for row in csv.DictReader(f):
            if int(row["year"]) in YEARS:
                yield row


def _strip_html(raw: str) -> str:
    raw = SEC_WRAPPER_RE.sub("", raw, count=1)
    raw = re.sub(r"</TEXT>\s*</DOCUMENT>\s*$", "", raw)
    doc = lxml_html.fromstring(raw or "<html></html>")
    for bad in doc.xpath("//script|//style|//head"):
        bad.drop_tree()
    for el in doc.iter():
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.lower()
        if tag in BLOCK_TAGS:
            el.tail = "\n" + (el.tail or "")
        elif tag in CELL_TAGS:
            el.tail = " | " + (el.tail or "")
    return doc.text_content()


def _normalise(text: str) -> str:
    text = text.replace("\xa0", " ").replace("​", "")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip(" |") for ln in text.split("\n")]
    out, blank = [], 0
    for ln in lines:
        if ln.strip():
            out.append(ln.strip())
            blank = 0
        else:
            blank += 1
            if blank == 1:
                out.append("")
    return "\n".join(out).strip()


def load_text(archive_name: str) -> str:
    """Read a contract and return plain text. Nothing is written to disk."""
    path = DOCS_DIR / archive_name
    if path.suffix.lower() == ".pdf":
        return ""  # 2 PDFs in scope; skipped, recorded with zero chars
    raw = path.read_bytes().decode("utf-8", errors="replace")
    if path.suffix.lower() in (".htm", ".html") or "<html" in raw[:5000].lower():
        try:
            raw = _strip_html(raw)
        except Exception:
            raw = re.sub(r"<[^>]+>", " ", raw)
    else:
        raw = SEC_WRAPPER_RE.sub("", raw, count=1)
    return _normalise(raw)


TITLE_SKIP_RE = re.compile(
    r"^(exhibit|ex-?\d|confidential|execution (version|copy)|final|"
    r"certain information|\[\*|page \d|table of contents|\d+$)",
    re.IGNORECASE,
)
TITLE_HINT_RE = re.compile(
    r"agreement|contract|amendment|addendum|order|terms|statement of work|"
    r"license|memorandum|letter",
    re.IGNORECASE,
)


def guess_title(text: str) -> str:
    candidates = []
    for ln in text.split("\n")[:60]:
        s = ln.strip()
        if len(s) < 6 or len(s) > 200 or TITLE_SKIP_RE.match(s):
            continue
        candidates.append(s)
        if TITLE_HINT_RE.search(s):
            return s
    return candidates[0] if candidates else ""


def count_redactions(text: str):
    legend = bool(LEGEND_RE.search(text))
    cleaned = LEGEND_RE.sub(" ", text)
    return len(REDACTION_RE.findall(cleaned)), legend


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA journal_mode=WAL")
    return con
