"""Build the GitHub Pages site in docs/ from the book's Word files in source/.

Usage: python3 tools/build_site.py [source_dir]

source_dir holds the three folders of one build ("1 Directory", "2 Basic Legal Concepts",
"3 Resources for Native Nations"). The site text comes only from those files; the few
lines the site adds of its own are in SITE_TEXT below.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
import tempfile
import unicodedata
from pathlib import Path

from PIL import Image
from bs4 import BeautifulSoup, NavigableString, Tag

sys.path.insert(0, str(Path(__file__).resolve().parent))
from convert import (autolink, checked_dates, docx_to_soup, fmt_date, html_of,  # noqa: E402
                     split_by, top_nodes)
from search_index import records as search_records  # noqa: E402
from sitekit import OUT, REPO, SITE, Page, Site, slugify  # noqa: E402
from downloads import Downloads, table as files_table  # noqa: E402
import start_page  # noqa: E402
from concepts_book import guide_mark  # noqa: E402
import users_guide  # noqa: E402

SITE_TEXT = {
    # The short form is in every page's footer; the full note is on the About page.
    "ai_note": "The guides in Basic Legal Concepts were researched, written and reviewed with "
               "artificial intelligence (AI) tools, and no lawyer has reviewed them in full. "
               "AI tools also helped research and confirm the directory entries.",
    "ai_note_full": "The guides in Basic Legal Concepts were researched and written with artificial "
                    "intelligence (AI) tools, from the sources named in each guide’s notes. AI tools "
                    "then reviewed the guides several times, for accuracy, clarity, usefulness, language "
                    "and scope. No lawyer has reviewed the guides in full. The directory entries were "
                    "found and checked with the help of the same tools, and each entry gives the date "
                    "its details were last checked.",
    "nnl_copy": "On this site, the copy of this volume in Resources for Native Nations is the same set of "
                "pages as in Basic Legal Concepts:",
    "finder_intro": "The finder points to the pages of this directory for a place in New York State "
                    "and a kind of problem: the county page, the directory sections to look in, in "
                    "the order the directory gives them, and the Basic Legal Concepts guides on that "
                    "problem. A place alone, or a problem alone, is enough for a result, and step 1 can add "
                    "pages from Resources for Native Nations. It does not decide anything about a "
                    "person's situation.",
    "finder_place": "For help with a court case, the directory uses the page for the county where the court "
                    "is, which may not be the county where the person lives. The list shows the 62 counties; "
                    "cities, towns and villages appear as letters are typed. More than one place can be "
                    "chosen, for a case or problem that reaches into several counties.",
    "finder_topics": "The topics are the volumes of Basic Legal Concepts. Each topic opens a short list of "
                     "problems from the directory's Sections by Problem table, and more than one problem can "
                     "be checked. More than one topic can be open at a time.",
    # Credit line on the About page (wording approved December 16, 2026). The first sentence is set in bold.
    "credit": ["Compiled by Ius Omnibus.",
               "The compiler holds a bachelor’s degree in paralegal studies. The compiler is not a lawyer, "
               "and this site is legal information, not legal advice."],
    # Privacy and safety note on the About page (wording approved December 15, 2026).
    "privacy": [
        "This site asks for no name and no account, sets no cookies and does not track readers. What a reader "
        "types in the search or on the Where Do I Start? page stays in the reader’s own browser and is not sent to the "
        "site. The choices made in the finder are not sent either, but when a page or booklet is opened, the browser "
        "asks GitHub for the files it needs, such as those for a county or a guide. The page’s address does not show the "
        "choices, so the browser’s list of pages does not normally hold them. A link made with a “Copy a link” button "
        "does hold them, and so does a finder link opened in a new tab. Anyone who has such a link can see the choices, "
        "and a browser that opens it may keep the whole link in its list.",
        "The site is hosted on GitHub Pages. GitHub records the internet (IP) address of each visitor for security "
        "purposes, as it does for every site it hosts. A link to another organization opens that organization’s "
        "own website, which has its own privacy practices.",
        "A browser keeps its own list of the pages opened on a phone or computer. The Quick exit button on every "
        "page, or the Esc key, leaves this site at once and opens a weather page. It does not remove the pages from that "
        "list, which can show the name of a county or a guide. It does not close other tabs or delete downloaded files. "
        "A private or incognito window keeps no list once it is closed, but someone who watches the phone, computer or "
        "internet connection may still see what was opened.",
    ],
    "booklet_intro": "This page joins the booklet into one, so that it prints at once: the directory pages, cut "
                     "down to the sections the choices in the finder call for, and, where chosen, the guides in full.",
    # Every county page has this line, the same on each, so that the site draws no borders.
    "county_native": "For Native people and families, on or off Nation land: {}, in Resources for Native Nations.",
    "finder_nations": "Resources for Native Nations has one page, For All Native Nations, with help and programs "
                      "available to all Native nations and Native people. Under it are a page for each of the "
                      "Nations named in New York’s Indian Law, then Nations and Peoples with Homelands in New York, "
                      "a page about the others, and after it a page for each of those that has an office listed. "
                      "For All Native Nations can be checked by itself. Each of the other pages checked adds "
                      "itself and For All Native Nations to the results and the booklet, ahead of the other "
                      "pages. Any of these boxes can be checked with a county or without one.",
    # The files of the edition (wording written for the site, December 17, 2026).
    "downloads_home": "The Directory, Basic Legal Concepts and Resources for Native Nations, and each county file "
                      "and volume, can be downloaded as PDF, Word and OpenDocument files.",
    "downloads_intro": "Every part of the edition of {edition} is here as a file, in three formats: PDF, Word (.docx) "
                       "and OpenDocument (.odt), which LibreOffice and other free programs open. Each county page, "
                       "Statewide, National Services, the User’s Guide, each volume of Basic Legal Concepts and the "
                       "contents page of each resource also ends with its own files.",
    "downloads_odt": "The PDF and Word files are the edition’s own. The OpenDocument files were made from the Word "
                     "files and have the same text. A page break can fall in a different place in them, and the page "
                     "numbers they refer to follow the page breaks.",
    "downloads_site_text": "The files hold the edition as it was built. The cards on the Where Do I Start? page "
                           "and the About page are on this site only and are not in the files.",
    "downloads_counties": "A county file holds every program for that county written out, as its page on this site "
                          "does. In the whole Directory, a program that serves several counties appears once, under its area.",
    "finder_kinds": "The directory sorts its sections into four kinds of help, and Basic Legal Concepts holds "
                    "the guides. All five are included unless a box is unchecked.",
}

DIR, BLC, RNN = "directory", "concepts", "native-nations"
HOMELANDS = "Nations and Peoples with Homelands in New York"  # its "###" entries each get a page
WHERE_TO_TURN = "for-all-native-nations.html#where-to-turn"
# Directory entries that "Where to Turn" names, by page and reference number: there each name becomes a link to the entry.
WHERE_ENTRIES = {"New York Indian Council": ("new-york-city", "RES-1625"),
                 "Lockport Service Unit": ("niagara-county", "RES-1626"),
                 "Native American Community Services": ("erie-county", "RES-1624"),
                 "American Indian Community House": ("new-york-city", "RES-1623")}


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


def sources_line(nodes) -> str:
    """For a history with no entries: when its sources were read, which can be after the edition's date."""
    m = re.search(r"Sources, read in ([A-Z][a-z]+ \d{4}):", text_of(nodes))
    return f"The sources for this page were read in {m[1]}." if m else ""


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


def mark_entries(nodes, soup) -> list:
    """Give each directory entry a box and an id per reference number. Returns the new node list."""
    def starts_with_name(p):
        first = next((c for c in p.contents if not (isinstance(c, str) and not c.strip())), None)
        return isinstance(first, Tag) and first.name == "strong"

    out = []
    for n in nodes:
        if not isinstance(n, Tag):
            out.append(n)
            continue
        for p in ([n] if n.name == "p" else n.find_all("p")):
            m = ENTRY_REF_RE.search(p.get_text())
            if not m:
                continue
            refs = m.group(1).split("; ")
            box = p
            prev = out[-1] if out else None
            if (p is n and not starts_with_name(p) and isinstance(prev, Tag) and prev.name == "p"
                    and starts_with_name(prev) and not ENTRY_REF_RE.search(prev.get_text())):
                # The name is in its own paragraph: put both in one box.
                box = soup.new_tag("div")
                out.pop()
                box.append(prev.extract())
                box.append(p.extract())
                n = box
            box["class"] = box.get("class", []) + ["entry"]
            box["id"] = "e" + refs[0].replace("-", "")
            for extra in refs[1:]:
                box.insert(0, soup.new_tag("span", id="e" + extra.replace("-", "")))
        out.append(n)
    return out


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


# --------------------------------------------------------------------------- reading aids

PHONE_RE = re.compile(r"(?<![\w(-])(?:\((\d{3})\) |1-(\d{3})-)(\d{3})-(\d{4})(?![\d-])")


def link_phones(h: str) -> str:
    """Make each ten-digit phone number a tel: link, so a phone can call it with one tap."""
    def number(m):
        digits = (m.group(1) or m.group(2)) + m.group(3) + m.group(4)
        return f'<a href="tel:+1{digits}">{m.group(0)}</a>'

    parts = re.split(r"(<a\b.*?</a>|<script\b.*?</script>|<[^>]+>)", h, flags=re.S)
    return "".join(part if part.startswith("<") else PHONE_RE.sub(number, part) for part in parts)


COURTHOUSE_RE = re.compile(r"<p>\s*<strong>Courthouse:.*?</strong>\s*</p>", re.S)


def entry_headings(nodes: list, soup) -> list:
    """Make each entry's name a heading under its section, so a screen reader can move from entry to entry.

    An entry marked with a triangle belongs to the entry or the courthouse line above it; its heading
    is one level lower.
    """
    level, parent = 2, False

    def convert(box, lvl, has_parent=False):
        first = box.find("p") if box.name == "div" else box
        name = next((c for c in first.contents if not (isinstance(c, str) and not c.strip())), None)
        if not (isinstance(name, Tag) and name.name == "strong"):
            return box, False
        sub = name.get_text().lstrip().startswith("▸")
        head = soup.new_tag(f"h{min(lvl + (1 if sub and has_parent else 0), 6)}")
        for c in list(name.contents):
            head.append(c.extract())
        if sub:
            text = head.find(string=re.compile("▸"))
            mark = soup.new_tag("span", attrs={"aria-hidden": "true"})
            mark.string = "▸ "
            text.replace_with(mark, NavigableString(str(text).lstrip().lstrip("▸").lstrip()))
        name.extract()
        while first.contents and ((isinstance(first.contents[0], str) and not first.contents[0].strip())
                                  or (isinstance(first.contents[0], Tag) and first.contents[0].name == "br")):
            first.contents[0].extract()
        if box.name == "div":
            first.replace_with(head) if not first.contents else first.insert_before(head)
            return box, sub
        new = soup.new_tag("div", attrs={k: box[k] for k in ("class", "id") if box.get(k)})
        for sp in [c for c in box.contents if isinstance(c, Tag) and c.name == "span" and c.get("id") and not c.contents]:
            new.append(sp.extract())
        new.append(head)
        for k in ("class", "id"):
            if k in box.attrs:
                del box[k]
        if box.contents:
            if box.parent is not None:
                box.replace_with(new)
            new.append(box)
        elif box.parent is not None:
            box.replace_with(new)
        return new, sub

    out = []
    for n in nodes:
        if isinstance(n, Tag):
            if re.fullmatch(r"h[1-6]", n.name):
                level, parent = int(n.name[1]), False
            elif n.name == "p" and COURTHOUSE_RE.fullmatch(str(n).strip()):
                # A courthouse line names the building; the courts marked with a triangle under it sit there.
                head = soup.new_tag(f"h{min(level + 1, 6)}", attrs={"class": "courthouse"})
                for c in list(n.strong.contents):
                    head.append(c.extract())
                if n.parent is not None:
                    n.replace_with(head)
                n, parent = head, True
            elif "entry" in (n.get("class") or []):
                n, sub = convert(n, level + 1, parent)
                parent = True
            else:
                for box in n.select(".entry"):
                    convert(box, level + 1)
        out.append(n)
    return out


def nested_list(items: list, here: str) -> str:
    """A nested list from (level, label, path) rows, so the levels are real and not only indents."""
    root: list = []
    stack = [(-1, root)]
    for level, label, path in items:
        node = (label, path, [])
        while stack[-1][0] >= level:
            stack.pop()
        stack[-1][1].append(node)
        stack.append((level, node[2]))

    def render(nodes):
        if not nodes:
            return ""
        return "<ul>" + "".join(f'<li><a href="{rel(here, path)}">{html.escape(label)}</a>{render(kids)}</li>'
                                for label, path, kids in nodes) + "</ul>"
    return render(root)


def side_tree(items: list) -> list:
    """(level, label, path) rows as nested {"href", "label", "children"} items for the side list."""
    root: list = []
    stack = [(-1, root)]
    for level, label, path in items:
        node = {"href": path, "label": label, "children": []}
        while stack[-1][0] >= level:
            stack.pop()
        stack[-1][1].append(node)
        stack.append((level, node["children"]))
    return root


# --------------------------------------------------------------------------- county files

SEE_ALSO_FILE = re.compile(r"^See also (.+?) under (Statewide|National Services Available in NYS) in the "
                           r"(?:Statewide|National Services) file\.$")
IN_THIS_FILE = re.compile(r"^In this file: (Sections [\d. to]+)\. Separate files in the set: (.+)$")
PLACE_KINDS = {"Cities": "city", "Towns": "town", "Villages": "village"}


def county_files(folder: Path, tmp: Path) -> dict:
    """The county files of the build, each with every resource for the county written out.

    Returns page title -> {"soup", "body" (the nodes after the title), "places" [(name, kind)]}.
    """
    out = {}
    for f in sorted(folder.glob("*.docx")):
        soup = docx_to_soup(f, tmp / ("c-" + slugify(f.stem)))
        nodes = top_nodes(soup)
        at = next(i for i, n in enumerate(nodes) if isinstance(n, Tag) and n.name == "h1")
        places, on = [], False
        for n in nodes[at + 1:]:
            if not isinstance(n, Tag):
                continue
            if n.name == "h2":
                on = n.get_text(" ").strip() == "Places in this county"
            elif on and n.name == "p":
                m = re.match(r"^(Cities|Towns|Villages): (.*?)\.?$", re.sub(r"\s+", " ", n.get_text(" ")).strip())
                if m:
                    places += [(x.strip(), PLACE_KINDS[m.group(1)]) for x in m.group(2).split(", ") if x.strip()]
        out[nodes[at].get_text(" ").strip()] = {"soup": soup, "body": nodes[at + 1:], "places": places, "stem": f.stem}
    return out


def native_line(here: str) -> str:
    """The line on each county's and region's page that points to help for Native people."""
    native = "".join(f'<a href="{rel(here, f"{RNN}/{to}")}">{name}</a>{after}' for to, name, after in (
        (WHERE_TO_TURN, "Where to Turn", " and "), (f"{slugify(HOMELANDS)}.html", HOMELANDS, "")))
    return f"<p>{SITE_TEXT['county_native'].format(native)}</p>"


def where_to_turn(h: str, here: str) -> str:
    """A guide's words "For All Native Nations: Where to Turn" become a link."""
    return h.replace("For All Native Nations: Where to Turn",
                     f'<a href="{rel(here, f"{RNN}/{WHERE_TO_TURN}")}">For All Native Nations: Where to Turn</a>')


def link_short_codes(h: str) -> str:
    """911, 988 and the like on the pages for Native Nations: one tap calls, or opens a message to a number to text."""
    h = re.sub(r"\bcall or text (988)\b", r'<a href="tel:\1">call</a> or <a href="sms:\1">text</a> \1', h)
    h = re.sub(r"\b(call |or )(911)\b", r'\1<a href="tel:\2">\2</a>', h)
    h = re.sub(r"\b(text NATIVE to )(741741)\b", r'\1<a href="sms:\2">\2</a>', h)
    h = re.sub(r"\b(2-1-1)(?= can)", r'<a href="tel:211">\1</a>', h)
    return re.sub(r'(?<!call or )\btext <a href="tel:', 'text <a href="sms:', h)


def county_body(cf: dict, here: str) -> list:
    """A county file's text as a site page: its "see the Statewide file" lines become links."""
    soup, out, code = cf["soup"], [], None
    pages = {"Statewide": f"{DIR}/statewide.html", "National Services Available in NYS": f"{DIR}/national.html"}
    separate = {"Statewide": f"{DIR}/statewide.html", "National Services": f"{DIR}/national.html",
                "Resources for Native Nations": f"{RNN}/index.html", "User’s Guide": UG,
                "Basic Legal Concepts": f"{BLC}/index.html", "Common Forms": f"{BLC}/common-forms.html",
                "Glossary": f"{BLC}/glossary.html"}

    def fragment(markup: str) -> Tag:
        return BeautifulSoup(markup, "lxml").body.contents[0]

    for n in cf["body"]:
        if isinstance(n, Tag) and n.name == "h2":
            code = section_code(n.get_text(" ").strip())
        elif isinstance(n, Tag) and n.name == "p":
            t = re.sub(r"\s+", " ", n.get_text(" ")).strip()
            m = SEE_ALSO_FILE.match(t)
            if m and code:
                target = pages[m.group(2)] + "#s-" + code.replace(".", "-")
                n = fragment(f'<p><em>See also</em> {html.escape(m.group(1))} under '
                             f'<a href="{rel(here, target)}">{html.escape(m.group(2))}</a>.</p>')
            m = IN_THIS_FILE.match(t)
            if m:
                rest = html.escape(m.group(2), quote=False)
                for name in sorted(separate, key=len, reverse=True):
                    rest = re.sub(rf"(?<![\w>]){re.escape(html.escape(name, quote=False))}(?![\w<])",
                                  f'<a href="{rel(here, separate[name])}">{html.escape(name, quote=False)}</a>',
                                  rest, count=1)
                n = fragment(f"<p>On this page: {html.escape(m.group(1))}. Separate pages: {rest}</p>")
                out.append(n)
                n = fragment(native_line(here))
        out.append(n)
    return out


def county_links(h: str, here: str, name_map: dict) -> str:
    """Link the page names a county file gives in plain words: areas, neighbors, sections."""
    def names(m, sep):
        parts = []
        for part in m.group(2).split(sep):
            key = part.strip()
            target = name_map.get(key) or name_map.get(key + " County")
            parts.append(f'<a href="{rel(here, target)}">{key}</a>' if target and target != here else key)
        return m.group(1) + sep.join(parts) + m.group(3)

    h = re.sub(r"(<p>Also part of: )(.*?)(</p>)", lambda m: names(m, " · "), h)
    h = re.sub(r"(<p>Neighboring counties: )(.*?)(</p>)", lambda m: names(m, ", "), h)
    counties = sorted((k for k, v in name_map.items() if k.endswith(" County")), key=len, reverse=True)
    alt = "|".join(re.escape(k) for k in counties)

    def other_county(m):
        target = name_map[m.group(1)] + f"#s-{m.group(3)}-{m.group(4)}"
        return f'<a href="{rel(here, target)}">{m.group(1)}, {m.group(2)}</a>'

    h = re.sub(rf"(?<!\w)({alt}), (Section (\d)\.(\d))", other_county, h)
    return re.sub(r"\b([Ss]ee |New York City pages, )(Section (\d)\.(\d)(?: \([^()<]*\))?)",
                  r'\1<a href="#s-\3-\4">\2</a>', h)


# --------------------------------------------------------------------------- page references

PAGE_REF_NAMED = re.compile(
    r"([A-Z0-9][\w’'.&–\- ]*?(?: \([^()<]*\))?) \(p\. <a href=\"#([\w-]+)\">\d+</a>\)")
PAGE_REF_PHRASE = re.compile(
    r"((?:Section \d\.\d(?: \([^()<]*\))?)|(?:the User’s Guide)|(?:[A-Z](?:(?!\. )[\w’'.&– ])*?\([^()<]*\))),? p\. <a href=\"#([\w-]+)\">\d+</a>")
PAGE_REF_QUOTED = re.compile(r"“([^”<]+?)(,?)” \(p\. <a href=\"#([\w-]+)\">\d+</a>\)")
PAGE_REF_COMMA = re.compile(
    r"([A-Z][\w’'.&– ]*?(?: \([^()<]*\))?), p\. <a href=\"#([\w-]+)\">\d+</a>")
PAGE_REF_UNDER = re.compile(r"under ([^,<>]+?), p\. <a href=\"#([\w-]+)\">\d+</a>")
PAGE_REF_LEFT = re.compile(r"(,? )?\(?p\. <a href=\"#([\w-]+)\">\d+</a>\)?")
BLC_REF = re.compile(r"<em>([^<]+?)</em>( \(Volume \d+\))")
QUOTED_TITLE = re.compile(r"“([^”<]{4,90}?)([,.]?)”")


def resolve_anchor(a_id: str, anchors: dict, entries: dict, county_by_code: dict, area_by_code: dict) -> str | None:
    if a_id in anchors:
        return anchors[a_id]
    m = re.match(r"^e([A-Z]+\d+)(.*)$", a_id)
    if m:
        ref, rest = m.groups()
        page = None
        if rest in area_by_code:
            page = area_by_code[rest]
        elif rest.startswith("c") and rest[1:] in county_by_code:
            page = county_by_code[rest[1:]]
        elif rest[:1].islower():  # a reference number with a letter, such as ORG-0001a
            ref, rest = ref + rest[0], rest[1:]
            if rest in area_by_code:
                page = area_by_code[rest]
            elif rest.startswith("c") and rest[1:] in county_by_code:
                page = county_by_code[rest[1:]]
        if page is None and not rest:
            pages = entries.get(ref, [])
            page = pages[0] if pages else None
        if page and page in entries.get(ref, []):
            return f"{page}#e{ref}"
        return page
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
        return "\x00" + rel(here, t)  # marked as done, so the last pass leaves it alone

    def named(m):
        url = target(m.group(2))
        if url is None:
            return m.group(1)
        name = m.group(1)
        lead = ""
        for pre in ("See ", "see "):
            if name.startswith(pre):
                lead, name = pre, name[len(pre):]
        dest = resolver(m.group(2)) or ""
        dest_title = titles.get(dest.partition("#")[0], "") if "#" not in dest else ""
        if dest_title and " " not in name.strip() and name.strip().lower() not in dest_title.lower():
            return f'{lead}{name} (<a href="{url}">{dest_title}</a>)'
        return f'{lead}<a href="{url}">{name}</a>'

    def under(m):
        url = target(m.group(2))
        return f'under <a href="{url}">{m.group(1)}</a>' if url is not None else f"under {m.group(1)}"

    def left(m):
        url = target(m.group(2))
        lead = m.group(1) or ""
        return f'{lead}(<a href="{url}">link</a>)' if url is not None else ""

    def quoted(m):
        url = target(m.group(3))
        if url is None:
            return f"“{m.group(1)}{m.group(2)}”"
        return f'“<a href="{url}">{m.group(1)}</a>{m.group(2)}”'

    # "…National Services Available in NYS, right after the Statewide pages (p. 61)": the page number is the
    # named page's, so the link goes on that name, not on the words next to the number.
    if titles:
        alt = "|".join(re.escape(html.escape(t, quote=False)) for t in sorted(set(titles.values()), key=len, reverse=True))

        def earlier(m):
            dest = resolver(m.group(3))
            if not dest or "#" in dest or titles.get(dest) != html.unescape(m.group(1)):
                return m.group(0)
            return f'<a href="\x00{rel(here, dest)}">{m.group(1)}</a>{m.group(2)}'

        h = re.sub(rf'(?<!\w)({alt})([^<>]{{1,80}}?) \(p\. <a href="#([\w-]+)">\d+</a>\)', earlier, h)
    h = PAGE_REF_QUOTED.sub(quoted, h)
    h = PAGE_REF_NAMED.sub(named, h)
    h = PAGE_REF_PHRASE.sub(named, h)
    h = PAGE_REF_UNDER.sub(under, h)
    h = PAGE_REF_COMMA.sub(named, h)
    h = PAGE_REF_LEFT.sub(left, h)

    def blc(m):
        p = guide_paths.get(norm_title(m.group(1)))
        if not p:
            return m.group(0)
        return f'<a href="{rel(here, p)}"><em>{m.group(1)}</em></a>{m.group(2) or ""}'

    h = BLC_REF.sub(blc, h)
    # Any other internal link to the old book anchors.
    def other(m):
        if re.match(r"^s-\d-\d$", m.group(1)):  # the site's own section anchors
            return m.group(0)
        url = target(m.group(1))
        return f'href="{url}"' if url is not None else 'href="#"'

    h = re.sub(r'href="#([\w-]+)"', other, h)
    return h.replace("\x00", "")


def link_named_refs(h: str, here: str, name_map: dict) -> str:
    """Turn "Name (p. 12)" and "Name, p. 12" for a known page name into a link, dropping the page number."""
    if not name_map:
        return h
    keys = sorted(name_map, key=len, reverse=True)
    alt = "|".join(re.escape(k) for k in keys)

    def paren(m):
        return f'<a href="{rel(here, name_map[m.group(1)])}">{m.group(1)}</a>'

    h = re.sub(rf"(?<!\w)({alt}) \(pp?\. \d+(?:–\d+)?\)", paren, h)
    h = re.sub(rf"(?<!\w)({alt}), pp?\. \d+(?:–\d+)?", paren, h)
    h = re.sub(rf"(?<!\w)({alt}) \(Directory, pp?\. \d+(?:–\d+)?\)",
               lambda m: paren(m) + " (Directory)", h)
    # Book names with a page number: keep the name, drop the number.
    h = re.sub(r"(Basic Legal Concepts|Resources for Native Nations|the Directory|Directory), pp?\. \d+(?:–\d+)?", r"\1", h)
    return h


SECTION_NAMES = ["1.1 Courts", "1.2 Court Services", "2.1 Civil Legal Help", "2.2 Criminal and Family Court",
                 "2.3 Law School Clinics", "2.4 Specialized Legal Help", "2.5 Financial Assistance",
                 "3.1 Legal Hotlines", "3.2 Guides &amp; Websites", "4.1 Government Offices", "4.2 Crisis Hotlines",
                 "4.3 Community Support", "4.4 Support for Adjacent Issues", "4.5 Adjacent Financial Assistance"]
UG = f"{DIR}/users-guide.html"


def link_section_refs(h: str, here: str) -> str:
    """In a "Related Directory Sections:" line, link each section to its description in the User's Guide."""
    alt = "|".join(re.escape(n) for n in sorted(SECTION_NAMES, key=len, reverse=True))

    def line(m):
        def one(mm):
            code = mm.group(1)[:3]
            return f'<a href="{rel(here, UG + "#s-" + code.replace(".", "-"))}">{mm.group(1)}</a>'
        return re.sub(rf"({alt})", one, m.group(0))

    return re.sub(r"<p>Related Directory Sections:.*?</p>", line, h, flags=re.S)


def link_guide_mentions(h: str, here: str, guide_paths: dict) -> str:
    """ "Title, Basic Legal Concepts" with a known guide title becomes a link."""
    def sub(m):
        p = guide_paths.get(norm_title(html.unescape(m.group(1))))
        if not p:
            return m.group(0)
        return f'<a href="{rel(here, p)}">{m.group(1)}</a>, Basic Legal Concepts'
    return re.sub(r"(?<![\w>])([A-Z][^(),;<>]{3,80}), Basic Legal Concepts", sub, h)


def subheadings(h: str, tag: str) -> str:
    """A paragraph that is only bold text is a subheading in the book: make it a real heading with an id."""
    used = set()

    def sub(m):
        inner = m.group(1)
        if "<strong>" in inner:
            return m.group(0)
        sid = slugify(html.unescape(re.sub(r"<[^>]+>", "", inner)))[:60] or "part"
        base, i = sid, 2
        while sid in used:
            sid, i = f"{base}-{i}", i + 1
        used.add(sid)
        return f'<{tag} id="{sid}">{inner}</{tag}>'

    return re.sub(r"<p><strong>(.*?)</strong></p>", sub, h)


def glossary_ids(h: str) -> str:
    """Give each Glossary entry an id, and link "See X" to the entry it names."""
    ids, alias = {}, {}

    def entry(m):
        term = re.sub(r"<[^>]+>", "", m.group(1)).rstrip(":").strip()
        gid = "g-" + slugify(html.unescape(term))
        while gid in ids.values():
            gid += "-2"
        key = norm_title(html.unescape(term))
        ids[key] = gid
        for part in key.split(" / "):  # "Assigned counsel / 18-B", "Veto (pocket veto)"
            alias.setdefault(part.strip(), gid)
            alias.setdefault(re.sub(r"\s*\(.*?\)", "", part).strip(), gid)
        return f'<p id="{gid}"><strong>{m.group(1)}</strong>'

    h = re.sub(r"<p><strong>(.*?)</strong>", entry, h)

    def see(m):
        key = norm_title(html.unescape(m.group(2)))
        gid = ids.get(key) or alias.get(key)
        return f'{m.group(1)}<a href="#{gid}"><em>{m.group(2)}</em></a>' if gid else m.group(0)

    return re.sub(r"(See (?:also )?|; |, | and )<em>([^<]+)</em>", see, h)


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
    # Notes, by volume number and guide title. Each volume's notes are numbered from 1.
    notes = {}
    forms_notes = []
    for nhead, nbody in split_by(parts["Notes"], "h2"):
        if nhead is None:
            continue
        m = re.match(r"Notes to Volume (\d+):", nhead.get_text(" ").strip())
        for ghead, gbody in split_by(nbody, "h3"):
            if ghead is None:
                continue
            if m:
                notes.setdefault((int(m.group(1)), ghead.get_text(" ").strip()), []).append(gbody)
            else:
                forms_notes.append(gbody)
    return {"soup": soup, "front": groups[0][1], "intro": intro, "volumes": volumes,
            "notes": notes, "forms_notes": forms_notes, "forms": parts["Common Forms"],
            "glossary": parts["Glossary"], "notes_intro": split_by(parts["Notes"], "h2")[0][1]}


NOTE_P_RE = re.compile(r"^\s*(\d+)\\?\.\s")


def render_notes(note_bodies, soup, vol) -> tuple[str, str, set]:
    """Return (accessed line, notes HTML, set of note numbers). `vol` is the volume's number, or "f" for
    Common Forms: it goes into each note's id, since every volume's notes are numbered from 1."""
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
                items.append(f'<li id="n-{vol}-{num}" value="{num}">{inner} <a href="#r-{vol}-{num}" class="back" aria-label="Back to the text of note {num}">↩</a></li>')
            elif n.name == "ol":
                start = int(n.get("start", 1))
                for i, li in enumerate(n.find_all("li", recursive=False)):
                    num = start + i
                    nums.add(num)
                    items.append(f'<li id="n-{vol}-{num}" value="{num}">{li.decode_contents()}</li>')
            else:
                items.append(f"<li class='plain'>{n.decode_contents() if n.name == 'p' else str(n)}</li>")
    return accessed, "<ol>\n" + "\n".join(items) + "\n</ol>", nums


def link_supra(h: str, here: str, vol, note_pages: dict) -> str:
    """Link "supra note 4" and "supra Volume 2, note 4" in a note to the note it names."""
    def sub(m):
        key = (int(m.group(3)) if m.group(3) else vol, int(m.group(4)))
        page = note_pages.get(key)
        return f'{m.group(1)}<a href="{rel(here, f"{page}#n-{key[0]}-{key[1]}")}">{m.group(2)}</a>' if page else m.group(0)
    return re.sub(r"(supra(?:</em>)? )((?:Volume (\d+), )?note (\d+))", sub, h)


def link_note_refs(h: str, nums: set, vol) -> str:
    seen = set()

    def sub(m):
        n = int(m.group(1))
        if n not in nums:
            return m.group(0)
        if n in seen:  # a note cited twice: only the first place gets the id the note links back to
            return f'<sup><a href="#n-{vol}-{n}" aria-label="Note {n}">{n}</a></sup>'
        seen.add(n)
        return f'<sup><a href="#n-{vol}-{n}" id="r-{vol}-{n}" aria-label="Note {n}">{n}</a></sup>'
    return re.sub(r"<sup>(\d+)</sup>", sub, h)


# --------------------------------------------------------------------------- build

def build(src: Path) -> None:
    site = Site()
    tmp = Path(tempfile.mkdtemp())
    dl = Downloads(src)
    # The edition's files, for the Downloads page: (name, files) for each part.
    dl_dir, dl_counties, dl_blc = [], [], []
    missing: list = []

    d_book, d = directory_book(src / "1 Directory" / "Directory.docx", tmp / "dmedia")
    cfiles = county_files(src / "1 Directory" / "Counties", tmp / "cmedia")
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
    sizes: dict[str, tuple] = {}

    def keep_images(h: str, here: str) -> str:
        def sub(m):
            src_path = Path(m.group(1))
            if not src_path.exists():
                return m.group(0)
            name = images.setdefault(str(src_path), f"{len(images):03d}{src_path.suffix}")
            if str(src_path) not in sizes:
                with Image.open(src_path) as im:
                    sizes[str(src_path)] = im.size
            w, hgt = sizes[str(src_path)]
            return f'src="{rel(here, "img/" + name)}" width="{w}" height="{hgt}"'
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
    # County pages come from the county files, where each county's resources are written out in full.
    book_entries = {ref: list(paths) for ref, paths in entries.items()}  # where the one-volume book puts each entry
    repeated: set = set()  # (page, entry id) pairs that repeat an entry kept elsewhere; search lists it once
    for pg in d["pages"]:
        if pg["kind"] != "county":
            continue
        cf = cfiles.get(pg["h1"])
        if cf is None:
            raise SystemExit(f"no county file for {pg['h1']}")
        pg["county_file"] = cf
        for ref in ENTRY_REF_RE.findall(text_of(cf["body"])):
            ids = [r_.replace("-", "") for r_ in ref.split("; ")]
            for r_ in ids:
                if pg["path"] not in entries.setdefault(r_, []):
                    entries[r_].append(pg["path"])
            if pg["path"] not in book_entries.get(ids[0], [pg["path"]]):
                repeated.add((pg["path"], "e" + ids[0]))
    county_by_code = {a[1:]: p for a, p in d["county_pages"].items()}
    area_by_code = {a[1:]: p for a, p in d["area_pages"].items()}

    def resolver(a_id):
        return resolve_anchor(a_id, d_book.anchor, entries, county_by_code, area_by_code)

    # ---- Resources for Native Nations
    rgroups = split_by(top_nodes(r_soup), "h1")
    nn_pages = []
    home_heads: dict[str, Tag] = {}
    nnl_volume = next((v for v in b["volumes"] if v["name"] == "Native Nations and the Law"), None)
    for head, body in rgroups:
        if head is None:
            continue
        t = head.get_text(" ").strip()
        if t in ("Resources for Native Nations", "Notes"):
            continue
        if t == "Native Nations and the Law":
            continue  # the same text as that volume of Basic Legal Concepts; a contents page stands for the copy
        path = f"{RNN}/index.html" if t == "Introduction" else f"{RNN}/{slugify(t)}.html"
        if t != HOMELANDS:
            nn_pages.append((t, path, body))
            continue
        # This section's own page has its introduction, its list and any text a region opens with; each nation or
        # people in it has a page.
        front, inside = [], []
        for region, rbody in split_by(body, "h2"):
            for i, (h3, ebody) in enumerate(split_by(rbody, "h3")):
                if h3 is not None:
                    inside.append((h3.get_text(" ").strip(), h3, ebody))
                elif ebody:
                    front += ([region] if region is not None else []) + ebody
        nn_pages.append((t, path, front))
        for name, h3, ebody in inside:
            plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().replace(":", "")
            nn_pages.append((name, f"{RNN}/{slugify(plain)}.html", ebody))
            home_heads[name] = h3
    # ---- names of pages, for "Name (p. 12)" references in the text
    name_map: dict[str, str] = {}
    for pg in d["pages"]:
        name_map.setdefault(pg["h1"], pg["path"])
        name_map.setdefault(pg["title"], pg["path"])
        name_map.setdefault(re.sub(r"^The ", "", pg["title"]), pg["path"])
    for t, path, _ in nn_pages:
        if t != "Introduction" and t not in home_heads:  # "Erie (p. 12)" elsewhere is not the people
            name_map.setdefault(t, path)
    name_map["Statewide"] = f"{DIR}/statewide.html"
    name_map["For All Native Nations (programs for every Native nation)"] = f"{RNN}/for-all-native-nations.html"

    # side navigation for the Directory: the Contents tree, as nested lists
    tree_rows = []  # (level, label, path), each page once
    parent_of = {}
    stack = []
    for level, label, anc in d["tree"]:
        path = resolver(anc)
        if not path or not path.startswith(DIR + "/") or "#" in path or path == UG:
            continue
        if any(row[2] == path for row in tree_rows):
            continue
        tree_rows.append((level, label, path))
        while stack and stack[-1][0] >= level:
            stack.pop()
        parent_of[path] = [(lab, p) for _, lab, p in stack]
        stack.append((level, label, path))
    dir_side = {"label": "Directory",
                "links": [{"href": f"{DIR}/index.html", "label": "Directory contents"},
                          {"href": UG, "label": "User’s Guide"}]
                         + side_tree(tree_rows)
                         + [{"href": f"{DIR}/places.html", "label": "Index of Places"}]}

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
        cf = pg.get("county_file")
        if cf:
            body, soup = county_body(cf, pg["path"]), cf["soup"]
        body = entry_headings(mark_entries(body, soup), soup)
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
        h = re.sub(r"<p><em>(See(?: also)?)</em>", r'<p class="see-also"><em>\1</em>', h)
        h = re.sub(r"<p>(From the NYS Free Legal Help)", r'<p class="page-note">\1', h)
        h = re.sub(r"<p>((?:Courts and Court Help|Free Lawyers and Legal Funds|Legal Information|Other Help, not legal help) \([^)<]*\))</p>",
                   r'<p class="group-label">\1</p>', h)
        if cf:
            h = county_links(h, pg["path"], name_map)
        h = fix_page_refs(h, pg["path"], resolver, guide_paths, missing)
        h = link_named_refs(h, pg["path"], name_map)
        h = link_quoted_titles(h, pg["path"], guide_paths)
        h = link_guide_mentions(h, pg["path"], guide_paths)
        h = keep_images(h, pg["path"])
        if not cf:  # a region's page, which lists its counties
            h = re.sub(r"<p>Counties \(\d+\): .*?</p>", lambda m: m[0] + "\n" + native_line(pg["path"]), h, count=1, flags=re.S)
        files = []
        if cf:
            files = dl.files("1 Directory/Counties", cf["stem"], "directory/counties")
            dl_counties.append((pg["title"], files))
        elif pg["path"] in (f"{DIR}/statewide.html", f"{DIR}/national.html"):
            stem = "Statewide" if pg["path"].endswith("statewide.html") else "National Services"
            files = dl.files("1 Directory", stem, "directory")
            dl_dir.append((pg["title"], files))
        site.add(Page(path=pg["path"], title=pg["title"], body=h, part="directory",
                      crumbs=dir_crumbs(pg["path"]), side=dir_side,
                      checked=checked_line(body) or edition_line,
                      downloads=dl.block(pg["title"], f"{pg['title']} as a file", files)))

    # User's Guide
    ug = d["users_guide"]
    for n in ug:
        if isinstance(n, Tag) and n.name in ("h2", "h3", "h4"):
            t = n.get_text(" ").strip()
            code = section_code(t)
            n["id"] = f"s-{code.replace('.', '-')}" if code else slugify(t)
    problems = parse_problems(ug, guide_paths)
    path = f"{DIR}/users-guide.html"
    ug = problems_table(ug, problems, path, section_labels)
    h = html_of(ug)
    h = fix_page_refs(h, path, resolver, guide_paths, missing)
    h = link_named_refs(h, path, name_map)
    h = link_quoted_titles(h, path, guide_paths)
    h = keep_images(h, path)
    files = dl.files("1 Directory", "User's Guide", "directory")
    dl_dir.insert(0, ("User’s Guide", files))
    site.add(Page(path=path, title="User’s Guide", body=h, part="directory",
                  crumbs=[{"label": "Directory", "href": f"{DIR}/index.html"}], side=dir_side,
                  checked=edition_line, downloads=dl.block("the User’s Guide", "The User’s Guide as a file", files)))

    # Index of Places
    ib = d["index_body"]
    for n in ib:
        if isinstance(n, Tag) and n.name == "h2":
            n["id"] = slugify(n.get_text(" "))
    path = f"{DIR}/places.html"
    h = fix_page_refs(html_of(ib), path, resolver, guide_paths, missing)
    h = link_named_refs(h, path, name_map)
    h = re.sub(r", (?:p\. )?\(?<a href=\"([^\"]+)\">link</a>\)?", r' (<a href="\1">page</a>)', h)
    h = re.sub(r"<p>([^<]*?) — ([^<,]*?) \(<a href=\"([^\"]+)\">page</a>\)</p>",
               r'<p>\1 — <a href="\3">\2</a></p>', h)
    h = re.sub(r"<p>([^<]*?) \(<a href=\"([^\"]+)\">page</a>\)</p>", r'<p><a href="\2">\1</a></p>', h)
    site.add(Page(path=path, title="Index of Places", body=h, part="directory",
                  crumbs=[{"label": "Directory", "href": f"{DIR}/index.html"}], side=dir_side,
                  checked=edition_line))

    # Directory index: intro + tree
    contents = nested_list([(0, "User’s Guide", UG)] + tree_rows, f"{DIR}/index.html")
    intro = fix_page_refs(html_of(d["dir_intro"]), f"{DIR}/index.html", resolver, guide_paths, missing)
    body = (keep_images(cover(d["front"]), f"{DIR}/index.html") + intro + '<p><a href="users-guide.html">User’s Guide</a>: how the directory is arranged, '
            'its sections, and the Sections by Problem table. <a href="places.html">Index of Places</a>: '
            'every county, city, town and village, with its county page.</p>'
            '<h2 id="contents">Statewide, national, area and county pages</h2>'
            + contents.replace("<ul>", '<ul class="tree">', 1))
    dl_whole = [("Directory", dl.files("1 Directory", "Directory", "directory"))]
    site.add(Page(path=f"{DIR}/index.html", title="Directory", body=body, part="directory",
                  side=None, checked=edition_line,
                  downloads=dl.block("the whole Directory", "The whole Directory as a file", dl_whole[0][1])))

    # ---- Basic Legal Concepts pages
    note_pages = {}  # (volume number, or "f" for Common Forms, note number) -> the page the note is on
    for v in b["volumes"]:
        for g in v["guides"]:
            for num in render_notes(b["notes"].get((v["num"], g["title"]), []), b["soup"], v["num"])[2]:
                note_pages[(v["num"], num)] = g["path"]
    for num in render_notes(b["forms_notes"], b["soup"], "f")[2]:
        note_pages[("f", num)] = f"{BLC}/common-forms.html"
    blc_index_items = []
    blc_side = {"label": "Basic Legal Concepts",
                "links": [{"href": vol_paths[v["num"]], "label": f"Volume {v['num']}: {v['name']}"} for v in b["volumes"]]
                         + [{"href": f"{BLC}/common-forms.html", "label": "Common Forms"},
                            {"href": f"{BLC}/glossary.html", "label": "Glossary"}]}
    for v in b["volumes"]:
        vpath = vol_paths[v["num"]]
        side = {"label": f"Volume {v['num']}: {v['name']}",
                "links": [{"href": vpath, "label": "Volume contents"}] +
                         [{"href": g["path"], "label": g["title"]} for g in v["guides"]]}
        glist = "".join(f'<li><a href="{rel(vpath, g["path"])}">{html.escape(g["title"])}</a></li>'
                        for g in v["guides"])
        vintro = html_of(v["intro"])
        vfile = next(iter(sorted((src / "2 Basic Legal Concepts" / "Volumes").glob(f"Volume {v['num']:02d} - *.docx"))), None)
        files = dl.files("2 Basic Legal Concepts/Volumes", vfile.stem, "concepts/volumes") if vfile else []
        dl_blc.append((f"Volume {v['num']}: {v['name']}", files))
        site.add(Page(path=vpath, title=f"Volume {v['num']}: {v['name']}",
                      body=vintro + f"<ul>{glist}</ul>", part="concepts",
                      crumbs=[{"label": "Basic Legal Concepts", "href": f"{BLC}/index.html"}],
                      side=blc_side, checked=edition_line,
                      downloads=dl.block(f"Volume {v['num']}, with all its guides", "This volume as a file", files)))
        # "Other Relevant Guides" is a volume's list of guides kept in other volumes, not a guide of its own.
        own = sum(1 for g in v["guides"] if g["title"] != "Other Relevant Guides")
        blc_index_items.append(f'<li><a href="volume-{v["num"]:02d}.html">Volume {v["num"]}: '
                               f'{html.escape(v["name"])}</a> ({own} {"guide" if own == 1 else "guides"})</li>')
        for g in v["guides"]:
            nb = b["notes"].get((v["num"], g["title"]), [])
            accessed, notes_html, nums = render_notes(nb, b["soup"], v["num"])
            for n in g["body"]:
                if isinstance(n, Tag):
                    if n.name in ("h4", "h5") and n.has_attr("id"):
                        del n["id"]
                    autolink(n, b["soup"])
            h = subheadings(html_of(g["body"]), "h2")
            h = link_note_refs(h, nums, v["num"])
            h = where_to_turn(link_quoted_titles(h, g["path"], guide_paths), g["path"])
            h = link_section_refs(h, g["path"])
            h = keep_images(h, g["path"])
            notes_soup = BeautifulSoup(notes_html, "lxml")
            autolink(notes_soup, notes_soup)
            notes_html = "".join(str(x) for x in (notes_soup.body or notes_soup).children)
            notes_html = link_supra(notes_html, g["path"], v["num"], note_pages)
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
            h = subheadings(h, "h3")
            accessed, notes_html, nums = render_notes(b["forms_notes"], b["soup"], "f")
            h = link_note_refs(h, nums, "f")
            notes_soup = BeautifulSoup(notes_html, "lxml")
            autolink(notes_soup, notes_soup)
            notes_html = "".join(str(x) for x in (notes_soup.body or notes_soup).children)
            notes_html = link_supra(notes_html, path, "f", note_pages)
            if nums:
                h += ('<section class="notes" aria-labelledby="notes-h"><h2 id="notes-h">Notes</h2>'
                      + (f"<p><em>{html.escape(accessed)}</em></p>" if accessed else "") + notes_html + "</section>")
            page_checked = accessed or edition_line
        else:
            h = glossary_ids(h)
            page_checked = edition_line
        h = link_quoted_titles(h, path, guide_paths)
        h = link_section_refs(h, path)
        files = dl.files("2 Basic Legal Concepts", title, "concepts")
        dl_blc.append((title, files))
        site.add(Page(path=path, title=title, body=h, part="concepts",
                      crumbs=[{"label": "Basic Legal Concepts", "href": f"{BLC}/index.html"}],
                      side=blc_side, checked=page_checked,
                      downloads=dl.block(title if title == "Common Forms" else "the Glossary", f"{'The ' if title == 'Glossary' else ''}{title} as a file", files)))
    blc_intro = keep_images(cover(b["front"]), f"{BLC}/index.html") + html_of(b["intro"])
    site.add(Page(path=f"{BLC}/index.html", title="Basic Legal Concepts",
                  body=blc_intro + "<ul>" + "".join(blc_index_items) + "</ul>"
                       '<p><a href="common-forms.html">Common Forms</a> · <a href="glossary.html">Glossary</a></p>',
                  part="concepts", checked=edition_line,
                  downloads=dl.block("the whole of Basic Legal Concepts", "The whole of Basic Legal Concepts as a file",
                                     dl.files("2 Basic Legal Concepts", "Basic Legal Concepts", "concepts"))))
    dl_whole.append(("Basic Legal Concepts", site.pages[f"{BLC}/index.html"].downloads["files"]))

    home_path = next(p for t, p, _ in nn_pages if t == HOMELANDS)
    nn_side = {"label": "Resources for Native Nations",
               "links": [{"href": p, "label": t} | ({"children": [{"href": q, "label": u} for u, q, _ in nn_pages
                                                                  if u in home_heads]} if t == HOMELANDS else {})
                         for t, p, _ in nn_pages if t not in home_heads]
                        + ([{"href": f"{RNN}/native-nations-and-the-law.html", "label": "Native Nations and the Law"}] if nnl_volume else [])}
    compact = lambda x: re.sub(r"[^A-Za-z0-9]", "", x)
    rnn_anchor = {"aNAT": f"{RNN}/for-all-native-nations.html", "fmNationMaps": f"{RNN}/index.html#nation-maps"}
    nnl_path = f"{RNN}/native-nations-and-the-law.html"
    if nnl_volume:
        rnn_anchor["rnnNNL"] = nnl_path
    for v in b["volumes"]:
        for g in v["guides"]:
            rnn_anchor.setdefault(guide_mark(g["title"]), g["path"])  # the book shortens a long title's bookmark
    for t, path, body in nn_pages:
        rnn_anchor["nHomelands" if t == HOMELANDS else "n" + compact(t)] = path
        if t in home_heads:
            for a_id in [home_heads[t].get("id"), ("pn" + compact(t))[:40]]:  # as in tools/native_nations.py
                rnn_anchor.setdefault(a_id, path)
        for n in body:
            note = re.match(r"Language note, (.+?):", n.get_text()) if isinstance(n, Tag) and n.name == "p" else None
            if note:
                n["id"] = "note-" + slugify(re.sub("[“”]", "", note[1]))
                rnn_anchor["pnnote" + compact(note[1])] = f"{path}#{n['id']}"
            if isinstance(n, Tag) and n.name == "h2":
                rnn_anchor.setdefault("pn" + compact(n.get_text(" ")), f"{path}#{slugify(n.get_text(' '))}")
                if n.get("id"):  # the id the conversion gave the heading: links to it in the book use that id
                    rnn_anchor.setdefault(n["id"], f"{path}#{slugify(n.get_text(' '))}")
        for ref in ENTRY_REF_RE.findall(text_of(body)):
            for r_ in ref.split("; "):
                eid = "e" + r_.replace("-", "")
                rnn_anchor.setdefault(eid + "NAT", f"{path}#{eid}")
                rnn_anchor.setdefault(eid + ("nHomelands" if t in home_heads else "n" + compact(t)), f"{path}#{eid}")

    def rnn_resolver(a_id):
        return rnn_anchor.get(a_id)

    page_names = {path: t for t, path, _ in nn_pages if t != "Introduction"}

    def whole_name(m):
        """A page's own name before its page number is the link, whatever words come before the name."""
        dest = rnn_resolver(m.group(2))
        if page_names.get(dest) != html.unescape(m.group(1)):
            return m.group(0)
        return f'<a href="\x00{rel(here_path[0], dest)}">{m.group(1)}</a>'

    map_names = {html.escape(alt.strip(), quote=False): title for title, alt in re.findall(
        r"^## \d+ \| (.+?) \|.*\nAlt: (.*)$", (REPO / "text/native-nations/maps/maps.md").read_text(encoding="utf-8"), re.M)}

    def open_larger(m):
        """A map, as a link to its picture, and a line that says so."""
        img, alt, src = m.groups()
        return (f'<p><a class="map" href="{src}">{img}</a></p>\n<p class="map-open"><a href="{src}">Open this map larger: '
                f'{map_names[alt]}</a>. Use the browser’s Back button to return.</p>')

    # The maps that only the site has: one or two on each page of a nation or people with homelands in New York.
    page_maps: dict[str, list] = {}
    for block in re.split(r"^## ", (REPO / "text/native-nations/maps/pages/pages.md").read_text(encoding="utf-8"), flags=re.M)[1:]:
        head, alt, *words = [x.strip() for x in block.split("\n") if x.strip()]
        number, entry, label = [x.strip() for x in head.split("|")]
        page_maps.setdefault(entry, []).append((number, label, alt.removeprefix("Alt: "), words))
    if set(page_maps) != set(home_heads):
        raise SystemExit(f"maps/pages/pages.md and the homelands entries differ: {set(page_maps) ^ set(home_heads)}")

    def maps_link(words, here):
        """The words folded under a page map, with “Nation Maps” as a link to that page."""
        w = html.escape(words, quote=False)
        if w.count("“Nation Maps”") != 1:
            raise SystemExit(f"maps/pages/pages.md: the folded words should name “Nation Maps” once: {words[:80]}")
        return w.replace("“Nation Maps”", f'“<a href="{rel(here, f"{RNN}/index.html")}#nation-maps">Nation Maps</a>”')

    def with_page_maps(h, entry, here):
        """A page of the homelands section, with its maps after its first paragraph."""
        out = ""
        for number, label, alt, words in page_maps[entry]:
            img = keep_images(f'<img alt="{html.escape(alt)}" src="{REPO}/text/native-nations/maps/pages/{number}.jpg"/>', here)
            src = re.search(r'src="([^"]+)"', img)[1]
            out += (f'\n<p><a class="map" href="{src}">{img}</a></p>\n<p class="map-open"><a href="{src}">Open this map larger: '
                    f'{html.escape(label, quote=False)}</a>. Use the browser’s Back button to return.</p>\n'
                    + "\n".join(f"<p>{html.escape(w, quote=False)}</p>" for w in words if not w.startswith("Read: "))
                    + "".join(f'\n<details class="map-how"><summary>How to read this map</summary><p>{maps_link(w[6:], here)}</p></details>\n'
                              for w in words if w.startswith("Read: ")))
        first, end, rest = h.partition("</p>")
        return first + end + out + rest

    here_path = [""]
    any_name = re.compile("(" + "|".join(re.escape(html.escape(x, quote=False)) for x in
                                         sorted(page_names.values(), key=len, reverse=True))
                          + r') \(p\. <a href="#([\w-]+)">\d+</a>\)')
    for t, path, body in nn_pages:
        body = entry_headings(mark_entries(body, r_soup), r_soup)
        for n in body:
            if isinstance(n, Tag):
                if n.name in ("h2", "h3"):
                    n["id"] = slugify(n.get_text(" "))
                autolink(n, r_soup)
        h = html_of(body)
        if t == "Introduction":
            h = cover(rgroups[0][1]) + h
        here_path[0] = path
        h = any_name.sub(whole_name, h)
        h = fix_page_refs(h, path, rnn_resolver, guide_paths, missing)
        h = link_quoted_titles(h, path, guide_paths)
        h = link_named_refs(h, path, name_map)
        h = link_guide_mentions(h, path, guide_paths)
        if path == f"{RNN}/for-all-native-nations.html":
            head, sep, rest = h.partition('id="where-to-turn"')
            part, end, rest = rest.partition("<h2")
            for name, (place, r_) in WHERE_ENTRIES.items():
                to = rel(path, f"{DIR}/{place}.html#e{r_.replace('-', '')}")
                part = part.replace(f"{name},", f'<a href="{to}">{name}</a>,')
            h = head + sep + part + end + rest
        h = keep_images(h, path)
        # Each map opens larger when it is chosen; the cover does not.
        h = re.sub(r'<p>(<img [^>]*?alt="((?:Map|Close-up maps)[^"]*)"[^>]*?src="([^"]+)"[^>]*>)</p>', open_larger, h)
        if t in home_heads:
            h = with_page_maps(h, t, path)
        files = []
        if t == "Introduction":
            files = dl.files("3 Resources for Native Nations", "Resources for Native Nations", "native-nations")
            dl_whole.append(("Resources for Native Nations", files))
        site.add(Page(path=path, title="Resources for Native Nations" if t == "Introduction" else t,
                      body=h, part="native", side=nn_side,
                      crumbs=[] if t == "Introduction" else [{"label": "Resources for Native Nations", "href": f"{RNN}/index.html"}]
                      + ([{"label": HOMELANDS, "href": home_path}] if t in home_heads else []),
                      checked=checked_line(body) or (sources_line(body) if t in home_heads or t == HOMELANDS else "") or edition_line,
                      downloads=dl.block("the whole of Resources for Native Nations",
                                         "The whole of Resources for Native Nations as a file", files)))

    if nnl_volume:
        glist = "".join(f'<li><a href="{rel(nnl_path, g["path"])}">{html.escape(g["title"])}</a></li>' for g in nnl_volume["guides"])
        site.add(Page(path=nnl_path, title="Native Nations and the Law", part="native", side=nn_side,
                      crumbs=[{"label": "Resources for Native Nations", "href": f"{RNN}/index.html"}],
                      body=html_of(nnl_volume["intro"]) + f'<p>{SITE_TEXT["nnl_copy"]} '
                           f'<a href="{rel(nnl_path, vol_paths[nnl_volume["num"]])}">Volume {nnl_volume["num"]}: {html.escape(nnl_volume["name"])}</a>.</p><ul>{glist}</ul>',
                      checked=edition_line))

    # ---- Finder, home, about
    finder_data = finder_json(d, problems, section_labels, page_sections, b["volumes"])
    # The Nation pages of Resources for Native Nations, in the book's order, for the finder's Nation choice.
    for_all = f"{RNN}/for-all-native-nations.html"
    if for_all in site.pages:
        finder_data["nations"] = [{"name": t, "href": path} for t, path, body in nn_pages
                                  if t != "Introduction" and path != for_all
                                  and (t not in home_heads or ENTRY_REF_RE.search(text_of(body)))]
        finder_data["allNations"] = {"name": site.pages[for_all].title, "href": for_all}
    site.add(Page(path="finder.html", title="Find pages by place and problem", part="finder",
                  body=finder_page(), checked=edition_line))
    site.add(Page(path="booklet.html", title="Booklet", part="finder", body=booklet_page(), checked=edition_line,
                  crumbs=[{"label": "Finder", "href": "finder.html"}]))
    site.add(Page(path="search.html", title="Search", part="search", body=search_page(), checked=edition_line))
    site.add(Page(path="index.html", title=SITE["title"], part="home",
                  body=home_page(d, b, {k: cover_src(keep_images(cover(front), "index.html")) for k, front in
                                        (("directory", d["front"]), ("concepts", b["front"]),
                                         ("native", rgroups[0][1]))}),
                  checked=edition_line))
    site.add(Page(path="about.html", title="About this site", part="about",
                  body=about_page(), checked=edition_line))
    site.add(Page(path="downloads.html", title="Files to download", part="about",
                  body=downloads_page(dl_whole, dl_dir, dl_counties, dl_blc), checked=edition_line,
                  crumbs=[{"label": "About this site", "href": "about.html"}]))

    for page in site.pages.values():
        if page.part in ("directory", "concepts", "native"):
            page.body = link_phones(page.body)
            if page.path.startswith(f"{RNN}/"):
                page.body = link_short_codes(page.body)
    search_data = search_records(site.pages.values(), repeated)
    # The Where Do I Start? pages, the lists by section for every county and the "Urgent help" boxes. They come after the
    # search's records are made: what they hold is in the guides and entries already.
    start = start_page.add_pages(site, finder_data, guide_paths, link_quoted_titles, link_phones, dir_side, edition_line)
    site.write()
    start.data()
    print(f"downloads: {dl.copy(OUT)} files")
    import json as _json2
    (OUT / "assets" / "search-data.js").write_text(
        "window.SEARCH_DATA = " + _json2.dumps(search_data, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8")
    print(f"search: {len(search_data['recs'])} records")
    import json as _json
    (OUT / "assets" / "finder-data.js").write_text(
        "window.FINDER_DATA = " + _json.dumps(finder_data, ensure_ascii=False) + ";\n", encoding="utf-8")
    # The one-page booklet reads each directory page it may need as a small script file, which also
    # works when the site is opened from a folder and not from a web server.
    parts_dir, part_problems = OUT / "assets" / "parts", []
    parts_dir.mkdir(parents=True, exist_ok=True)
    booklet_pages = [c["href"] for c in finder_data["counties"].values()] + [finder_data["statewide"]["href"],
                                                                           finder_data["national"]["href"]]
    for path in booklet_pages:
        part = booklet_part(site.pages[path], set(site.pages), part_problems)
        (parts_dir / (Path(path).stem + ".js")).write_text(
            "window.BOOKLET_PART && window.BOOKLET_PART(" + _json.dumps(part, ensure_ascii=False, separators=(",", ":")) + ");\n",
            encoding="utf-8")
    # The Nation pages, each whole: they have no numbered sections to cut down to.
    nation_pages = [n["href"] for n in finder_data.get("nations", [])]
    if nation_pages:
        nation_pages.append(finder_data["allNations"]["href"])
        (parts_dir / "nations").mkdir(parents=True, exist_ok=True)
    for path in nation_pages:
        part = booklet_whole(site.pages[path], set(site.pages), part_problems)
        (parts_dir / "nations" / (Path(path).stem + ".js")).write_text(
            "window.BOOKLET_PART && window.BOOKLET_PART(" + _json.dumps(part, ensure_ascii=False, separators=(",", ":")) + ");\n",
            encoding="utf-8")
    # The guides the finder can name, in full, for the booklet that prints with its guides.
    guide_paths_used = sorted({g["href"] for p in finder_data["problems"] for g in p["guides"]})
    note_ids: dict[str, int] = {}
    for path in guide_paths_used:
        for i in set(re.findall(r'\bid="([nr]-(?:\d+|f)-\d+)"', site.pages[path].body)):
            note_ids[i] = note_ids.get(i, 0) + 1
    unique_notes = all(v == 1 for v in note_ids.values())
    (parts_dir / "guides").mkdir(parents=True, exist_ok=True)
    for path in guide_paths_used:
        part = booklet_guide(site.pages[path], set(site.pages), part_problems, unique_notes)
        (parts_dir / "guides" / (Path(path).stem + ".js")).write_text(
            "window.BOOKLET_PART && window.BOOKLET_PART(" + _json.dumps(part, ensure_ascii=False, separators=(",", ":")) + ");\n",
            encoding="utf-8")
    print(f"booklet: {len(guide_paths_used)} guides in full; note ids {'kept' if unique_notes else 'dropped (some repeat)'}")
    print(f"booklet: {len(nation_pages)} pages from Resources for Native Nations")
    print(f"booklet: {len(booklet_pages)} parts" + (f"; {len(part_problems)} links did not resolve: {part_problems[:10]}" if part_problems else ""))
    img_dir.mkdir(parents=True, exist_ok=True)
    for srcp, name in images.items():
        shutil.copy(srcp, img_dir / name)
    site.stamp()
    # Report links that did not resolve.
    if missing:
        print(f"{len(missing)} links did not resolve; first 20:", file=sys.stderr)
        for m in missing[:20]:
            print("  ", m, file=sys.stderr)
    print(f"{len(site.pages)} pages, {len(images)} images -> {OUT}")


# --------------------------------------------------------------------------- booklet

def booklet_fragment(nodes, page, known: set, problems: list, shift: int = 1, keep_id=None) -> str:
    """Page content made ready for the one-page booklet, which sits at the top of the site and joins pages.

    Ids are dropped unless `keep_id` says an id cannot repeat, headings go `shift` levels down, and links
    are rewritten to work from the top of the site.
    """
    box = BeautifulSoup("".join(str(n) for n in nodes), "html.parser")
    for t in box.find_all(True):
        if t.name == "span" and t.get("id") and not t.contents and not (keep_id and keep_id(t["id"])):
            t.decompose()
            continue
        if t.get("id") and not (keep_id and keep_id(t["id"])):
            del t["id"]
        if re.fullmatch(r"h[2-6]", t.name):
            t.name = f"h{min(int(t.name[1]) + shift, 6)}"
        for attr in ("href", "src"):
            v = t.get(attr)
            if not v or re.match(r"[a-z][a-z0-9+.-]*:", v):
                continue
            if v.startswith("#"):
                if keep_id and keep_id(v[1:]):
                    continue
                v = page.path + v
            elif v.startswith("../"):
                v = v[3:]
            else:
                problems.append(f"{page.path}: {v}")
            if attr == "href" and v.split("#")[0] not in known:
                problems.append(f"{page.path}: {v}")
            t[attr] = v
    return str(box).strip()


def booklet_part(page, known: set, problems: list) -> dict:
    """One directory page as data for the one-page booklet: its opening lines and each numbered section."""
    soup = BeautifulSoup(page.body, "html.parser")
    pre, sections, cur = [], [], None
    for n in list(soup.contents):
        if isinstance(n, Tag):
            cls = n.get("class") or []
            if n.name == "h2":
                m = re.fullmatch(r"s-(\d)-(\d)", n.get("id", ""))
                cur = [f"{m[1]}.{m[2]}" if m else "", n.get_text(" ", strip=True), []]
                if m:
                    sections.append(cur)
                continue
            if "group-label" in cls or "page-note" in cls or "start-box" in cls:
                continue
            if cur is None and n.name == "p" and n.get_text().lstrip().startswith("On this page:"):
                continue
        (pre if cur is None else cur[2]).append(n)
    return {"href": page.path, "title": page.title, "checked": page.checked,
            "pre": booklet_fragment(pre, page, known, problems),
            "sections": [[code, label, booklet_fragment(nodes, page, known, problems)] for code, label, nodes in sections]}


def booklet_whole(page, known: set, problems: list) -> dict:
    """One page whole as data for the one-page booklet, where its title becomes a second-level heading."""
    soup = BeautifulSoup(page.body, "html.parser")
    return {"href": page.path, "title": page.title, "checked": page.checked,
            "html": booklet_fragment(list(soup.contents), page, known, problems)}


NOTE_ID = re.compile(r"[nr]-(?:\d+|f)-\d+")


def booklet_guide(page, known: set, problems: list, unique_notes: bool) -> dict:
    """One guide in full as data for the one-page booklet. Its title becomes a third-level heading there,
    so its own headings go two levels down. Note numbers keep their ids when no two guides share one."""
    soup = BeautifulSoup(page.body, "html.parser")
    keep = (lambda i: bool(NOTE_ID.fullmatch(i))) if unique_notes else None
    return {"href": page.path, "title": page.title, "checked": page.checked,
            "html": booklet_fragment(list(soup.contents), page, known, problems, shift=2, keep_id=keep)}


def booklet_page() -> str:
    return f"""
<p>{html.escape(SITE_TEXT['booklet_intro'])}</p>
<p id="booklet-status" role="status"></p>
<div id="booklet-top"></div>
<div id="booklet-body"></div>
<noscript><p>The booklet needs JavaScript. The <a href="directory/index.html">Directory contents</a> and the
<a href="directory/users-guide.html#sections-by-problem">Sections by Problem</a> table lead to the same pages.</p></noscript>
<script src="assets/finder-data.js"></script>
<script src="assets/booklet-page.js"></script>
"""


# --------------------------------------------------------------------------- finder

def problems_table(ug_nodes, problems, here, section_labels):
    """Replace the print layout of Sections by Problem with a table; the words stay the book's."""
    out, on, lead_done, placed = [], False, False, False

    def cell(code):
        if code == "RNN":
            return f'<a href="{rel(here, RNN + "/index.html")}">RNN</a>'
        label = section_labels.get(code, "")
        return f'<a href="#s-{code.replace(".", "-")}">{code}</a> {html.escape(label)}'

    def cells(codes):
        codes = (codes + ["", "", ""])[:3]
        return "".join(f"<td>{cell(c) if c else ''}</td>" for c in codes)

    for n in ug_nodes:
        if isinstance(n, Tag) and n.name == "h2":
            on = n.get_text(" ").strip() == "Sections by Problem"
            lead_done = False
            out.append(n)
            continue
        if not on:
            out.append(n)
            continue
        if not isinstance(n, Tag):
            continue
        t = re.sub(r"\s+", " ", n.get_text(" ")).strip()
        if not lead_done:
            if t.startswith("Problem "):
                lead_done = True
            else:
                out.append(n)
            continue
        if placed:
            continue
        rows = ['<table class="problems"><thead><tr><th scope="col">Problem</th><th scope="col">1st</th>'
                '<th scope="col">2nd</th><th scope="col">3rd</th></tr></thead>']
        for i, p in enumerate(problems):
            rows.append(f'<tbody id="problem-{i + 1}"><tr><th scope="row">{html.escape(p["label"])}</th>{cells(p["sections"])}</tr>')
            for alt in p["alt"]:
                rows.append(f'<tr class="alt"><th scope="row" class="or"><span class="sr">{html.escape(p["label"])}: </span>or</th>{cells(alt)}</tr>')
            if p["guides"]:
                links = "; ".join(
                    (f'<a href="{rel(here, g["href"])}"><em>{html.escape(g["title"])}</em></a>' if g["href"]
                     else f'<em>{html.escape(g["title"])}</em>') for g in p["guides"])
                note = "RNN is the separate resource “Resources for Native Nations.” " if "RNN" in p["sections"] else ""
                rows.append(f'<tr class="read"><td colspan="4">{note}Read in Basic Legal Concepts: {links}.</td></tr>')
            rows.append("</tbody>")
        rows.append("</table>")
        box = ('<div class="table-scroll" role="region" aria-label="Sections by Problem table" tabindex="0">'
               + "".join(rows) + "</div>")
        out.append(BeautifulSoup(box, "lxml").div)
        placed = True
    return out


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
            codes = re.findall(r"\b(?:\d\.\d|RNN)\b", t[len(label):])
            cur = {"label": label, "sections": codes, "alt": [], "guides": []}
            out.append(cur)
        elif cur and t.startswith("or "):
            cur["alt"].append(re.findall(r"\b(?:\d\.\d|RNN)\b", t))
        elif cur and "Read in Basic Legal Concepts" in t:
            for em in n.find_all("em"):
                title = em.get_text(" ").strip()
                p = guide_paths.get(norm_title(title))
                cur["guides"].append({"title": title, "href": p})
    return out


HELP_KINDS = ["Courts and Court Help", "Free Lawyers and Legal Funds", "Legal Information",
              "Other Help, not legal help"]  # the Directory's four groups of sections, 1.x to 4.x


def finder_names(probs: list, topics: list, volumes: list) -> dict:
    """Give each problem and topic of the finder its short fixed name, which its links use. Returns the names that go
    with the row numbers in links made from the edition of December 11, 2026."""
    text = REPO / "text"
    keys = {p["label"]: p["key"] for p in users_guide.problems()}
    if len(set(keys.values())) != len(keys):
        raise SystemExit("sections-by-problem.md: a short name is there twice")
    for p in probs:
        if p["label"] not in keys:
            raise SystemExit(f"finder: no short name for “{p['label']}”; is the User’s Guide up to date?")
        p["key"] = keys[p["label"]]
    folders = {v["name"]: v["dir"] for v in json.loads((text / "concepts/volumes.json").read_text(encoding="utf-8"))}
    for t in topics:
        t["key"] = folders[t["label"]]
    old = json.loads((text / "directory/finder-old-numbers.json").read_text(encoding="utf-8"))
    lost = (set(old["problems"]) - set(keys.values())) | (set(old["topics"]) - set(folders.values()))
    if lost:
        raise SystemExit(f"finder-old-numbers.json: names that are gone: {', '.join(sorted(lost))}")
    return {"p": old["problems"], "t": old["topics"]}


def finder_json(d, problems, section_labels, page_sections, volumes) -> dict:
    counties, places = {}, []
    by_anchor = {anc: re.sub(r"^The ", "", n) for anc, n in d["county_anchor"].items()}
    files = {pg["anc"]: pg.get("county_file") for pg in d["pages"] if pg["kind"] == "county"}
    listed: dict[str, set] = {}
    for anc, short in by_anchor.items():
        p = d["county_pages"].get(anc)
        counties[short] = {"href": p, "sections": page_sections.get(p, [])}
        places.append({"name": short, "kind": "county", "county": short})
        m = re.match(r"^(.*?) \((.*?)\)$", short)
        if m:  # "Brooklyn (Kings County)" is also found as "Kings County"
            places.append({"name": m.group(2), "kind": "county", "county": short})
        # Cities, towns and villages, from "Places in this county" in the county file.
        for name, kind in (files.get(anc) or {}).get("places", []):
            places.append({"name": name, "kind": kind, "county": short})
            listed.setdefault(short, set()).add(name)
    # Other places the Index of Places names (county seats that are not a city, town or village).
    for name, anc in d["places"]:
        c = by_anchor.get(anc)
        if not c or name in listed.get(c, ()):
            continue
        first = re.sub(r",.*$", "", name)
        if c.startswith(first) or first in c.split(" (")[0]:
            continue  # the five boroughs are already in the list as counties
        places.append({"name": name, "kind": "place", "county": c})

    sections = {code: {"label": label, "statewide": f"{DIR}/statewide.html#s-{code.replace('.', '-')}",
                       "national": f"{DIR}/national.html#s-{code.replace('.', '-')}"}
                for code, label in section_labels.items()}
    probs = [{"label": p["label"], "sections": p["sections"], "alt": p["alt"],
              "guides": [g for g in p["guides"] if g["href"]]} for p in problems]

    # Topics: the volumes of Basic Legal Concepts. A problem is under each volume that holds one of its guides;
    # a problem with no guide goes with the problem before it in the table.
    volume_of = {g["path"]: v["num"] for v in volumes for g in v["guides"]}
    topics = [{"label": v["name"], "volume": v["num"], "problems": []} for v in volumes]
    by_num = {t["volume"]: t for t in topics}
    last = None
    for i, p in enumerate(probs):
        nums = list(dict.fromkeys(volume_of[g["href"]] for g in p["guides"] if g["href"] in volume_of))
        if not nums and last is not None:
            nums = [last]
        for n in nums:
            by_num[n]["problems"].append(i)
        if nums:
            last = nums[0]
    sw, nat = f"{DIR}/statewide.html", f"{DIR}/national.html"
    old = finder_names(probs, topics, volumes)
    return {"old": old, "places": places, "counties": counties, "sections": sections, "problems": probs,
            "topics": [t for t in topics if t["problems"]],
            "kinds": [{"label": label, "digit": str(i + 1)} for i, label in enumerate(HELP_KINDS)],
            "statewide": {"href": sw, "sections": page_sections.get(sw, [])},
            "national": {"href": nat, "sections": page_sections.get(nat, [])}}


def finder_page() -> str:
    return f"""
<p>{html.escape(SITE_TEXT['finder_intro'])}</p>
<div class="finder" id="finder">
<section class="step" aria-labelledby="step-place">
  <h2 id="step-place">1. Where the case or problem is</h2>
  <p>{html.escape(SITE_TEXT['finder_place'])}</p>
  <label for="place">County, city, town or village where the case or problem is</label>
  <input id="place" role="combobox" aria-autocomplete="list" aria-expanded="true" aria-controls="place-list"
         autocomplete="off" placeholder="For example: Cortland, or Brooklyn">
  <div id="place-list" class="picklist" role="listbox" aria-label="Places"></div>
  <ul id="place-chosen" class="chosen" aria-label="Places chosen"></ul>
  <p id="place-status" class="sr" role="status"></p>
  <details id="nation-box" class="adv">
  <summary>Native Nations: add For All Native Nations or a Nation’s page</summary>
  <p>{html.escape(SITE_TEXT['finder_nations'])}</p>
  <div id="nations" role="group" aria-label="Pages from Resources for Native Nations"></div>
  </details>
</section>
<section class="step" aria-labelledby="step-kinds">
  <h2 id="step-kinds">2. Kinds of help</h2>
  <p>{html.escape(SITE_TEXT['finder_kinds'])}</p>
  <div id="kinds" role="group" aria-labelledby="step-kinds"></div>
</section>
<section class="step" aria-labelledby="step-problem">
  <h2 id="step-problem">3. What the problem is about</h2>
  <p>{html.escape(SITE_TEXT['finder_topics'])}</p>
  <div id="topics" class="chips" role="group" aria-label="Topics"></div>
  <label for="word">Or a word from the problem, such as rent or custody</label>
  <input id="word" autocomplete="off">
  <div id="problems"></div>
  <div id="guide-picks"></div>
</section>
</div>
<p id="finder-status" class="sr" role="status"></p>
<div id="finder-results"></div>
<noscript><p>The finder needs JavaScript. The <a href="directory/index.html">Directory contents</a> and the
<a href="directory/users-guide.html#sections-by-problem">Sections by Problem</a> table lead to the same pages.</p></noscript>
<script src="assets/finder-data.js"></script>
<script src="assets/finder.js"></script>
"""


def cover(front_nodes) -> str:
    """The cover drawing of a book, as a figure."""
    for n in front_nodes:
        if isinstance(n, Tag):
            img = n if n.name == "img" else n.find("img")
            if img is not None:
                return f'<p class="cover">{img}</p>'
    return ""


def search_page() -> str:
    return """
<p>The search looks through the directory entries, the guides, the Glossary and Common Forms for the words typed.
Words inside quotation marks are matched as a phrase. A county, city, town or village name also shows its county page.
The Advanced search boxes build a search line with OR and NOT, and can keep a search to names, to text, or to
one page or section.</p>
<form class="finder step" id="search" role="search">
  <div><label for="q">Words to search for</label>
  <input id="q" type="search" autocomplete="off"></div>
  <div><label for="scope">Search in</label>
  <select id="scope"><option value="">Everything</option><option>Directory</option>
  <option>Basic Legal Concepts</option><option>Glossary</option><option>Common Forms</option>
  <option>Resources for Native Nations</option></select></div>
  <button type="submit">Search</button>
  <details id="adv" class="adv">
  <summary>Advanced search</summary>
  <p>Each box filled in adds to the search line above. The line can also be typed directly.</p>
  <div><label for="a-all">All of these words</label>
  <input id="a-all" autocomplete="off"></div>
  <div><label for="a-phrase">This exact phrase</label>
  <input id="a-phrase" autocomplete="off"></div>
  <div><label for="a-any">Any of these words</label>
  <input id="a-any" autocomplete="off"></div>
  <div><label for="a-none">None of these words</label>
  <input id="a-none" autocomplete="off"></div>
  <div><label for="a-page">Only on a page or in a section with this in its name (such as Housing, or Student Loans)</label>
  <input id="a-page" autocomplete="off"></div>
  <div><label for="field">Look for the words in</label>
  <select id="field"><option value="">Anywhere: names, page and section names, text</option>
  <option value="name">Names only</option><option value="text">Text only</option></select></div>
  <label class="check"><input type="checkbox" id="whole"> Whole words only (without this, rent also finds parent and apartment)</label>
  <p class="adv-actions"><button type="button" id="a-go">Search with these boxes</button>
  <button type="button" id="a-clear" class="plain">Clear the boxes</button></p>
  <details class="adv-how">
  <summary>How a search line is read</summary>
  <ul>
  <li>Words with nothing between them must all be found: <code>eviction notice</code>. AND between them means the same.</li>
  <li>OR between two words finds either one: <code>tenant OR renter</code>.</li>
  <li>NOT, or a hyphen straight before a word, leaves out anything with that word: <code>custody NOT divorce</code>, <code>custody -divorce</code>.</li>
  <li>Quotation marks keep words together as a phrase: <code>"order of protection"</code>.</li>
  <li>Parentheses group words: <code>(eviction OR lockout) "legal aid"</code>.</li>
  <li>OR, NOT and AND count only in capital letters. In small letters they are ordinary words.</li>
  <li>With whole words only checked, a star lets a word go on: <code>evict*</code> finds evict, evicted and eviction.</li>
  <li>The name of a result is the name of an entry, the heading of a part of a guide, a Glossary word or the name of
  a form. Its page line, shown under the name, gives the page and the section it is in.</li>
  <li><code>name:</code> straight before a word or phrase looks only in names, and <code>text:</code> only in the
  text under a name: <code>name:"legal aid"</code>, <code>text:interpreter</code>.</li>
  <li><code>page:</code> straight before a word or phrase keeps to the pages and sections with it in their name:
  <code>page:"student loans" default</code>, <code>page:"government offices" aging</code>. An entry written out on
  several county pages is listed once in the search, so a county's own page shows more than <code>page:</code> with
  the county's name finds.</li>
  </ul>
  </details>
  </details>
</form>
<p id="search-status" role="status"></p>
<div id="search-results"></div>
<noscript><p>The search needs JavaScript. The <a href="directory/index.html">Directory contents</a>, the
<a href="concepts/index.html">Basic Legal Concepts volumes</a> and the <a href="concepts/glossary.html">Glossary</a>
lead to the same pages.</p></noscript>
<script src="assets/finder-data.js"></script>
<script src="assets/search.js"></script>
"""


def cover_src(cover_html: str) -> str:
    """The address of a cover drawing, from the figure the site makes for it."""
    m = re.search(r'<img[^>]*\bsrc="([^"]+)"', cover_html)
    return m.group(1) if m else ""


def home_page(d, b, covers: dict) -> str:
    def card(href, art, title, words):
        pic = f'<div class="art"><img src="{html.escape(art)}" alt=""></div>' if art else ""
        return (f' <div class="card pic">{pic}<div class="words"><h2><a href="{href}">{html.escape(title)}</a></h2>\n'
                f'  <p>{html.escape(words)}</p></div></div>\n')

    return f"""
<p>Free legal help, court help and funds that pay for a lawyer, bail or other costs, for every county
of New York State, with plain-language guides to the law. Edition {html.escape(SITE['edition'])}.</p>
<form class="home-search" id="home-search" action="search.html" role="search">
  <label for="hq">Search the directory and guides</label>
  <div class="row"><input id="hq" type="search" autocomplete="off"><button type="submit">Search</button></div>
</form>
<script src="assets/home-search.js"></script>
<div class="cards home">
{card("start.html", "assets/start-card.svg", "Where Do I Start?",
      "Type or select what’s happening, and get some possible next steps, rights, places to go and people to call.")}{card("finder.html", "assets/finder-card.svg", "Find pages by place and problem",
      "A county, city, town or village, and a kind of problem, lead to the county page, the sections to look in "
      "and the guides on that problem.")} <div class="books">
{card("directory/index.html", covers.get("directory", ""), "Directory",
      "Statewide and national programs, then each area and each of the 62 counties, in fourteen sections from "
      "courts to crisis hotlines.")}{card("concepts/index.html", covers.get("concepts", ""), "Basic Legal Concepts",
      f"Short explanations of common legal problems, in {len(b["volumes"])} volumes, with the source for each point, a Glossary "
      "and Common Forms.")}{card("native-nations/index.html", covers.get("native", ""), "Resources for Native Nations",
      "Legal help and government programs for all Native nations, and a section for each Nation in and around "
      "New York.")} </div>
</div>
<p>{html.escape(SITE_TEXT["downloads_home"])} <a href="downloads.html">Files to download</a>.</p>
"""


def downloads_page(whole, directory, counties, concepts) -> str:
    return (f"""
<p>{html.escape(SITE_TEXT["downloads_intro"].replace("{edition}", SITE["edition"]))}</p>
<p>{html.escape(SITE_TEXT["downloads_odt"])}</p>
<p>{html.escape(SITE_TEXT["downloads_site_text"])}</p>
<h2 id="whole">The three resources, each whole</h2>
{files_table("The three resources, each whole", whole, False)}
<h2 id="directory-parts">Parts of the Directory</h2>
<p>{html.escape(SITE_TEXT["downloads_counties"])}</p>
{files_table("The User’s Guide, Statewide and National Services", directory)}
{files_table("County files", sorted(counties))}
<h2 id="concepts-parts">Parts of Basic Legal Concepts</h2>
{files_table("Parts of Basic Legal Concepts", concepts, False)}
""")


def about_page() -> str:
    return f"""
<p>This site presents the NYS Free Legal Help &amp; Defense Funds Directory and its two companion resources,
Basic Legal Concepts and Resources for Native Nations, edition {html.escape(SITE['edition'])}.
The pages are made directly from the text of that edition.</p>
<h2>What this site is</h2>
<p><strong>{html.escape(SITE_TEXT['credit'][0])}</strong> {html.escape(SITE_TEXT['credit'][1])}</p>
<p>{html.escape(SITE['footer'][0])}</p>
<p>{html.escape(SITE_TEXT['ai_note_full'])}</p>
<h2 id="privacy">Privacy and safety</h2>
{"".join(f"<p>{html.escape(t)}</p>" for t in SITE_TEXT['privacy'])}
<h2>Dates</h2>
<p>Each directory entry ends with the date its details were last compared with the organization’s own website
or an official page. Each guide gives the date its sources were last accessed. Programs, phone numbers and laws
change; an entry marked “Unverified: call first” has not yet been confirmed with the organization.</p>
<h2>Files</h2>
<p>{html.escape(SITE_TEXT["downloads_home"])} <a href="downloads.html">Files to download</a>.</p>
<h2>Reuse</h2>
<p>The text is available under the Creative Commons Attribution 4.0 International license (CC BY 4.0).
The maps in Resources for Native Nations are drawn partly from other people’s data, so please keep the credits given under
<a href="{RNN}/index.html#nation-maps">Nation Maps</a> with them.
The code that builds the site is available under the MIT License.</p>
"""


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "source"
    build(src)
