"""Build the GitHub Pages site in docs/ from the book's Word files in source/.

Usage: python3 tools/build_site.py [source_dir]

source_dir holds the three folders of one build ("1 Directory", "2 Basic Legal Concepts",
"3 Resources for Native Nations"). The site text comes only from those files; the few
lines the site adds of its own are in SITE_TEXT below.
"""
from __future__ import annotations

import html
import re
import shutil
import sys
import tempfile
from pathlib import Path

from bs4 import BeautifulSoup, Tag

sys.path.insert(0, str(Path(__file__).resolve().parent))
from convert import (autolink, checked_dates, docx_to_soup, fmt_date, html_of,  # noqa: E402
                     split_by, top_nodes)
from sitekit import OUT, REPO, SITE, Page, Site, slugify  # noqa: E402

SITE_TEXT = {
    "ai_note": "Research tools that use artificial intelligence (AI) helped find and check the "
               "information in this directory and its guides. Each directory entry gives the date "
               "its details were last checked, and each guide names its sources in its notes.",
    "finder_intro": "The finder points to the pages of this directory for a place in New York State "
                    "and a kind of problem: the county page, the directory sections to look in, in "
                    "the order the directory gives them, and the Basic Legal Concepts guides on that "
                    "problem. It does not decide anything about a person's situation.",
}

DIR, BLC, RNN = "directory", "concepts", "native-nations"


# --------------------------------------------------------------------------- helpers

def rel(from_path: str, to_path: str) -> str:
    """Relative URL from one site page to another (both site-relative)."""
    if not to_path:
        return ""
    target, _, frag = to_path.partition("#")
    up = "../" * from_path.count("/")
    url = up + target if target else ""
    if target == from_path:
        url = ""
    return url + ("#" + frag if frag else "")


def text_of(nodes) -> str:
    return " ".join(n.get_text(" ") if isinstance(n, Tag) else str(n) for n in nodes)


def section_code(title: str) -> str | None:
    m = re.match(r"(\d\.\d) ", title)
    return m.group(1) if m else None


def checked_line(nodes) -> str:
    dates = checked_dates(text_of(nodes))
    if not dates:
        return ""
    lo, hi = min(dates), max(dates)
    if lo == hi:
        return f"Details on this page were last checked {fmt_date(hi)}. Each entry shows its own date."
    return (f"Details on this page were last checked between {fmt_date(lo)} and {fmt_date(hi)}. "
            "Each entry shows the date its details were last checked.")


class Book:
    """Pages from one Word file, with their anchors."""

    def __init__(self):
        self.pages: list[Page] = []
        self.anchor: dict[str, str] = {}  # old book anchor id -> "path#frag"


# --------------------------------------------------------------------------- Directory

ENTRY_REF_RE = re.compile(r"Ref\. ((?:[A-Z]+-\d+[a-z]?)(?:; [A-Z]+-\d+[a-z]?)*)")


def mark_entries(nodes, soup) -> None:
    """Give each directory entry a box and an id per reference number."""
    for n in nodes:
        if not isinstance(n, Tag):
            continue
        for p in ([n] if n.name == "p" else n.find_all("p")):
            m = ENTRY_REF_RE.search(p.get_text())
            if not m:
                continue
            p["class"] = p.get("class", []) + ["entry"]
            refs = m.group(1).split("; ")
            p["id"] = "e" + refs[0].replace("-", "")
            for extra in refs[1:]:
                span = soup.new_tag("span", id="e" + extra.replace("-", ""))
                p.insert(0, span)


def directory_book(docx: Path, media: Path) -> tuple[Book, dict]:
    soup = docx_to_soup(docx, media)
    book = Book()
    groups = split_by(top_nodes(soup), "h1")
    by_title = {}
    for head, body in groups:
        if head is None:
            continue
        by_title.setdefault(head.get_text(" ").strip(), []).append(body)

    def first(title):
        return by_title[title][0]

    info = {"soup": soup}

    # Contents: the tree of areas and counties, and their book anchor ids.
    tree = []  # (level, label, anchor)
    for n in first("Contents"):
        if not isinstance(n, Tag) or n.name != "p":
            continue
        a = n.find("a")
        t = n.get_text(" ").strip()
        if not a or not a.get("href", "").startswith("#"):
            continue
        m = re.match(r"^((?:— )*)(.*?), p\.\s*\d+$", re.sub(r"\s+", " ", t))
        if not m:
            continue
        tree.append((m.group(1).count("—"), m.group(2), a["href"][1:]))

    # Index of Places: counties' anchors, and places with their county.
    county_anchor, places = {}, []
    index_body = first("Index of Places")
    part = None
    for n in index_body:
        if isinstance(n, Tag) and n.name == "h2":
            part = n.get_text(" ").strip()
            continue
        if not isinstance(n, Tag) or n.name != "p":
            continue
        t = re.sub(r"\s+", " ", n.get_text(" ")).strip()
        a = n.find("a")
        if part and part.startswith("Counties") and a:
            name = re.sub(r", p\. ?\d+$", "", t)
            county_anchor[a["href"][1:]] = name
        elif part and part.startswith("Cities") and a:
            m = re.match(r"^(.*?) — (.*?), p\. ?\d+", t)
            if m:
                places.append((m.group(1), a["href"][1:]))
    info["county_anchor"] = county_anchor
    info["places"] = places

    # Pages in book order.
    area_anchor_by_title = {label: anc for _, label, anc in tree}
    seen_titles = {}
    county_pages, area_pages = {}, {}
    pages_in_order = []
    skip = {"NYS Free Legal Help & Defense Funds Directory", "Contents", "Directory", "User’s Guide",
            "Index of Places"}
    for head, body in groups:
        if head is None:
            continue
        title = head.get_text(" ").strip()
        if title in skip:
            continue
        seen_titles[title] = seen_titles.get(title, 0) + 1
        # match to Contents/Index anchor
        anc = None
        for a_id, name in county_anchor.items():
            if name == title or name.startswith(title + " (") or name == "The " + title:
                anc = a_id
        if anc is None:
            for label, a_id in area_anchor_by_title.items():
                if label == title or label.startswith(title + " (") or label.startswith(title + ","):
                    anc = a_id
        if anc is None:
            for label, a_id in area_anchor_by_title.items():
                if title.startswith(label) or label.startswith(title):
                    anc = a_id
        kind = "county" if anc and anc.startswith("c") else "area"
        if title == "Statewide":
            slug = "statewide"
        elif title.startswith("National Services"):
            slug = "national"
        else:
            slug = slugify(re.sub(r"\s*\(.*?\)", "", title))
        path = f"{DIR}/{slug}.html"
        label = county_anchor.get(anc, title) if kind == "county" else title
        pages_in_order.append(dict(title=label, h1=title, body=body, anc=anc, kind=kind, path=path))
        if anc:
            book.anchor[anc] = path
            (county_pages if kind == "county" else area_pages)[anc] = path
    for pg in pages_in_order:
        titles[pg["path"]] = pg["title"]
    info["county_pages"] = county_pages
    info["area_pages"] = area_pages
    info["tree"] = tree
    info["pages"] = pages_in_order

    # User's Guide and front matter
    ug = first("User’s Guide")
    info["users_guide"] = ug
    info["front"] = first("NYS Free Legal Help & Defense Funds Directory")
    info["dir_intro"] = first("Directory")
    info["index_body"] = index_body
    book.anchor.update({
        "fmUG": f"{DIR}/users-guide.html",
        "fmSections": f"{DIR}/users-guide.html#sections",
        "fmOnce": f"{DIR}/users-guide.html#courts-and-county-programs",
        "fmProblems": f"{DIR}/users-guide.html#sections-by-problem",
        "fmCrim": f"{DIR}/users-guide.html#s-2-2",
        "ixTop": f"{DIR}/places.html",
        "bkCounties": f"{DIR}/places.html#counties",
        "ixNations": f"{DIR}/places.html#native-nations",
        "ixPlaces": f"{DIR}/places.html#cities-towns-and-villages",
    })
    return book, info


# --------------------------------------------------------------------------- page references

PAGE_REF_NAMED = re.compile(
    r"([A-Z0-9][\w’'.&–\- ]*?(?: \([^()<]*\))?) \(p\. <a href=\"#([\w-]+)\">\d+</a>\)")
PAGE_REF_PHRASE = re.compile(
    r"((?:Section \d\.\d(?: \([^()<]*\))?)|(?:the User’s Guide)|(?:[A-Z](?:(?!\. )[\w’'.&– ])*?\([^()<]*\))),? p\. <a href=\"#([\w-]+)\">\d+</a>")
PAGE_REF_COMMA = re.compile(
    r"([A-Z][\w’'.&– ]*?(?: \([^()<]*\))?), p\. <a href=\"#([\w-]+)\">\d+</a>")
PAGE_REF_UNDER = re.compile(r"under ([^,<>]+?), p\. <a href=\"#([\w-]+)\">\d+</a>")
PAGE_REF_LEFT = re.compile(r"(,? )?\(?p\. <a href=\"#([\w-]+)\">\d+</a>\)?")
BLC_REF = re.compile(r"<em>([^<]+?)</em> \(p\. \d+\)")
QUOTED_TITLE = re.compile(r"“([^”<]{4,90}?)(,?)”")


def resolve_anchor(a_id: str, anchors: dict, entries: dict, county_by_code: dict, area_by_code: dict) -> str | None:
    if a_id in anchors:
        return anchors[a_id]
    m = re.match(r"^e([A-Z]+\d+[a-z]?)(.*)$", a_id)
    if m:
        ref, code = m.groups()
        page = area_by_code.get(code) or county_by_code.get(code)
        if page is None:
            pages = entries.get(ref, [])
            page = pages[0] if pages else None
        return f"{page}#e{ref}" if page else None
    m = re.match(r"^s(\d)(\d)c(\w+)$", a_id)
    if m:
        page = county_by_code.get(m.group(3))
        return f"{page}#s-{m.group(1)}-{m.group(2)}" if page else None
    # Fallback: a known page code at the end of the id.
    codes = sorted(list(area_by_code.items()) + list(county_by_code.items()), key=lambda kv: -len(kv[0]))
    for code, page in codes:
        if a_id.endswith(code) and len(a_id) > len(code):
            m = re.match(r"^s(\d)(\d)", a_id)
            return f"{page}#s-{m.group(1)}-{m.group(2)}" if m else page
    return None


titles: dict[str, str] = {}


def fix_page_refs(h: str, here: str, resolver, guide_paths: dict, missing: list) -> str:
    def target(a_id):
        t = resolver(a_id)
        if t is None:
            missing.append((here, a_id))
            return None
        return rel(here, t)

    def named(m):
        url = target(m.group(2))
        if url is None:
            return m.group(1)
        name = m.group(1)
        dest = resolver(m.group(2)) or ""
        dest_title = titles.get(dest.partition("#")[0], "") if "#" not in dest else ""
        if dest_title and " " not in name.strip() and name.strip().lower() not in dest_title.lower():
            return f'{name} (<a href="{url}">{dest_title}</a>)'
        return f'<a href="{url}">{name}</a>'

    def under(m):
        url = target(m.group(2))
        return f'under <a href="{url}">{m.group(1)}</a>' if url is not None else f"under {m.group(1)}"

    def left(m):
        url = target(m.group(2))
        lead = m.group(1) or ""
        return f'{lead}(<a href="{url}">go to it</a>)' if url is not None else ""

    h = PAGE_REF_NAMED.sub(named, h)
    h = PAGE_REF_PHRASE.sub(named, h)
    h = PAGE_REF_UNDER.sub(under, h)
    h = PAGE_REF_COMMA.sub(named, h)
    h = PAGE_REF_LEFT.sub(left, h)

    def blc(m):
        p = guide_paths.get(norm_title(m.group(1)))
        if not p:
            return m.group(0)
        return f'<a href="{rel(here, p)}"><em>{m.group(1)}</em></a>'

    h = BLC_REF.sub(blc, h)
    # Any other internal link to the old book anchors.
    def other(m):
        url = target(m.group(1))
        return f'href="{url}"' if url is not None else 'href="#"'

    h = re.sub(r'href="#([\w-]+)"', lambda m: other(m) if not m.group(1).startswith(("n-", "s-")) else m.group(0), h)
    return h


def link_named_refs(h: str, here: str, name_map: dict) -> str:
    """Turn "Name (p. 12)" and "Name, p. 12" for a known page name into a link, dropping the page number."""
    if not name_map:
        return h
    keys = sorted(name_map, key=len, reverse=True)
    alt = "|".join(re.escape(k) for k in keys)

    def paren(m):
        return f'<a href="{rel(here, name_map[m.group(1)])}">{m.group(1)}</a>'

    h = re.sub(rf"(?<![\w>])({alt}) \(pp?\. \d+(?:–\d+)?\)", paren, h)
    h = re.sub(rf"(?<![\w>])({alt}), pp?\. \d+(?:–\d+)?", paren, h)
    # Book names with a page number: keep the name, drop the number.
    h = re.sub(r"(Basic Legal Concepts|Resources for Native Nations|the Directory|Directory), pp?\. \d+(?:–\d+)?", r"\1", h)
    return h


def norm_title(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("’", "'").replace("“", '"').replace("”", '"')).strip().lower()


def link_quoted_titles(h: str, here: str, guide_paths: dict) -> str:
    def sub(m):
        p = guide_paths.get(norm_title(m.group(1)))
        if not p or p == here:
            return m.group(0)
        return f'“<a href="{rel(here, p)}">{m.group(1)}</a>{m.group(2)}”'
    return QUOTED_TITLE.sub(sub, h)


# --------------------------------------------------------------------------- Basic Legal Concepts

def blc_book(docx: Path, media: Path) -> dict:
    soup = docx_to_soup(docx, media)
    groups = split_by(top_nodes(soup), "h1")
    parts = {}
    for head, body in groups:
        if head is not None:
            parts.setdefault(head.get_text(" ").strip(), body)
    # Volumes and guides are in the second "Basic Legal Concepts" h1 (the first is the cover).
    bodies = [b for h, b in groups if h is not None and h.get_text(" ").strip() == "Basic Legal Concepts"]
    main = bodies[-1]
    intro, volumes = [], []
    for vhead, vbody in split_by(main, "h2"):
        if vhead is None:
            intro = vbody
            continue
        vtitle = vhead.get_text(" ").strip()
        m = re.match(r"Volume (\d+): (.*)", vtitle)
        num, name = int(m.group(1)), m.group(2)
        guides, vintro = [], []
        for ghead, gbody in split_by(vbody, "h3"):
            if ghead is None:
                vintro = gbody
                continue
            guides.append({"title": ghead.get_text(" ").strip(), "body": gbody})
        volumes.append({"num": num, "name": name, "intro": vintro, "guides": guides})
    # Notes, by guide title, in order.
    notes = {}
    order = []
    for nhead, nbody in split_by(parts["Notes"], "h2"):
        if nhead is None:
            continue
        for ghead, gbody in split_by(nbody, "h3"):
            if ghead is None:
                continue
            t = ghead.get_text(" ").strip()
            order.append(t)
            notes.setdefault(t, []).append(gbody)
    return {"soup": soup, "front": groups[0][1], "intro": intro, "volumes": volumes,
            "notes": notes, "notes_order": order, "forms": parts["Common Forms"],
            "glossary": parts["Glossary"], "notes_intro": split_by(parts["Notes"], "h2")[0][1]}


NOTE_P_RE = re.compile(r"^\s*(\d+)\\?\.\s")


def render_notes(note_bodies, soup) -> tuple[str, str, set]:
    """Return (accessed line, notes HTML, set of note numbers)."""
    accessed, items, nums = "", [], set()
    for body in note_bodies:
        for n in body:
            if not isinstance(n, Tag):
                continue
            t = n.get_text(" ").strip()
            if n.name == "p" and n.find("em") and t.startswith("Sources last accessed"):
                accessed = t
                continue
            m = NOTE_P_RE.match(t)
            if n.name == "p" and m:
                num = int(m.group(1))
                nums.add(num)
                inner = n.decode_contents()
                inner = re.sub(r"^\s*\d+\\?\.\s*", "", inner, count=1)
                items.append(f'<li id="n-{num}" value="{num}">{inner} <a href="#r-{num}" class="back" aria-label="Back to the text of note {num}">↩</a></li>')
            elif n.name == "ol":
                start = int(n.get("start", 1))
                for i, li in enumerate(n.find_all("li", recursive=False)):
                    num = start + i
                    nums.add(num)
                    items.append(f'<li id="n-{num}" value="{num}">{li.decode_contents()}</li>')
            else:
                items.append(f"<li class='plain'>{n.decode_contents() if n.name == 'p' else str(n)}</li>")
    return accessed, "<ol>\n" + "\n".join(items) + "\n</ol>", nums


def link_note_refs(h: str, nums: set) -> str:
    def sub(m):
        n = int(m.group(1))
        if n in nums:
            return f'<sup><a href="#n-{n}" id="r-{n}">{n}</a></sup>'
        return m.group(0)
    return re.sub(r"<sup>(\d+)</sup>", sub, h)


# --------------------------------------------------------------------------- build

def build(src: Path) -> None:
    site = Site()
    tmp = Path(tempfile.mkdtemp())
    missing: list = []

    d_book, d = directory_book(src / "1 Directory" / "Directory.docx", tmp / "dmedia")
    b = blc_book(src / "2 Basic Legal Concepts" / "Basic Legal Concepts.docx", tmp / "bmedia")
    r_soup = docx_to_soup(src / "3 Resources for Native Nations" / "Resources for Native Nations.docx", tmp / "rmedia")

    # Edition date, from the Directory's cover.
    ed = re.search(r"Edition ([A-Z][a-z]+ \d{1,2}, \d{4})", text_of(d["front"]))
    SITE["edition"] = ed.group(1) if ed else ""
    disclaimer = next(p for p in d["front"] if isinstance(p, Tag) and "not a lawyer" in p.get_text())
    SITE["footer"] = [disclaimer.get_text(" ").strip(), SITE_TEXT["ai_note"]]
    edition_line = f"Text as of the edition of {SITE['edition']}."

    img_dir = OUT / "img"
    images: dict[str, str] = {}

    def keep_images(h: str, here: str) -> str:
        def sub(m):
            src_path = Path(m.group(1))
            if not src_path.exists():
                return m.group(0)
            name = images.setdefault(str(src_path), f"{len(images):03d}{src_path.suffix}")
            return f'src="{rel(here, "img/" + name)}"'
        h = re.sub(r'src="([^"]+)"', sub, h)
        return re.sub(r'\sstyle="width:[^"]*"', "", h)

    # ---- guide paths (needed by every part for cross-links)
    guide_paths: dict[str, str] = {}
    vol_paths = {}
    used_slugs = set()
    for v in b["volumes"]:
        vol_paths[v["num"]] = f"{BLC}/volume-{v['num']:02d}.html"
        for g in v["guides"]:
            slug = slugify(g["title"])
            if slug in used_slugs:
                slug = f"volume-{v['num']:02d}-{slug}"
            used_slugs.add(slug)
            g["path"] = f"{BLC}/{slug}.html"
            if g["title"] != "Other Relevant Guides":
                guide_paths.setdefault(norm_title(g["title"]), g["path"])

    # ---- Directory: resolver for old anchors
    entries: dict[str, list] = {}
    for pg in d["pages"]:
        for ref in ENTRY_REF_RE.findall(text_of(pg["body"])):
            for r_ in ref.split("; "):
                entries.setdefault(r_.replace("-", ""), []).append(pg["path"])
    county_by_code = {a[1:]: p for a, p in d["county_pages"].items()}
    area_by_code = {a[1:]: p for a, p in d["area_pages"].items()}

    def resolver(a_id):
        return resolve_anchor(a_id, d_book.anchor, entries, county_by_code, area_by_code)

    # ---- Resources for Native Nations
    rgroups = split_by(top_nodes(r_soup), "h1")
    nn_pages = []
    vol17 = vol_paths.get(17)
    for head, body in rgroups:
        if head is None:
            continue
        t = head.get_text(" ").strip()
        if t in ("Resources for Native Nations", "Notes"):
            continue
        if t == "Native Nations and the Law":
            continue  # the same text as Basic Legal Concepts, Volume 17; linked instead
        path = f"{RNN}/index.html" if t == "Introduction" else f"{RNN}/{slugify(t)}.html"
        nn_pages.append((t, path, body))
    # ---- names of pages, for "Name (p. 12)" references in the text
    name_map: dict[str, str] = {}
    for pg in d["pages"]:
        name_map.setdefault(pg["h1"], pg["path"])
        name_map.setdefault(pg["title"], pg["path"])
        name_map.setdefault(re.sub(r"^The ", "", pg["title"]), pg["path"])
    for t, path, _ in nn_pages:
        if t != "Introduction":
            name_map.setdefault(t, path)
    name_map["Statewide"] = f"{DIR}/statewide.html"

    # side navigation for the Directory: the Contents tree
    dir_side_links = [{"href": f"{DIR}/index.html", "label": "Directory contents"},
                      {"href": f"{DIR}/users-guide.html", "label": "User’s Guide"}]
    parent_of = {}
    stack = []
    for level, label, anc in d["tree"]:
        path = resolver(anc)
        if not path or not path.startswith(DIR + "/") or "#" in path:
            continue
        prefix = " " * level
        dir_side_links.append({"href": path, "label": prefix + label})
        while stack and stack[-1][0] >= level:
            stack.pop()
        parent_of[path] = [(lab, p) for _, lab, p in stack]
        stack.append((level, label, path))
    dir_side_links.append({"href": f"{DIR}/places.html", "label": "Index of Places"})
    dir_side = {"label": "Directory", "links": dir_side_links}

    def dir_crumbs(path):
        cr = [{"label": "Directory", "href": f"{DIR}/index.html"}]
        for lab, p in parent_of.get(path, []):
            cr.append({"label": lab, "href": p})
        return cr

    # ---- Directory pages
    section_labels = {}
    page_sections: dict[str, list] = {}
    for pg in d["pages"]:
        body = pg["body"]
        soup = d["soup"]
        mark_entries(body, soup)
        for n in body:
            if isinstance(n, Tag) and n.name in ("h2",):
                code = section_code(n.get_text(" ").strip())
                n["id"] = f"s-{code.replace('.', '-')}" if code else slugify(n.get_text(" "))
                if code:
                    section_labels.setdefault(code, n.get_text(" ").strip()[4:])
                    page_sections.setdefault(pg["path"], []).append(code)
            elif isinstance(n, Tag) and n.name in ("h3", "h4"):
                del n["id"]
        for n in body:
            if isinstance(n, Tag):
                autolink(n, soup)
        h = html_of(body)
        h = re.sub(r"<p><em>See also</em>", '<p class="see-also"><em>See also</em>', h)
        h = re.sub(r"<p>((?:Courts and Court Help|Free Lawyers and Legal Funds|Legal Information|Other Help, not legal help) \([^)<]*\))</p>",
                   r'<p class="group-label">\1</p>', h)
        h = fix_page_refs(h, pg["path"], resolver, guide_paths, missing)
        h = link_named_refs(h, pg["path"], name_map)
        h = link_quoted_titles(h, pg["path"], guide_paths)
        h = keep_images(h, pg["path"])
        site.add(Page(path=pg["path"], title=pg["title"], body=h, part="directory",
                      crumbs=dir_crumbs(pg["path"]), side=dir_side,
                      checked=checked_line(body) or edition_line))

    # User's Guide
    ug = d["users_guide"]
    for n in ug:
        if isinstance(n, Tag) and n.name in ("h2", "h3", "h4"):
            t = n.get_text(" ").strip()
            code = section_code(t)
            n["id"] = f"s-{code.replace('.', '-')}" if code else slugify(t)
    problems = parse_problems(ug, guide_paths)
    h = html_of(ug)
    path = f"{DIR}/users-guide.html"
    h = fix_page_refs(h, path, resolver, guide_paths, missing)
    h = link_named_refs(h, path, name_map)
    h = link_quoted_titles(h, path, guide_paths)
    h = keep_images(h, path)
    site.add(Page(path=path, title="User’s Guide", body=h, part="directory",
                  crumbs=[{"label": "Directory", "href": f"{DIR}/index.html"}], side=dir_side,
                  checked=edition_line))

    # Index of Places
    ib = d["index_body"]
    for n in ib:
        if isinstance(n, Tag) and n.name == "h2":
            n["id"] = slugify(n.get_text(" "))
    path = f"{DIR}/places.html"
    h = fix_page_refs(html_of(ib), path, resolver, guide_paths, missing)
    h = re.sub(r", (?:p\. )?\(?<a href=\"([^\"]+)\">go to it</a>\)?", r' (<a href="\1">page</a>)', h)
    h = re.sub(r"<p>([^<]*?) — ([^<,]*?) \(<a href=\"([^\"]+)\">page</a>\)</p>",
               r'<p>\1 — <a href="\3">\2</a></p>', h)
    h = re.sub(r"<p>([^<]*?) \(<a href=\"([^\"]+)\">page</a>\)</p>", r'<p><a href="\2">\1</a></p>', h)
    site.add(Page(path=path, title="Index of Places", body=h, part="directory",
                  crumbs=[{"label": "Directory", "href": f"{DIR}/index.html"}], side=dir_side,
                  checked=edition_line))

    # Directory index: intro + tree
    items = []
    for level, label, anc in d["tree"]:
        p = resolver(anc)
        if p and "#" not in p:
            items.append(f'<li class="lvl{level}" style="margin-left:{level * 1.25}rem">'
                         f'<a href="{rel(DIR + "/index.html", p)}">{html.escape(label)}</a></li>')
    intro = fix_page_refs(html_of(d["dir_intro"]), f"{DIR}/index.html", resolver, guide_paths, missing)
    body = (intro + '<p><a href="users-guide.html">User’s Guide</a>: how the directory is arranged, '
            'its sections, and the Sections by Problem table. <a href="places.html">Index of Places</a>: '
            'every county, city, town and village, with its county page.</p>'
            '<h2 id="contents">Statewide, national, area and county pages</h2><ul style="list-style:none;padding:0">'
            + "\n".join(items) + "</ul>")
    site.add(Page(path=f"{DIR}/index.html", title="Directory", body=body, part="directory",
                  side=None, checked=edition_line))

    # ---- Basic Legal Concepts pages
    blc_index_items = []
    for v in b["volumes"]:
        vpath = vol_paths[v["num"]]
        side = {"label": f"Volume {v['num']}: {v['name']}",
                "links": [{"href": vpath, "label": "Volume contents"}] +
                         [{"href": g["path"], "label": g["title"]} for g in v["guides"]]}
        glist = "".join(f'<li><a href="{rel(vpath, g["path"])}">{html.escape(g["title"])}</a></li>'
                        for g in v["guides"])
        vintro = html_of(v["intro"])
        site.add(Page(path=vpath, title=f"Volume {v['num']}: {v['name']}",
                      body=vintro + f"<ul>{glist}</ul>", part="concepts",
                      crumbs=[{"label": "Basic Legal Concepts", "href": f"{BLC}/index.html"}],
                      side=side, checked=edition_line))
        blc_index_items.append(f'<li><a href="volume-{v["num"]:02d}.html">Volume {v["num"]}: '
                               f'{html.escape(v["name"])}</a> ({len(v["guides"])} guides)</li>')
        for g in v["guides"]:
            nb = b["notes"].get(g["title"], [])
            accessed, notes_html, nums = render_notes(nb, b["soup"])
            for n in g["body"]:
                if isinstance(n, Tag):
                    if n.name in ("h4", "h5") and n.has_attr("id"):
                        del n["id"]
                    autolink(n, b["soup"])
            h = html_of(g["body"])
            h = link_note_refs(h, nums)
            h = link_quoted_titles(h, g["path"], guide_paths)
            h = keep_images(h, g["path"])
            notes_soup = BeautifulSoup(notes_html, "lxml")
            autolink(notes_soup, notes_soup)
            notes_html = "".join(str(x) for x in (notes_soup.body or notes_soup).children)
            if nums:
                h += ('<section class="notes" aria-labelledby="notes-h"><h2 id="notes-h">Notes</h2>'
                      + (f"<p><em>{html.escape(accessed)}</em></p>" if accessed else "") + notes_html + "</section>")
            site.add(Page(path=g["path"], title=g["title"], body=h, part="concepts",
                          crumbs=[{"label": "Basic Legal Concepts", "href": f"{BLC}/index.html"},
                                  {"label": f"Volume {v['num']}", "href": vpath}],
                          side=side, checked=accessed or edition_line))

    # Common Forms and Glossary
    for key, title, slug in (("forms", "Common Forms", "common-forms"), ("glossary", "Glossary", "glossary")):
        body_nodes = b[key]
        for n in body_nodes:
            if isinstance(n, Tag):
                if n.name in ("h2", "h3"):
                    n["id"] = slugify(n.get_text(" "))
                autolink(n, b["soup"])
        path = f"{BLC}/{slug}.html"
        h = html_of(body_nodes)
        if key == "forms":
            nb = b["notes"].get("Common Forms", [])
            accessed, notes_html, nums = render_notes(nb, b["soup"])
            h = link_note_refs(h, nums)
            if nums:
                h += '<section class="notes"><h2 id="notes-h">Notes</h2>' + notes_html + "</section>"
        h = link_quoted_titles(h, path, guide_paths)
        site.add(Page(path=path, title=title, body=h, part="concepts",
                      crumbs=[{"label": "Basic Legal Concepts", "href": f"{BLC}/index.html"}],
                      checked=edition_line))
    blc_intro = html_of(b["intro"])
    site.add(Page(path=f"{BLC}/index.html", title="Basic Legal Concepts",
                  body=blc_intro + "<ul>" + "".join(blc_index_items) + "</ul>"
                       '<p><a href="common-forms.html">Common Forms</a> · <a href="glossary.html">Glossary</a></p>',
                  part="concepts", checked=edition_line))

    nn_side = {"label": "Resources for Native Nations",
               "links": [{"href": p, "label": "Introduction" if t == "Introduction" else t} for t, p, _ in nn_pages]
                        + ([{"href": vol17, "label": "Native Nations and the Law (Basic Legal Concepts, Volume 17)"}] if vol17 else [])}
    for t, path, body in nn_pages:
        for n in body:
            if isinstance(n, Tag):
                if n.name in ("h2", "h3"):
                    n["id"] = slugify(n.get_text(" "))
                autolink(n, r_soup)
        h = html_of(body)
        h = link_quoted_titles(h, path, guide_paths)
        h = link_named_refs(h, path, name_map)
        h = keep_images(h, path)
        site.add(Page(path=path, title="Resources for Native Nations" if t == "Introduction" else t,
                      body=h, part="native", side=nn_side,
                      crumbs=[] if t == "Introduction" else [{"label": "Resources for Native Nations", "href": f"{RNN}/index.html"}],
                      checked=checked_line(body) or edition_line))

    # ---- Finder, home, about
    finder_data = finder_json(d, d_book, resolver, problems, section_labels, page_sections)
    site.add(Page(path="finder.html", title="Find pages by place and problem", part="finder",
                  body=finder_page(), checked=edition_line))
    site.add(Page(path="index.html", title=SITE["title"], part="home",
                  body=home_page(d, b), checked=edition_line))
    site.add(Page(path="about.html", title="About this site", part="about",
                  body=about_page(), checked=edition_line))

    site.write()
    import json as _json
    (OUT / "assets" / "finder-data.js").write_text(
        "window.FINDER_DATA = " + _json.dumps(finder_data, ensure_ascii=False) + ";\n", encoding="utf-8")
    img_dir.mkdir(parents=True, exist_ok=True)
    for srcp, name in images.items():
        shutil.copy(srcp, img_dir / name)
    # Report links that did not resolve.
    if missing:
        print(f"{len(missing)} links did not resolve; first 20:", file=sys.stderr)
        for m in missing[:20]:
            print("  ", m, file=sys.stderr)
    print(f"{len(site.pages)} pages, {len(images)} images -> {OUT}")


# --------------------------------------------------------------------------- finder

def parse_problems(ug_nodes, guide_paths) -> list:
    """The Sections by Problem table: each problem, its sections in order, and its guides."""
    out, on = [], False
    cur = None
    for n in ug_nodes:
        if not isinstance(n, Tag):
            continue
        if n.name == "h2":
            on = n.get_text(" ").strip() == "Sections by Problem"
            continue
        if not on or n.name != "p":
            continue
        t = re.sub(r"\s+", " ", n.get_text(" ")).strip()
        strong = n.find("strong")
        if strong and t.startswith(strong.get_text(" ").strip()):
            label = re.sub(r"\s+", " ", strong.get_text(" ")).strip()
            codes = re.findall(r"\b\d\.\d\b", t[len(label):])
            cur = {"label": label, "sections": codes, "alt": [], "guides": []}
            out.append(cur)
        elif cur and t.startswith("or "):
            cur["alt"].append(re.findall(r"\b\d\.\d\b", t))
        elif cur and t.startswith("Read"):
            for em in n.find_all("em"):
                title = em.get_text(" ").strip()
                p = guide_paths.get(norm_title(title))
                cur["guides"].append({"title": title, "href": p})
    return out


def finder_json(d, d_book, resolver, problems, section_labels, page_sections) -> dict:
    counties = {}
    places = []
    for anc, name in d["county_anchor"].items():
        p = d["county_pages"].get(anc)
        short = re.sub(r"^The ", "", name)
        counties[short] = {"href": p, "sections": page_sections.get(p, [])}
        places.append({"label": short, "name": short, "kind": "county", "county": short})
        m = re.match(r"^(.*?) \((.*?)\)$", short)
        if m:
            places.append({"label": m.group(2), "name": m.group(2), "kind": "county", "county": short})
    by_anchor = {anc: re.sub(r"^The ", "", n) for anc, n in d["county_anchor"].items()}
    for name, anc in d["places"]:
        c = by_anchor.get(anc)
        if c:
            places.append({"label": f"{name} ({c})", "name": name, "kind": "place", "county": c})
    sections = {code: {"label": label, "statewide": f"{DIR}/statewide.html#s-{code.replace('.', '-')}",
                       "national": f"{DIR}/national.html#s-{code.replace('.', '-')}"}
                for code, label in section_labels.items()}
    probs = []
    for p in problems:
        codes = list(dict.fromkeys(p["sections"] + [c for alt in p["alt"] for c in alt]))
        probs.append({"label": p["label"], "sections": p["sections"], "alt": p["alt"],
                      "guides": [g for g in p["guides"] if g["href"]]})
    sw, nat = f"{DIR}/statewide.html", f"{DIR}/national.html"
    return {"places": places, "counties": counties, "sections": sections, "problems": probs,
            "statewide": {"href": sw, "sections": page_sections.get(sw, [])},
            "national": {"href": nat, "sections": page_sections.get(nat, [])}}


def finder_page() -> str:
    return f"""
<p>{html.escape(SITE_TEXT['finder_intro'])}</p>
<form class="finder" id="finder">
  <div><label for="place">Place: county, city, town or village</label>
  <input id="place" list="places" autocomplete="off" placeholder="For example: Cortland, or Brooklyn">
  <datalist id="places"></datalist></div>
  <div><label for="issue">Problem</label>
  <select id="issue"><option value="">(any problem)</option></select></div>
  <button type="submit">Show pages</button>
</form>
<div id="finder-results" aria-live="polite"></div>
<noscript><p>The finder needs JavaScript. The <a href="directory/index.html">Directory contents</a> and the
<a href="directory/users-guide.html#sections-by-problem">Sections by Problem</a> table lead to the same pages.</p></noscript>
<script src="assets/finder-data.js"></script>
<script src="assets/finder.js"></script>
"""


def home_page(d, b) -> str:
    intro = next((p for p in d["users_guide"] if isinstance(p, Tag) and p.name == "p"), None)
    return f"""
<p>Free legal help, court help and funds that pay for a lawyer, bail or other costs, for every county
of New York State, with plain-language guides to the law. Edition {html.escape(SITE['edition'])}.</p>
<div class="cards">
 <div class="card"><h2><a href="finder.html">Find pages by place and problem</a></h2>
  <p>A county, city, town or village, and a kind of problem, lead to the county page, the sections to look in and the guides on that problem.</p></div>
 <div class="card"><h2><a href="directory/index.html">Directory</a></h2>
  <p>Statewide and national programs, then each area and each of the 62 counties, in fourteen sections from courts to crisis hotlines.</p></div>
 <div class="card"><h2><a href="concepts/index.html">Basic Legal Concepts</a></h2>
  <p>Short explanations of common legal problems, in 19 volumes, with the source for each point, a Glossary and Common Forms.</p></div>
 <div class="card"><h2><a href="native-nations/index.html">Resources for Native Nations</a></h2>
  <p>Legal help and government programs for all Native nations, and a section for each Nation in New York.</p></div>
</div>
"""


def about_page() -> str:
    return f"""
<p>This site presents the NYS Free Legal Help &amp; Defense Funds Directory and its two companion resources,
Basic Legal Concepts and Resources for Native Nations, edition {html.escape(SITE['edition'])}.
The pages are made directly from the text of that edition.</p>
<h2>What this site is</h2>
<p>{html.escape(SITE['footer'][0])}</p>
<p>{html.escape(SITE_TEXT['ai_note'])}</p>
<h2>Dates</h2>
<p>Each directory entry ends with the date its details were last compared with the organization’s own website
or an official page. Each guide gives the date its sources were last accessed. Programs, phone numbers and laws
change; an entry marked “Unverified: call first” has not yet been confirmed with the organization.</p>
<h2>Reuse</h2>
<p>The text is available under the Creative Commons Attribution 4.0 International license (CC BY 4.0).
The code that builds the site is available under the MIT License.</p>
"""


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "source"
    build(src)
