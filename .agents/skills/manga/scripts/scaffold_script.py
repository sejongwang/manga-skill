"""Make script.scaffold.json from a placement plan and its metro, and optionally one writer's brief per home route."""
import argparse
import json
import sys
from pathlib import Path

from comic_lib import (SCRIPT_SCHEMA, STRINGS, avoid, event_nodes, facts_by_node, home_route, lead, leg_ends,
                       linked_events, load_json, load_strings, needs_text, preorder, reach_claims, route_by_id,
                       sha256_file, slug, text_owner, text_slot, write_json)

EXCERPT = 300
KIND_ORDER = {kind: i for i, kind in enumerate(["event", "claim", "unknown", "transfer", "leg", "source", "observed"])}
LIMITS = """\
Shapes. `face` is the closed cut: `pic` tells the image model what to draw, `labels` are the only words allowed
inside the picture. `beats` are one to three cells shown in reading order when the event opens. Tell the story in
picture cells; the situation goes into a picture cell's `cap` (or a short `tag`), never into a cell of its own:

```json
{"kind": "talk", "pic": "<two stick figures and where they are>", "dramatized": true,
 "cap": "<optional caption: the situation>", "facts": ["<fact id, needed with cap or tag>"],
 "lines": [{"who": "A", "say": "<line>", "facts": ["<fact id>"]}, {"who": "B", "say": "<line>", "facts": ["<fact id>"]}]}
{"kind": "pic", "use": "face", "cap": "<caption>", "facts": ["<fact id>"]}
{"kind": "pic", "pic": "<its own picture>", "labels": [], "cap": "<caption>", "facts": ["<fact id>"]}
{"kind": "text", "text": "<lettered cell, no picture>", "facts": ["<fact id>"]}
```

A `text` beat is the exception: use one only where the story turns, or for words no picture can carry. The checker
warns when more than a quarter of this route's beats are `text` beats.

A `texts` entry is `{"text": "<sentence>", "facts": ["<fact id>"]}`.

Limits (code points; `check_script.py` enforces them):

- `texts` head and body: the node's budget, given with each slot below.
- `text` beat: 70 and at most 4 lines (a line ends at `\n`). `cap`: 64. `say`: 30 each, at most 3 `lines` entries
  and 2 speakers per `talk` beat. `tag` (optional, on a `talk` or `pic` beat): 12; not on an event's first beat when
  its lead has a tag, because code letters the time tag there.
- `labels`: at most 4 per picture, 14 each. `pic`: 400.
- Every `talk` beat has `"dramatized": true`. Every event has a `face` and one to three `beats`.
- Every sentence (`texts` entry, `face`, `text` beat, `cap`, each `lines` entry) carries `facts`: fact ids from this
  brief (shown in brackets beside each fact) go into the `facts` array, not into the sentence. Inside an event cite only that event's facts, a `leg:` fact that
  touches it, or `event:<x>` for another stop of this route. A `texts` entry cites facts listed under its node.
- `stages.<route>` needs at least one prop; every `who` in a `talk` beat is a `cast` id (at most two figures).
- Never state as known what an event's do-not-assert line leaves open."""


def scaffold(plan, metro, plan_sha, metro_sha, strings, lang):
    """Every code-owned field filled; every writer-owned field present and empty."""
    events = {}
    for e in event_nodes(plan):
        events[e] = {"route": home_route(plan, e), "lead": lead(plan, metro, strings, e), "avoid": avoid(metro, e),
                     "face": None, "beats": []}
    return {
        "schema": SCRIPT_SCHEMA,
        "input": {"plan": {"sha256": plan_sha}, "metro": {"sha256": metro_sha}},
        "lang": lang,
        "texts": {},
        "stages": {rid: {"props": [], "cast": []} for rid in sorted({entry["route"] for entry in events.values()})},
        "events": events,
    }


# ---------------------------------------------------------------- brief

def quote(value):
    return "(none)" if value is None or value == "" else str(value).replace("\n", " / ")


def excerpt(value):
    value = quote(value)
    return value if len(value) <= EXCERPT else value[:EXCERPT] + "…"


def slot_line(node, name):
    t = text_slot(node, name)
    if t is None:
        return f"{name}: no slot"
    if "needsText" in t and not node["budget"][name]:
        return f"{name}: none wanted (budget 0; plan says {t['needsText']})"
    if "needsText" in t:
        return f"{name}: needsText ({t['needsText']}), write `texts[\"{node['id']}#{name}\"]`"
    if "missing" in t:
        return f"{name}: missing ({t['missing']})"
    return f"{name}: \"{quote(t['text'])}\" [{', '.join(t['facts']) or 'shown, no fact of its own'}]"


class Brief:
    """Renders the facts of a plan and metro as Markdown lines a writer can cite by id."""

    def __init__(self, plan, metro, strings, lang):
        self.plan, self.metro, self.strings, self.lang = plan, metro, strings, lang
        self.housed = facts_by_node(plan)
        self.nodes = event_nodes(plan)
        self.claims = metro.get("claims") or {}
        self.sources = metro.get("sources") or {}
        self.quoting = {}  # source id -> observed claims that rest on that source alone
        for cid, claim in self.claims.items():
            if claim.get("level") == "observed" and len(claim.get("evidence") or []) == 1:
                self.quoting.setdefault(claim["evidence"][0], []).append(cid)

    def node(self, nid):
        return self.plan["nodes"][nid]

    def event_title(self, e):
        ev = self.metro["events"][e]
        return f"{quote(ev.get('title'))} (label \"{quote(ev.get('label'))}\")"

    def fact_lines(self, facts, shown):
        """Bullets for facts not yet shown, by kind; a source carries the observed claim that quotes it."""
        order = sorted(facts, key=self.rank)
        return [line for fact in order if (line := self.fact_line(fact, shown))]

    def rank(self, fact):
        kind, _, key = fact.partition(":")
        if kind == "claim" and self.claims.get(key, {}).get("level") == "observed":
            kind = "observed"
        return KIND_ORDER.get(kind, len(KIND_ORDER))

    def fact_line(self, fact, shown):
        if fact in shown:
            return None
        shown.add(fact)
        kind, _, key = fact.partition(":")
        if kind == "event":
            return f"- `{fact}` title: {self.event_title(key)}, time {quote(self.metro['events'][key].get('time'))}"
        if kind == "unknown":
            return f"- `{fact}` unknown: {quote(self.metro['events'][key].get('unknown'))}"
        if kind == "transfer":
            transfer = (self.metro.get("transfers") or {}).get(key, {})
            return (f"- `{fact}` transfer to routes {', '.join(transfer.get('routes') or [])}: "
                    f"{quote(transfer.get('reason'))}")
        if kind == "leg":
            start, leg, end = leg_ends(fact)
            return f"- `{fact}` leg: `{start}` {leg} `{end}`"
        if kind == "source":
            twins = [f"claim:{c}" for c in self.quoting.get(key, []) if f"claim:{c}" in self.plan["positions"]
                     and f"claim:{c}" not in shown]
            shown.update(twins)
            s = self.sources.get(key, {})
            return (f"- `{fact}`{''.join(f' and `{t}`' for t in twins)} source, kind {quote(s.get('kind'))}, "
                    f"label \"{quote(s.get('label'))}\", locator {quote(s.get('locator'))}, url {quote(s.get('url'))}"
                    f"\n  excerpt: {excerpt(s.get('excerpt'))}")
        claim = self.claims.get(key, {})
        text = excerpt(claim.get("text")) if claim.get("level") == "observed" else quote(claim.get("text"))
        return f"- `{fact}` {quote(claim.get('level'))} claim: {text}"

    def field_fact(self, e, field):
        """The claim fact whose text equals an event field, else the event fact itself."""
        value = self.metro["events"][e].get(field)
        same = [c for c in reach_claims(self.metro, e) if value and self.claims[c].get("text") == value]
        return f"claim:{same[0]}" if same else f"event:{e}"

    def event_section(self, number, e):
        nid, ev, node = self.nodes[e], self.metro["events"][e], self.node(self.nodes[e])
        out = [f"### {number}. `{e}`: {quote(ev.get('title'))}", ""]
        step = lead(self.plan, self.metro, self.strings, e)
        if step is None:
            out.append("- lead: none, first stop of the route")
        else:
            leg = f"leg:{step['from']}>{step['legKind']}>{e}"
            leg_ref = f" (`{leg}`)" if leg in self.plan["positions"] else ""
            out.append(f"- lead: from `{step['from']}`, leg kind {quote(step['legKind'])}{leg_ref}, {step['hours']} hours, "
                       f"tag \"{quote(step['tag'])}\", connector \"{step['connector']}\" (code letters these; "
                       f"do not repeat them)")
        out += [f"- node `{nid}`, time {quote(ev.get('time'))}, grade {node['grade']}, role {node['role']['value']} "
                f"({node['role']['basis']}), budget head {node['budget']['head']} / body {node['budget']['body']}",
                f"- planned face {slot_line(node, 'head')}",
                f"- planned face {slot_line(node, 'body')}"]
        for part in node["children"]:
            child = self.node(part)
            shows = [t["slot"] for t in child["texts"]] + ([f"{len(child['cards'])} cards"] if child["cards"] else [])
            out.append(f"- part `{part}` ({child.get('part')}, grade {child['grade']}) shows {', '.join(shows)}")
        for line in avoid(self.metro, e):
            out.append(f"- do not assert (this stays unknown): {quote(line)}")
        summary, detail = self.field_fact(e, "summary"), self.field_fact(e, "detail")
        out += ["", "Story fields (cite the id in brackets):", "",
                f"- title [`event:{e}`]: {quote(ev.get('title'))}",
                f"- label [`event:{e}`]: {quote(ev.get('label'))}",
                f"- summary [`{summary}`]: {quote(ev.get('summary'))}",
                f"- detail [`{detail}`]: {quote(ev.get('detail'))}",
                f"- unknown [`unknown:{e}`]: {quote(ev.get('unknown'))}",
                "", "Other facts housed in this event:", ""]
        shown = {f"event:{e}", summary, detail, f"unknown:{e}"}
        out += self.fact_lines(self.subtree(nid), shown) or ["- none"]
        touching = [f for f in self.plan["positions"] if f.startswith("leg:") and e in (leg_ends(f)[0], leg_ends(f)[2])]
        if touching:
            out += ["", "Legs that touch this event (citable here):", ""]
            out += self.fact_lines(touching, shown)
        return out + [""]

    def subtree(self, nid):
        return [fact for node in preorder(self.plan, nid) for fact in self.housed.get(node, [])]

    def text_section(self, nid, slots):
        node = self.node(nid)
        out = [f"### `{nid}` ({node['kind']}, grade {node['grade']}, role {node['role']['value']}, "
               f"depth {node['depth']})", ""]
        for slot, reason in slots:
            out.append(f"- write `texts[\"{nid}#{slot}\"]`, at most {node['budget'][slot]} code points "
                       f"(plan says: {reason})")
        for slot in ("head", "body"):
            t = text_slot(node, slot)
            if t is not None and "text" in t:
                out.append(f"- its {slot} already reads \"{quote(t['text'])}\"")
        if node.get("members"):
            out.append(f"- members: {', '.join(f'`{m}`' for m in node['members'])}")
        facts = self.subtree(nid)
        out += ["", "Citable: any fact housed in this subtree, which the event briefs list. Stops under it:", ""]
        shown = set()
        out += self.fact_lines([f for f in facts if f.startswith("event:")], shown) or ["- none"]
        own = self.fact_lines(self.housed.get(nid, []), shown)
        if own:
            out += ["", "Facts housed on this node itself:", ""] + own
        linked = [x for x in linked_events(self.plan, nid) if f"event:{x}" not in facts]
        if linked:
            out += ["", "Linked stops (their `event:` fact and narrated claims are citable here):", ""]
            for x in linked:
                out.append(f"- `event:{x}` title: {self.event_title(x)}")
                narrated = [c for c in reach_claims(self.metro, x) if self.claims[c].get("level") == "narrated"]
                out += [f"  - `claim:{c}` narrated: {quote(self.claims[c].get('text'))}" for c in narrated]
        return out + [""]

    def render(self, rid, homes):
        route = route_by_id(self.metro, rid)
        mine = list(dict.fromkeys(e for e in route["stops"] if e in self.nodes and home_route(self.plan, e) == rid))
        path = []
        at = self.node(self.nodes[mine[0]])["parent"] if mine else f"cut:route:{rid}"
        if at not in self.plan["nodes"]:
            at = None
        while at is not None:
            path.append(at)
            at = self.node(at)["parent"]
        owned, slots = [], {}
        for nid, slot, reason in needs_text(self.plan):
            if text_owner(self.plan, nid, homes) == rid:
                owned.append(f"{nid}#{slot}")
                if self.node(nid)["kind"] != "event":
                    slots.setdefault(nid, []).append((slot, reason))
        out = [f"# Script brief: route `{rid}`", "",
               f"Write `script.parts/{slug(rid)}.json`. Every sentence is in language `{self.lang}`. "
               "Code owns route, lead and avoid; you write the stage, each event's face and beats, and the texts "
               "listed here. Fill in this skeleton:", "", "```json", self.skeleton(rid, mine, owned), "```", "",
               LIMITS, "", "## Route", "",
               f"- id `{rid}`, number {quote(route.get('number'))}, color {quote(route.get('color'))}",
               f"- title: {quote(route.get('title'))}",
               f"- question: {quote(route.get('question'))}",
               "- path from the top: " + " > ".join(f"`{n}` ({self.node(n)['kind']})" for n in reversed(path)),
               "- stops in order (an `event:` fact of any stop is citable inside this route's events):", ""]
        for e in route["stops"]:
            where = "home here" if e in mine else f"home on `{home_route(self.plan, e)}`, drawn elsewhere"
            out.append(f"  - `event:{e}` {quote(self.metro['events'][e].get('time'))}, {where}: {self.event_title(e)}")
        out += ["", "## Stage", "",
                f"`stages.{rid}`: `props` are the things that come back in this route's pictures, each with an `id`, "
                "a `name` that may be lettered in a picture and a `look` that says how to draw it in words with one "
                "meaning. `cast` holds at most two anonymous stick figures, ids `A` and `B`, each with a `look`.", "",
                f"## Events in story order ({len(mine)})", ""]
        for number, e in enumerate(mine, 1):
            out += self.event_section(number, e)
        out += [f"## Texts for upper cells ({sum(len(v) for v in slots.values())})", ""]
        if not slots:
            out += ["None. Every upper cell on this route already has its text or belongs to another brief.", ""]
        for nid, entries in slots.items():
            out += self.text_section(nid, entries)
        return "\n".join(out).rstrip() + "\n"

    def skeleton(self, rid, mine, owned):
        texts = {key: {"text": "", "facts": []} for key in owned}
        stage = {rid: {"props": [{"id": "", "name": "", "look": ""}], "cast": [{"id": "A", "look": ""}]}} if mine else {}
        event = {"face": {"pic": "", "labels": [], "facts": []}, "beats": []}
        lines = ['{"stages": ' + one_line(stage) + ",", ' "events": {']
        lines += [f"  {one_line(e)}: {one_line(event)}," for e in mine]
        lines[-1] = lines[-1].rstrip(",")
        lines += [" },", ' "texts": {']
        lines += [f"  {one_line(k)}: {one_line(v)}," for k, v in texts.items()]
        lines[-1] = lines[-1].rstrip(",")
        return "\n".join(lines + [" }}"])


def one_line(value):
    return json.dumps(value, ensure_ascii=False)


def write_briefs(plan, metro, strings, lang, folder):
    brief = Brief(plan, metro, strings, lang)
    routes = {route["id"] for route in metro["routes"]}
    homes = {home_route(plan, e) for e in brief.nodes}
    owners = {text_owner(plan, nid, routes) for nid, _, _ in needs_text(plan)}
    writers = sorted(homes | (owners - {None}))
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for rid in writers:
        (folder / f"{slug(rid)}.md").write_text(brief.render(rid, routes), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--metro", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--briefs", type=Path, help="Folder for one Markdown brief per home route")
    parser.add_argument("--lang", default="en")
    parser.add_argument("--strings", type=Path, default=STRINGS)
    args = parser.parse_args()
    for path in (args.plan, args.metro, args.strings):
        if not path.is_file():
            parser.error(f"{path} does not exist")
    try:
        strings = load_strings(args.strings, args.lang)
    except KeyError as exc:
        parser.error(str(exc.args[0]))
    plan, metro = load_json(args.plan), load_json(args.metro)
    write_json(args.out, scaffold(plan, metro, sha256_file(args.plan), sha256_file(args.metro), strings, args.lang))
    if args.briefs:
        write_briefs(plan, metro, strings, args.lang, args.briefs)


if __name__ == "__main__":
    sys.exit(main())
