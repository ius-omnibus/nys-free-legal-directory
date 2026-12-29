"""Change Resources for Native Nations: its entries from a list, and its copy of a volume from the volume's text.

    python3 tools/native_nations.py text/native-nations/2026-12-22.md     apply the list, then all of the below
    python3 tools/native_nations.py                                       only what is below

Each time, it writes again the section "Nations and Peoples with Homelands in New York", from its own
file in text/native-nations; the "Nation Maps" text and every map, from text/native-nations/maps; the copy of the volume; the edition date; and the page numbers, here and where the Directory
and the county files give a page of this resource. It names the Directory's files it changed: they need
tools/make_pdf.py and tools/make_odt.py too.

The list is Markdown. Each change starts with a line "## action | ...":

    ## add | page | heading | where        a new entry, written as in text/directory (tools/directory_entries.py)
    ## see | page | heading | where        "See" lines, one to a line; several pages may be named, with commas
    ## change | <reference number>         new text for the lines given; the other lines stay
    ## words                               two lines: words now in the text, and the words to put there
    ## first | heading                     a new first paragraph under a heading
    ## next | words                        a new paragraph after the one that starts with those words; it may
                                           open with **words** in bold, and give pages
    ## section | page | heading | where    a heading and its paragraphs and lists, written as in the section's file
                                           below; where is "before <heading>" or "after <heading>"
    ## drop | words                        takes out every paragraph that starts with those words

page     a Nation, or For All Native Nations
where    first, end, "after <reference number>", "before <words of a line>", or "new after <heading>" (the heading
         is made there if the page doesn't have it)

"p. {RES-0845}" gives an entry's page in this resource, and "p. {#Oneida Nation (Wisconsin)}" the page of a nation
in the section "Nations and Peoples with Homelands in New York"; "(Directory, p. 0)" is filled in from the Directory's
Word file, which has to be finished first. The copy of "Native Nations and the Law" and its Notes is written
again each time from text/concepts, so it always matches the volume. Applying a list twice does no harm.

The section's file has "# title", "## region" and "### nation or people" lines, paragraphs (with **words** in bold at
the start and *words* in italics), "- " lists, "See" lines, a "Sources, read" line for each nation, and entries
written as in text/directory. {contents} is the list of its nations, region by region, with their pages;
{p:<nation>} the page of a nation of the section, {p:!<title>} of a Nation with its own section, {p:note <words>} of a
language note, {p:<heading>} of a heading of For All Native Nations, {RES-0845} of an entry, and {guide:<title>} of a
guide in the copy of the volume. The site makes a page of each "###" entry.
{map:<number>} is a map.

maps/maps.md starts with the text of "Nation Maps". Then each map has a line "## number | title | width in inches", a line
"Alt: " with its description, and the words under it. Its picture is maps/<number>.jpg or .png. A map whose title is a
Nation's goes on that Nation's first page, in place of the map there; the section's file places the others.
"""
from __future__ import annotations

import copy
import json
import re
import sys
import tempfile
from pathlib import Path

from lxml import etree
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import concepts_book as book  # noqa: E402
from directory_entries import (BOLD, ITALIC, NS, REPO, SRC, W, Doc, change, drop, entry, esc, page_field, para,  # noqa: E402
                               put_after, read_list, run, style, text, update_pages, web)
from users_guide import DATE, replace  # noqa: E402

FILE = REPO / "source" / "3 Resources for Native Nations" / "Resources for Native Nations.docx"
ALL = "For All Native Nations"
VOLUME = "Native Nations and the Law"
NATIONS_LAST = "Unkechaug Nation"  # the last of the Nations' own sections
SECTION = "Nations and Peoples with Homelands in New York"
HOMELANDS = REPO / "text" / "native-nations" / "nations-and-peoples-with-homelands-in-new-york.md"
MAPS = REPO / "text" / "native-nations" / "maps"
TEXT_WIDTH = 6.7  # inches between the margins
BLIP = "{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
BULLETS = 1001  # the file's own bulleted list
COPY_FIRST_NUM = 3000  # list numbers of the copy, clear of the file's own


def flat(e) -> str:
    return text(e).replace("\u00a0", " ").strip()


def page(doc: Doc, title: str) -> list:
    out = doc.place(title)
    if not out:
        raise SystemExit(f"no page “{title}”")
    return out


def group(doc: Doc, title: str, heading: str) -> list:
    """The paragraphs under a heading of a page, the heading included."""
    out = []
    for e in page(doc, title):
        if e.tag != W + "p":
            continue
        if style(e).startswith("Heading"):
            if out:
                break
            if flat(e) == heading:
                out = [e]
                level = style(e)
        elif out:
            out.append(e)
    return out


def mark(title: str) -> str:
    if title == SECTION:  # Word allows 40 letters in a bookmark, and an entry's holds this one
        return "nHomelands"
    return "NAT" if title == ALL else "n" + re.sub(r"\W", "", title)


def make_heading(doc: Doc, title: str, heading: str, after: str, before: str = "") -> None:
    near = group(doc, title, before or after)
    if not near:
        raise SystemExit(f"{title}: no heading “{before or after}”")
    if before:  # ahead of the bookmark that the next heading is in
        at = near[0].getprevious().getprevious()
    else:
        at = near[-1]
        while at.getnext() is not None and at.getnext().tag != W + "bookmarkStart":
            at = at.getnext()
    i, doc.next_id = doc.next_id, doc.next_id + 1
    name = nation_mark(heading) if title == ALL else {
        "Public Safety": "nSafety", "Other Resources": "nOther", "Child Welfare": "nChild",
        "Other Mohawk Communities in New York": "nMohawk"}[heading] + mark(title)
    for x in (etree.fromstring(f'<w:bookmarkEnd {NS} w:id="{i}"/>'), para("Heading2", run(heading)),
              etree.fromstring(f'<w:bookmarkStart {NS} w:id="{i}" w:name="{name}"/>')):
        at.addnext(x)
    if title == ALL:  # there each heading starts a page with its own running header; put_after() moves the section's end
        head, e = group(doc, title, heading)[0], at
        while e.find(f"{W}pPr/{W}sectPr") is None:
            e = e.getprevious()
        sect = copy.deepcopy(e.find(f"{W}pPr/{W}sectPr"))
        sect.find(W + "headerReference").set(
            "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id", new_header(doc, f"{ALL} | {heading}"))
        end = para("BodyText", "")
        end.find(W + "pPr").append(sect)
        head.addnext(end)


def put_section(doc: Doc, title: str, heading: str, where: str, body: str) -> None:
    """A heading of a page with the paragraphs and lists under it; what was under it is replaced."""
    if not group(doc, title, heading):
        kind, _, other = where.partition(" ")
        make_heading(doc, title, heading, other, other if kind == "before" else "")
    head, *old = group(doc, title, heading)
    for e in old:
        drop(e)
    new = []
    for i, b in enumerate(x.strip() for x in re.split(r"\n\s*\n", body) if x.strip()):
        new += bullets(doc, b) if b.startswith("- ") else [para("BodyText" if i else "FirstParagraph", bold_start(doc, b))]
    put_after(head, new)


def groups_line(doc: Doc) -> None:
    """The line at the top of For All Native Nations that lists its headings."""
    heads = [flat(e) for e in page(doc, ALL) if e.tag == W + "p" and style(e) == "Heading2"]
    line = next(e for e in page(doc, ALL) if e.tag == W + "p" and flat(e).startswith("Groups: "))
    inner = run("Groups: ") + run(" · ").join(run(f"{h} (p.\u00a0") + page_field(nation_mark(h)) + run(")") for h in heads)
    line.getparent().replace(line, para("CoverLine", inner))


def place_for(doc: Doc, title: str, heading: str, where: str):
    """The paragraph a new one goes after."""
    if where.startswith("new after ") and not group(doc, title, heading):
        make_heading(doc, title, heading, where[10:])
    g = group(doc, title, heading)
    if not g:
        raise SystemExit(f"{title}: no heading “{heading}”")
    if where == "first":
        return g[0]
    if where.startswith("after "):
        ref = "e" + where[6:].replace("-", "")
        at = next(e for e in g if any(b.get(W + "name").startswith(ref) for b in e.findall(W + "bookmarkStart")))
        return at.getnext() if style(at) == "EntryTitle" else at
    if where.startswith("before "):
        return next(e for e in g if flat(e).startswith("See " + where[7:])).getprevious()
    return [e for e in g if flat(e) and e.find(f"{W}pPr/{W}sectPr") is None][-1]


def see_line(line: str, last: bool):
    inner = run("See", ITALIC) + run(" ")
    for i, part in enumerate(re.split(r"\{([A-Z]+-\d+|#[^}]+)\}", line)):
        if i % 2:
            inner += page_field(nation_mark(part[1:]) if part[0] == "#" else "e" + part.replace("-", "") + "@")
        else:
            inner += run(part.replace("p. ", "p.\u00a0"))
    return para("SeeLine" if last else "SeeLineKeep", inner)


def without_pages(t: str) -> str:
    return re.sub(r"p\. ?\S*", "p.", t.replace("\u00a0", " "))


def apply(doc: Doc, path: Path) -> None:
    raw = re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)[1:]
    for block in raw:
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "one.md"
            f.write_text("## " + block if block.startswith(("add", "change", "see")) else "", encoding="utf-8")
            c = (read_list(f) or [None])[0]
        head, _, body = block.partition("\n")
        parts = [x.strip() for x in head.split("|")]
        lines = [x for x in body.strip().split("\n") if x.strip()]
        if parts[0] == "change":
            copies = doc.find(parts[1])
            if len(copies) != 1:
                raise SystemExit(f"{parts[1]}: {len(copies)} copies")
            change(copies[0], c)
        elif parts[0] == "words":
            old, new = lines
            n = 0
            for p in doc.body.iter(W + "p"):
                whole = "".join(t.text or "" for t in p.iter(W + "t"))
                n += new in whole or replace(p, old, new)
            if n != 1:
                raise SystemExit(f"{n} places have “{old[:60]}”")
        elif parts[0] == "first":
            h = next(e for e in doc.body.iter(W + "p") if style(e).startswith("Heading") and flat(e) == parts[1])
            n = h.getnext()
            if flat(n) != lines[0]:
                n.find(f"{W}pPr/{W}pStyle").set(W + "val", "BodyText")
                h.addnext(para("FirstParagraph", run(lines[0])))
        elif parts[0] == "next":
            p = next(e for e in doc.body.iter(W + "p") if flat(e).startswith(parts[1]))
            opening = re.match(r"\*\*(.+?)\*\*", lines[0])
            if opening and flat(p.getnext()).startswith(opening[1]):  # there already: the new words take its place
                drop(p.getnext())
            if flat(p.getnext()) != lines[0]:
                put_after(p, [para("BodyText", bold_start(doc, lines[0]))])
        elif parts[0] == "drop":
            for p in [e for e in doc.body if e.tag == W + "p" and flat(e).startswith(parts[1])]:
                drop(p)
        elif parts[0] == "section":
            put_section(doc, parts[1], parts[2], parts[3], body)
        elif parts[0] == "add":
            title, heading, where = c["places"][0], c["section"], c["where"]
            for g in doc.find(c["ref"]):
                for e in g:
                    drop(e)
            at = place_for(doc, title, heading, where)
            c["fields"] = [(a, v if a == "Website" else links(v)) for a, v in c["fields"]]
            put_after(at, entry(doc, c, mark(title), None))
        elif parts[0] == "see":
            for title in c["places"]:
                have = {without_pages("See " + re.sub(r"\{[^}]+\}", "0", x)) for x in lines}
                for e in group(doc, title, c["section"]):
                    if style(e).startswith("SeeLine") and without_pages(text(e)) in have:
                        drop(e)
                at = place_for(doc, title, c["section"], c["where"])
                nxt = at.getnext()
                more = nxt is not None and nxt.tag == W + "p" and style(nxt).startswith("SeeLine")
                put_after(at, [see_line(x, i == len(lines) - 1 and not more) for i, x in enumerate(lines)])
        else:
            raise SystemExit(f"an action this tool doesn't know: {parts[0]}")
        print(head)
    groups_line(doc)
    # A page number's bookmark ends in the name of the page the entry is on.
    names = {b.get(W + "name") for b in doc.root.iter(W + "bookmarkStart")}
    for i in doc.root.iter(W + "instrText"):
        m = re.search(r"(e[A-Z]+\d+)@", i.text or "")
        if m:
            full = [n for n in names if re.fullmatch(m[1] + r"(NAT|n[A-Z]\w+)", n)]
            if len(full) != 1:
                raise SystemExit(f"{m[1]}: no entry to point to")
            i.text = i.text.replace(m[0], full[0])


def nation_mark(name: str) -> str:
    """The bookmark of a nation's heading, or of a language note, in the section SECTION."""
    if name.startswith("!"):  # a Nation with a section of its own
        return mark(name[1:])
    return ("pn" + re.sub(r"[^A-Za-z0-9]", "", name))[:40]


def links(t: str) -> str:
    """Text with its web addresses made to break after a slash."""
    return re.sub(r"https?://\S+", lambda m: web(m[0]), t)


def words(doc: Doc, t: str) -> str:
    """The runs of a line of the section's file: italics, web addresses and page numbers."""
    out = ""
    for part in re.split(r"(\*[^*]+\*|\{(?:guide|p):[^}]+\}|\{[A-Z]+-\d+\})", t):
        if part.startswith("*"):
            out += run(part.strip("*"), ITALIC)
        elif re.fullmatch(r"\{[A-Z]+-\d+\}", part):  # apply() finds the page the entry is on
            out += page_field("e" + part[1:-1].replace("-", "") + "@")
        elif part.startswith("{"):
            kind, _, name = part[1:-1].partition(":")
            out += page_field(guide_mark(doc, name) if kind == "guide" else nation_mark(name))
        elif part:
            out += run(links(part).replace("p. ", "p.\u00a0") if part.endswith("p. ") else links(part))
    return out


def bold_start(doc: Doc, t: str) -> str:
    """The runs of a paragraph that may open with **words** in bold."""
    m = re.match(r"\*\*(.+?)\*\*(.*)", t, re.S)
    return run(m[1], BOLD) + words(doc, m[2]) if m else words(doc, t)


def bullets(doc: Doc, block: str) -> list:
    """The paragraphs of a list, one from each "- " line."""
    out = []
    for x in block.split("\n"):
        p = para("Compact", bold_start(doc, x[2:]))
        p.find(W + "pPr").append(etree.fromstring(
            f'<w:numPr {NS}><w:ilvl w:val="0"/><w:numId w:val="{BULLETS}"/></w:numPr>'))
        out.append(p)
    return out


def guide_mark(doc: Doc, title: str) -> str:
    """The bookmark of a guide in the copy of the volume."""
    for e in doc.body.iter(W + "bookmarkStart"):
        n = e.getnext()
        if e.get(W + "name").startswith("g") and n is not None and style(n) == "Heading3" and flat(n) == title:
            return e.get(W + "name")
    raise SystemExit(f"no guide “{title}” in the copy of the volume")


def new_header(doc: Doc, title: str) -> str:
    """The id of a running header that says `title`, made like the last Nation's where there is none yet."""
    rels, types = "word/_rels/document.xml.rels", "[Content_Types].xml"
    for name, data in doc.z.items():
        if name.startswith("word/headerRH") and f">{esc(title)}<" in data.decode("utf-8"):
            return re.search(rf'Id="([^"]+)"[^>]*Target="{Path(name).name}"|Target="{Path(name).name}"[^>]*Id="([^"]+)"',
                             doc.z[rels].decode("utf-8")).group(1)
    last = max(n for n in doc.z if re.fullmatch(r"word/headerRH\d+\.xml", n))
    old = Path(last).stem.removeprefix("header")
    new = f"RH{int(old[2:]) + 1:03d}"
    root = etree.fromstring(doc.z[last])
    words = [t for t in root.iter(W + "t") if t.text]
    words[0].text = title
    for t in words[1:]:
        t.text = ""
    doc.z[f"word/header{new}.xml"] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    for part, tag in ((rels, "Relationship"), (types, "Override")):
        data = doc.z[part].decode("utf-8")
        m = re.search(rf"<{tag} [^>]*header{old}\.xml[^>]*>", data)
        if m:
            data = data.replace(m[0], m[0] + m[0].replace(old, new))
        elif tag == "Relationship":
            raise SystemExit(f"no relationship for {last}")
        doc.z[part] = data.encode("utf-8")
    return f"rId{new}"


def read_maps() -> tuple[str, dict[str, dict]]:
    """The text of "Nation Maps", and each map by its number."""
    intro, *rest = re.split(r"^## ", (MAPS / "maps.md").read_text(encoding="utf-8"), flags=re.M)
    maps = {}
    for block in rest:
        head, alt, *caption = [x.strip() for x in block.strip().split("\n") if x.strip()]
        number, title, width = [x.strip() for x in head.split("|")]
        maps[number] = {"title": title, "width": float(width), "alt": alt.removeprefix("Alt: "), "caption": caption,
                        "file": next(f for f in sorted(MAPS.glob(f"{number}.*")) if f.suffix in (".jpg", ".png"))}
    return intro.partition("\n")[2], maps


def map_paras(doc: Doc, number: str, m: dict) -> list:
    """The picture of a map and the words under it."""
    f, rels, types = m["file"], "word/_rels/document.xml.rels", "[Content_Types].xml"
    name, rid = f"map{f.name}", f"rIdMap{number}"
    doc.z[f"word/media/{name}"] = f.read_bytes()
    if f'"{rid}"' not in doc.z[rels].decode("utf-8"):
        doc.z[rels] = doc.z[rels].replace(b"</Relationships>", (
            '<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
            f'Id="{rid}" Target="media/{name}"/></Relationships>').encode())
    ext = f.suffix[1:]
    if f'Extension="{ext}"' not in doc.z[types].decode("utf-8"):
        doc.z[types] = doc.z[types].replace(b"<Default ", (
            f'<Default Extension="{ext}" ContentType="image/{"jpeg" if ext == "jpg" else ext}"/><Default ').encode(), 1)
    with Image.open(f) as im:
        cx, cy = round(m["width"] * 914400), round(m["width"] * 914400 * im.height / im.width)
    a = "http://schemas.openxmlformats.org/drawingml/2006"
    n, alt = 9000 + int(number), esc(m["alt"]).replace('"', "&quot;")
    p = para("BodyText", f"""<w:r><w:drawing><wp:inline xmlns:wp="{a}/wordprocessingDrawing">
        <wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{n}" name="Map {number}" descr="{alt}"/>
        <a:graphic xmlns:a="{a}/main"><a:graphicData uri="{a}/picture"><pic:pic xmlns:pic="{a}/picture">
        <pic:nvPicPr><pic:cNvPr id="{n}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>
        <pic:blipFill><a:blip xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:embed="{rid}"/>
        <a:stretch><a:fillRect/></a:stretch></pic:blipFill>
        <pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
        <a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>
        </wp:inline></w:drawing></w:r>""")
    ppr = p.find(W + "pPr")
    if m["caption"]:
        ppr.append(etree.fromstring(f"<w:keepNext {NS}/>"))
    ppr.append(etree.fromstring(f'<w:spacing {NS} w:before="60" w:after="80"/>'))
    side = round(min(0, TEXT_WIDTH - m["width"]) / 2 * 1440)  # a wide map reaches a little into both margins
    if side:
        ppr.append(etree.fromstring(f'<w:ind {NS} w:left="{side}" w:right="{side}"/>'))
    return [p] + [para("MapCaption", words(doc, x)) for x in m["caption"]]


def nation_maps(doc: Doc) -> None:
    """The text of "Nation Maps", and the map on each Nation's first page."""
    intro, maps = read_maps()
    head = next(e for e in doc.body.iter(W + "p") if style(e) == "Heading2" and flat(e) == "Nation Maps")
    old = []
    for e in head.itersiblings():
        if e.tag != W + "p" or style(e).startswith("Heading"):
            break
        old.append(e)
    new = []
    for i, b in enumerate(x.strip() for x in re.split(r"\n\s*\n", intro) if x.strip()):
        kind = "MapCaption" if b.startswith("Map sources: ") else "BodyText" if i else "FirstParagraph"
        new.append(para(kind, bold_start(doc, b)))
    for e in old:
        drop(e)
    put_after(head, new)
    for number, m in maps.items():
        here = next((e for e in doc.place(m["title"]) if e.tag == W + "p" and next(e.iter(BLIP), None) is not None), None)
        if here is None:  # a map of the section, which its file places
            continue
        while here.getnext().tag == W + "p" and style(here.getnext()) == "MapCaption":
            doc.body.remove(here.getnext())
        for x in reversed(map_paras(doc, number, m)):
            here.addnext(x)
        doc.body.remove(here)


def drop_unused_pictures(doc: Doc) -> None:
    """Take out of the file the pictures that no page shows any more."""
    rels = "word/_rels/document.xml.rels"
    used = {v for b in doc.root.iter(BLIP) for v in b.attrib.values()}
    for m in re.finditer(r'<Relationship [^>]*relationships/image"[^>]*>', doc.z[rels].decode("utf-8")):
        if re.search(r' Id="([^"]+)"', m[0])[1] not in used:
            doc.z[rels] = doc.z[rels].replace(m[0].encode(), b"")
            doc.z.pop("word/" + re.search(r'Target="([^"]+)"', m[0])[1], None)


def homelands(doc: Doc) -> None:
    """The section after the Nations' own, from its file."""
    blocks = [b.strip() for b in re.split(r"\n\s*\n", HOMELANDS.read_text(encoding="utf-8")) if b.strip()]
    title, maps = blocks[0].removeprefix("# "), read_maps()[1]
    regions: dict[str, list[str]] = {}
    for b in blocks:
        if b.startswith("## "):
            regions[b[3:]] = []
        elif b.startswith("### "):
            regions[list(regions)[-1]].append(b[4:])
    marks = [nation_mark(n) for names in regions.values() for n in names]
    if title != SECTION or len(set(marks)) != len(marks):
        raise SystemExit("the section's title is not SECTION, or two of its nations would have one bookmark")
    out, after_heading = [para("Heading1", run(title))], True
    for b in blocks[1:]:
        lines, was_heading, after_heading = b.split("\n"), after_heading, False
        if b.startswith("#"):
            level, _, name = b.partition(" ")
            anchor = doc.bookmark(nation_mark(name)) if level == "###" or not regions.get(name, True) else ""
            out.append(para(f"Heading{len(level)}", anchor + run(name)))
            after_heading = True
        elif re.fullmatch(r"\*\*[^*]+\*\*", lines[0]) and len(lines) > 1:
            m = re.fullmatch(r"Checked: (.+?) · Ref\. ([A-Z]+-\d+)", lines[-1])
            if not m:
                raise SystemExit(f"{lines[0]}: an entry needs “Checked: … · Ref. …” last")
            fields = [tuple(x.split(": ", 1)) for x in lines[1:-1]]
            c = {"name": lines[0].strip("*"), "checked": m[1], "ref": m[2],
                 "fields": [(a, v if a == "Website" else links(v)) for a, v in fields]}
            out += entry(doc, c, mark(title), None)
        elif b.startswith("See "):
            out += [para("SeeLine" if x is lines[-1] else "SeeLineKeep", run("See", ITALIC) + words(doc, x[3:])) for x in lines]
        elif b.startswith("- "):
            out += bullets(doc, b)
        elif re.match(r"Sources?(, read| for )", b):
            out.append(para("MapCaption", words(doc, b)))
        elif b.startswith("{map:"):
            out += map_paras(doc, b[5:-1], maps[b[5:-1]])
            after_heading = was_heading
        elif b == "{contents}":
            for region, names in regions.items():
                if not names:
                    continue
                inner = run(" · ").join(run(f"{n} (p.\u00a0") + page_field(nation_mark(n)) + run(")") for n in names)
                out.append(para("BodyText", run(f"{region}:", BOLD) + run(" ") + inner))
        else:
            note = re.match(r"\*\*Language note, (.+?):\*\*", b)
            anchor = doc.bookmark(nation_mark("note " + note[1])) if note else ""
            out.append(para("FirstParagraph" if was_heading else "BodyText",
                            anchor + bold_start(doc, b)))
            if re.fullmatch(r"\*\*[^*]+:\*\*", b):  # it opens a list, so it stays with it
                out[-1].find(W + "pPr").append(etree.fromstring(f"<w:keepNext {NS}/>"))
    name = mark(title)
    start = next((e for e in doc.body if e.tag == W + "bookmarkStart" and e.get(W + "name") == name), None)
    if start is None:  # after the last Nation's page: the marks that close there first, then this section
        end_of_last = [e for e in doc.body if e.tag == W + "p" and e.find(f"{W}pPr/{W}sectPr") is not None
                       and e in doc.place(NATIONS_LAST)][-1]
        at, e = end_of_last, end_of_last.getnext()
        while e.get(W + "name") != "rnnNNL":
            nxt = e.getnext()
            if e.tag == W + "bookmarkEnd":
                at.addnext(e)
                at = e
            e = nxt
        i, doc.next_id = doc.next_id, doc.next_id + 1
        start = etree.fromstring(f'<w:bookmarkStart {NS} w:id="{i}" w:name="{name}"/>')
        at.addnext(start)
        start.addnext(etree.fromstring(f'<w:bookmarkEnd {NS} w:id="{i}"/>'))
        sect = copy.deepcopy(end_of_last.find(f"{W}pPr/{W}sectPr"))
    else:
        sect = None
    while not (start.getnext().tag == W + "bookmarkEnd" and start.getnext().get(W + "id") == start.get(W + "id")):
        old = start.getnext()
        sect = old.find(f"{W}pPr/{W}sectPr") if old.find(f"{W}pPr/{W}sectPr") is not None else sect
        doc.body.remove(old)
    sect.find(W + "headerReference").set(
        "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id", new_header(doc, title))
    out[-1].find(W + "pPr").append(sect)
    for x in reversed(out):
        start.addnext(x)
    contents = next(e for e in doc.body.iter(W + "p") if flat(e).startswith("In this collection: "))
    if title not in flat(contents):
        last = next(r for r in contents.iter(W + "r") if text(r).replace("\u00a0", " ") == f") · {VOLUME} (p. ")
        for x in etree.fromstring(f"<w:p {NS}>{run(f') · {title} (p.\u00a0')}{page_field(name)}</w:p>"):
            last.addprevious(x)


def reprint(doc: Doc) -> None:
    """The copy of the volume and its Notes, from the text of the volume."""
    c = book.Concepts()
    v = next(v for v in c.volumes if v["name"] == VOLUME)
    w = book.Word()
    w.marks = doc.next_id + 1000
    blocks = book.read_md("\n".join(c.guide_md(g, 3) for g in v["books"]))
    book.numbered_guides(w, blocks, 3, True)
    guides, w.out = w.out, []
    book.note_heads(w, book.read_md("\n".join(c.notes_md(g, 3) for g in v["books"] if g.notes)), 3)
    notes = w.out
    if w.links:
        raise SystemExit("the copy has links the file can't carry")

    def put(start: str, keep: int, new: list[str]) -> None:
        """Replace what follows the first `keep` paragraphs after a bookmark, up to where the bookmark ends."""
        s = next(e for e in doc.body if e.tag == W + "bookmarkStart" and e.get(W + "name") == start)
        end = next(e for e in doc.body if e.tag == W + "bookmarkEnd" and e.get(W + "id") == s.get(W + "id"))
        at, seen = s, 0
        while seen < keep:
            at = at.getnext()
            seen += at.tag == W + "p"
        while at.getnext() is not end:
            doc.body.remove(at.getnext())
        joined = etree.fromstring(f"<w:body {NS} xmlns:r='http://schemas.openxmlformats.org/officeDocument/2006/"
                                  f"relationships'>{''.join(new)}</w:body>")
        for x in reversed(list(joined)):
            at.addnext(x)

    put("rnnNNL", 2, guides)
    put("rntTop", 3, notes)
    abbreviations = next(e for e in doc.body if e.tag == W + "p" and flat(e).startswith("Abbreviations: "))
    abbreviations.getparent().replace(abbreviations, para("BodyText", run(
        book.ABBREVIATIONS.read_text(encoding="utf-8").strip().replace("*", ""))))
    # List numbers: the copy's bullets, and one list for each numbered list.
    shift = {str(i): COPY_FIRST_NUM + k for k, (i, _) in enumerate(w.nums)}
    e = next(e for e in doc.body if e.tag == W + "bookmarkStart" and e.get(W + "name") == "rnnNNL")
    while e is not None:
        for n in e.iter(W + "numId"):
            if n.get(W + "val") in shift:
                n.set(W + "val", str(shift[n.get(W + "val")]))
        e = e.getnext()
    num = doc.z["word/numbering.xml"].decode("utf-8")
    num = re.sub(r'<w:num w:numId="3\d{3}">.*?</w:num>', "", num, flags=re.S)
    extra = "".join(
        f'<w:num w:numId="{COPY_FIRST_NUM + k}"><w:abstractNumId w:val="{a}"/>'
        + ('<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride>' if a == book.DECIMAL else "")
        + "</w:num>" for k, (_, a) in enumerate(w.nums))
    doc.z["word/numbering.xml"] = num.replace("</w:numbering>", extra + "</w:numbering>").encode("utf-8")


def directory_pages(doc: Doc) -> None:
    """The page numbers that point into the Directory."""
    d = Doc(SRC / "Directory.docx")
    with tempfile.TemporaryDirectory() as t:
        pages = book.mark_pages(book.to_pdf(SRC / "Directory.docx", Path(t), marks=True))
    where, area, before = {}, None, None
    for e in d.body:
        if e.tag == W + "bookmarkStart":
            before = e.get(W + "name")
        elif e.tag == W + "p":
            if style(e) == "Heading1":
                area = flat(e)
                where.setdefault((area, ""), pages.get(before))
            for b in e.findall(W + "bookmarkStart"):
                if b.get(W + "name") in pages and style(e).startswith("Entry"):
                    where.setdefault((area, flat(e).split("\n")[0]), pages[b.get(W + "name")])

    def page_of(area: str, name: str = "") -> int:
        hits = [p for (a, n), p in where.items() if a == area and (n.startswith(name) if name else n == "")]
        if not hits or hits[0] is None:
            raise SystemExit(f"the Directory has no “{name}” under “{area}”")
        return hits[0]

    for e in doc.body.iter(W + "p"):
        whole = "".join(t.text or "" for t in e.iter(W + "t")).replace("\u00a0", " ")
        if style(e).startswith("SeeLine") and "Directory, p. " in whole:
            m = re.match(r"See (.+), (.+?),? \(?Directory, p\. (\d+)", flat(e))
            name = re.sub(r" \((?:Canton office|Legal Line).*$", "", m[1])
            old, new = f"Directory, p.\u00a0{m[3]}", f"Directory, p.\u00a0{page_of(m[2], name)}"
            if not replace(e, old, new):
                raise SystemExit(f"could not set the page in: {flat(e)}")
        elif whole.startswith("In the Directory, also see:"):
            for name, n in re.findall(r"([A-Z][\w. ]+?)(?:, p\.| \(p\.) (\d+)", whole):
                name = name.removeprefix("New York State (")
                old = f"p.\u00a0{n}"
                spot = next(s for s in (f"{name}, {old}", f"{name} ({old}", f"{name.replace('St. ', 'St.\u00a0')} ({old}")
                            if s in "".join(t.text or "" for t in e.iter(W + "t")))
                replace(e, spot, spot[:-len(n)] + str(page_of(name)))


def in_the_directory() -> list[str]:
    """The pages of this resource that the Directory and the county files give. Returns the files changed."""
    doc = Doc(FILE)
    with tempfile.TemporaryDirectory() as t:
        marks = book.mark_pages(book.to_pdf(FILE, Path(t), marks=True))
    pages, before = {}, None
    for e in doc.body:
        if e.tag == W + "bookmarkStart":
            before = e.get(W + "name")
        elif e.tag == W + "p" and style(e) == "Heading1" and before in marks:
            pages.setdefault(flat(e), marks[before])
    changed = []
    for path in [SRC / "Directory.docx"] + sorted((SRC / "Counties").glob("*.docx")):
        d, n, index = Doc(path), 0, False
        for e in d.body:
            if e.tag == W + "bookmarkStart":
                index = e.get(W + "name") == "ixNations"
            if e.tag != W + "p" or not (index or flat(e).startswith("Native Nations ")):
                continue
            for m in re.finditer(r"(\(p\.|, p\.) (\d+)", flat(e)):
                name = next((x for x in sorted(pages, key=len, reverse=True)
                             if re.search(rf"(?:^|\W){re.escape(x)}(?: \([^)]*\))? ?$", flat(e)[:m.start()])), None)
                if name is None:
                    raise SystemExit(f"{path.name}: no page here for “{flat(e)}”")
                if int(m[2]) != pages[name]:
                    whole = "".join(t.text or "" for t in e.iter(W + "t"))
                    i = whole.replace("\u00a0", " ").index(name)
                    old = whole[i:i + m.end() - flat(e).index(name)]
                    if not replace(e, old, old[:-len(m[2])] + str(pages[name])):
                        raise SystemExit(f"could not set the page in: {flat(e)}")
                    n += 1
        if n:
            d.save()
            changed.append(path.stem)
    return changed


def main(args: list[str]) -> None:
    doc = Doc(FILE)
    homelands(doc)
    if args:
        apply(doc, Path(args[0]))
    nation_maps(doc)
    drop_unused_pictures(doc)
    reprint(doc)
    edition = json.loads((REPO / "text/edition.json").read_text())["edition"]
    for p in doc.body.iter(W + "p"):
        m = re.search(rf"(Edition |edition )({DATE})", "".join(t.text or "" for t in p.iter(W + "t")))
        if m and m[2] != edition:
            replace(p, m[0], m[1] + edition)
    directory_pages(doc)
    doc.save()
    if update_pages(FILE):
        raise SystemExit("page numbers did not settle")
    print("Directory files with a new page number of this resource:", ", ".join(in_the_directory()) or "none")


if __name__ == "__main__":
    main(sys.argv[1:])
