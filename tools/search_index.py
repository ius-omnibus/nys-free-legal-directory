"""Make the records the site search reads: one per directory entry, guide part, Glossary word and form."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

KINDS = {"directory": "Directory", "concepts": "Basic Legal Concepts", "native": "Resources for Native Nations"}


def _text(node) -> str:
    if isinstance(node, Tag):
        for sup in node.find_all("sup"):
            sup.decompose()
        t = node.get_text(" ")
    else:
        t = str(node)
    return re.sub(r"\s+", " ", t).strip()


def records(pages, repeated=frozenset()) -> dict:
    """`repeated` holds (page path, entry id) pairs to leave out: an entry written out on many
    county pages is listed once, on the page where the one-volume Directory has it."""
    page_list, recs = [], []

    def add(pi, anchor, title, heading, text, kind, named=True, section=0):
        """`named`: the text begins with the record's own name, as an entry's or a Glossary word's does.
        The record then says where the text under the name starts, so a search of the text alone can
        leave the name out. `section`: the name is the heading of a part of a page."""
        start = 0
        if named and title:
            p = text.find(title)
            if 0 <= p <= 3:
                start = p + len(title)
                while start < len(text) and text[start] in ": ":
                    start += 1
        recs.append([pi, anchor, title, heading, text, kind, start, section])

    for page in pages:
        if page.part not in KINDS or page.path.endswith(("/places.html", "/index.html")):
            continue
        pi = len(page_list)
        page_list.append([page.path, page.title])
        soup = BeautifulSoup(page.body, "lxml")
        body = soup.body
        if body is None:
            continue
        for sec in body.select("section.notes"):
            sec.decompose()
        kind = KINDS[page.part]
        is_glossary = page.path.endswith("glossary.html")
        is_forms = page.path.endswith("common-forms.html")
        heading, anchor, buf = "", "", []

        def flush():
            nonlocal buf
            text = " ".join(t for t in buf if t)
            if text:
                add(pi, anchor, page.title if not heading else heading, page.title if heading else "", text, kind,
                    named=False, section=1 if heading else 0)
            buf = []

        for n in body.children:
            if not isinstance(n, Tag):
                continue
            if n.name in ("h2", "h3", "h4"):
                if n.get("id"):  # the site gives ids only to the headings that divide a page
                    flush()
                    heading, anchor = _text(n), n["id"]
                elif "courthouse" in (n.get("class") or []):
                    buf.append(_text(n))
                continue
            if {"see-also", "group-label", "page-note"} & set(n.get("class") or []):
                continue
            if "entry" in (n.get("class") or []):
                if (page.path, n.get("id", "")) in repeated:
                    continue
                name = n.find(["h3", "h4", "h5", "h6"]) or n.find("strong")
                add(pi, n.get("id", ""), _text(name).lstrip("▸ ") if name else page.title,
                    f"{page.title} · {heading}" if heading else page.title, _text(n), kind)
                continue
            if is_glossary and n.name == "p" and n.get("id", "").startswith("g-"):
                term = n.find("strong")
                add(pi, n["id"], _text(term).rstrip(":"), heading, _text(n), "Glossary")
                continue
            if is_forms and n.name == "ul":
                for li in n.find_all("li", recursive=False):
                    name = li.find("strong")
                    add(pi, anchor, _text(name).rstrip(":") if name else heading, f"Common Forms · {heading}",
                        _text(li), "Common Forms")
                continue
            table = n if n.name == "table" else n.find("table") if "table-scroll" in (n.get("class") or []) else None
            if table is not None and "problems" in (table.get("class") or []):
                for sr in table.select(".sr"):
                    sr.decompose()
                for tb in table.find_all("tbody"):
                    th = tb.find("th")
                    add(pi, tb.get("id", ""), _text(th), "Sections by Problem", _text(tb), kind)
                continue
            if n.name == "p" and n.find("img") and not _text(n):
                continue
            buf.append(_text(n))
        flush()
    # A page with nothing in the search can't be found from the search box, so that stops the build.
    found = {page_list[r[0]][0] for r in recs}
    missing = [path for path, _ in page_list if path not in found]
    if missing:
        raise SystemExit(f"no search record for {len(missing)} pages: {', '.join(missing[:10])}")
    return {"pages": page_list, "recs": recs}
