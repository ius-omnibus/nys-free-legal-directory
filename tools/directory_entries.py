"""Change the Directory's entries in every Word file that carries them, from one list of changes.

    python3 tools/directory_entries.py text/directory/2026-12-22.md     apply the list
    python3 tools/directory_entries.py --recount                        only recount the "See also" lines
    python3 tools/directory_entries.py --pages                          only bring page numbers up to date

An entry is in the whole Directory once, and written out in the file of each county it serves, so one
change can touch many files. The list is Markdown. Each change starts with a line "## action | ...":

    ## add | place | section | where           a new entry: a **Name** line, then "Label: text" lines, then
                                               "Checked: <date> · Ref. <number>"
    ## see | place | section | where           a line that points to an entry elsewhere (starts with "See")
    ## change | <reference number>             new text for the labels given; the other lines stay
    ## remove | <reference number>

place    Statewide, National, New York City, or one or more counties ("Franklin County, Essex County")
section  4.2 and so on; a section the place does not have yet is made
where    end (the default), first, "after RES-0495", "before <bookmark>", "end <heading>" or
         "in <heading>" (its place by name in that group)

Applying a list twice does no harm: an entry whose reference number is already there is replaced.
Statewide's and National's entries are counted again for the "See also ... resources" lines of the counties.
"""
from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "source" / "1 Directory"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
SECTIONS = {"1.1": "Courts", "1.2": "Court Services", "2.1": "Civil Legal Help", "2.2": "Criminal and Family Court",
            "2.3": "Law School Clinics", "2.4": "Specialized Legal Help", "2.5": "Financial Assistance",
            "3.1": "Legal Hotlines", "3.2": "Guides & Websites", "4.1": "Government Offices", "4.2": "Crisis Hotlines",
            "4.3": "Community Support", "4.4": "Support for Adjacent Issues", "4.5": "Adjacent Financial Assistance"}
NATIONAL = "National Services Available in NYS"
BOROUGHS = {"The Bronx": "Bronx (Bronx County)", "Brooklyn": "Brooklyn (Kings County)",
            "Manhattan": "Manhattan (New York County)", "Queens": "Queens (Queens County)",
            "Staten Island": "Staten Island (Richmond County)"}
NUMBERS = ("no one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
           "seventeen eighteen nineteen twenty").split()
LONG, VERY_LONG = 1000, 1390  # letters: past the first an entry's name is its own paragraph; past the second it may split
PHONE = re.compile(r"(\(\d{3}\)) (\d{3})-(\d{4})")


# ------------------------------------------------------------------ Word files

def style(p) -> str:
    s = p.find(f"{W}pPr/{W}pStyle")
    return s.get(W + "val") if s is not None else ""


def text(p) -> str:
    out = []
    for x in p.iter(W + "t", W + "br", W + "noBreakHyphen"):
        out.append("\n" if x.tag == W + "br" else "-" if x.tag == W + "noBreakHyphen" else x.text or "")
    return "".join(out)


def esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def run(t: str, props: str = "") -> str:
    """A run of text; phone numbers are kept on one line, as in the rest of the book."""
    rpr = f"<w:rPr>{props}</w:rPr>" if props else ""
    t = PHONE.sub("\\1\u00a0\\2\u2060\\3", t)
    hyphen = f"<w:r>{rpr}<w:noBreakHyphen/></w:r>"
    return hyphen.join(f'<w:r>{rpr}<w:t xml:space="preserve">{esc(x)}</w:t></w:r>' for x in t.split("\u2060"))


def web(u: str) -> str:
    """An address that can break after a slash and never at a hyphen."""
    return re.sub(r"(//|/)", "\\1\u200b", u).replace("-", "\u2011")


BOLD, ITALIC, BR = "<w:bCs/><w:b/>", "<w:iCs/><w:i/>", "<w:r><w:br/></w:r>"


def para(style_name: str, inner: str):
    return etree.fromstring(f'<w:p {NS}><w:pPr><w:pStyle w:val="{style_name}"/></w:pPr>{inner}</w:p>')


def field_runs(label: str, value: str) -> str:
    if label == "Website":
        value = web(value)
    if label == "Best Contact":
        return run("Best Contact:", BOLD) + run(" ") + run(value)
    return run(f"{label}: {value}")


class Doc:
    def __init__(self, path: Path):
        self.path = path
        self.z = {n.filename: zipfile.ZipFile(path).read(n) for n in zipfile.ZipFile(path).infolist()}
        self.root = etree.fromstring(self.z["word/document.xml"])
        self.body = self.root.find(W + "body")
        self.next_id = max([int(b.get(W + "id")) for b in self.root.iter(W + "bookmarkStart")] + [0]) + 1

    def save(self) -> None:
        self.z["word/document.xml"] = etree.tostring(self.root, xml_declaration=True, encoding="UTF-8", standalone=True)
        with zipfile.ZipFile(self.path, "w", zipfile.ZIP_DEFLATED) as out:
            for name, data in self.z.items():
                out.writestr(name, data)

    def bookmark(self, name: str) -> str:
        i = self.next_id
        self.next_id += 1
        return f'<w:bookmarkStart w:id="{i}" w:name="{name}"/><w:bookmarkEnd w:id="{i}"/>'

    # An area or county runs from its Heading1 to the next one; a section from its Heading2.
    def place(self, title: str) -> list:
        out = None
        for e in self.body:
            if e.tag == W + "p" and style(e) == "Heading1":
                if out is not None:
                    return out
                if text(e).replace("\u00a0", " ").strip() == title:
                    out = []
            if out is not None:
                out.append(e)
        return out or []

    def section(self, title: str, code: str) -> list:
        out = None
        for e in self.place(title):
            if e.tag == W + "p" and style(e) in ("Heading2", "GroupLabel"):
                if out is not None:
                    return out
                if style(e) == "Heading2" and text(e).startswith(code + " "):
                    out = []
            if out is not None:
                out.append(e)
        return out or []

    def sections(self) -> dict:
        """(place, section) -> its elements, for the whole file in one pass; good until something is added."""
        out, title, key = {}, None, None
        for e in self.body:
            s = style(e) if e.tag == W + "p" else ""
            if s == "Heading1":
                title, key = text(e).replace("\u00a0", " ").strip(), None
            elif s in ("Heading2", "GroupLabel"):
                m = re.match(r"(\d\.\d) ", text(e)) if s == "Heading2" else None
                key = (title, m.group(1)) if m else None
            if key:
                out.setdefault(key, []).append(e)
        return out

    @staticmethod
    def count(section: list) -> int:
        """The entries of a section: each has a bookmark with its reference number."""
        return sum(1 for e in section
                   if e.tag == W + "p" and any(b.get(W + "name").startswith("e") for b in e.findall(W + "bookmarkStart")))

    def find(self, ref: str) -> list[list]:
        """Each copy of the entry with this reference number: its one or more paragraphs."""
        name = "e" + ref.replace("-", "")
        out = []
        for e in self.body.findall(W + "p"):
            marks = [b.get(W + "name") for b in e.findall(W + "bookmarkStart")]
            if not any(re.fullmatch(name + r"[A-Z]*[a-z]?\w*", m) and not m[len(name):len(name) + 1].isdigit() for m in marks):
                continue
            group = [e]
            n = e.getnext()
            while style(e) == "EntryTitle" and n is not None and n.tag == W + "p" and style(n) in ("EntryLong", "EntrySplit"):
                group.append(n)
                n = n.getnext()
            out.append(group)
        return out


# ------------------------------------------------------------------ the list of changes

def read_list(path: Path) -> list[dict]:
    out = []
    for block in re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
        head, _, body = block.partition("\n")
        parts = [x.strip() for x in head.split("|")]
        c = {"do": parts[0], "lines": [x for x in body.strip().split("\n") if x.strip()], "head": head}
        if c["do"] in ("add", "see"):
            c["places"] = ([parts[1]] if parts[1] in ("Statewide", "National", "New York City")
                           else [x.strip() for x in parts[1].split(",")])
            c["section"], c["where"] = parts[2], parts[3] if len(parts) > 3 else "end"
        else:
            c["ref"] = parts[1]
        if c["do"] == "add":
            m = re.fullmatch(r"Checked: (.+?) · Ref\. ([A-Z]+-\d+)", c["lines"][-1])
            if not m or not re.fullmatch(r"\*\*.+\*\*", c["lines"][0]):
                raise SystemExit(f"{head}: an entry needs a **Name** first and “Checked: … · Ref. …” last")
            c["checked"], c["ref"] = m.groups()
            c["name"] = c["lines"][0].strip("*")
            c["fields"] = [tuple(x.split(": ", 1)) for x in c["lines"][1:-1]]
        out.append(c)
    return out


def entry(doc: Doc, c: dict, suffix: str, served: str | None) -> list:
    fields = ([("Area served", served)] if served else []) + c["fields"]
    title = doc.bookmark("e" + c["ref"].replace("-", "") + suffix) + run(c["name"], BOLD)
    inner = BR.join(field_runs(a, b) for a, b in fields) + BR + record(c["checked"], c["ref"])
    size = len(c["name"]) + sum(len(a) + len(b) + 3 for a, b in fields)
    if size <= LONG:
        return [para("Entry", title + BR + inner)]
    return [para("EntryTitle", title), para("EntryLong" if size <= VERY_LONG else "EntrySplit", inner)]


def record(checked: str, ref: str) -> str:
    return run(f"Details checked {checked} · Ref. {ref}", '<w:rStyle w:val="RecordNote"/>')


def put_after(at, new: list) -> None:
    """New paragraphs after `at`. A section of the file that ended at `at` now ends at the last of them."""
    for x in reversed(new):
        at.addnext(x)
    end = at.find(f"{W}pPr/{W}sectPr")
    if new and end is not None:
        new[-1].find(W + "pPr").append(end)


def drop(e) -> None:
    end = e.find(f"{W}pPr/{W}sectPr")
    if end is not None:
        back = e.getprevious()
        while back.tag != W + "p":
            back = back.getprevious()
        back.find(W + "pPr").append(end)
    e.getparent().remove(e)


def new_section(doc: Doc, title: str, code: str, suffix: str) -> None:
    """An empty section, at the end of the place's part of the same group."""
    before = [k for k in SECTIONS if k < code]
    last = next(s for s in (doc.section(title, k) for k in reversed(before)) if s)
    at = last[-1]
    while at.tag != W + "bookmarkEnd":  # after the entries, inside the marks that close there
        at = at.getprevious() if at.getprevious() is not None and at in last else last[-1]
        if at is last[0]:
            at = last[-1]
            break
    i = doc.next_id
    doc.next_id += 1
    for x in reversed([etree.fromstring(f'<w:bookmarkStart {NS} w:id="{i}" w:name="s{code.replace(".", "")}{suffix}"/>'),
                       para("Heading2", run(f"{code} {SECTIONS[code]}")),
                       etree.fromstring(f'<w:bookmarkEnd {NS} w:id="{i}"/>')]):
        first_end = next(e for e in last if e.tag == W + "bookmarkEnd")
        first_end.addnext(x)
    close = [e for e in last if e.tag == W + "p" and style(e) == "ClosingNote"]
    if close:  # a file's closing note, and the blank line above it, stay at the end
        at = next(e for e in doc.body if e.tag == W + "bookmarkStart" and e.get(W + "id") == str(i)).getnext().getnext()
        blank = close[0].getprevious()
        at.addnext(close[0])
        if not text(blank).strip():
            at.addnext(blank)


def insert(doc: Doc, title: str, code: str, where: str, new: list, suffix: str) -> None:
    if not doc.section(title, code):
        new_section(doc, title, code, suffix)
    sec = doc.section(title, code)
    kind, _, arg = where.partition(" ")
    paras = [e for e in sec if e.tag == W + "p"]
    is_entry = lambda e: style(e).startswith("Entry")
    at = None  # insert after this paragraph
    if kind == "after":
        for e in paras:
            if any(b.get(W + "name").startswith("e" + arg.replace("-", "")) for b in e.findall(W + "bookmarkStart")):
                at = e
                while style(at) == "EntryTitle" or (at.getnext() is not None and style(e) == "EntryTitle"
                                                    and at.getnext().tag == W + "p"
                                                    and style(at.getnext()) in ("EntryLong", "EntrySplit")):
                    at = at.getnext()
    elif kind == "before":
        mark = next(e for e in sec if e.tag == W + "bookmarkStart" and e.get(W + "name") == arg)
        at = mark.getprevious()
    elif kind in ("in", "end") and arg:
        group, on = [], False
        for e in paras:
            if style(e) == "Heading3":
                on = text(e).strip() == arg
            if on:
                group.append(e)
        if not group:
            raise SystemExit(f"{title} {code}: no group “{arg}”")
        entries = [e for e in group if is_entry(e)]
        at = entries[-1] if entries else group[0]
        if kind == "in":
            name = re.sub(r"\W", "", text(new[0]).split("\n")[0].lower())
            heads = [e for e in entries if e.findall(W + "bookmarkStart")]
            later = next((e for e in heads if re.sub(r"\W", "", text(e).split("\n")[0].lower()) > name), None)
            if later is not None:
                at = later.getprevious()
    if at is None:
        entries = [e for e in paras if is_entry(e)]
        at = paras[0] if kind == "first" or not entries else entries[-1]
        if kind != "first":  # after the pointers already added there
            while at.getnext() is not None and at.getnext().tag == W + "p" and style(at.getnext()) == "SeeLine" \
                    and not text(at.getnext()).startswith("See also"):
                at = at.getnext()
    put_after(at, new)


def county_file(name: str) -> Path:
    return SRC / "Counties" / f"{BOROUGHS.get(name, name)}.docx"


def targets(place: str) -> list[tuple[Path, str, str, str | None]]:
    """(file, heading, end of the entry's bookmark, the "Area served" line there) for one place."""
    if place == "Statewide":
        return [(SRC / "Directory.docx", "Statewide", "SW", None), (SRC / "Statewide.docx", "Statewide", "SW", None)]
    if place == "National":
        return [(SRC / "Directory.docx", NATIONAL, "NATL", None), (SRC / "National Services.docx", NATIONAL, "NATL", NATIONAL)]
    if place == "New York City":
        return [(SRC / "Directory.docx", place, "NYC", None)] + [(county_file(b), b, "NYC", place) for b in BOROUGHS]
    code = "c" + re.sub(r"\W", "", place.replace(" County", ""))
    return [(SRC / "Directory.docx", place, code, None), (county_file(place), place, code, None)]


def change(p_group: list, c: dict) -> None:
    """New text for some of an entry's lines; the paragraphs and the other lines stay as they are."""
    p = p_group[-1]
    lines, cur = [], []
    ppr = p.find(W + "pPr")
    for e in [x for x in p if x is not ppr]:
        if e.tag == W + "r" and e.find(W + "br") is not None:
            lines.append(cur)
            cur = []
        else:
            cur.append(e)
    lines.append(cur)
    line_text = lambda l: "".join(text(e) if e.tag != W + "r" else "".join(
        "-" if x.tag == W + "noBreakHyphen" else x.text or "" for x in e.iter(W + "t", W + "noBreakHyphen")) for e in l)
    make = lambda s: list(etree.fromstring(f"<w:p {NS}>{s}</w:p>"))
    for raw in c["lines"]:
        label, value = raw.split(": ", 1)
        if label == "Checked":
            ref = re.search(r"Ref\. (.+)$", line_text(lines[-1])).group(1)
            lines[-1] = make(record(value, ref))
            continue
        k = next((i for i, l in enumerate(lines) if line_text(l).startswith(label + ":")), None)
        if k is None:  # in the book's order of lines
            order = ["Who can use it", "Services", "Best Contact", "Phone", "Address", "Hours", "Website", "Email"]
            k = next((i for i, l in enumerate(lines) if any(line_text(l).startswith(o + ":") for o in order[order.index(label) + 1:])),
                     len(lines) - 1)
            lines.insert(k, make(field_runs(label, value)))
        else:
            lines[k] = make(field_runs(label, value))
    for e in [x for x in p if x is not ppr]:
        p.remove(e)
    for i, l in enumerate(lines):
        if i:
            p.append(make(BR)[0])
        for e in l:
            p.append(e)


# ------------------------------------------------------------------ counts and pages

SEE_ALSO = re.compile(r"^See also (\S+) (courts?|resources?) under (.+?)(, p\.\u00a0| in the .* file\.|,|$)")


def amount(n: int, noun: str) -> str:
    return f"{NUMBERS[n] if n <= 20 else n} {noun}{'' if n == 1 else 's'}"


def page_field(mark: str) -> str:
    return ('<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGEREF '
            f'{mark} \\h </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r>'
            '<w:r><w:fldChar w:fldCharType="end"/></w:r>')


def recount(docs: dict) -> int:
    """Bring every "See also N resources under ..." line up to date; add the line where a section is new."""
    whole = docs[SRC / "Directory.docx"]
    parts = whole.sections()
    counts: dict = {}

    def n_of(area, code):
        if (area, code) not in counts:
            counts[area, code] = whole.count(parts.get((area, code), []))
        return counts[area, code]
    wide = [(area, code) for area in ("Statewide", NATIONAL) for code in SECTIONS if n_of(area, code)]
    fixed = 0
    for path, doc in docs.items():
        if path.stem in ("Statewide", "National Services", "User's Guide"):
            continue
        in_whole = path.stem == "Directory"
        here = doc.sections()
        titles = [t for t in dict.fromkeys(t for t, _ in here) if t.endswith(" County") or t in BOROUGHS]
        for title in titles:
            for code in SECTIONS:
                sec = here.get((title, code), [])
                seen = {}
                for e in sec:
                    if e.tag != W + "p" or style(e) != "SeeLine":
                        continue
                    m = SEE_ALSO.match(text(e))
                    if not m:
                        continue
                    seen[m.group(3)] = e
                    n = n_of(m.group(3), code)
                    t = next(x for x in e.iter(W + "t") if f"{m.group(1)} {m.group(2)} under" in (x.text or ""))
                    now = t.text.replace(f"{m.group(1)} {m.group(2)}", amount(n, m.group(2).rstrip("s")), 1)
                    if now != t.text:
                        t.text = now
                        fixed += 1
                for area in ("Statewide", NATIONAL):
                    if (area, code) in wide and area not in seen:
                        if not sec:
                            raise SystemExit(f"{path.name}: {title} has no section {code}")
                        code_mark = f"s{code.replace('.', '')}{'SW' if area == 'Statewide' else 'NATL'}"
                        lead = f" {amount(n_of(area, code), 'court' if code == '1.1' else 'resource')} under {area}"
                        file = "Statewide" if area == "Statewide" else "National Services"
                        line = para("SeeLine", run("See also", ITALIC) + (
                            run(lead + ", p.\u00a0") + page_field(code_mark) + run(".") if in_whole
                            else run(f"{lead} in the {file} file.")))
                        other = seen.get(NATIONAL) if area == "Statewide" else None
                        if other is not None:
                            other.addprevious(line)
                        else:
                            [e for e in sec if e.tag == W + "p"][-1].addnext(line)
                        fixed += 1
    return fixed


def in_this_file(doc: Doc, title: str) -> None:
    """Statewide and National Services open with a list of their sections."""
    for e in doc.body.findall(W + "p"):
        if text(e).startswith("In this file: 1.1"):
            have = [f"{k} {v}" for k, v in SECTIONS.items() if doc.section(title, k)]
            runs = e.findall(W + "r")
            next(runs[0].iter(W + "t")).text = "In this file: " + " · ".join(have) + "."
            for r in runs[1:]:
                e.remove(r)


def update_pages(path: Path) -> int:
    """Set each page number in a Word file to the page its bookmark is on, as LibreOffice lays it out."""
    import tempfile
    from concepts_book import mark_pages, to_pdf
    changed = 0
    for _ in range(4):
        with tempfile.TemporaryDirectory() as t:
            pages = mark_pages(to_pdf(path, Path(t), marks=True))
        doc = Doc(path)
        changed = 0
        for p in doc.body.iter(W + "p"):
            mark = shown = None
            for r in p.iter(W + "r"):
                i = r.find(W + "instrText")
                if i is not None and "PAGEREF" in i.text:
                    mark, shown = i.text.split()[1], False
                c = r.find(W + "fldChar")
                if c is not None and mark:
                    shown = c.get(W + "fldCharType") == "separate"
                    if c.get(W + "fldCharType") == "end":
                        mark = None
                elif mark and shown and r.find(W + "t") is not None:
                    if mark not in pages:
                        raise SystemExit(f"{path.name}: no bookmark {mark}")
                    if r.find(W + "t").text != str(pages[mark]):
                        r.find(W + "t").text = str(pages[mark])
                        changed += 1
        if not changed:
            return 0
        doc.save()
    return changed


# ------------------------------------------------------------------ main

def apply(path: Path) -> None:
    changes = read_list(path)
    files = [SRC / f"{n}.docx" for n in ("Directory", "Statewide", "National Services")] + sorted((SRC / "Counties").glob("*.docx"))
    docs = {f: Doc(f) for f in files}
    for c in changes:
        if c["do"] in ("change", "remove"):
            copies = [(d, g) for d in docs.values() for g in d.find(c["ref"])]
            if not copies:
                raise SystemExit(f"{c['ref']}: not in the Directory")
            for _, g in copies:
                if c["do"] == "change":
                    change(g, c)
                else:
                    for e in g:
                        drop(e)
            print(f"{c['do']} {c['ref']}: {len(copies)} copies")
            continue
        n = 0
        if c["do"] == "add":
            for d in docs.values():
                for g in d.find(c["ref"]):
                    for e in g:
                        drop(e)
        for place in c["places"]:
            for file, title, suffix, served in targets(place):
                doc = docs[file]
                if not doc.place(title):
                    raise SystemExit(f"{file.name}: no heading “{title}”")
                if c["do"] == "add":
                    new = entry(doc, c, suffix, served)
                else:
                    t = " ".join(c["lines"])
                    for e in [e for e in doc.section(title, c["section"]) if e.tag == W + "p" and text(e).replace("\u00a0", " ") == "See " + t]:
                        drop(e)
                    new = [para("SeeLine", run("See", ITALIC) + run(" " + t))]
                insert(doc, title, c["section"], c["where"], new, suffix)
                n += 1
        print(f"{c['do']} {c['head'].split('|', 1)[1].strip()}: {n} files")
    print("See also lines brought up to date:", recount(docs))
    in_this_file(docs[SRC / "Statewide.docx"], "Statewide")
    in_this_file(docs[SRC / "National Services.docx"], NATIONAL)
    for d in docs.values():
        d.save()


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--recount"]:
        docs = {f: Doc(f) for f in [SRC / "Directory.docx"] + sorted((SRC / "Counties").glob("*.docx"))}
        print("See also lines brought up to date:", recount(docs))
        for d in docs.values():
            d.save()
    elif args == ["--pages"]:
        sys.exit(1 if update_pages(SRC / "Directory.docx") else 0)
    elif len(args) == 1:
        apply(Path(args[0]))
    else:
        sys.exit(__doc__)
