"""The edition's files that the site offers for download: which page gets which, and the Downloads page.

Each part of the edition is a Word file and a PDF in source/, with an OpenDocument file beside them made by
tools/make_odt.py. The build copies them to docs/downloads/ under names without spaces.
"""
from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

# In the order shown: extension, name on the page.
FORMATS = [("pdf", "PDF"), ("docx", "Word"), ("odt", "OpenDocument")]


def _safe(name: str) -> str:
    name = name.replace("&", "and").replace("’", "").replace("'", "")
    return re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-")


def _size(n: int) -> str:
    return f"{n / 1_000_000:.1f} MB" if n >= 1_000_000 else f"{max(1, round(n / 1000))} KB"


class Downloads:
    def __init__(self, src: Path):
        self.src = src
        self.used: dict[str, Path] = {}  # site path of the copy -> the file in source/

    def files(self, folder: str, stem: str, dest: str) -> list[dict]:
        """The files of one part of the edition, in the order of FORMATS; a format with no file is left out."""
        out = []
        for ext, label in FORMATS:
            f = self.src / folder / f"{stem}.{ext}"
            if f.exists():
                href = f"downloads/{dest}/{_safe(stem)}.{ext}"
                self.used[href] = f
                out.append({"href": href, "label": label, "ext": ext, "size": _size(f.stat().st_size)})
        return out

    def block(self, name: str, heading: str, files: list[dict]) -> dict | None:
        """What a page shows at its end: see templates/page.html."""
        return {"name": name, "heading": heading, "files": files} if files else None

    def copy(self, out: Path) -> int:
        for href, f in self.used.items():
            dest = out / href
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dest)
        return len(self.used)


def table(caption: str, rows: list[tuple[str, list[dict]]], show_caption: bool = True) -> str:
    """rows: (name, files). One row for each part, one column for each format.

    A caption that only repeats the heading above its table is kept for screen readers and not shown."""
    head = "".join(f'<th scope="col">{label}</th>' for _, label in FORMATS)
    body = []
    for name, files in rows:
        by = {f["ext"]: f for f in files}
        cells = "".join(
            (f'<td><a href="{html.escape(by[ext]["href"])}">{label}<span class="sr"> file of {html.escape(name)}</span></a> '
             f'<span class="size">({by[ext]["size"]})</span></td>') if ext in by else "<td></td>"
            for ext, label in FORMATS)
        body.append(f'<tr><th scope="row">{html.escape(name)}</th>{cells}</tr>')
    return ('<div class="table-scroll" role="region" aria-label="' + html.escape(caption) + '" tabindex="0">'
            f'<table class="files"><caption{"" if show_caption else " class=\"sr\""}>{html.escape(caption)}</caption>'
            f'<thead><tr><th scope="col">Part</th>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')
