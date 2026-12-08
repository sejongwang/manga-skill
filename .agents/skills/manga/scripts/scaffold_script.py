"""Make script.scaffold.json from a placement plan and its metro, and optionally one writer's brief per home route."""
import argparse
import json
import sys
from pathlib import Path

from comic_lib import (SCRIPT_SCHEMA, STRINGS, avoid, event_nodes, facts_by_node, home_route, lead, leg_ends,
                       linked_events, load_json, load_strings, needs_text, preorder, reach_claims, route_by_id,
                       sha256_file, slug, text_owner, text_slot, write_json)
from lettering import limits, scaled

EXCERPT = 300
KIND_ORDER = {kind: i for i, kind in enumerate(["event", "claim", "unknown", "transfer", "leg", "source", "observed"])}
WRITING_MODE = "visual-first"
COVER_KINDS = {"chapter", "route"}

LIMITS = """\
Use the route and fact order below. Keep a small stage of reusable props and let their visible
states carry the story. Carry forward event faces and beats from an existing route script. A new
event can use `change` for one working line about its before and after.

Use the optional `visual` fields when they help direct the illustration:

- `kind`: `structure`, `comparison`, `before-after`, `timeline`, or `dialogue`. Vary formats as the
  route moves between revealing a structure, comparing outcomes, and showing state changes.
- `props`: IDs from this stage. `accent`: one target for orange. `readWithoutCaption`: the visible
  cue that lets a reader recover the idea with the caption covered. Describe the cue, not the caption.
- `pic`: draw concrete objects and their arrangement. `labels` names the parts. Optional `marks`
  carry exact label text. Their coordinates are useful when editing or reusing the panel.
- `face.cap`: the caption shown with the closed face. An event's body text goes here, not in `texts`.
- `cast`: at most two anonymous figures, each `{"id": "A", "look": "<fixed appearance>"}`. Add them
  when a person uses the thing or a question and answer explains it; otherwise use an empty list.
  Delete any optional field you leave empty.

`covers` can add a new drawing to a chapter or route. Give `route`, `pic`, `visual`, and `facts`.
Use a dated timeline or a representative scene that has its own composition.

Use two or three ordered `beats` for an expansion. Use an empty list when the records do not
support a sequence. Read the preceding face, the entire expansion in place of this face, and
the following face as one story. Start where the preceding cut leaves the reader, show the
key observed action, and end with the outcome needed for the next cut. When one beat carries
the main change, set `featuredBeat` to its one-based position so the cut dictionary can give it weight.
An illustrated beat can open another two or three scenes when they answer a more specific question.
Count page depth from the root at zero and stop by depth five. Give a beat a stable sibling `id`
when referring to it by name. A beat may specify its `question`, `grade`, and requested `emphasisType`.

`beats` accepts:

- `{"kind":"pic","pic":"<new close-up or action>","facts":["source:<id>"]}` for a fresh scene
  that reveals a specific observation, action, or consequence from the route's records.
  Keep the recurring props. Give each opened cut its own drawing directions. Add optional
  `cap` and `tag` if either performs a distinct job.
- `{"kind":"talk","pic":"<stage action>","visual":{...},"dramatized":true,"facts":[...],"lines":[...]}`.
  A line is `{"who":"A","say":"<short line>","facts":[...]}`. A dialogue face uses the same `lines`
  and `dramatized` fields plus `visual.kind:"dialogue"`.
- `{"kind":"text","text":"<exact wording>","reason":"verbatim","why":"<one-line reason>","facts":[...]}`.
  Default to zero text beats. Use `reason:"unknown"` for the unavoidable wording of an unknown.
  Put scene transitions and setup in the illustrated scene's caption, dialogue, or date tag.
  Sources open from the source link on the panel.

Write captions and dialogue for a reader who has never opened the repository. Every caption should
read as a natural, self-contained sentence stating what problem or situation triggered the step,
what changed, and what effect it had—never a cryptic commit-title fragment or unexplained code
token (for example, do not write "cursor -1" or "returns 409"; explain why it resets or rejects).
Make every page (both a route's stops and an event's opened beats) read top-to-bottom as ONE
continuous story, never as isolated changelog bullets. Each caption after the first must visibly
bridge from the previous cut's state, cause, or shared subsystem thread (for example: "이 병합 직후...",
"하지만...", "같은 배틀 루프에서 이번엔...", "그 결과...") so a reader feels the handoff between panels.
Apply the shuffle test: if shuffling the captions on a page leaves every sentence unchanged, they lack
narrative flow—rewrite them to connect. Reuse at least one stage prop or visual anchor across adjacent
cuts on a route so the drawings also read as one evolving world.
Connectors such as "But" introduce concrete actions or observations. Existing storyboard captions
and lines can carry forward when the records support them.
Introduce before you change: the first cut on a route where a domain term appears (a module, a
protocol, a setting) says in plain words what it does for the user, the next what went wrong for
them, and only then what changed. A route never opens on the change itself.
Dramatized dialogue is an explanation device, not a transcript. Use a `talk` cut when a newcomer's
question and a short answer would introduce an unfamiliar term, explain why a bug happened, show a
user interaction, or weigh a tradeoff faster than narration. Mark it `dramatized: true`, cite the
facts each line rests on, keep the figures anonymous, and never put an invented claim in a named
real person's mouth.
Caption: at most {caption} code points in up to three lines. Dialogue: up to two lines of {say} each. A short `tag`
is at most {tag} code points. The event face can show the gap from the previous stop. Give a beat
its own tag only when the record dates the step it depicts.
Each authored claim or depiction must carry fact IDs. Cite only the brief's scoped facts. Keep
the do-not-assert boundaries intact even if leaving the outcome unresolved makes the story less tidy.
A `texts` entry is `{"text":"<text>","facts":["<fact id>"]}` and obeys the budget in the brief.
When a shared station's home caption does not fit this route's flow, set an optional route-local
caption in `linkCaps["cut:link:<route>:<station>"] = {"cap":"<text>","facts":["event:<station>"]}`.
"""


def limits_text(lang):
    """The writing limits with the lettering budget for lang filled in."""
    text = LIMITS
    for name, count in limits(lang).items():
        text = text.replace("{" + name + "}", str(count))
    return text


def cover_owners(plan, metro):
    """The writer responsible for each chapter and route illustration."""
    routes = {route["id"] for route in metro["routes"]}
    return {nid: text_owner(plan, nid, routes) for nid, node in plan["nodes"].items()
            if node["kind"] in COVER_KINDS}


def writer_slots(plan):
    """A closed illustration supplies the event or cover body."""
    for nid, slot, reason in needs_text(plan):
        if slot != "body" or plan["nodes"][nid]["kind"] not in COVER_KINDS | {"event"}:
            yield nid, slot, reason


def scaffold(plan, metro, plan_sha, metro_sha, strings, lang):
    """Every code-owned field filled; every writer-owned field present and empty."""
    events = {}
    for e in event_nodes(plan):
        events[e] = {"route": home_route(plan, e), "lead": lead(plan, metro, strings, e), "avoid": avoid(metro, e),
                     "change": None, "face": None, "beats": []}
    return {
        "schema": SCRIPT_SCHEMA,
        **{key: metro[key] for key in ("mode", "depthProfile", "leafGrain", "questions") if key in metro},
        "input": {"plan": {"sha256": plan_sha}, "metro": {"sha256": metro_sha}},
        "lang": lang,
        "writing": WRITING_MODE,
        "texts": {},
        "covers": {},
        "stages": {rid: {"props": [], "cast": []} for rid in sorted({entry["route"] for entry in events.values()})},
        "events": events,
    }


# ---------------------------------------------------------------- brief

def quote(value):
    return "(none)" if value is None or value == "" else str(value).replace("\n", " / ")


def excerpt(value):
    value = quote(value)
    return value if len(value) <= EXCERPT else value[:EXCERPT] + "…"


def slot_line(node, name, event=None, lang="en"):
    t = text_slot(node, name)
    if t is None:
        return f"{name}: no slot"
    budget = scaled(node["budget"][name], lang)
    if "needsText" in t and not budget:
        return f"{name}: none wanted (budget 0; plan says {t['needsText']})"
    if "needsText" in t and event is not None and name == "body" and WRITING_MODE == "visual-first":
        # writer_slots drops an event body in this mode: a texts entry for it would never reach the page.
        # Face captions follow the shared caption budget in lettering.py rather than the legacy text-slot body cap.
        return (f"{name}: needsText ({t['needsText']}), write it as the face caption "
                f"`events[\"{event}\"].face.cap`, at most {limits(lang)['caption']} code points")
    if "needsText" in t:
        return f"{name}: needsText ({t['needsText']}), write `texts[\"{node['id']}#{name}\"]`, at most {budget} code points"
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
            prev_ev = self.metro["events"].get(step["from"], {})
            prev_title = quote(prev_ev.get("title"))
            prev_summary = prev_ev.get("summary")
            home_rid = home_route(self.plan, e)
            incoming_leg = next((l for l in (route_by_id(self.metro, home_rid) or {}).get("legs", [])
                                 if l.get("from") == step["from"] and l.get("to") == e), None)
            leg_q = incoming_leg.get("question") if isinstance(incoming_leg, dict) else None
            leg = f"leg:{step['from']}>{step['legKind']}>{e}"
            leg_ref = f" (`{leg}`)" if leg in self.plan["positions"] else ""
            line = (f"- lead: from `{step['from']}` ({prev_title}), leg kind {quote(step['legKind'])}{leg_ref}, "
                    f"{step['hours']} hours, tag \"{quote(step['tag'])}\" (code letters the date tag; "
                    f"do not repeat the time gap in the caption — bridge naturally from `{step['from']}` "
                    f"using a narrative transition such as \"{step['connector']}\")")
            if prev_summary:
                line += f"\n  previous stop summary: {quote(prev_summary)}"
            if leg_q:
                line += f"\n  incoming leg question: {quote(leg_q)}"
            out.append(line)
        out += [f"- node `{nid}`, time {quote(ev.get('time'))}, grade {node['grade']}, role {node['role']['value']} "
                f"({node['role']['basis']}), budget head {scaled(node['budget']['head'], self.lang)} / body {scaled(node['budget']['body'], self.lang)}",
                f"- planned face {slot_line(node, 'head', lang=self.lang)}",
                f"- planned face {slot_line(node, 'body', e, self.lang)}"]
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
            out.append(f"- write `texts[\"{nid}#{slot}\"]`, at most {scaled(node['budget'][slot], self.lang)} code points "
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
        for nid, slot, reason in writer_slots(self.plan):
            if text_owner(self.plan, nid, homes) == rid:
                owned.append(f"{nid}#{slot}")
                if self.node(nid)["kind"] != "event":
                    slots.setdefault(nid, []).append((slot, reason))
        covers = [nid for nid, owner in cover_owners(self.plan, self.metro).items() if owner == rid]
        out = [f"# Script brief: route `{rid}`", "",
               f"Write `script.parts/{slug(rid)}.json`. Every sentence is in language `{self.lang}`. "
               "Write the stage, each event's change, face and beats, the assigned covers, and the text slots. "
               "Fill in this skeleton:", "", "```json", self.skeleton(rid, mine, owned, covers), "```", "",
               limits_text(self.lang), "", "## Route", "",
               f"- id `{rid}`, number {quote(route.get('number'))}, color {quote(route.get('color'))}",
               f"- title: {quote(route.get('title'))}",
               f"- question: {quote(route.get('question'))}",
               "- path from the top: " + " > ".join(f"`{n}` ({self.node(n)['kind']})" for n in reversed(path)),
               "- stops in order (an `event:` fact of any stop is citable inside this route's events):", ""]
        for e in route["stops"]:
            where = "home here" if e in mine else f"connected cut (home on `{home_route(self.plan, e)}`, shown here with a route link — bridge the next cut from it)"
            out.append(f"  - `event:{e}` {quote(self.metro['events'][e].get('time'))}, {where}: {self.event_title(e)}")
        other_routes = [r for r in self.metro.get("routes", []) if r.get("id") != rid]
        if other_routes:
            out += ["", "- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):"]
            for other in other_routes:
                out.append(f"  - `{other['id']}` ({quote(other.get('title'))}): {quote(other.get('question'))}")
        out += ["", "## Stage and covers", "",
                f"`stages.{rid}`: define the objects that come back in later cuts. Each prop's `look` names "
                "a plain silhouette (a box, a disc, a lever), never a material or ornament. "
                "`cast` lists anonymous figures in fixed left-to-right order.", ""]
        for nid in covers:
            out += [f"- `covers[{one_line(nid)}]`: illustrate this {self.node(nid)['kind']} with a "
                    "timeline or a newly composed representative scene that belongs to it."]
        out += ["", f"## Events in story order ({len(mine)})", ""]
        for number, e in enumerate(mine, 1):
            out += self.event_section(number, e)
        out += [f"## Texts for upper cells ({sum(len(v) for v in slots.values())})", ""]
        if not slots:
            out += ["None. Every upper cell on this route already has its text or belongs to another brief.", ""]
        for nid, entries in slots.items():
            out += self.text_section(nid, entries)
        return "\n".join(out).rstrip() + "\n"

    def skeleton(self, rid, mine, owned, covers):
        texts = {key: {"text": "", "facts": []} for key in owned}
        stage = {"props": [{"id": "", "name": "", "look": "", "states": {"": ""}}],
                 "cast": [{"id": "A", "look": ""}]}
        face = {"pic": "", "cap": "", "labels": [], "facts": [],
                "visual": {"kind": "", "props": [], "accent": "", "readWithoutCaption": ""}}
        fragment = {
            "stages": {rid: stage} if mine or covers else {},
            "events": {e: {"change": "", "face": face, "beats": []} for e in mine},
            "covers": {nid: {"route": rid, "pic": "<new route overview>", "facts": []} for nid in covers},
            "texts": texts,
        }
        return json.dumps(fragment, ensure_ascii=False, indent=2)


def one_line(value):
    return json.dumps(value, ensure_ascii=False)


def write_briefs(plan, metro, strings, lang, folder):
    brief = Brief(plan, metro, strings, lang)
    routes = {route["id"] for route in metro["routes"]}
    homes = {home_route(plan, e) for e in brief.nodes}
    owners = {text_owner(plan, nid, routes) for nid, _, _ in writer_slots(plan)}
    owners.update(cover_owners(plan, metro).values())
    writers = sorted(homes | (owners - {None}))
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for rid in writers:
        (folder / f"{slug(rid)}.md").write_text(brief.render(rid, routes), encoding="utf-8", newline="\n")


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
