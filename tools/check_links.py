"""Check every internal link and anchor in docs/. Prints problems; exits 1 if there are any."""
from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

DOCS = Path(__file__).resolve().parent.parent / "docs"


def main() -> int:
    ids: dict[Path, set] = {}
    links: list[tuple[Path, str]] = []
    dups: list[tuple[Path, str]] = []
    for f in sorted(DOCS.rglob("*.html")):
        soup = BeautifulSoup(f.read_text(encoding="utf-8"), "lxml")
        all_ids = [t["id"] for t in soup.find_all(id=True)]
        ids[f] = set(all_ids)
        for dup in sorted({i for i in all_ids if all_ids.count(i) > 1}):
            dups.append((f, dup))
        for tag, attr in (("a", "href"), ("img", "src"), ("link", "href"), ("script", "src")):
            for t in soup.find_all(tag):
                if t.get(attr) is not None:
                    links.append((f, t[attr]))
    bad = []
    for f, url in links:
        u = urlsplit(url)
        if u.scheme or url.startswith("//"):
            continue
        target = (f.parent / unquote(u.path)).resolve() if u.path else f
        if not target.exists():
            bad.append((f, url, "no such file"))
        elif u.fragment and "=" not in u.fragment and target.suffix == ".html" and unquote(u.fragment) not in ids.get(target, set()):
            bad.append((f, url, "no such anchor"))
        elif not url:
            bad.append((f, url, "empty link"))
    for f, url, why in bad[:60]:
        print(f"{f.relative_to(DOCS)}: {url!r}: {why}")
    for f, dup in dups[:60]:
        print(f"{f.relative_to(DOCS)}: id {dup!r} is used more than once")
    print(f"{len(links)} links checked in {len(ids)} pages; {len(bad)} problems; {len(dups)} repeated ids")
    return 1 if bad or dups else 0


if __name__ == "__main__":
    sys.exit(main())
