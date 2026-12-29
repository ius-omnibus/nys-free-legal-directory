"""Build the Where Do I Start? pages, the "in every county" lists and the "Urgent help" boxes.

The text comes from text/start/ (cards, lenses, what happens when a person reaches out); start_cards.py reads it.
Both start pages hold every card as a table that works without JavaScript. assets/start.js reads the same rows for
its search and picker; the cards on the second page also go into assets/start-cards.js, loaded when they are needed.
"""
from __future__ import annotations

import html
import json
import re
from collections import OrderedDict
from urllib.parse import urlencode

from bs4 import BeautifulSoup, Tag

import start_cards as sc
from sitekit import OUT, Page

START, GROUPS_PAGE, EVERY = "start.html", "start-groups.html", "directory/every-county"
RNN, FINDER = "native-nations/index.html", "finder.html"
BY_TEXT = "concepts/reaching-911-by-text-relay-or-interpreter.html"

TEXT = {
    "title": "Where Do I Start?",
    "groups_title": "Cards written for particular groups",
    # Approved December 21, 2026.
    "top": ["Type what’s happening, or pick the situation closest to yours, to see possible next steps, rights, people to call and articles to "
            "read. This is legal information, not advice: what fits depends on the person and the place.",
            "Some numbers here won’t suit everyone. The directory also lists groups that serve particular "
            "communities, such as Native people, LGBTQ+ people, veterans, immigrants, and Deaf and disabled people, "
            "and one of those may fit better.",
            "This site is free and never asks who you are. Quick exit, or the Esc key, leaves the site at once."],
    "groups_top": "These cards go with the ones on the Where Do I Start? page. Each is written for a situation and "
                  "something about the person in it, such as immigration status, age or a disability. The parts after "
                  "them say, for each group, what can change and which lines and guides may fit. Most people belong "
                  "to several groups at once, and a card can fit in part.",
    "no_voice": "If a voice call isn’t possible: 911 takes texts in New York City and some other counties. “Reaching 911 "
                "by Text, Relay or Interpreter” lists them.",
    "enter": "Enter shows the cards. Shift and Enter together start a new line.",
    "private": "The words typed and the choices made here stay on this page. They are not sent anywhere, not kept, "
               "and not put in the address.",
    "about": ["These lines are about you, not about what happened. Some laws, programs and safe ways to get help are "
              "different for a veteran, a teenager or someone who is Deaf, for example. What you choose adds the parts "
              "that fit you: what can change, people to call and guides to read.",
              ["Two or three lines can be enough to start: the ones that feel important, or that affect your daily life.",
               "Each one adds its own part. More choices bring more detail, and more to read.",
               "Each heading opens to show its lines. A tap or a drag moves the button along a line, and between two choices, you get the help for both.",
               "“It’s complicated” brings as much help as “yes”. “Not sure” brings everything for that line.",
               "Any line can be skipped."],
              "The “Show cards” button brings up the parts for your choices. Your choices stay on this page: they are not sent, not kept, and not put in the "
              "address."],
    "columns": ["If this is you", "Potential next steps: a few of many options", "Free legal help for this"],
    "reach": "What its own page says about privacy, police and reports",
}

# The home page's "Urgent help" card: the words, the directory entry they lead to, and how to reach it. A number after
# "text" opens a message, any other a call. The build stops if the entry no longer gives one of the numbers.
URGENT = [("In danger right now", "", "911"),
          ("Abuse at home, or sexual assault", r"^New York State Domestic and Sexual Violence Hotline", "call (800) 942-6906 or text (844) 997-2121"),
          ("Suicide or mental health crisis", r"^988 Suicide", "call 988 or text 988"),
          ("Veterans or service members in crisis", r"^Veterans Crisis Line", "call 988, then press 1, or text 838255"),
          ("Any crisis, by text", r"^Crisis Text Line", "text HOME to 741741"),
          ("Abuse by a partner", r"^National Domestic Violence Hotline", "call (800) 799-7233, or text START to 88788"),
          ("Abuse by a partner, for Deaf, DeafBlind and hard of hearing people", r"^National Deaf Domestic Violence Hotline", "videophone (855) 812-1001"),
          ("Dating abuse, for young people", r"^love is respect", "call (866) 331-9474, or text LOVEIS to 22522"),
          ("Sexual assault", r"^RAINN", "call (800) 656-4673, or text HOPE to 64673"),
          ("Abuse or sexual violence, for Native people", r"^StrongHearts", "call or text (844) 762-8483"),
          ("Trafficking or forced work", r"^National Human Trafficking Hotline", "call (888) 373-7888, or text 233733"),
          ("LGBTQ+ young people in crisis", r"^The Trevor Project", "text START to 678-678"),
          ("Food, housing or bills", r"^211 New York", "2-1-1, or text a ZIP code to 898-211")]
URGENT_NUMBER = re.compile(r"((?<!call or )text (?:[A-Z]+ to |a ZIP code to )?)?(\(\d{3}\) \d{3}-\d{4}|\d{3}-\d{3}|2-1-1|\d{5,6}|911|988)")
# Phones keep calls and texts; said under the card.
URGENT_AFTER = ("Calls and texts can stay on a phone, and texts can show on other devices linked to it. If someone checks this "
                "phone, one they can’t get to is safer.")

# The order of the general cards under each heading.
ORDER = ["g-hurt", "g-crisis", "g-abuse", "g-sexassault", "g-child", "g-olderharm", "g-forced", "g-attacked", "g-stalked", "g-missing", "g-sleep",
         "g-courtpapers", "g-landlord", "g-debt", "g-benefits", "g-oop",
         "g-arrested", "g-charged", "g-missedcourt", "g-immagents", "g-released",
         "g-wages", "g-fired", "g-injury", "g-business",
         "g-kin", "g-divorce", "g-relative", "g-older", "g-will",
         "g-unfair", "g-pregnant", "g-name", "g-immpapers", "g-burial", "g-unsure", "g-multiple", "g-nomoney",
         "g-interpreter", "g-deaf", "g-accommodation", "g-reading"]

# The parts about the person that put their phone lines before anything else.
LINES_FIRST = ("mh", "abuse", "sex")

# Words in a card that name a place or a line, and where they lead. The first rule that matches a line is used.
PLACES = [
    (r"Nation’s own court|Nation’s own page|Nation’s own offices|Nation’s police or public safety office|Nation’s health clinic", RNN),
    (r"Domestic and sexual violence programs, by county|domestic violence program hotline|domestic violence program|mobile crisis team", "4.2"),
    (r"runaway and homeless youth (?:program|coordinator)|youth drop-in centers?", "concepts/runaway-and-homeless-youth.html"),
    (r"intake centers|PATH|the Single Adult Intake Center|the Franklin Shelter|AFIC", "concepts/homeless-shelters-and-the-right-to-shelter.html"),
    (r"crisis stabilization center", "concepts/getting-help-with-mental-health.html"),
    (r"Court Help Center|community dispute resolution center", "1.2"),
    (r"Human Trafficking Intervention Court", ""),
    (r"Find a Court|Family Court|small claims court|Surrogate’s Court|Supreme(?: or County)? Court|court clerk’s office|court named on the (?:papers|summons)", "1.1"),
    (r"volunteer lawyer program", "2.1"), (r"law school clinic", "2.3"),
    (r"public defender or assigned lawyer office", "2.2"),
    (r"Adult Protective Services(?=, at)|county Office for the Aging|district attorney’s victim services|local victim assistance program", "4.1"),
    # The state's list has the address and phone number of each county's office.
    (r"(?:county )?Department of Social Services", "https://otda.ny.gov/workingfamilies/dss.asp"),
]
# Pages of Resources for Native Nations a card names after a colon.
NATIVE_PAGES = {"For All Native Nations": "native-nations/for-all-native-nations.html",
                "Where to Turn": "native-nations/for-all-native-nations.html#where-to-turn",
                "Nations and Peoples with Homelands in New York": "native-nations/nations-and-peoples-with-homelands-in-new-york.html"}
# Websites a card names, and their addresses.
SITES = {"locator.ice.gov": "https://locator.ice.gov/"}
# Lines with no phone number in the card, by the directory entry's name.
LINES = {"LawHelpNY": r"LawHelpNY", "HIICAP": r"HIICAP|Health Insurance Information", "Mental Hygiene Legal Service": r"^Mental Hygiene Legal Service",
         "Lambda Legal Help Desk": r"Lambda Legal", "Sikh Coalition": r"Sikh Coalition", "StandWithUs Law": r"StandWithUs",
         "The Lawfare Project": r"Lawfare Project", "NYS Office of Language Access": r"Office of Language Access",
         "New York State American Indian Health Program": r"American Indian Health Program", "NamUs": r"NamUs|National Missing and Unidentified",
         "Person in Custody Lookup": r"Person in Custody", "Armed Forces Legal Assistance locator": r"Armed Forces Legal Assistance",
         "Agricultural Worker Project": r"Agricultural Worker Project", "Worker Justice Center of New York": r"^Worker Justice Center",
         "National Immigration Detention Hotline": r"National Immigration Detention Hotline|Freedom for Immigrants"}
PHONE = re.compile(r"\(\d{3}\) \d{3}-\d{4}")
CODES = re.compile(r"(?<![\w-])(911|988|2-1-1|711|311)(?![\w-])")

# The program the "Urgent help" box names on a county's page, where the first entry of Section 2.1 is not the best one to
# start with: it is far away or takes one kind of problem. The number is the office for that county.
LAWNY, MIDNY = "Legal Assistance of Western New York", "Legal Aid Society of Mid-New York"
COUNTY_HELP = {
    "allegany": (LAWNY, "(607) 776-4126"), "steuben": (LAWNY, "(607) 776-4126"),
    "chemung": (LAWNY, "(607) 734-1647"), "schuyler": (LAWNY, "(607) 734-1647"),
    "livingston": (LAWNY, "(315) 781-1465"), "ontario": (LAWNY, "(315) 781-1465"), "seneca": (LAWNY, "(315) 781-1465"),
    "wayne": (LAWNY, "(315) 781-1465"), "yates": (LAWNY, "(315) 781-1465"),
    "tioga": (LAWNY, "(607) 273-3667"), "tompkins": (LAWNY, "(607) 273-3667"),
    "chautauqua": (LAWNY, "(716) 664-4535"), "cattaraugus": (LAWNY, "(716) 373-4701"), "monroe": (LAWNY, "(585) 325-2520"),
    "cayuga": (MIDNY, "(877) 777-6152"), "cortland": (MIDNY, "(877) 777-6152"), "oswego": (MIDNY, "(877) 777-6152"),
}

esc = lambda s: html.escape(s, quote=False)


class Entries:
    """The directory's entries, found by phone number or name; statewide ones come first."""

    def __init__(self, pages, statewide: str, national: str, counties: dict):
        self.by_phone, self.all, self.sections = {}, [], {}
        order = [statewide, national] + [p for p in pages if p.startswith("directory/") and p not in (statewide, national)] \
            + [p for p in pages if p.startswith("native-nations/")]
        for path in order:
            sec = ""
            for n in BeautifulSoup(pages[path].body, "lxml").body.children:
                if not isinstance(n, Tag):
                    continue
                if n.name == "h2":
                    m = re.match(r"s-(\d)-(\d)$", n.get("id") or "")
                    sec = f"{m[1]}.{m[2]}" if m else ""
                if n.name not in ("div", "p") or "entry" not in (n.get("class") or []) or not n.get("id"):
                    continue
                name = n.find(re.compile(r"^(h[2-6]|strong)$"))
                if name is None:
                    continue
                e = {"name": " ".join(name.get_text(" ").split()).lstrip("▸ "), "href": f"{path}#{n['id']}",
                     "phones": PHONE.findall(n.get_text(" ")), "text": " ".join(n.get_text(" ").split())}
                self.all.append(e)
                self.sections.setdefault((path, sec), []).append(e)
                for p in e["phones"]:
                    self.by_phone.setdefault(p, e)

    def named(self, pattern: str):
        return next((e for e in self.all if re.search(pattern, e["name"])), None)


class Builder:
    def __init__(self, site, finder: dict, guide_paths: dict, link_titles, link_phones, side: dict):
        self.site, self.finder, self.guide_paths = site, finder, guide_paths
        self.link_titles, self.link_phones, self.side = link_titles, link_phones, side
        self.entries = Entries(site.pages, finder["statewide"]["href"], finder["national"]["href"], finder["counties"])
        self.cards, self.lenses, self.reach = sc.cards(), sc.lenses(), sc.reaching_out()
        self.problem = {p["label"]: i for i, p in enumerate(finder["problems"])}
        general = [c for c in self.cards.values() if not c["needs"]]
        if sorted(ORDER) != sorted(c["id"] for c in general):
            raise SystemExit("start_page.py: ORDER does not list the general cards")
        self.unlinked: list = []

    # ---- pieces of a card
    def words(self, t: str) -> str:
        """A line of a card: guide titles, phone numbers and the book's parts become links."""
        h = self.link_titles(esc(t), START, self.guide_paths)
        # A card can also name another card by its title, or by the title's first words.
        for title in re.findall(r"“([^”<]{4,90}?),?”", re.sub(r"<a .*?</a>", "", h)):
            card = next((i for i in ORDER if html.unescape(title) in self.cards[i]["title"] and len(title) > 18), None)
            if card:
                h = h.replace(f"“{title}", f'“<a data-quiet href="{START}#{card}">{title}</a>', 1)
            else:
                self.unlinked.append(title)
        h = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", h)
        if "native-nations/index.html" not in h:
            h = re.sub(r"Resources for Native Nations(?:: (" + "|".join(NATIVE_PAGES) + "))?",
                       lambda m: f'<a href="{NATIVE_PAGES[m[1]] if m[1] else RNN}">{m[0]}</a>', h, count=1)
        for name, to in SITES.items():
            h = h.replace(name, f'<a href="{to}">{name}</a>', 1)
        h = re.sub(r"\bThe Glossary\b", f'<a href="{self.glossary}">The Glossary</a>', h, count=1)
        return self.link_phones(h)

    def place(self, t: str) -> str:
        h = esc(t)
        for rule, to in PLACES:
            m = re.search(rule, h, 0 if rule.isupper() or "PATH" in rule else re.I)
            if m:
                if not to:
                    return h
                href = to if "/" in to else f"{EVERY}/{to.replace('.', '-')}.html"
                return f'{h[:m.start()]}<a href="{href}">{m[0]}</a>{h[m.end():]}'
        e = self.entries.named(r"NamUs|National Missing and Unidentified") if "NamUs" in t else None
        return h.replace("NamUs", f'<a href="{e["href"]}">NamUs</a>', 1) if e else self.words(t)

    def line(self, t: str) -> str:
        """A phone line: its name leads to its directory entry, its number calls it."""
        m, name, entry = PHONE.search(t), "", None
        if m:
            entry = self.entries.by_phone.get(m[0])
            before = t[:m.start()]
            head, colon, rest = before.partition(": ")
            name = rest if colon and len(rest) > 6 and (re.match(r"[A-Z](?!all|ext)", rest) or re.match(r"(For|If|In) ", head)) else before
            name = re.sub(r"^In New York City, ", "", name)
            name = re.split(r",| \(|: | at $| text$|, or", name.strip() + " ")[0].strip(" ,:")
        else:
            for n, pattern in LINES.items():
                if n in t:
                    name, entry = n, self.entries.named(pattern)
            for n in ("988 Suicide & Crisis Lifeline", "Crisis Text Line", "Veterans Crisis Line", "National Domestic Violence Hotline", "NYC 988"):
                if t.startswith(n):
                    name, entry = n, self.entries.named("^" + re.escape(n))
        h = esc(t)
        if entry and name and esc(name) in h:
            h = h.replace(esc(name), f'<a href="{entry["href"]}">{esc(name)}</a>', 1)
            if name == "The Lawfare Project" and (e := self.entries.named("StandWithUs")):
                h = h.replace("StandWithUs Law", f'<a href="{e["href"]}">StandWithUs Law</a>', 1)
        elif not CODES.match(t):
            h = self.place(t)
            if "<a " not in h:
                self.unlinked.append("line: " + t)
        # The short codes, once in each line, where a line says to call one.
        def code(m):
            return f'{m[1]}<a href="tel:{m[2].replace("-", "")}">{m[2]}</a>'
        h = re.sub(r"(^|, |[Cc]all (?:or text )?)(911|988|2-1-1|711|311)(?![\w-])(?! Suicide)", code, h, count=1)
        h = re.sub(r"\b([\w.]+@[\w.]+\.(?:gov|org))\b", r'<a href="mailto:\1">\1</a>', h)
        # A number to text opens a message, not a call.
        return re.sub(r'\btext <a href="tel:', 'text <a href="sms:', self.link_phones(h))

    def policy(self, t: str) -> str:
        keys = PHONE.findall(t)
        if "NYC 988" in t:
            keys = []
        elif "838255" in t:
            keys = ["838255"]
        elif "741741" in t:
            keys = ["741741"]
        elif "88788" in t:
            keys = ["88788"]
        elif not keys and re.search(r"\b988\b", t):
            keys = ["988"]
        for k in keys:
            if k in self.reach:
                return f'<details class="reach"><summary>{TEXT["reach"]}</summary><p>{esc(self.reach[k])}</p></details>'
        return ""

    def part(self, name: str, lines: list) -> str:
        if not lines:
            return ""
        if name == "People to call":
            items = [self.line(t) + self.policy(t) for t in lines]
        else:
            items = [(self.place if name == "Places to go" else self.words)(t) for t in lines]
        items = [f"<li>{i}</li>" for i in items]
        more = ""
        if name == "Rights to remember" and len(items) > 3:
            more = f'<details class="more"><summary>{len(items) - 2} more rights</summary><ul>{"".join(items[2:])}</ul></details>'
            items = items[:2]
        return f'<p class="part">{name}</p><ul>{"".join(items)}</ul>{more}'

    def help(self, c: dict) -> str:
        """Free legal help: by place through the finder, and the same sections for every county."""
        if not c["help"]:
            return f'<p><a href="{FINDER}">The finder</a>, by place and problem</p>'
        near, codes = [], []
        for label in c["help"]:
            if label not in self.problem:
                raise SystemExit(f"{c['id']}: no such problem: {label}")
            i = self.problem[label]
            p = self.finder["problems"][i]
            legal = [s for s in sum(p["alt"], list(p["sections"])) if s.startswith("2")]
            codes += [s for s in legal if s not in codes]
            q = {"p": p["key"], "ng": 1, **({"k": 2} if legal else {})}
            near.append(f'<li><a href="{FINDER}#{html.escape(urlencode(q))}">{esc(label)}</a></li>')
        out = f'<p class="part">Near you: the finder, set to this problem</p><ul>{"".join(near)}</ul>'
        if codes:
            links = "".join(f'<li><a href="{EVERY}/{s.replace(".", "-")}.html">{esc(self.finder["sections"][s]["label"])}</a></li>' for s in sorted(codes))
            out += f'<p class="part">In every county</p><ul>{links}</ul>'
        return out

    def cells(self, c: dict) -> list:
        you = "".join(f"<p>{self.words(c[k])}</p>" for k in ("you", "along") if c[k])
        return [you, "".join(self.part(n, c["parts"][n]) for n in sc.PARTS), self.help(c)]

    def row(self, c: dict, row_id: str, extra: str = "") -> str:
        you, steps, legal = self.cells(c)
        a, b, d = TEXT["columns"]
        return (f'<tr role="row" id="{row_id}"><th role="rowheader" scope="row"><strong class="card-title">{esc(c["title"])}</strong>{you}{extra}</th>'
                f'<td role="cell"><p class="cell-label">{b}</p><div class="steps">{steps}</div></td>'
                f'<td role="cell" class="legal"><p class="cell-label">{d}</p><div class="help">{legal}</div></td></tr>\n')

    def table(self, name: str, rows: str) -> str:
        heads = "".join(f'<th role="columnheader" scope="col">{t}</th>' for t in TEXT["columns"])
        return (f'<table class="start" role="table" aria-label="{html.escape(name)}"><thead role="rowgroup"><tr role="row">{heads}</tr></thead>'
                f'<tbody role="rowgroup">\n{rows}</tbody></table>')

    # ---- lenses
    def lens_lists(self, lists: list) -> list:
        """The lines and guides of a lens or of one of its points, as (heading, html)."""
        out = []
        for name, lines in lists:
            line = self.words if name.startswith("Guides") else (lambda t: self.line(t) + self.policy(t))
            out.append((name, f'<p class="part">{esc(name)}</p><ul>{"".join(f"<li>{line(t)}</li>" for t in lines)}</ul>'))
        return out

    def lens_block(self, code: str) -> str:
        L = self.lenses[code]
        labels = dict(L["points"])
        h = f'<p>{self.words(L["text"])}</p>' if L["text"] else ""
        lists = [x for _, x in self.lens_lists(L["lists"])]
        if code in LINES_FIRST:
            h = lists.pop(0) + h
        for point, more in L["extra"].items():
            h += f'<p id="lens-{code}-{point}"><strong>{esc(labels[point][0].upper() + labels[point][1:])}.</strong> {self.words(more["text"])}</p>'
            h += "".join(x for _, x in self.lens_lists(more["lists"]))
        return h + "".join(lists)

    def note(self, n: dict) -> str:
        """A general card's note for a group, from its Markdown."""
        out = []
        for block in re.split(r"\n\s*\n", n["text"]):
            block = block.strip()
            if re.match(r"\*\*(Along this lens|For this point):\*\*$", block):
                continue
            m = re.match(r"\*\*(Along this lens|Lines that may fit|Guides):\*\* (.*)$", block, re.S)
            if m and m[1] == "Along this lens":
                out.append(f"<p>{self.words(' '.join(m[2].split()))}</p>")
            elif m:
                items = re.split(r";\s+", m[2].strip().rstrip("."))
                f = self.words if m[1] == "Guides" else self.line
                out.append(f'<p class="part">{m[1]}</p><ul>{"".join(f"<li>{f(t)}</li>" for t in items)}</ul>')
            elif block.startswith("- "):
                out.append(f'<ul>{"".join(f"<li>{self.words(t)}</li>" for t in sc.bullets(block))}</ul>')
            elif block:
                out.append(f"<p>{self.words(' '.join(block.split()))}</p>")
        return "".join(out)

    def lens_form(self) -> str:
        """The sliders. Each is a set of radio buttons drawn as a line with stops: unlike a browser's own slider, it can
        stand at no stop at all, and a screen reader hears each stop's words. Between two stops is a radio button too, so
        the arrow keys and a screen reader reach it. start.js lets the button rest anywhere on the line."""
        out = OrderedDict()
        for i, s in enumerate(sc.sliders(self.lenses)):
            def radio(points, words, mark="", on=""):
                return f'<label><input type="radio" name="about-{i}" value="{" ".join(points)}"{on}>{mark}<span>{esc(words)}</span></label>'
            n = len(s["stops"])
            stops = [radio(points, words, '<i class="stop"></i><i class="knob"></i>') for words, points in s["stops"]]
            between = [radio(points, words).replace("<label>", '<label class="between">') for words, points in s["between"]] + [""]
            line = "".join(a + b for a, b in zip(stops, between))
            buttons = "".join(radio(points, words) for words, points in s["buttons"])
            line = f'<div class="line n{n}{" few" if n < 4 else ""}">{line}</div><p class="where" aria-hidden="true"></p>'
            if s["years"]:
                line = self.years_line(s)
            out.setdefault(s["heading"], []).append(f'<fieldset class="slider"><legend>{esc(s["name"])}</legend>{line}'
                       f'<div class="aside">{buttons}{radio(s["unsure"], "not sure")}{radio([], s["unsaid"], on=" checked")}</div></fieldset>')
        # Closed until opened; start.js says on a heading how many choices are made under it.
        return "".join(f'<details class="slider-group"><summary>{esc(h)} <span class="count"></span></summary>{"".join(fs)}</details>' for h, fs in out.items())

    def years_line(self, s: dict) -> str:
        """A line of years. The browser's own slider is there for the keys and for a screen reader; start.js draws the knob,
        and ticks the hidden box, which holds the group the age falls in, once an age is chosen."""
        number = lambda words: int(re.match(r"\d+", words)[0])
        first, last = s["years"]
        groups = " ".join(f'{number(words)}:{",".join(points)}' for words, points in s["stops"])
        name = esc(s["name"])
        return (f'<div class="years" data-groups="{groups}" data-first="{esc(first)}" data-last="{esc(last)}">'
                '<label hidden><input type="checkbox" value=""><span></span></label>'
                f'<div class="track"><input type="range" min="{number(first)}" max="{number(last)}" step="1" value="40" aria-label="{name}"><i class="knob"></i></div>'
                f'<div class="ends"><span>{esc(first)}</span><span class="year"><button type="button" value="-1" aria-label="One year younger">−</button>'
                f'<b aria-hidden="true"></b><button type="button" value="1" aria-label="One year older">+</button></span><span>{esc(last)}</span></div></div>')

    # ---- pages
    def start(self) -> str:
        cards, by_group = self.cards, OrderedDict((g, []) for g in sc.GROUPS)
        for i in ORDER:
            by_group[cards[i]["group"]].append(cards[i])
        self.for_groups = {}
        for c in cards.values():
            for need in c["needs"]:
                self.for_groups.setdefault(need["on"], []).append(c)

        def extra(c):
            n, notes = len({x["id"] for x in self.for_groups.get(c["id"], [])}), len(c["notes"])
            if not n and not notes:
                return ""
            label = f"{n} card{'s' if n != 1 else ''} on this, written for particular groups" if n else "What can change for particular groups"
            return f'<p class="for-groups"><a data-quiet href="{GROUPS_PAGE}#for-{c["id"]}">{label}</a></p>'

        danger = "".join(f'<li><a href="#{c["id"]}">{esc(c["title"])}</a></li>' for c in by_group[sc.GROUPS[0]])
        tables = "".join(f'<details class="start-group"><summary>{esc(g)} <span class="count">({len(cs)} situation{"s" if len(cs) != 1 else ""})</span></summary>\n'
                         + self.table(g, "".join(self.row(c, c["id"], extra(c)) for c in cs)) + "</details>\n" for g, cs in by_group.items())
        picks = "".join(f'<fieldset><legend>{esc(g)}</legend><ul class="situations">' + "".join(
            f'<li><label class="check"><input type="checkbox" value="{c["id"]}"> {esc(c["title"])}</label></li>' for c in cs) + "</ul></fieldset>" for g, cs in by_group.items())
        return f"""
<div class="start-page">
{"".join(f"<p>{esc(t)}</p>" for t in TEXT["top"])}
<section class="danger-box" aria-labelledby="danger-now">
<h2 id="danger-now">In danger right now</h2>
<p><a class="big" href="tel:911">911</a> Police, fire or ambulance. &nbsp; <a class="big" href="tel:988">988</a> Suicide or mental health crisis: call 988 or <a href="sms:988">text 988</a>.</p>
<p>{self.words(TEXT["no_voice"])}</p>
<ul class="danger-list">{danger}</ul>
</section>
<div id="start-tools" hidden>
<form id="start-form" class="start-form" role="search" autocomplete="off">
  <label for="happening">What is happening, in a few words</label>
  <textarea id="happening" rows="3" autocomplete="off" enterkeyhint="search" aria-describedby="happening-how"></textarea>
  <button type="submit">Show cards</button>
  <p id="happening-how">{esc(TEXT["enter"])} {esc(TEXT["private"])}</p>
</form>
<details class="adv" id="about-you"><summary>Anything about you that might change what helps? (optional)</summary>
  {"".join(f"<p>{esc(t)}</p>" if isinstance(t, str) else f"<ul>{''.join(f'<li>{esc(x)}</li>' for x in t)}</ul>" for t in TEXT["about"])}
  <form id="lens-form" autocomplete="off">{self.lens_form()}
  <p class="adv-actions"><button type="submit" id="lens-show">Show cards</button> <button type="reset" class="plain">Clear all of these</button></p></form>
</details>
<details class="adv" id="picker"><summary>Pick from a list of situations</summary>
  <form id="pick-form" autocomplete="off">{picks}
  <p class="adv-actions"><button type="submit">Show cards</button> <button type="reset" class="plain">Clear all of these</button></p></form>
</details>
<p id="start-status" class="sr" role="status"></p>
<div id="start-results"></div>
</div>
<h2 id="all">All {len(ORDER)} situations</h2>
<p>Each line opens a table. <a href="{GROUPS_PAGE}">{TEXT["groups_title"]}</a> are on a page of their own.</p>
{tables}
</div>
<script src="assets/start.js"></script>
"""

    def groups(self) -> str:
        done, sections, contents = set(), "", []
        for i in ORDER:
            mine = list({c["id"]: c for c in self.for_groups.get(i, [])}.values())
            c = self.cards[i]
            if not mine and not c["notes"]:
                continue
            rows = "".join(self.row(x, "c-" + x["id"]) for x in mine if x["id"] not in done)
            again = "".join(f'<li><a href="#c-{x["id"]}">{esc(x["title"])}</a></li>' for x in mine if x["id"] in done)
            done |= {x["id"] for x in mine}
            body = (self.table(c["title"], rows) if rows else "") + (f'<p class="part">Also written for this</p><ul>{again}</ul>' if again else "")
            body += "".join(f'<h3 id="note-{i}-{k}">{esc(n["name"])}</h3>{self.note(n)}' for k, n in enumerate(c["notes"]))
            sections += (f'<details class="start-group" id="for-{i}"><summary>{esc(c["title"])}</summary>\n'
                         f'<p><a data-quiet href="{START}#{i}">The general card for this</a></p>{body}</details>\n')
        lenses = "".join(f'<details class="start-group" id="lens-{code}"><summary>{esc(L["name"])}</summary>{self.lens_block(code)}</details>\n'
                         for code, L in self.lenses.items())
        return f"""
<div class="start-page">
<p>{esc(TEXT["groups_top"])}</p>
<p>In danger right now: <a href="tel:911">911</a>, or <a href="tel:988">988</a> for a suicide or mental health crisis. Quick exit, or the Esc key, leaves the site at once.</p>
<h2 id="situations">Cards, by situation</h2>
{sections}
<h2 id="groups">What can change, by group</h2>
{lenses}
</div>
<script src="assets/start.js"></script>
"""

    def data(self) -> None:
        """The scripts' own files: the search's words, and the cards written for groups."""
        def js(name, var, value):
            (OUT / "assets" / name).write_text(f"window.{var} = " + json.dumps(value, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
        js("start-data.js", "START_DATA", sc.search_data(self.cards))
        cards = {c["id"]: [c["title"], *self.cells(c)] for c in self.cards.values() if c["needs"]}
        lenses = {code: {"name": L["name"],
                         "text": f'<p>{self.words(L["text"])}</p>' if L["text"] else "",
                         "extra": {k: (f'<p>{self.words(x["text"])}</p>' if x["text"] else "") + "".join(h for _, h in self.lens_lists(x["lists"]))
                                   for k, x in L["extra"].items()},
                         "lists": self.lens_lists(L["lists"]), "linesFirst": code in LINES_FIRST} for code, L in self.lenses.items()}
        notes = {c["id"]: [{"name": n["name"], "on": n["on"], "html": self.note(n)} for n in c["notes"]] for c in self.cards.values() if c["notes"]}
        js("start-cards.js", "START_CARDS", {"cards": cards, "lenses": lenses, "notes": notes})

    # ---- the same section for every county
    def every_county(self) -> None:
        f = self.finder
        for code, s in sorted(f["sections"].items()):
            path = f"{EVERY}/{code.replace('.', '-')}.html"
            up = "../../"
            frag = "#s-" + code.replace(".", "-")
            wide = " and ".join(f'<a href="{up}{f[k]["href"]}{frag}">{n}</a>' for k, n in (("statewide", "Statewide"), ("national", "National Services"))
                                if code in f[k]["sections"])
            body = f'<p>Every program the county pages list in Section {code}, {esc(s["label"])}, county by county.'
            body += f' Programs that serve the whole state are listed on the {wide} page{"s" if " and " in wide else ""}, not here.</p>' if wide else "</p>"
            body += '<ul class="grid-list">' + "".join(f'<li><a href="#{slug(n)}">{esc(n)}</a></li>' for n, c in f["counties"].items()) + "</ul>"
            for name, c in f["counties"].items():
                es = self.entries.sections.get((c["href"], code), [])
                items = "".join(f'<li><a href="{up}{e["href"]}">{esc(e["name"])}</a>{" " + self.link_phones(e["phones"][0]) if e["phones"] else ""}</li>' for e in es)
                body += f'<h2 id="{slug(name)}"><a href="{up}{c["href"]}{frag}">{esc(name)}</a></h2>' + (f"<ul>{items}</ul>" if items else "<p>No entries in this section.</p>")
            self.site.add(Page(path=path, title=f"{s['label']} in every county", body=body, part="directory", side=self.side,
                               crumbs=[{"label": "Directory", "href": "directory/index.html"}], checked=self.checked))

    # ---- the home page's first card
    def urgent(self) -> str:
        items = ""
        if BY_TEXT not in self.site.pages:
            raise SystemExit(f"start_page.py: no page {BY_TEXT}")
        for words, entry, how in URGENT:
            name = esc(words)
            if entry:
                e = self.entries.named(entry)
                if e is None:
                    raise SystemExit(f"start_page.py: no directory entry for {words!r}")
                for m in URGENT_NUMBER.finditer(how):
                    # The word to send has to be right too: "START to 88788".
                    said = " ".join(re.findall(r"[A-Z]{3,} to", m[1] or "")[:1] + [m[2]]) if "ZIP" not in (m[1] or "") else m[2]
                    if said not in e["text"]:
                        raise SystemExit(f"start_page.py: the directory entry for {words!r} does not give {said}")
                name = f'<a href="{e["href"]}">{name}</a>'

            def number(m):
                digits = re.sub(r"\D", "", m[2])
                return f'{m[1] or ""}<a class="number" href="{"sms" if m[1] else "tel"}:{digits}">{m[2]}</a>'
            items += f"<li>{name}: {URGENT_NUMBER.sub(number, how)}"
            if not entry:
                items += f' (<a href="{BY_TEXT}">911 by text or relay</a>)'
            items += "</li>"
        return (f'<section class="card urgent" aria-labelledby="urgent-help"><h2 id="urgent-help">Urgent help</h2><ul>{items}</ul>'
                f"<p>{URGENT_AFTER}</p></section>\n")

    # ---- the box on the county pages
    def box(self, here: str, county: dict) -> str:
        up = "../" * here.count("/")
        near = f'<a href="{up}{FINDER}">the finder</a>, by place and problem'
        es = self.entries.sections.get((county["href"], "2.1"), [])
        chosen = COUNTY_HELP.get(here.split("/")[-1].removesuffix("-county.html"))
        if chosen:
            e = next((x for x in es if x["name"].startswith(chosen[0]) and chosen[1] in x["phones"]), None)
            if e is None:
                raise SystemExit(f"{here}: no entry in Section 2.1 for {chosen}")
            phone = chosen[1]
        else:
            e = next((x for x in es if x["phones"]), None)
            phone = e["phones"][0] if e else ""
        if e:
            near = f'<a href="#{e["href"].split("#")[1]}">{esc(e["name"])}</a> {self.link_phones(phone)}'
        return ('<section class="start-box" aria-labelledby="urgent-help"><h2 id="urgent-help">Urgent help, and free legal help</h2><ul>'
                '<li>In danger right now: <a href="tel:911">911</a></li>'
                f'<li>Crisis lines, <a href="tel:988">988</a> and others: <a href="{up}{START}">Where Do I Start?</a></li>'
                f'<li>Free legal help for this county: {near}</li>'
                '<li>Food, housing or bills: <a href="tel:211">2-1-1</a></li></ul></section>\n')


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def add_pages(site, finder: dict, guide_paths: dict, link_titles, link_phones, side: dict, checked: str) -> Builder:
    """Adds the pages, the boxes and the home page's cards. Call data() on the result once the site is written."""
    b = Builder(site, finder, guide_paths, link_titles, link_phones, side)
    b.checked = checked
    b.glossary = next(p for p in site.pages if p.startswith("concepts/") and "glossary" in p)
    site.add(Page(path=START, title=TEXT["title"], body=b.start(), part="start", checked=checked,
                  description="Possible next steps, rights, people to call and articles to read, by situation. Free, and it never asks who you are."))
    site.add(Page(path=GROUPS_PAGE, title=TEXT["groups_title"], body=b.groups(), part="start", checked=checked,
                  crumbs=[{"label": TEXT["title"], "href": START}]))
    b.every_county()
    for c in finder["counties"].values():
        site.pages[c["href"]].body = b.box(c["href"], c) + site.pages[c["href"]].body
    contents = site.pages["directory/index.html"]
    lists = "".join(f'<li><a href="every-county/{code.replace(".", "-")}.html">{code} {esc(s["label"])}</a></li>' for code, s in sorted(finder["sections"].items()))
    contents.body += f'<h2 id="every-county">One section for every county</h2><p>Each list has the programs in one section of the county pages, county by county.</p><ul class="grid-list">{lists}</ul>'
    home = site.pages["index.html"]
    home.body = home.body.replace('<div class="cards home">', '<div class="cards home">\n' + b.urgent(), 1)
    if b.unlinked:
        print(f"start pages: {len(set(b.unlinked))} names without a link:", *sorted(set(b.unlinked)), sep="\n   ")
    return b
