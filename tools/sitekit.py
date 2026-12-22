"""Shared pieces for building the static site: page model, rendering, writing."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "docs"

SITE = {
    "title": "NYS Free Legal Help & Defense Funds Directory",
    "short": "NYS Free Legal Help Directory",
    "description": "Free legal help, court help and defense funds in New York State, county by county, with plain-language guides to the law.",
    "edition": "",  # filled from the source
    # The site's public address, used only for the picture a shared link shows (it must be a full address).
    # Change this line if the site moves to another address.
    "url": "https://ius-omnibus.github.io/nys-free-legal-directory/",
    "card": "assets/social-card.png",
    "card_alt": "The covers of the Directory, Basic Legal Concepts and Resources for Native Nations",
    # Where the Quick exit button goes: a plain page with no tie to legal help.
    "exit": "https://www.weather.gov/",
    "nav": [
        {"label": "Where Do I Start?", "href": "start.html", "part": "start"},
        {"label": "Finder", "href": "finder.html", "part": "finder"},
        {"label": "Search", "href": "search.html", "part": "search"},
        {"label": "Directory", "href": "directory/index.html", "part": "directory"},
        {"label": "Basic Legal Concepts", "href": "concepts/index.html", "part": "concepts"},
        {"label": "Native Nations", "href": "native-nations/index.html", "part": "native"},
        {"label": "About", "href": "about.html", "part": "about"},
    ],
    # Lines that appear on every page. Wording is taken from the book where it has one.
    "footer": [],
}


def slugify(text: str) -> str:
    text = text.lower().replace("&", " and ").replace("’", "").replace("'", "")
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "page"


@dataclass
class Page:
    path: str  # site-relative, e.g. "directory/counties/cortland.html"
    title: str
    body: str
    part: str = ""
    crumbs: list = field(default_factory=list)
    side: dict | None = None
    checked: str = ""
    description: str = ""
    # The edition's files for this page, shown at its end: {"name", "heading", "files": [{"href", "label", "size"}]}.
    downloads: dict | None = None


class Site:
    def __init__(self, out: Path = OUT):
        self.out = out
        self.pages: dict[str, Page] = {}
        self.env = Environment(
            loader=FileSystemLoader(str(REPO / "templates")),
            autoescape=select_autoescape(["html"]),
        )

    def add(self, page: Page) -> Page:
        if page.path in self.pages:
            raise ValueError(f"duplicate page path {page.path}")
        self.pages[page.path] = page
        return page

    def write(self) -> None:
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        tpl = self.env.get_template("page.html")
        for page in self.pages.values():
            depth = page.path.count("/")
            root = "../" * depth
            html = tpl.render(page=_Markup(page), site=SITE, root=root)
            html = html.replace("<html lang=\"en\">", f"<html lang=\"en\" data-root=\"{root}\">", 1)
            dest = self.out / page.path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(html, encoding="utf-8")
        shutil.copytree(REPO / "assets", self.out / "assets", dirs_exist_ok=True)
        (self.out / ".nojekyll").write_text("")

    def stamp(self) -> None:
        """Pages ask for the styles and scripts by version, so a browser never uses the ones it kept from before a change.
        The version counts the data files too, so this comes last, once every file is written. The scripts that load a
        data file pass the version on."""
        assets = self.out / "assets"
        code = sorted(p for p in assets.rglob("*") if p.suffix in (".css", ".js"))
        version = hashlib.sha256(b"".join(p.relative_to(assets).as_posix().encode() + p.read_bytes() for p in code)).hexdigest()[:8]
        for path in self.pages:
            f = self.out / path
            html = f.read_text(encoding="utf-8")
            f.write_text(re.sub(r'((?:src|href)="(?:\.\./)*assets/[\w-]+\.(?:js|css))"', rf'\1?v={version}"', html), encoding="utf-8")

    def write_json(self, rel: str, data) -> None:
        dest = self.out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


class _Markup:
    """Wraps a Page so its body renders as trusted HTML (it comes from pandoc)."""

    def __init__(self, page: Page):
        from markupsafe import Markup

        self._p = page
        self.body = Markup(page.body)

    def __getattr__(self, name):
        return getattr(self._p, name)
