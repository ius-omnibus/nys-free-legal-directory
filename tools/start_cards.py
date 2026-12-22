"""Read the Where Do I Start? cards, lenses and search words in text/start/. The site build uses this.

One card is one Markdown file in text/start/cards/. A general card (g-….md) names its heading; a card written for
a particular group names in `needs` the situation it goes with and the points it is for:

    needs: g-abuse: imm=green,nopapers,ns,visa            one lens
    needs: g-abuse: age=65+,ns + dis=daily,ns | g-x: …    two lenses together; "|" adds a second situation

Lens and point codes are in text/start/lenses.md, the sliders that choose them in text/start/sliders.md; "ns" is "not sure".
"""
from __future__ import annotations

import json
import re
from pathlib import Path

START = Path(__file__).resolve().parent.parent / "text" / "start"
PARTS = ["Things you could do", "Rights to remember", "Places to go", "People to call", "Articles to read"]
# The eight headings of the page, in order.
GROUPS = ["If you’re in danger right now", "If you got papers with a date on them",
          "If police, jail or immigration agents are involved", "Money, work and benefits",
          "If you’re caring for family, or getting older", "Rights, identity and fair treatment",
          "If you’re not sure where to start", "If calling or reading is hard"]


def bullets(text: str) -> list:
    return re.findall(r"^- (.*)$", text, re.M)


def parse_points(value: str) -> dict:
    """"imm=green,visa" as {"imm": ["green", "visa"]}."""
    return {lens: points.split(",") for lens, _, points in (p.partition("=") for p in re.split(r" \+ | \| ", value))}


def parse_notes(text: str) -> list:
    """The "Lens notes" of a general card: what changes for a group. Any lens named in "Points" brings a note up."""
    out = []
    for part in re.split(r"^### ", text, flags=re.M)[1:]:
        name, _, body = part.partition("\n")
        points = re.search(r"^Points: (.*)$", body, re.M).group(1)
        out.append({"name": name.strip(), "on": parse_points(points),
                    "text": re.sub(r"^Points:.*\n", "", body.strip(), flags=re.M).strip()})
    return out


def parse_needs(value: str) -> list:
    out = []
    for one in value.split(" | "):
        on, _, rest = one.partition(": ")
        lenses = parse_points(rest)
        need = {"on": on.strip()}
        if "_word" in lenses:  # the card also needs one of these words typed
            need["word"] = lenses.pop("_word")
        out.append({**need, "lenses": lenses})
    return out


def card(path: Path) -> dict:
    head, text = re.match(r"---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), re.S).groups()
    c = {"id": path.stem, "needs": [], "danger": False, "group": ""}
    for line in head.split("\n"):
        key, _, value = line.partition(": ")
        c[key] = parse_needs(value) if key == "needs" else value == "yes" if key == "danger" else value
    text, _, notes = text.partition("\n## Lens notes\n")
    c["notes"] = parse_notes(notes)

    def lead(name):
        m = re.search(rf"^\*\*{re.escape(name)}:\*\*(.*)$", text, re.M)
        return m.group(1).strip() if m else ""

    c["you"], c["along"] = lead("If this is you"), lead("Along this lens")
    c["parts"] = {}
    for name in PARTS:
        m = re.search(rf"^\*\*{re.escape(name)}\*\*\n((?:- .*\n?)*)", text, re.M)
        c["parts"][name] = bullets(m.group(1)) if m else []
    c["help"] = [x for x in lead("Free legal help for this").split(" · ") if x and x != "The finder"]
    return c


def cards() -> dict:
    """Every card by its id: the general cards first, then the others, each kind in a fixed order."""
    kind = lambda p: (0 if p.stem.startswith("g-") else 1 if re.match(r"\d[a-z]$", p.stem) else 2 if p.stem[0] == "0"
                      else 3 if p.stem[0] == "X" else 4, p.stem)
    out = {p.stem: card(p) for p in sorted((START / "cards").glob("*.md"), key=kind)}
    for c in out.values():
        if not c["needs"] and c["group"] not in GROUPS:
            raise SystemExit(f"{c['id']}: no such heading: {c['group']!r}")
        for need in c["needs"]:
            if need["on"] not in out:
                raise SystemExit(f"{c['id']}: no card {need['on']}")
    return out


def lists(text: str) -> list:
    """The lists under a heading in bold: [(heading, lines)]."""
    return [(m[0], bullets(m[1])) for m in re.findall(r"^\*\*(.*?)\*\*\n((?:- .*\n?)*)", text, re.M)]


def lenses() -> dict:
    """The rows of choices about the person: {code: {name, points, text, lists, extra}}."""
    out = {}
    for part in re.split(r"^## ", (START / "lenses.md").read_text(encoding="utf-8"), flags=re.M)[1:]:
        head, _, body = part.partition("\n")
        code, name = head.split(": ", 1)
        first, *extra = re.split(r"^### ", body, flags=re.M)
        points = [p.split(" = ") for p in re.search(r"^Points: (.*)$", first, re.M).group(1).split("; ")]
        text = [p for p in first.split("\n\n") if p.strip() and not re.match(r"\s*(Points: |\*\*)", p)]
        out[code] = {"name": name.strip(), "points": points,
                     "text": " ".join(" ".join(p.split()) for p in text),
                     "lists": lists(first),
                     # What a point adds: its words, and lines or guides of its own.
                     "extra": {point.strip(): {"text": " ".join(re.split(r"^\*\*", rest, maxsplit=1, flags=re.M)[0].split()), "lists": lists(rest)}
                               for point, _, rest in (e.partition("\n") for e in extra)}}
    return out


def sliders(ls: dict) -> list:
    """The sliders about the person: [{heading, name, stops: [(words, ["lens.point", …])], buttons: [the same],
    between: [the same, one for each two stops side by side], unsure: ["lens.ns", …], unsaid: "rather not say",
    years: None, or [first words, last words] of a line of years, whose stops are the groups the ages fall in}].
    Every point of lenses.md has to be on a stop, and every stop has to stand for a point there."""
    out, seen, heading = [], set(), ""
    # The first "# " line is the file's own title.
    for mark, part in re.findall(r"^(##?) (.*?)(?=^##? |\Z)", (START / "sliders.md").read_text(encoding="utf-8"), flags=re.M | re.S)[1:]:
        name, _, body = part.partition("\n")
        if mark == "#":
            heading = name.strip()
            continue
        read = lambda lines: [(words, points.split(", ")) for words, points in (b.rsplit(" = ", 1) for b in lines)]
        stops, buttons = read(bullets(body)), read(re.findall(r"^Button: (.*)$", body, re.M))
        used = {p for _, points in stops + buttons for p in points}
        for p in sorted(used):
            lens, _, point = p.partition(".")
            if lens not in ls or point not in ["none", *dict(ls[lens]["points"])]:
                raise SystemExit(f"sliders.md: {name}: no such point: {p}")
        seen |= used
        years = re.search(r"^Years: (.*)$", body, re.M)
        years = years.group(1).split(", ") if years else None
        if years and not (len(years) == 2 and all(re.match(r"\d+", w) for w in [*years, *(w for w, _ in stops)])):
            raise SystemExit(f"sliders.md: {name}: a line of years needs a first and a last age, and stops that start with a number")
        # "Not sure" can also stand for a point whose own words it should bring up.
        also = re.search(r"^Not sure also: (.*)$", body, re.M)
        also = also.group(1).split(", ") if also else []
        # It brings up what every point of the line adds.
        also += sorted(p for p in used - set(also) if p.partition(".")[2] in ls[p.partition(".")[0]]["extra"])
        if not set(also) <= used:
            raise SystemExit(f"sliders.md: {name}: \"Not sure also\" names a point that is on no stop there")
        # Between two stops, the button stands for the points of both.
        between = [(f"between “{a}” and “{b}”", list(dict.fromkeys(x + y))) for (a, x), (b, y) in zip(stops, stops[1:]) if not years]
        unsaid = re.search(r"^Rather not say: (.*)$", body, re.M)
        out.append({"heading": heading, "name": name.strip(), "stops": stops, "buttons": buttons, "between": between, "years": years,
                    "unsaid": unsaid.group(1) if unsaid else "rather not say", "unsure": sorted({p.partition(".")[0] + ".ns" for p in used}) + also})
    missing = {f"{code}.{p}" for code, L in ls.items() for p, _ in L["points"]} - seen
    if missing:
        raise SystemExit(f"sliders.md: on no slider: {', '.join(sorted(missing))}")
    return out


def reaching_out() -> dict:
    """What happens when a person reaches out: {number: text}."""
    text = (START / "reaching-out.md").read_text(encoding="utf-8")
    out = {m[0]: " ".join(m[1].split()) for m in re.findall(r"^## ([^\n]*?) \| [^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)}
    empty = [k for k, v in out.items() if not v]
    if empty or len(out) != len(re.findall(r"^## ", text, re.M)):
        raise SystemExit(f"reaching-out.md: a part has no text or no date: {', '.join(empty)}")
    return out


def rows(name: str) -> list:
    lines = (START / "search" / name).read_text(encoding="utf-8").split("\n")[1:]
    return [line.split("\t") for line in lines if line.strip()]


def search_data(cs: dict) -> dict:
    """What assets/start-rank.js needs."""
    words = json.loads((START / "search" / "words.json").read_text(encoding="utf-8"))
    words.pop("note", None)
    # Danger rows keep the order the cards have on the page.
    needs = [{"card": c["id"], **need} for c in cs.values() for need in c["needs"]]
    return {"words": words, "phrases": [r[:2] for r in rows("phrases.tsv")],
            "danger": [c["id"] for c in cs.values() if c["danger"]], "needs": needs}


if __name__ == "__main__":
    # For tools/check_start.js: the search's data, and the points of every place a slider can stand at.
    print(json.dumps({**search_data(cards()), "choices": [
        [f"{s['name']}: {words}", points] for s in sliders(lenses())
        for words, points in [*s["stops"], *s["between"], *s["buttons"], ("not sure", s["unsure"])]]}, ensure_ascii=False))
