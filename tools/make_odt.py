"""Make an OpenDocument (.odt) file beside every Word file in source/, and check each one.

The edition is built as Word and PDF files. This tool adds the third format the site offers for
download. It needs LibreOffice (the "soffice" command); the site build itself does not.

    python3 tools/make_odt.py            make the files, then check them
    python3 tools/make_odt.py --check    check the files already there

The check compares each .odt with its .docx: the same text, letter for letter (spaces aside), and the
same number of page references, pictures and tables. It exits 1 if any file differs or is missing.
"""
from __future__ import annotations

import html
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "source"


def docx_facts(path: Path) -> dict:
    z = zipfile.ZipFile(path)
    text = ""
    for name in sorted(n for n in z.namelist() if re.match(r"word/(document|footnotes|endnotes)\.xml$", n)):
        x = z.read(name).decode("utf-8")
        x = re.sub(r"<w:instrText[^>]*>.*?</w:instrText>", "", x, flags=re.S)
        x = re.sub(r'<w:(footnote|endnote) [^>]*w:type="(separator|continuationSeparator|continuationNotice)".*?</w:\1>',
                   "", x, flags=re.S)
        x = x.replace("<w:noBreakHyphen/>", "<w:t>\u2011</w:t>").replace("<w:softHyphen/>", "<w:t>\u00ad</w:t>")
        text += "".join(html.unescape(t) for t in re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", x))
    doc = z.read("word/document.xml").decode("utf-8")
    return {
        "text": re.sub(r"\s+", "", text),
        "page references": len(re.findall(r"<w:instrText[^>]*>\s*PAGEREF", doc)),
        "pictures": len(re.findall(r"<w:drawing>", doc)),
        "tables": len(re.findall(r"<w:tbl>", doc)),
    }


def odt_facts(path: Path) -> dict:
    z = zipfile.ZipFile(path)
    x = z.read("content.xml").decode("utf-8")
    body = x[x.index("<office:body>"):]
    b = re.sub(r"<text:(sequence-decls|tracked-changes).*?</text:\1>", "", body, flags=re.S)
    b = re.sub(r"<svg:(title|desc)>.*?</svg:\1>", "", b, flags=re.S)
    b = re.sub(r"<text:note-citation[^>]*>.*?</text:note-citation>", "", b, flags=re.S)
    b = re.sub(r'<text:s text:c="(\d+)"/>', lambda m: " " * int(m.group(1)), b)
    return {
        "text": re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", b))),
        "page references": len(re.findall(r'<text:bookmark-ref [^>]*text:reference-format="page"', body)),
        "pictures": len(re.findall(r"<draw:image ", body)),
        "tables": len(re.findall(r"<table:table ", body)),
    }


def differences(docx: Path, odt: Path) -> list[str]:
    a, b = docx_facts(docx), odt_facts(odt)
    out = []
    if a["text"] != b["text"]:
        n = min(len(a["text"]), len(b["text"]))
        i = next((k for k in range(n) if a["text"][k] != b["text"][k]), n)
        out.append(f"text differs from letter {i}: {a['text'][max(0, i - 30):i + 30]!r} / {b['text'][max(0, i - 30):i + 30]!r}")
    for key in ("page references", "pictures", "tables"):
        if a[key] != b[key]:
            out.append(f"{key}: {a[key]} in the Word file, {b[key]} in the OpenDocument file")
    return out


def convert(folder: Path, files: list[Path]) -> None:
    """One LibreOffice run per folder; a profile of its own, so no person's settings or name get in."""
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run(["soffice", f"-env:UserInstallation=file://{profile}", "--headless",
                        "--convert-to", "odt", "--outdir", str(folder)] + [str(f) for f in files],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> int:
    check_only = "--check" in sys.argv[1:]
    docx = sorted(SOURCE.rglob("*.docx"))
    if not check_only:
        for folder in sorted({f.parent for f in docx}):
            convert(folder, [f for f in docx if f.parent == folder])
    bad = 0
    for f in docx:
        odt = f.with_suffix(".odt")
        problems = differences(f, odt) if odt.exists() else ["no .odt file"]
        for p in problems:
            print(f"{f.relative_to(SOURCE)}: {p}")
        bad += bool(problems)
    print(f"{len(docx)} Word files; {len(docx) - bad} OpenDocument files match; {bad} with problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
