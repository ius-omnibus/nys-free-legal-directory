"""Build the Word files of Basic Legal Concepts from the text in text/.

    python3 tools/concepts_book.py                 every volume, Common Forms, the Glossary and the whole resource
    python3 tools/concepts_book.py --volumes 1 2   only these volumes, and the whole resource
    python3 tools/concepts_book.py --check         read the text and report problems; write nothing

The text is one Markdown file per guide, in text/concepts/<volume>/. text/concepts/volumes.json gives the order.
A guide's notes are at its end, under "### Notes". A note's label is a number, or a number and a letter for a note
added between two others ("4a"); the labels only join a note to its place in the text, and the printed numbers are
counted here, from 1 in each volume. So a change to one volume leaves every other volume's file as it is.
"supra note 4a" is a label in the same guide; "supra note [[Guide title#4a]]" is a label in another guide.

Page numbers (the Contents and the Word Index) come from a PDF of the same file, made with LibreOffice.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

REPO = Path(__file__).resolve().parent.parent
TEXT = REPO / "text"
SRC = REPO / "source" / "2 Basic Legal Concepts"
EDITION = json.loads((TEXT / "edition.json").read_text(encoding="utf-8"))["edition"]

DISCLAIMER = "This guide gives general information, not legal advice for a particular case."
SECTIONS_LINE = "Related Directory Sections:"
NO_PRINT = re.compile(r"\n<!-- ?NON-PRINTING.*", re.S)


# ------------------------------------------------------------------ the text

class Guide:
    def __init__(self, path: Path, volume: dict):
        raw = path.read_text(encoding="utf-8")
        raw = NO_PRINT.sub("\n", raw)
        m = re.match(r"\s*## (.+?)\n", raw)
        if not m:
            raise SystemExit(f"{path}: no title line")
        self.path, self.volume = path, volume
        self.title = typographic(m.group(1).strip())
        rest = raw[m.end():]
        body, _, notes = rest.partition("\n### Notes\n")
        self.body = re.sub(r"^\*Group:.*?\*\s*\n", "", body.strip() + "\n").strip()
        self.accessed, self.notes = "", []
        for block in re.split(r"\n\s*\n", notes.strip()):
            block = " ".join(block.split())
            if not block:
                continue
            m = re.match(r"(\d+[a-z]*)\\?\.\s+(.*)", block)
            if m:
                self.notes.append((m.group(1), m.group(2)))
            elif block.startswith("*Sources last accessed"):
                self.accessed = block
            else:
                raise SystemExit(f"{path}: a line in the notes is not a note: {block[:80]}")
        self.number: dict[str, int] = {}


def typographic(t: str) -> str:
    t = re.sub(r"(^|[\s(\[“])\"", r"\1“", t).replace('"', "”")
    return re.sub(r"(^|[\s(\[“])'", r"\1‘", t).replace("'", "’")


class Concepts:
    def __init__(self):
        self.volumes = json.loads((TEXT / "concepts" / "volumes.json").read_text(encoding="utf-8"))
        self.by_title: dict[str, Guide] = {}
        for i, v in enumerate(self.volumes, 1):
            v["num"] = i
            v["books"] = [Guide(TEXT / "concepts" / v["dir"] / f"{g}.md", v) for g in v["guides"]]
            n = 0
            for g in v["books"]:
                for label, _ in g.notes:
                    if label in g.number:
                        raise SystemExit(f"{g.path}: note {label} is there twice")
                    n += 1
                    g.number[label] = n
                if g.title != "Other Relevant Guides":
                    if g.title in self.by_title:
                        raise SystemExit(f"two guides are called {g.title}")
                    self.by_title[g.title] = g
        self.problems: list[str] = []
        self.forms = (TEXT / "concepts" / "common-forms.md").read_text(encoding="utf-8")
        self.glossary = []
        for v in self.volumes:
            p = TEXT / "glossary" / f"{v['dir']}.md"
            if p.exists():
                entries = [e.strip() for e in p.read_text(encoding="utf-8").split("\n\n")[1:] if e.strip()]
                entries.sort(key=glossary_key)
                self.glossary.append((v["name"], entries))
        self.check()

    def check(self):
        for g in self.by_title.values():
            used = re.findall(r"\^(\d+[a-z]*)\^", g.body)
            for label in dict.fromkeys(used):
                if label not in g.number:
                    self.problems.append(f"{g.title}: the text cites note {label}, which is not there")
            for label in g.number:
                if label not in used:
                    self.problems.append(f"{g.title}: note {label} is not cited in the text")
            order = [g.number[u] for u in dict.fromkeys(used) if u in g.number]
            if order != sorted(order):
                self.problems.append(f"{g.title}: notes are not cited in order: {order}")
            if DISCLAIMER not in g.body or SECTIONS_LINE not in g.body:
                self.problems.append(f"{g.title}: a closing line is missing")

    def refs(self, text: str, guide: Guide) -> str:
        """Labels to printed numbers, in one note or in a guide's text."""
        def other(m):
            title, label = typographic(m.group(1)), m.group(2)
            g = self.by_title.get(title)
            if g is None or label not in g.number:
                self.problems.append(f"{guide.title}: no note {label} in “{title}”")
                return m.group(0)
            where = "" if g.volume is guide.volume else f"Volume {g.volume['num']}, "
            return f"{where}note {g.number[label]}"

        def own(m):
            if m.group(2) not in guide.number:
                self.problems.append(f"{guide.title}: a note says “{m.group(0)}”, which is not there")
                return m.group(0)
            return f"{m.group(1)}\x00{guide.number[m.group(2)]}"

        text = re.sub(r"((?:supra|in) notes? )(\d+[a-z]*)\b(?! USC)", own, text)
        text = re.sub(r"(\x00\d+ and )(\d+[a-z]*)\b", lambda m: m.group(1) + str(guide.number.get(m.group(2), m.group(2))), text)
        text = re.sub(r"note \[\[(.+?)#(\w+)\]\]", other, text)
        return text.replace("\x00", "")

    def guide_md(self, g: Guide, level: int) -> str:
        body = re.sub(r"\^(\d+[a-z]*)\^", lambda m: f"^{g.number.get(m.group(1), 0)}^", g.body)
        attrs = "{#%s .guide}" % guide_mark(g.title)
        return f"{'#' * level} {g.title} {attrs}\n\n{self.refs(body, g)}\n"

    def notes_md(self, g: Guide, level: int) -> str:
        lines = [f"{g.number[label]}\\. {self.refs(t, g)}" for label, t in g.notes]
        head = f"{'#' * level} {g.title}\n\n" + (g.accessed + "\n\n" if g.accessed else "")
        return head + "\n\n".join(lines) + "\n"


def glossary_key(entry: str) -> str:
    term = re.match(r"\*\*(.+?)\*\*", entry)
    if not term:
        raise SystemExit(f"Glossary: no term in {entry[:60]}")
    return re.sub(r"[^a-z0-9 ]", "", term.group(1).lower().replace("-", " ").replace("/", " "))


def guide_mark(title: str) -> str:
    name = "g" + re.sub(r"[^A-Za-z0-9]", "", title)
    return name if len(name) <= 40 else name[:31] + hashlib.sha1(title.encode()).hexdigest()[:8]


# ------------------------------------------------------------------ Markdown to Word

BULLET, DECIMAL = 991, 99411
URL = re.compile(r"(https?://\S+|(?<![\w@])www\.[a-z0-9.-]+\.[a-z]{2,}/\S+)")
PHONE = re.compile(r"(\(\d{3}\)) (\d{3})[-\u2011](\d{4})")


class Word:
    """Paragraphs of one Word file, from pandoc's reading of the Markdown."""

    def __init__(self):
        self.out: list[str] = []
        self.marks = 100
        self.nums: list[tuple[int, int]] = [(1001, BULLET)]
        self.links: dict[str, str] = {}

    # text
    def run(self, text: str, props: str = "") -> str:
        text = URL.sub(lambda m: m.group(0).replace("/", "/\u200b").replace("/\u200b/\u200b", "//\u200b")
                       .replace("-", "\u2011"), text)
        text = PHONE.sub("\\1\u00a0\\2\x01\\3", text).replace("\u2011", "\u2011")
        rp = f"<w:rPr>{props}</w:rPr>" if props else ""
        parts = []
        for i, piece in enumerate(text.split("\x01")):
            if i:
                parts.append(f"<w:r>{rp}<w:noBreakHyphen/></w:r>")
            for j, line in enumerate(piece.split("\n")):
                if j:
                    parts.append("<w:r><w:br/></w:r>")
                if line:
                    parts.append(f'<w:r>{rp}<w:t xml:space="preserve">{escape(line)}</w:t></w:r>')
        return "".join(parts)

    def inlines(self, items, bold=False, italic=False) -> str:
        out, buf = [], []
        props = ("<w:b/><w:bCs/>" if bold else "") + ("<w:i/><w:iCs/>" if italic else "")

        def flush():
            if buf:
                out.append(self.run("".join(buf), props))
                buf.clear()

        for it in items:
            t, c = it["t"], it.get("c")
            if t == "Str":
                buf.append(c)
            elif t in ("Space", "SoftBreak"):
                buf.append(" ")
            elif t == "LineBreak":
                buf.append("\n")
            elif t == "Quoted":
                l, r = ("“", "”") if c[0]["t"] == "DoubleQuote" else ("‘", "’")
                simple = plain(c[1])
                if simple is not None:
                    buf.append(l + simple + r)
                else:
                    buf.append(l)
                    flush()
                    out.append(self.inlines(c[1], bold, italic))
                    buf.append(r)
            elif t == "Strong":
                flush()
                out.append(self.inlines(c, True, italic))
            elif t == "Emph":
                flush()
                out.append(self.inlines(c, bold, not italic))
            elif t == "Superscript":
                flush()
                num = plain(c)
                out.append('<w:r><w:rPr><w:position w:val="6"/><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr>'
                           f"<w:t>{escape(num)}</w:t></w:r>")
            elif t == "Link":
                flush()
                url = c[2][0]
                text = plain(c[1])
                if url.startswith("page:"):
                    out.append(self.page_field(url[5:]))
                elif url.replace("mailto:", "") == text:
                    buf.append(text)
                else:
                    rid = self.links.setdefault(url, f"rIdL{len(self.links) + 1}")
                    out.append(f'<w:hyperlink r:id="{rid}"><w:r><w:rPr><w:rStyle w:val="Hyperlink"/></w:rPr>'
                               f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:hyperlink>')
            elif t == "Span":
                flush()
                out.append(self.inlines(c[1], bold, italic))
            elif t == "Code":
                buf.append(c[1])
            elif t == "RawInline":
                pass
            else:
                raise SystemExit(f"text the build cannot set: {t} {str(c)[:80]}")
        flush()
        return "".join(out)

    @staticmethod
    def page_field(mark: str) -> str:
        return ('<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGEREF '
                f'{mark} \\h </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'
                f'<w:r><w:t>[page:{mark}]</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>')

    # paragraphs
    def p(self, style: str | None, inner: str, keep=False, new_page=False, num=None, spacing="") -> None:
        pr = (f'<w:pStyle w:val="{style}"/>' if style else "") + ("<w:keepNext/>" if keep else "") + \
             ("<w:pageBreakBefore/>" if new_page else "") + \
             (f'<w:numPr><w:ilvl w:val="{num[1]}"/><w:numId w:val="{num[0]}"/></w:numPr>' if num else "") + spacing
        self.out.append(f"<w:p><w:pPr>{pr}</w:pPr>{inner}</w:p>")

    def open_mark(self, name: str) -> int:
        self.marks += 1
        self.out.append(f'<w:bookmarkStart w:id="{self.marks}" w:name="{escape(name)}"/>')
        return self.marks

    def close_mark(self, i: int) -> None:
        self.out.append(f'<w:bookmarkEnd w:id="{i}"/>')

    def blocks(self, blocks, para_style=None) -> None:
        first, end = True, len(blocks)
        for i, b in enumerate(blocks):
            t, c = b["t"], b.get("c")
            nxt = blocks[i + 1] if i + 1 < end else None
            before_close = bool(nxt and nxt["t"] == "Para" and text_of(nxt["c"]).startswith(DISCLAIMER))
            if t in ("Para", "Plain"):
                if len(c) == 1 and c[0]["t"] == "Strong":
                    self.p("EntryTitle", self.inlines(c))
                    first = False
                    continue
                keep = before_close or text_of(c).startswith(DISCLAIMER)
                self.p(para_style or ("FirstParagraph" if first else "BodyText"), self.inlines(c), keep=keep)
                first = False
            elif t in ("BulletList", "OrderedList"):
                self.items(b, 0, before_close)
                first = True
            elif t == "RawBlock":
                continue
            else:
                raise SystemExit(f"a block the build cannot set: {t} {str(c)[:100]}")

    def items(self, b, level: int, keep_last: bool) -> None:
        if b["t"] == "OrderedList":
            num = 1001 + len(self.nums)
            self.nums.append((num, DECIMAL))
            rows = b["c"][1]
        else:
            num, rows = 1001, b["c"]
        for r, item in enumerate(rows):
            for k, x in enumerate(item):
                last = keep_last and r == len(rows) - 1 and k == len(item) - 1
                if x["t"] in ("Para", "Plain"):
                    if k:
                        self.p("Compact", self.inlines(x["c"]), keep=last,
                               spacing=f'<w:ind w:left="{720 * (level + 1)}"/>')
                    else:
                        self.p("Compact", self.inlines(x["c"]), keep=last, num=(num, level))
                elif x["t"] in ("BulletList", "OrderedList"):
                    self.items(x, level + 1, last)
                elif x["t"] != "RawBlock":
                    raise SystemExit(f"a list item the build cannot set: {x['t']}")


def plain(items):
    out = ""
    for it in items:
        if it["t"] == "Str":
            out += it["c"]
        elif it["t"] in ("Space", "SoftBreak"):
            out += " "
        elif it["t"] == "Quoted":
            inner = plain(it["c"][1])
            if inner is None:
                return None
            out += ("“%s”" if it["c"][0]["t"] == "DoubleQuote" else "‘%s’") % inner
        else:
            return None
    return out


def text_of(items) -> str:
    out = ""
    for it in items:
        t, c = it["t"], it.get("c")
        if t == "Str":
            out += c
        elif t in ("Space", "SoftBreak"):
            out += " "
        elif t == "Quoted":
            out += text_of(c[1])
        elif t in ("Strong", "Emph"):
            out += text_of(c)
        elif t in ("Link", "Span"):
            out += text_of(c[1])
    return out.replace("\u00a0", " ")


def read_md(md: str) -> list:
    """Markdown as pandoc's list of blocks. (Two hyphens in a web address stay two hyphens.)"""
    md = re.sub(r"https?://\S+|www\.\S+", lambda m: m.group(0).replace("--", "\\-\\-"), md)
    r = subprocess.run(["pandoc", "-f", "markdown-auto_identifiers-tex_math_dollars-raw_tex-citations-example_lists"
                        "-subscript-strikeout+hard_line_breaks-implicit_figures-fancy_lists+startnum",
                        "-t", "json"], input=md, capture_output=True, text=True, check=True)
    return json.loads(r.stdout)["blocks"]


def split_heads(blocks, level):
    """[(heading, [blocks])] at one heading level; blocks before the first heading come with None."""
    out, cur = [], (None, [])
    for b in blocks:
        if b["t"] == "Header" and b["c"][0] == level:
            out.append(cur)
            cur = (b, [])
        else:
            cur[1].append(b)
    out.append(cur)
    return [x for x in out if x[0] is not None or x[1]]


# ------------------------------------------------------------------ writing a file

def save(word: Word, model: Path, out: Path, title: str, pages: dict | None) -> None:
    """Put the paragraphs into a copy of `model` (a Word file of the book), which gives styles, header and footer."""
    body = "".join(word.out)
    if pages is not None:
        body = re.sub(r"\[page:([\w-]+)\]", lambda m: str(pages.get(m.group(1), "0")), body)
    with zipfile.ZipFile(model) as z:
        files = {n: z.read(n) for n in z.namelist()}
    doc = files["word/document.xml"].decode("utf-8")
    head = doc[:doc.index("<w:body>") + 8]
    sect = re.findall(r"<w:sectPr\b.*?</w:sectPr>", doc, re.S)[-1]
    files["word/document.xml"] = (head + body + sect + "</w:body></w:document>").encode("utf-8")
    num = files["word/numbering.xml"].decode("utf-8")
    first = num.index("<w:num ")
    num = num[:first] + "".join(
        f'<w:num w:numId="{i}"><w:abstractNumId w:val="{a}"/>'
        + ('<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride>'
           '<w:lvlOverride w:ilvl="1"><w:startOverride w:val="1"/></w:lvlOverride>' if a == DECIMAL else "")
        + "</w:num>" for i, a in word.nums) + "</w:numbering>"
    files["word/numbering.xml"] = num.encode("utf-8")
    rels = files["word/_rels/document.xml.rels"].decode("utf-8")
    rels = re.sub(r'<Relationship [^>]*TargetMode="External"[^>]*/>', "", rels)
    extra = "".join(f'<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
                    f'Id="{rid}" Target="{escape(url, {chr(34): "&quot;"})}" TargetMode="External"/>'
                    for url, rid in word.links.items())
    files["word/_rels/document.xml.rels"] = rels.replace("</Relationships>", extra + "</Relationships>").encode("utf-8")
    stamp = f"{datetime.datetime.strptime(EDITION, '%B %d, %Y'):%Y-%m-%d}T12:00:00Z"
    core = files["docProps/core.xml"].decode("utf-8")
    core = re.sub(r"<dc:title>.*?</dc:title>", lambda m: f"<dc:title>{escape(title)}</dc:title>", core)
    core = re.sub(r"(<dcterms:(?:created|modified)[^>]*>)[^<]*", rf"\g<1>{stamp}", core)
    files["docProps/core.xml"] = core.encode("utf-8")
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in files.items():
            info = zipfile.ZipInfo(n, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)


PDF_FILTER = ('pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},'
              '"ExportBookmarks":{"type":"boolean","value":"true"},'
              '"ExportBookmarksToPDFDestination":{"type":"boolean","value":"%s"}}')


def to_pdf(docx: Path, folder: Path, marks: bool = False) -> Path:
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run(["soffice", f"-env:UserInstallation=file://{profile}", "--headless", "--convert-to",
                        PDF_FILTER % ("true" if marks else "false"), "--outdir", str(folder), str(docx)],
                       check=True, capture_output=True)
    return folder / (docx.stem + ".pdf")


def mark_pages(pdf: Path) -> dict[str, int]:
    """Bookmark name -> page number, from a PDF made with marks=True."""
    import pypdf
    r = pypdf.PdfReader(str(pdf))
    page_no = {p.indirect_reference.idnum: i + 1 for i, p in enumerate(r.pages)}
    return {k.lstrip("/"): page_no[d.raw_get("/Page").idnum] for k, d in r.named_destinations.items()}


def page_texts(pdf: Path) -> list[str]:
    t = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    return t.split("\f")


# ------------------------------------------------------------------ the parts

ABBREVIATIONS = (TEXT / "concepts" / "abbreviations.md")


def numbered_guides(w: Word, blocks, level: int, first_new_page: bool) -> None:
    """Guides as headings of `level`, each on a new page."""
    for i, (h, body) in enumerate(split_heads(blocks, level)):
        if h is None:
            w.blocks(body)
            continue
        m = w.open_mark(h["c"][1][0])
        w.p(f"Heading{level}", w.inlines(h["c"][2]), new_page=first_new_page or i > 0)
        w.blocks(body)
        w.close_mark(m)


def note_heads(w: Word, blocks, level: int) -> None:
    for h, body in split_heads(blocks, level):
        if h is not None:
            w.p(f"Heading{level}", w.inlines(h["c"][2]))
        w.blocks(body)


def rule_page(w: Word) -> None:
    w.p(None, "", keep=True, new_page=True, spacing='<w:spacing w:before="2400" w:after="0"/>')


def volume_file(c: Concepts, v: dict) -> Word:
    w = Word()
    w.p("FirstParagraph", w.run("Basic Legal Concepts · NYS Free Legal Help & Defense Funds Directory"))
    w.p("Heading1", w.run(f"Volume {v['num']}: {v['name']}"))
    w.p("CoverLine", w.run("In this file: " + " · ".join(g.title for g in v["books"]) + " · Notes."))
    numbered_guides(w, read_md("\n".join(c.guide_md(g, 2) for g in v["books"])), 2, False)
    w.p("Heading1", w.run("Notes"), new_page=True)
    w.p("FirstParagraph", w.run(f"The sources for each numbered point in “{v['name']},” with the same numbers as in "
                                "Basic Legal Concepts. The numbers start at 1 in each volume. Web pages were read on the "
                                "date shown; check the page itself for anything that may have changed."))
    w.p("BodyText", w.run(ABBREVIATIONS.read_text(encoding="utf-8").strip()))
    note_heads(w, read_md("\n".join(c.notes_md(g, 2) for g in v["books"] if g.notes)), 2)
    return w


def forms_blocks(c: Concepts, w: Word, level: int, whole: bool):
    """(the form lists, the notes) of Common Forms. `level` is the level of its group headings."""
    text, _, notes = c.forms.partition("\n# Notes\n")
    labels = re.findall(r"^(\d+[a-z]*)\\\. ", notes, re.M)
    number = {x: i for i, x in enumerate(labels, 1)}
    text = re.sub(r"\^(\d+[a-z]*)\^", lambda m: f"^{number[m.group(1)]}^", text)
    holder = Guide.__new__(Guide)
    holder.title, holder.number, holder.volume = "Common Forms", number, None
    notes = re.sub(r"^(\d+[a-z]*)\\\. (.*)$", lambda m: f"{number[m.group(1)]}\\. {c.refs(m.group(2), holder)}",
                   notes, flags=re.M)
    return split_heads(read_md(text), 2), split_heads(read_md(notes), 2)


def put_forms(c: Concepts, w: Word, whole: bool):
    body, notes = forms_blocks(c, w, 2, whole)
    m = w.open_mark("cfTop")
    w.p("Heading1", w.run("Common Forms"), keep=whole, new_page=False)
    for h, bl in body:
        if h is None:
            w.blocks([b for b in bl if b["t"] != "Header"])
            continue
        name = re.sub(r"[^A-Za-z0-9]", "", text_of(h["c"][2]).split("(")[0])[:36]
        k = w.open_mark("cf" + name)
        w.p("Heading2", w.inlines(h["c"][2]))
        w.blocks(bl)
        w.close_mark(k)
    w.close_mark(m)
    return notes


def forms_file(c: Concepts) -> Word:
    w = Word()
    w.p("FirstParagraph", w.run("NYS Free Legal Help & Defense Funds Directory"))
    notes = put_forms(c, w, False)
    w.p("Heading1", w.run("Notes"), new_page=True)
    w.p("FirstParagraph", w.run("The sources for each numbered point in Common Forms, with the same numbers as in Basic "
                                "Legal Concepts. Web pages were read on the date shown; check the page itself for "
                                "anything that may have changed."))
    w.p("BodyText", w.run(ABBREVIATIONS.read_text(encoding="utf-8").strip()))
    for h, bl in notes:
        if h is not None:
            w.p("Heading2", w.inlines(h["c"][2]))
        w.blocks(bl)
    return w


def put_glossary(c: Concepts, w: Word, whole: bool) -> None:
    m = w.open_mark("glTop")
    w.p("Heading1", w.run("Glossary"), keep=whole)
    if whole:
        w.p("FirstParagraph", w.run("Legal words used in Basic Legal Concepts and the Directory, in plain language, "
                                    "grouped by subject."))
    for i, (name, entries) in enumerate(c.glossary):
        w.p("Heading2", w.run(name), new_page=whole or i > 0)
        for b in read_md("\n\n".join(entries)):
            w.p("Entry", w.inlines(b["c"]))
    w.close_mark(m)


def glossary_file(c: Concepts) -> Word:
    w = Word()
    w.p("FirstParagraph", w.run("NYS Free Legal Help & Defense Funds Directory"))
    put_glossary(c, w, False)
    return w


def whole_file(c: Concepts, index: list | None) -> Word:
    w = Word()
    cover = (TEXT / "concepts" / "cover.md").read_text(encoding="utf-8")
    paras = [p.strip() for p in cover.split("\n\n") if p.strip()]
    w.p(None, "", spacing='<w:spacing w:before="2400" w:after="0"/>')
    m = w.open_mark("fmTop")
    w.p("Heading1", w.run("Basic Legal Concepts"))
    w.p("FirstParagraph", w.run("A companion to the NYS Free Legal Help & Defense Funds Directory"))
    w.p("BodyText", w.run(f"Edition {EDITION}"), keep=True)
    w.p("BodyText", (TEXT / "concepts" / "cover-picture.xml").read_text(encoding="utf-8").strip(), keep=True)
    for i, x in enumerate(paras[:-1]):
        w.p("BodyText", w.run(x), new_page=i == 0)
    w.close_mark(m)
    m = w.open_mark("fmContents")
    w.p("Heading1", w.run("Contents"), new_page=True)
    w.p("FirstParagraph", w.run(paras[-1]))

    def line(depth, label, mark):
        w.p("ListLine", w.run("— " * depth + label + (", p.\u00a0" if mark else "")) + (w.page_field(mark) if mark else ""))
    line(0, "Basic Legal Concepts", "blcTop")
    for v in c.volumes:
        line(1, f"Volume {v['num']}: {v['name']}", None)
        for g in v["books"]:
            line(2, g.title, guide_mark(g.title) if g.title != "Other Relevant Guides" else f"gOther{v['num']}")
    for label, mark in (("Common Forms", "cfTop"), ("Glossary", "glTop"), ("Notes", "ntTop"), ("Word Index", "wiTop")):
        line(0, label, mark)
    rule_page(w)
    w.close_mark(m)
    m = w.open_mark("blcTop")
    w.p("Heading1", w.run("Basic Legal Concepts"), keep=True)
    w.p("FirstParagraph", w.run("Short explanations of common legal problems, in volumes by subject. The source for each "
                                "point is in the Notes, by volume; the numbers start at 1 in each volume."))
    for v in c.volumes:
        w.p("Heading2", w.run(f"Volume {v['num']}: {v['name']}"), new_page=True)
        md = "\n".join(c.guide_md(g, 3) for g in v["books"]).replace("{#gOtherRelevantGuides .guide}",
                                                                     "{#gOther%d .guide}" % v["num"])
        numbered_guides(w, read_md(md), 3, False)
    w.close_mark(m)
    rule_page(w)
    form_notes = put_forms(c, w, True)
    rule_page(w)
    put_glossary(c, w, True)
    rule_page(w)
    m = w.open_mark("ntTop")
    w.p("Heading1", w.run("Notes"), keep=True)
    w.p("FirstParagraph", w.run("The sources for each numbered point in Basic Legal Concepts and Common Forms, by volume. "
                                "The numbers start at 1 in each volume. Web pages were read on the date shown; check the "
                                "page itself for anything that may have changed."))
    w.p("BodyText", w.run(ABBREVIATIONS.read_text(encoding="utf-8").strip()))
    for v in c.volumes:
        w.p("Heading2", w.run(f"Notes to Volume {v['num']}: {v['name']}"), new_page=True)
        note_heads(w, read_md("\n".join(c.notes_md(g, 3) for g in v["books"] if g.notes)), 3)
    w.p("Heading2", w.run("Notes to Common Forms"), new_page=True)
    for h, bl in form_notes:
        if h is not None:
            w.p("Heading3", w.inlines(h["c"][2]))
        w.blocks(bl)
    w.close_mark(m)
    rule_page(w)
    m = w.open_mark("wiTop")
    w.p("Heading1", w.run("Word Index"), keep=True)
    w.p("FirstParagraph", w.run("Each word in the Glossary, A to Z: its Glossary page in bold, then the pages of Basic "
                                "Legal Concepts where it appears."))
    letter = None
    for term, gpage, pages in index or []:
        first = term.lstrip("“‘(")[0].upper()
        if first.isalpha() and first != letter:
            letter = first
            w.p("Heading2", w.run(letter), new_page=True)
        w.p("IndexLine", w.run(term) + "<w:r><w:tab/></w:r>" + w.run(gpage, "<w:b/><w:bCs/>")
            + (w.run("; " + pages) if pages else ""))
    w.close_mark(m)
    return w


def ranges(nums: list[int]) -> str:
    """12, 13, 14, 131, 132 -> "12–14, 131–32", the way the book prints page ranges."""
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        a, b = nums[i], nums[j]
        if a == b:
            out.append(str(a))
        else:
            sa, sb = str(a), str(b)
            if len(sa) == len(sb) and a >= 100 and a % 100:
                k = 0
                while k < len(sa) - 1 and sa[k] == sb[k]:
                    k += 1
                k = min(k, len(sb) - 2)
                short = sb[k:].lstrip("0") if a % 100 < 10 and b % 100 < 10 else sb[k:]
                sb = short or sb
            out.append(f"{sa}–{sb}")
        i = j + 1
    return ", ".join(out)


def word_pattern(term: str) -> re.Pattern | None:
    """What counts as the Glossary word on a page: any of its forms, whole, with a plural ending."""
    alt = json.loads((TEXT / "glossary" / "index-forms.json").read_text(encoding="utf-8"))
    if term in alt:
        # A phrase counts in any case; a single word or a set of initials only as written.
        return re.compile("|".join(f"(?i:{x})" if " " in x else x for x in alt[term])) if alt[term] else None
    forms = []
    base = re.sub(r"\s*\([^)]*\)", "", term).strip()
    for part in [base] + re.findall(r"\(([A-Z][A-Za-z0-9-]{1,}s?)\)", term):
        forms += [x.strip() for x in re.split(r"\s+/\s+", part)]
    pats = []
    for f in forms:
        if not f:
            continue
        words = r"s?[\s-]+".join(re.escape(x) for x in re.split(r"[\s-]+", f))
        acronym = f.isupper() or bool(re.search(r"[A-Z].*[A-Z]", f)) or bool(re.search(r"\d", f))
        body = words if acronym else f"[{f[0].upper()}{f[0].lower()}]" + words[len(re.escape(f[0])):]
        body = re.sub(r"y$", "(?:y|ies)", body) if not acronym and f.endswith("y") else body + r"(?:s|es)?"
        pat = rf"(?<!\w){body}(?!\w)"
        pats.append(pat if acronym else f"(?i:{pat})")
    return re.compile("|".join(pats))


def index_rows(c: Concepts, pdf: Path, marks: dict) -> list:
    texts = page_texts(pdf)
    start, stop, gl, nt = marks["blcTop"], marks["cfTop"], marks["glTop"], marks["ntTop"]
    flat = {p: re.sub(r"\s+", " ", texts[p - 1]) for p in range(start, nt)}
    rows, seen = [], set()
    for _, entries in c.glossary:
        for e in entries:
            term = typographic(re.match(r"\*\*(.+?):?\*\*", e).group(1).replace("\\", ""))
            if term in seen:
                continue
            seen.add(term)
            key = re.sub(r"\s+", " ", term)
            gp = [p for p in range(gl, nt) if re.search(rf"(?:^|[.”)\s]){re.escape(key)}:", flat[p])]
            if not gp:
                gp = [p for p in range(gl, nt) if key.lower() in flat[p].lower()]
            pat = word_pattern(term)
            pages = [p for p in range(start, stop) if pat and pat.search(flat[p])]
            rows.append((term, str(gp[0]) if gp else "", ranges(pages)))
    rows.sort(key=lambda r: re.sub(r"[^a-z0-9 ]", "", r[0].lower().replace("-", " ")))
    return [r for r in rows if r[0][0].isalpha()]


# ------------------------------------------------------------------ main

def build(volumes: list[int] | None, model: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor
    c = Concepts()
    for p in c.problems:
        print("  problem:", p, file=sys.stderr)
    jobs = []
    vdir = SRC / "Volumes"
    vmodel, fmodel = TEXT / "parts" / "volume.docx", TEXT / "parts" / "volume.docx"
    for v in c.volumes:
        if volumes and v["num"] not in volumes:
            continue
        stem = f"Volume {v['num']:02d} - {v['name']}"
        for old in vdir.glob(f"Volume {v['num']:02d} - *"):
            old.unlink()
        save(volume_file(c, v), vmodel, vdir / f"{stem}.docx", f"{v['name']} — Basic Legal Concepts", {})
        jobs.append(vdir / f"{stem}.docx")
    save(forms_file(c), fmodel, SRC / "Common Forms.docx", "Common Forms — NYS Free Legal Help & Defense Funds Directory", {})
    save(glossary_file(c), fmodel, SRC / "Glossary.docx", "Glossary — NYS Free Legal Help & Defense Funds Directory", {})
    jobs += [SRC / "Common Forms.docx", SRC / "Glossary.docx"]
    whole, name = SRC / "Basic Legal Concepts.docx", "Basic Legal Concepts — NYS Free Legal Help & Defense Funds Directory"
    with tempfile.TemporaryDirectory() as t, ThreadPoolExecutor(3) as pool:
        t = Path(t)
        pdfs = [pool.submit(to_pdf, j, j.parent) for j in jobs]
        save(whole_file(c, [("A", "1", "1")]), TEXT / "parts" / "concepts.docx", t / "a.docx", name, {})
        first = to_pdf(t / "a.docx", t, marks=True)
        marks = mark_pages(first)
        rows = index_rows(c, first, marks)
        save(whole_file(c, rows), TEXT / "parts" / "concepts.docx", whole, name, marks)
        (TEXT / "concepts" / "pages.json").write_text(json.dumps(marks, indent=0, sort_keys=True) + "\n")
        import shutil
        shutil.copy(whole, t / "b.docx")
        again = mark_pages(to_pdf(t / "b.docx", t, marks=True))
        moved = {k: (v, again.get(k)) for k, v in marks.items() if again.get(k) != v}
        if moved:
            raise SystemExit(f"page numbers moved between the passes: {list(moved.items())[:5]}")
        to_pdf(whole, SRC)
        for f in pdfs:
            f.result()
    if c.problems:
        print(f"{len(c.problems)} problems in the text", file=sys.stderr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--volumes", type=int, nargs="*")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        c = Concepts()
        for v in c.volumes:
            for g in v["books"]:
                c.guide_md(g, 2), c.notes_md(g, 2)
        print("\n".join(c.problems) or "no problems")
        sys.exit(1 if c.problems else 0)
    build(a.volumes, None)
