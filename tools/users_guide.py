"""Bring the User's Guide, the references to Basic Legal Concepts and the edition date up to date.

    python3 tools/users_guide.py

Sections by Problem is written from text/directory/sections-by-problem.md into Directory.docx and
User's Guide.docx. In every Directory file, "(…, Basic Legal Concepts, Volume N)" gets the volume the guide
is in now (text/concepts/volumes.json), and "edition <date>" the date in text/edition.json. The other words of
the User's Guide are edited in the Word files themselves.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from directory_entries import BOLD, ITALIC, REPO, SRC, W, Doc, para, run, style, text  # noqa: E402

TAB = "<w:r><w:tab/></w:r>"
RNN = "RNN is the separate resource “Resources for Native Nations.” "
DATE = r"(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, 20\d\d"


def volumes() -> dict:
    """Guide title -> volume number."""
    out = {}
    for n, v in enumerate(json.loads((REPO / "text/concepts/volumes.json").read_text()), 1):
        for g in v["guides"]:
            t = re.search(r"^## (.+)$", (REPO / "text/concepts" / v["dir"] / f"{g}.md").read_text(), re.M)[1].strip()
            if t != "Other Relevant Guides":
                out[t] = n
    return out


def problems() -> list[dict]:
    out = []
    for block in (REPO / "text/directory/sections-by-problem.md").read_text().split("\n## ")[1:]:
        head, codes, *guides = block.strip().split("\n")
        label, key = re.fullmatch(r"(.+) \{([a-z0-9-]+)\}", head).groups()
        out.append({"label": label, "key": key, "ways": [w.split() for w in codes.split(" or ")],
                    "guides": guides[0].split("; ") if guides else []})
    return out


def replace(p, old: str, new: str) -> bool:
    """Replace words in a paragraph, even where Word has split them over several runs."""
    ts = list(p.iter(W + "t"))
    whole = "".join(t.text or "" for t in ts)
    i = whole.find(old)
    if i < 0:
        return False
    at, first = 0, True
    for t in ts:
        s = t.text or ""
        a, b = max(i - at, 0), min(i + len(old) - at, len(s))
        at += len(s)
        if a < b or (a == b and first and old == ""):
            t.text = s[:a] + (new if first else "") + s[b:]
            first = False
    return True


def table(book: dict, whole: bool) -> list:
    rows = []
    for p in problems():
        cells = lambda way: "".join(TAB + run(c) for c in way)
        rows.append(para("ProblemLine", run(p["label"], BOLD) + cells(p["ways"][0])))
        rows += [para("ProblemOr", run("or") + cells(w)) for w in p["ways"][1:]]
        if not p["guides"]:
            continue
        inner = run((RNN if "RNN" in p["ways"][0] else "") + ("Read in Basic Legal Concepts: " if whole else "Read: "))
        for i, g in enumerate(p["guides"]):
            end = "." if i == len(p["guides"]) - 1 else "; "
            if g.startswith("Common Forms"):
                inner += run(g + end)
            else:
                if g not in book:
                    raise SystemExit(f"{p['label']}: no guide “{g}”")
                inner += run(g, ITALIC) + run(f" (Volume\u00a0{book[g]}){end}")
        rows.append(para("ProblemRead", inner))
    return rows


def main() -> None:
    book = volumes()
    edition = json.loads((REPO / "text/edition.json").read_text())["edition"]
    for path in sorted(SRC.rglob("*.docx")):
        doc = Doc(path)
        if path.stem in ("Directory", "User's Guide"):
            head = next(e for e in doc.body if e.tag == W + "p" and style(e) == "ProblemHead")
            while (n := head.getnext()) is not None and n.tag == W + "p" and style(n).startswith("Problem"):
                doc.body.remove(n)
            for r in reversed(table(book, path.stem == "Directory")):
                head.addnext(r)
        for p in doc.body.iter(W + "p"):
            words = "".join(t.text or "" for t in p.iter(W + "t"))
            for m in list(re.finditer(rf"(edition )({DATE})", words, re.I)):
                if m[2] != edition:
                    replace(p, m[0], m[1] + edition)
            for m in re.finditer(r"Basic Legal Concepts, ((?:p\.|Volume)[ \u00a0]\d+)", words):
                near = words[max(0, m.start() - 120):m.start()].rstrip(" (,”")
                title = next((t for t in sorted(book, key=len, reverse=True) if near.endswith(t)), None)
                if title is None:
                    raise SystemExit(f"{path.name}: which guide? {near[-80:]}")
                old = words[max(0, m.start() - 6):m.end()]
                replace(p, old, old.replace(m[1], f"Volume\u00a0{book[title]}"))
        doc.save()


if __name__ == "__main__":
    main()
