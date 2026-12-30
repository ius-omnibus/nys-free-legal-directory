# NYS Free Legal Help & Defense Funds Directory: website

This repository builds a website from the NYS Free Legal Help & Defense Funds Directory and its two companion resources, Basic Legal Concepts and Resources for Native Nations.

The site is at <https://ius-omnibus.github.io/nys-free-legal-directory/>. GitHub Pages serves it from the `docs/` folder of the `main` branch.

## What the site has

- **Where Do I Start?** (`start.html`, the same name in the header): 41 situations in eight tables, each with possible next steps, rights, places, people to call, guides and free legal help, and a search and a list to pick from. A second page, `start-groups.html`, has 56 cards written for particular groups (by immigration status, age, disability and so on, alone or two together) and what can change for each group. The danger numbers are always at the top. Both pages work without JavaScript, except the search and the picker. What a reader may say about themselves is on 34 sliders under seven headings (`text/start/sliders.md`), which all start at "rather not say". A slider's button can rest anywhere on its line, and between two choices it brings up the help for both. They are radio buttons drawn as a line, one for each stop and one for between each two, so the keyboard and a screen reader reach every place and read its words; age is a line of years, from 12 or younger to 80 or older, whose age picks the group. These cards are on the site only, not in the files.
- **Urgent help:** the home page's first card, across the top, with 911, 988, 2-1-1 and the short numbers that take texts, each linked to its directory entry (the build stops if an entry no longer gives its number). Every county page starts with a box of four lines: 911, crisis lines, a free legal help program for that county, and 2-1-1.
- **One section for every county:** 14 pages in `directory/every-county/`, one for each section of the county pages.
- **Directory:** the User's Guide, Statewide, National Services Available in NYS, every area page and all 62 county pages, and the Index of Places.
- **Basic Legal Concepts:** the 20 volumes, one page per guide with its notes, plus Common Forms and the Glossary.
- **Resources for Native Nations:** the introduction, For All Native Nations (which opens with Where to Turn, a list of offices and programs by need that every county page links to), a page for each Nation named in New York's Indian Law, and Nations and Peoples with Homelands in New York: a page about other nations and peoples whose homelands are here, and a page for each of them, with its history, who recognizes it and its offices where there are any. In the book, this resource ends with a copy of the volume "Native Nations and the Law". On the site, a contents page stands for that copy and links to the same guides in Basic Legal Concepts, Volume 18.
- **Finder:** three steps. In step 1 a reader picks one or more places where the case or problem is (the 62 counties are listed; cities, towns and villages appear as letters are typed). Step 2 is the kinds of help, all checked to start: the directory's four, and the Basic Legal Concepts guides (among the choices, `k=` holds the directory kinds still checked, and `ng=1` means the guides are left out). In step 3 the reader picks one or more topics (the Basic Legal Concepts volumes) and one or more problems from the Sections by Problem table; under the problems, the guides for each problem checked are listed, each with a box: unchecking a guide leaves it out of the booklet (`x=`), and a problem whose guides are not all in shows a dash in its box. Step 1 also has a box that opens, listing For All Native Nations and the Nations that have a page with an office in Resources for Native Nations: For All Native Nations can be checked by itself, and each Nation checked adds its own page and For All Native Nations, whole, ahead of the other pages (`n=`, by file name), with a county or without one. A place alone, For All Native Nations or a Nation alone, or a problem alone is enough. The finder then offers a booklet: each county page, Statewide and National Services cut down to the sections for those problems, and the guides. With a place and no problem, the booklet is those pages with every section of the kinds of help checked; with a problem and no place, it is Statewide, National Services and the guides; with no directory kind checked, it is the guides alone. The booklet's printable versions come first in the results, and the order of sections that the book's Sections by Problem table gives for each problem is in a box that opens. The finder points to pages only.

- **Booklet on one page:** `booklet.html` joins the booklet's county, Statewide and National pages, cut down to the chosen sections, so that the whole booklet prints at once. It has two versions: with the guides in full after the directory pages (`g=1` among the choices), and with the guides as a list of links (directory only). Nation pages chosen in the finder come first, whole. It reads each directory page from a small file in `assets/parts/`, each guide from one in `assets/parts/guides/` and each Nation page from one in `assets/parts/nations/`, all written by the build.

- **Files to download:** `downloads.html` lists every file of the edition as PDF, Word (.docx) and OpenDocument (.odt): the three resources whole, the User's Guide, Statewide, National Services, the 62 county files, the 20 volumes of Basic Legal Concepts, Common Forms and the Glossary. Each county page, Statewide, National Services, the User's Guide, each volume page, Common Forms, the Glossary and the contents page of each resource ends with its own files. The build copies them from `source/` to `docs/downloads/` under names without spaces.
- **Home page and link preview:** under Urgent help, five cards (Where Do I Start?, the finder, and the three books) carry the three cover drawings, one for Where Do I Start? (`assets/start-card.svg`) and one for the finder (`assets/finder-card.svg`). `assets/social-card.png` is the picture a shared link shows; its full address comes from `SITE["url"]` in `tools/sitekit.py`, which has to match where the site is published.

- **Tab icon:** `assets/favicon.svg`, a drawing of scales made for this site, with PNG copies for browsers and phones that do not take an SVG icon.

- **Search:** looks through the directory entries, the guides, the Glossary and Common Forms. It stands in for the book's Word Index, whose page numbers do not apply on the web. A place name also shows its county page. A search line can use OR, NOT, parentheses and quoted phrases, and `name:`, `text:` or `page:` before a word to say where to look; the Advanced search boxes on the page write such a line, with options for whole words and for where to look.

A county page follows its county file: the county's own programs and the regional ones that serve it are written out, and Statewide and National Services are linked ("See also three courts under Statewide"). The book's page references ("p. 22") are links.

Each page shows when its information was last checked: directory pages give the range of the "Details checked" dates of their entries, and guide pages give their "Sources last accessed" line. Every page carries the book's own disclaimer (its author is not a lawyer, and it is not legal advice) and a note that the guides were researched, written and reviewed with AI tools, with no lawyer's review in full, and that AI tools helped research and confirm the directory entries. The About page gives the longer form of that note.

## Privacy and reading aids

- What a reader types or chooses in the finder, the booklet and the search stays in the browser. The choices are not in the address, so the browser's history does not normally hold them: `assets/state.js` keeps them with the page's place in the tab's history, and hands them from one page to the next through the tab's own storage. A "Copy a link" button makes a link that does hold them, after a `#`, which a browser does not send to the server; the page that opens such a link takes them out of the address. What is typed or chosen on the Where Do I Start? page is not kept at all. The pages ask browsers not to pass the address on to other sites (`referrer` set to `no-referrer`). The site sets no cookies and loads nothing from other sites.
- Every page carries a Content-Security-Policy tag (in `templates/page.html`) that lets the browser load scripts, styles and pictures from this site only. The pages have no inline scripts and no `style` attributes, and anything added later has to keep to that or the browser will block it.
- Each entry's name is a heading, one level under its section. An entry marked with a triangle in the book is one level lower than the entry or courthouse line it belongs to.
- Phone numbers are `tel:` links. A printed page uses light colours and shows the address of each outside link.
- The finder, the booklet and the search report their results to screen readers in a status line.
- Every page has a Quick exit button that leaves the site for a weather page (set in `tools/sitekit.py`). The Esc key does the same. It replaces the page in the tab's history and clears the choices kept in the tab; it does not clear the browser's history.

## Source

`source/` holds the files of the edition of December 22, 2026, each as Word and PDF: `Directory`, `Basic Legal Concepts`, `Resources for Native Nations`, the 62 county files in `1 Directory/Counties/`, `Statewide`, `National Services` and `User's Guide` beside the Directory, and the 20 volumes in `2 Basic Legal Concepts/Volumes/` with `Common Forms` and `Glossary`. The site's pages are made from four of them: the three whole resources and the county files; the rest are there to be downloaded. The `.odt` file beside each Word file is not part of the build: `tools/make_odt.py` makes it from the Word file with LibreOffice and checks that its text is the same. The county pages come from the county files, where each county's resources are written out in full; their "see the Statewide file" lines become links. The site text comes only from the Word files. The few lines the site adds of its own (the AI note, the finder's lead-in and step notes, the Privacy and safety note, the credit line, the home and About pages) are in `tools/build_site.py`, and those of the Where Do I Start? pages in `tools/start_page.py`.

`text/` holds the words the files and the start pages are made from:

- `text/concepts/`: Basic Legal Concepts, one Markdown file per guide, with its notes at the end. `volumes.json` gives the order. Notes are numbered from 1 in each volume, so a change to one volume leaves the other volumes' files as they are.
- `text/glossary/`: the Glossary, one file per volume. `text/parts/`: the Word pieces the resource is put together from.
- `text/directory/` and `text/native-nations/`: the changes made to the entries for each edition, and the Sections by Problem table. The entries themselves are in the Word files, except those of one section: `text/native-nations/nations-and-peoples-with-homelands-in-new-york.md` holds the whole of Nations and Peoples with Homelands in New York, and `tools/native_nations.py` writes it into the Word file again on every run. That section keeps the word "homelands", which the rest of the book changes to "lands" outside quotations.
- `text/native-nations/maps/`: the maps in Resources for Native Nations, one picture each, and `maps.md`, with the text of "Nation Maps" and each map's description, the words under it and its width. `tools/native_nations.py` puts them into the Word file on every run. The pictures are exported from a QGIS project that is not in this repository. `maps/pages/` has the maps that only the website shows, on the pages of "Nations and Peoples with Homelands in New York", and `pages.md`, with their words; `tools/build_site.py` puts them on those pages.
- `text/start/`: the cards (one file each), what can change for each group (`lenses.md`), the sliders and what each stop stands for (`sliders.md`), what each phone line's own page says about privacy and police (`reaching-out.md`), and the search's words and tests (`search/`, with a README).
- `text/edition.json`: the edition's date.

## Building

Needs Python 3.10 or later with `beautifulsoup4`, `lxml`, `jinja2` and `pillow`, and `pandoc` (3.x).

```
python3 tools/build_site.py            # reads source/, writes docs/
python3 -m http.server -d docs 8000    # preview at http://localhost:8000

python3 tools/check_links.py           # checks every internal link and anchor in docs/

python3 tools/make_odt.py              # only after the Word files change: remakes and checks the .odt files (needs LibreOffice)
```

The build prints any book reference it could not turn into a link. A new edition, or a new round of one part of it:

```
python3 tools/concepts_book.py --volumes 5 6           # Word and PDF files of the volumes that changed, and the whole resource
python3 tools/directory_entries.py text/directory/<date>.md     # the entries' changes
python3 tools/users_guide.py                           # Sections by Problem, volume numbers, the edition's date
python3 tools/native_nations.py text/native-nations/<date>.md
python3 tools/make_pdf.py && python3 tools/make_odt.py
python3 tools/build_site.py && python3 tools/check_links.py
node tools/check_start.js                              # after a change to the cards or the search's words
```

The Word and PDF tools need LibreOffice. Each tool's opening lines say more.

## Layout

- `tools/build_site.py`: splits the books into pages, rewrites the book's page references ("p. 22") as links, and writes the finder data.
- `tools/convert.py`: Word to HTML (through pandoc) and text clean-up.
- `tools/search_index.py`: the records the search reads.
- `tools/check_links.py`: the link check.
- `tools/sitekit.py`: page model and writing. Pages name the styles and scripts with a version (`style.css?v=…`) that changes when any of them, or any data file they load, does, so that a browser does not show a new page with the old ones it kept.
- `tools/downloads.py`: which page gets which of the edition's files, and the tables on the Files to download page.
- `tools/start_page.py`, `tools/start_cards.py`: the Where Do I Start? pages, the lists for every county and the Urgent help card and boxes.
- `tools/check_start.js`: the tests of the Where Do I Start? search.
- `tools/concepts_book.py`, `tools/directory_entries.py`, `tools/users_guide.py`, `tools/native_nations.py`, `tools/make_pdf.py`: the edition's Word and PDF files.
- `tools/make_odt.py`: the OpenDocument files, made from the Word files and checked against them.
- `templates/page.html`, `assets/style.css`, `assets/finder.js`, `assets/booklet.js`, `assets/search.js`, `assets/home-search.js`, `assets/booklet-page.js`, `assets/site.js`, `assets/state.js`, `assets/start.js`, `assets/start-rank.js`: the page frame, styles, finder, the cut-down booklet view of a directory page, search, the home page's search box, the one-page booklet, the Quick exit button, the keeping of choices out of the address, and the Where Do I Start? page and its search.

## License

- Text (the directory, the guides and the other content in `source/`, `text/` and `docs/`): [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). See `LICENSE-TEXT.md`, which also has the credits that go with the maps.
- Code (`tools/`, `templates/`, `assets/`): MIT. See `LICENSE`.
