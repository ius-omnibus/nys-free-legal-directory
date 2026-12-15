# NYS Free Legal Help & Defense Funds Directory: website

This repository builds a website from the NYS Free Legal Help & Defense Funds Directory and its two companion resources, Basic Legal Concepts and Resources for Native Nations. The site is meant for GitHub Pages and is served from the `docs/` folder.

The repository is private while the site is being built.

## What the site has

- **Directory:** the User's Guide, Statewide, National Services Available in NYS, every area page and all 62 county pages, and the Index of Places.
- **Basic Legal Concepts:** the 19 volumes, one page per guide with its notes, plus Common Forms and the Glossary.
- **Resources for Native Nations:** the introduction, For All Native Nations, and a page for each Nation. Its copy of "Native Nations and the Law" links to Volume 17 of Basic Legal Concepts, which has the same text.
- **Finder:** a reader picks a county, city, town or village and a problem from the Sections by Problem table. The finder lists the county page, the sections to look in, in the book's order, and the guides for that problem. It points to pages only.

Each page shows when its information was last checked: directory pages give the range of the "Details checked" dates of their entries, and guide pages give their "Sources last accessed" line. Every page carries the book's own disclaimer (its author is not a lawyer, and it is not legal advice) and a note that AI research tools helped put it together.

## Source

`source/` holds the three Word files of build 1211c (edition December 11, 2026): `Directory.docx`, `Basic Legal Concepts.docx` and `Resources for Native Nations.docx`. The site text comes only from these files. The few lines the site adds of its own (the AI note, the finder's lead-in, the home and About pages) are in `tools/build_site.py`.

## Building

Needs Python 3.10 or later with `beautifulsoup4`, `lxml` and `jinja2`, and `pandoc` (3.x).

```
python3 tools/build_site.py            # reads source/, writes docs/
python3 -m http.server -d docs 8000    # preview at http://localhost:8000
```

The build prints any link it could not resolve. A new edition is built by replacing the three files in `source/` and running the build again.

## Layout

- `tools/build_site.py`: splits the books into pages, rewrites the book's page references ("p. 22") as links, and writes the finder data.
- `tools/convert.py`: Word to HTML (through pandoc) and text clean-up.
- `tools/sitekit.py`: page model and writing.
- `templates/page.html`, `assets/style.css`, `assets/finder.js`: the page frame, styles and finder.

## License

- Text (the directory, the guides and the other content in `source/` and `docs/`): [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). See `LICENSE-TEXT.md`.
- Code (`tools/`, `templates/`, `assets/`): MIT. See `LICENSE`.
