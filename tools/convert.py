"""Turn the book's Word files into HTML fragments that the site builder splits into pages."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag

# Characters the print build adds for line breaking. They do not belong on the web.
_CLEAN = {
    "\u200b": "",  # zero-width space (break points in addresses)
    "\u00ad": "",  # soft hyphen
    "\u2011": "-",  # non-breaking hyphen
    "\u00a0": " ",  # no-break space
}


def clean_text(s: str) -> str:
    for a, b in _CLEAN.items():
        s = s.replace(a, b)
    return s


def _superscript_copy(docx: Path, dest: Path) -> Path:
    """The print build raises note numbers with a position shift; make them real superscripts."""
    import zipfile
    out = dest / (docx.stem + ".sup.docx")
    with zipfile.ZipFile(docx) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                data = re.sub(rb'<w:position w:val="\d+"\s*/>', b'<w:vertAlign w:val="superscript"/>', data)
            zout.writestr(item, data)
    return out


def docx_to_soup(docx: Path, media_dir: Path) -> BeautifulSoup:
    media_dir.mkdir(parents=True, exist_ok=True)
    docx = _superscript_copy(docx, media_dir)
    html = subprocess.run(
        ["pandoc", str(docx), "-f", "docx", "-t", "html5", "--wrap=none",
         f"--extract-media={media_dir}"],
        check=True, capture_output=True, text=True,
    ).stdout
    html = html.replace("&nbsp;", " ").replace("&#8203;", "").replace("&#173;", "").replace("&shy;", "")
    soup = BeautifulSoup(clean_text(html), "lxml")
    for sp in soup.select("span.anchor"):  # the book's bookmarks; the site makes its own ids
        sp.decompose()
    return soup


def split_by(nodes, tag: str):
    """Group a flat list of nodes into (heading, [nodes]) runs at each `tag`."""
    groups, head, body = [], None, []
    for n in nodes:
        if isinstance(n, Tag) and n.name == tag:
            if head is not None or body:
                groups.append((head, body))
            head, body = n, []
        else:
            body.append(n)
    if head is not None or body:
        groups.append((head, body))
    return groups


def top_nodes(soup: BeautifulSoup):
    body = soup.body or soup
    return [n for n in body.children if not (isinstance(n, NavigableString) and not n.strip())]


def html_of(nodes) -> str:
    return "\n".join(str(n) for n in nodes)


URL_RE = re.compile(r"(?<![\"'=/\w])(https?://[^\s<>\"]+[^\s<>\".,;:)\]])")
WWW_RE = re.compile(r"(?<![\"'=/\w.@])((?:www\.)[a-z0-9.-]+\.[a-z]{2,}(?:/[^\s<>\"]*[^\s<>\".,;:)\]])?)")
EMAIL_RE = re.compile(r"(?<![\w.@/-])([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})(?![\w-])")


def autolink(soup_fragment: Tag | BeautifulSoup, soup: BeautifulSoup) -> None:
    """Make web addresses and email addresses in text into links."""
    for text in list(soup_fragment.find_all(string=True)):
        if text.find_parent("a") or text.parent.name in ("script", "style"):
            continue
        s = str(text)
        if "http" not in s and "www." not in s and "@" not in s:
            continue
        parts = []
        pos = 0
        pattern = re.compile(f"{URL_RE.pattern}|{WWW_RE.pattern}|{EMAIL_RE.pattern}")
        for m in pattern.finditer(s):
            parts.append(s[pos:m.start()])
            url, www, email = m.group(1), m.group(2), m.group(3)
            if url:
                a = soup.new_tag("a", href=url, attrs={"class": "url"})  # the text is the address
                a.string = url
            elif www:
                a = soup.new_tag("a", href="https://" + www, attrs={"class": "url"})
                a.string = www
            else:
                a = soup.new_tag("a", href="mailto:" + email)
                a.string = email
            parts.append(a)
            pos = m.end()
        if not parts:
            continue
        parts.append(s[pos:])
        for p in parts:
            if isinstance(p, str):
                if p:
                    text.insert_before(NavigableString(p))
            else:
                text.insert_before(p)
        text.extract()


MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], 1)}
MON_ABBR = {"Jan.": 1, "Feb.": 2, "Mar.": 3, "Apr.": 4, "May": 5, "June": 6, "July": 7,
            "Aug.": 8, "Sept.": 9, "Sep.": 9, "Oct.": 10, "Nov.": 11, "Dec.": 12}
CHECKED_RE = re.compile(r"Details checked (January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}), (\d{4})")


def fmt_date(t: tuple[int, int, int]) -> str:
    y, m, d = t
    name = [k for k, v in MONTHS.items() if v == m][0]
    return f"{name} {d}, {y}"


def checked_dates(text: str) -> list[tuple[int, int, int]]:
    return [(int(y), MONTHS[mo], int(d)) for mo, d, y in CHECKED_RE.findall(text)]
