"""Make the PDF beside each Word file of the Directory and of Resources for Native Nations.

    python3 tools/make_pdf.py                  every file
    python3 tools/make_pdf.py Statewide "Yates County"     only the files named

Basic Legal Concepts is not here: tools/concepts_book.py makes its Word and PDF files together.
The PDFs are tagged, so that a screen reader finds headings and lists. It needs LibreOffice.
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from concepts_book import to_pdf  # noqa: E402

SOURCE = Path(__file__).resolve().parent.parent / "source"


def main(names: list[str]) -> int:
    files = [f for d in ("1 Directory", "3 Resources for Native Nations") for f in sorted((SOURCE / d).rglob("*.docx"))]
    if names:
        missing = set(names) - {f.stem for f in files}
        if missing:
            raise SystemExit(f"no such file: {', '.join(sorted(missing))}")
        files = [f for f in files if f.stem in names]
    with ThreadPoolExecutor(3) as pool:
        made = list(pool.map(lambda f: to_pdf(f, f.parent), files))
    print(f"{len(made)} PDF files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
