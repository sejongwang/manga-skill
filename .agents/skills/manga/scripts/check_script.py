"""Check a comic script against its placement plan and metro: the rules of the script contract."""
import argparse
import json
import sys
from pathlib import Path

from comic_lib import (SKILL, STRINGS, event_nodes, event_scope_problem, linked_events, load_json, load_strings,
                       needs_text, sha256_file, text_scope_problem, text_slot)
from lettering import COVER_CAP_MIN, limits, scaled
from frame_tree import event_page_depths, scene_problems, scene_rows
from scaffold_script import WRITING_MODE, cover_owners, scaffold, writer_slots

SCHEMA = SKILL / "assets" / "script.schema.json"
NAMES = ["shape", "code-owned", "citations", "scope", "length", "dramatized", "texts", "stages", "beats",
         "text-share", "visual-first", "dialogue"]
CODE_FIELDS = ("route", "lead", "avoid")
# Lettering lengths (caption, say, tag, textBeat) come from lettering.limits for the script's language.
TEXT_BEAT_LINES, SAY_LINES, SPEAKERS, LABELS, LABEL, PIC = 4, 3, 2, 4, 14, 400
DIRECTION = 650
EXCEPTION_TEXT = 160
ANNOTATION = 160
TRANSITION_REASONS = (
    "scene change", "scene transition", "changes scene", "change of scene", "set the scene",
    "situation explanation", "set up the scene", "scene opens",
    "\uc7a5\uba74\uc774 \ubc14\ub00c", "\uc7a5\uba74 \uc804\ud658", "\uc0c1\ud669 \uc124\uba85",
)
TEXT_SHARE = 0.25  # of a route's beats; more lettered cells than this and the route reads as a document
SHOWN = 30


def items(doc, key):
    value = doc.get(key) if isinstance(doc, dict) else None
    return value.items() if isinstance(value, dict) else []


def beats_of(script):
    for e, event in items(script, "events"):
        for path, beat in scene_rows(event.get("beats") or [], f"events.{e}"):
            yield e, path, beat


def cuts(script):
    """(event id or None, cover node id or None, key, row) for every drawn cut the script writes. These are the
    only rows whose schema allows dialogue `lines`: covers, event faces, and scenes at any depth."""
    for nid, cover in items(script, "covers"):
        yield None, nid, f"covers.{nid}", cover
    for e, event in items(script, "events"):
        if isinstance(event.get("face"), dict):
            yield e, None, f"events.{e}.face", event["face"]
    for e, at, beat in beats_of(script):
        yield e, None, at, beat


def dialogue(script):
    """(event id or None, cover node id or None, key, line) for every line of dialogue the reader can show."""
    for e, nid, at, row in cuts(script):
        for j, line in enumerate(row.get("lines") or []):
            yield e, nid, f"{at}.lines[{j}]", line


def sentences(script):
    """(event id or None, key, facts, text node id or None) for every sentence that must cite facts."""
    for key, entry in items(script, "texts"):
        yield None, f"texts.{key}", entry.get("facts"), key.rpartition("#")[0]
    for nid, entry in items(script, "linkCaps"):
        yield None, f"linkCaps.{nid}", entry.get("facts"), nid
    for e, nid, at, row in cuts(script):
        if row.get("kind") != "talk" or any(key in row for key in ("cap", "tag", "facts", "visual")):
            yield e, at, row.get("facts"), nid
    for e, nid, at, line in dialogue(script):
        yield e, at, line.get("facts"), nid


def check_shape(script, ctx):
    from jsonschema import Draft7Validator

    bad = [f"{'.'.join(map(str, err.absolute_path)) or '(top)'}: {err.message[:200]}"
           for err in sorted(Draft7Validator(load_json(SCHEMA)).iter_errors(script), key=lambda x: list(map(str, x.path)))]
    for name in ("plan", "metro"):
        got = ((script.get("input") or {}).get(name) or {}).get("sha256")
        if got != ctx.sha[name]:
            bad.append(f"input.{name}.sha256: {got} is not the sha256 of the {name} given ({ctx.sha[name]})")
    writable = {f"{nid}#{slot}" for nid, slot, _ in ctx.needs}
    bad += [f"texts.{key}: names no needsText head or body of a drawn node" for key, _ in items(script, "texts")
            if key not in writable]
    link_nodes = {nid for nid, node in ctx.plan["nodes"].items() if node.get("kind") == "link"}
    bad += [f"linkCaps.{nid}: names no link cut in the plan" for nid, _ in items(script, "linkCaps")
            if nid not in link_nodes]
    routes = {r["id"] for r in ctx.metro["routes"]}
    bad += [f"stages.{rid}: no such route" for rid, _ in items(script, "stages") if rid not in routes]
    return bad


def check_code_owned(script, ctx):
    try:
        strings = load_strings(ctx.strings, script.get("lang"))
    except (KeyError, TypeError):
        return [f"lang: {script.get('lang')!r} is not a language of the strings table"]
    want = scaffold(ctx.plan, ctx.metro, ctx.sha["plan"], ctx.sha["metro"], strings, script["lang"])
    bad = [f"{key}: differs from the scaffold" for key in ("schema", "input") if script.get(key) != want[key]]
    got = dict(items(script, "events"))
    bad += [f"events.{e}: missing (the plan has this event)" for e in want["events"] if e not in got]
    bad += [f"events.{e}: the plan has no such event" for e in got if e not in want["events"]]
    for e, event in got.items():
        if e in want["events"]:
            bad += [f"events.{e}.{field}: {json.dumps(event.get(field), ensure_ascii=False)} is not the computed "
                    f"{json.dumps(want['events'][e][field], ensure_ascii=False)}"
                    for field in CODE_FIELDS if event.get(field) != want["events"][e][field]]
    return bad


def check_citations(script, ctx):
    bad = []
    for _, key, facts, _ in sentences(script):
        if not isinstance(facts, list) or not facts:
            bad.append(f"{key}: cites no fact")
            continue
        bad += [f"{key}: {fact} is not a fact of the plan" for fact in facts if fact not in ctx.plan["positions"]]
    return bad


def check_scope(script, ctx):
    bad = []
    for e, key, facts, nid in sentences(script):
        if nid is not None and nid not in ctx.plan["nodes"]:
            continue
        linked = linked_events(ctx.plan, nid) if nid is not None else None
        for fact in facts if isinstance(facts, list) else []:
            if fact not in ctx.plan["positions"]:
                continue  # rule 3 reports it
            problem = (text_scope_problem(ctx.plan, ctx.metro, nid, fact, linked) if nid is not None
                       else event_scope_problem(ctx.plan, ctx.metro, e, fact, ctx.event_nodes[e])
                       if e in ctx.event_nodes else "cited in an event the plan does not have")
            if problem:
                bad.append(f"{key}: {fact} {problem}")
    return bad


def over(key, value, limit):
    n = len(value) if isinstance(value, str) else 0
    return [f"{key}: {n} code points, over {limit}"] if n > limit else []


def picture(key, pic, limit=PIC):
    labels = pic.get("labels") or []
    bad = over(f"{key}.pic", pic.get("pic"), limit)
    bad += [f"{key}.labels: {len(labels)} labels, over {LABELS}"] if len(labels) > LABELS else []
    for i, label in enumerate(labels):
        bad += over(f"{key}.labels[{i}]", label, LABEL)
    return bad


def check_length(script, ctx):
    bad, cap = [], ctx.limits
    for key, entry in items(script, "texts"):
        nid, _, slot = key.rpartition("#")
        node = ctx.plan["nodes"].get(nid)
        if node and slot in node.get("budget", {}):
            bad += over(f"texts.{key}", entry.get("text"), scaled(node["budget"][slot], ctx.lang))
    for nid, entry in items(script, "linkCaps"):
        cap_text = entry.get("cap") or ""
        bad += over(f"linkCaps.{nid}.cap", cap_text, cap["caption"])
        if len(cap_text.splitlines()) > 3:
            bad.append(f"linkCaps.{nid}.cap: use at most three lines")
    direction_limit = DIRECTION if ctx.visual_first else PIC
    for nid, cover in items(script, "covers"):
        bad += picture(f"covers.{nid}", cover, direction_limit)
    for e, event in items(script, "events"):
        if event.get("face") is not None:
            bad += picture(f"events.{e}.face", event["face"], direction_limit)
    for _, at, beat in beats_of(script):
        kind = beat.get("kind")
        if kind == "text":
            text = beat.get("text") or ""
            bad += over(f"{at}.text", text, cap["textBeat"])
            lines = len(text.split("\n"))
            bad += [f"{at}.text: {lines} lines, over {TEXT_BEAT_LINES}"] if lines > TEXT_BEAT_LINES else []
        elif kind == "talk":
            lines = beat.get("lines") or []
            speakers = {line.get("who") for line in lines}
            bad += [f"{at}.lines: {len(lines)} lines, over {SAY_LINES}"] if len(lines) > SAY_LINES else []
            bad += [f"{at}.lines: {len(speakers)} speakers, over {SPEAKERS}"] if len(speakers) > SPEAKERS else []
            for j, line in enumerate(lines):
                bad += over(f"{at}.lines[{j}].say", line.get("say"), cap["say"])
            bad += picture(at, beat, direction_limit)
            bad += over(f"{at}.cap", beat.get("cap"), cap["caption"])
        elif kind == "pic":
            bad += over(f"{at}.cap", beat.get("cap"), cap["caption"])
            bad += picture(at, beat, direction_limit) if "pic" in beat else []
        bad += over(f"{at}.tag", beat.get("tag"), cap["tag"])
    return bad


def check_dramatized(script, ctx):
    talking_faces = [(f"events.{e}.face", event["face"]) for e, event in items(script, "events")
                     if (event.get("face") or {}).get("lines")]
    talking_beats = [(at, beat) for _, at, beat in beats_of(script) if beat.get("kind") == "talk"]
    return [f"{at}.dramatized: dialogue must say true" for at, row in talking_faces + talking_beats
            if row.get("dramatized") is not True]


def check_texts(script, ctx):
    written = dict(items(script, "texts"))
    required = writer_slots(ctx.plan) if ctx.visual_first else ctx.needs
    return [f"texts.{nid}#{slot}: not written ({reason})" for nid, slot, reason in required
            if f"{nid}#{slot}" not in written]


def check_stages(script, ctx):
    stages = dict(items(script, "stages"))
    bad = []
    for rid in sorted({ctx.plan["homes"][e]["route"] for e in ctx.event_nodes}):
        if not (stages.get(rid) or {}).get("props"):
            bad.append(f"stages.{rid}: a home route needs a stage with at least one prop")
    covers = dict(items(script, "covers"))
    for e, nid, at, line in dialogue(script):
        rid = covers[nid].get("route") if nid is not None else ctx.plan["homes"].get(e, {}).get("route")
        cast = {member.get("id") for member in (stages.get(rid) or {}).get("cast") or []}
        if line.get("who") not in cast:
            bad.append(f"{at}.who: {line.get('who')!r} is not in stages.{rid}.cast")
    return bad


def check_beats(script, ctx):
    bad = []
    depths = event_page_depths(ctx.plan)

    for e, event in items(script, "events"):
        if event.get("face") is None:
            bad.append(f"events.{e}.face: missing")
        beats = event.get("beats") or []
        bad.extend(scene_problems(beats, f"events.{e}", depths.get(e, 0), event_face=True))
        featured = event.get("featuredBeat")
        if featured is not None and (featured > len(beats) or beats[featured - 1]["kind"] == "text"):
            bad.append(f"events.{e}.featuredBeat: choose an illustrated beat in the split")
    return bad


def check_text_share(script, ctx):
    """Lettered cells are for the turn of a story and for words no picture can carry, not for setting a scene."""
    beats = {}
    for e, _, beat in beats_of(script):
        beats.setdefault(ctx.plan["homes"].get(e, {}).get("route"), []).append(beat.get("kind"))
    return [f"route {rid}: {kinds.count('text')} of {len(kinds)} beats are text beats, over a quarter; "
            f"move a situation into a picture beat's cap or tag"
            for rid, kinds in sorted(beats.items(), key=lambda kv: str(kv[0]))
            if kinds.count("text") > TEXT_SHARE * len(kinds) and (not ctx.routes or rid in ctx.routes)]


def is_line(text, limit=ANNOTATION):
    return isinstance(text, str) and text.splitlines() == [text] and 0 < len(text.strip()) <= limit


def normalized(text):
    return "".join(ch.casefold() for ch in text if ch.isalnum())


def caption_problems(row, visual, change, at, cap):
    caption = row.get("cap") or ""
    failures = over(f"{at}.cap", caption, cap["caption"])
    if len(caption.splitlines()) > 3:
        failures.append(f"{at}.cap: use at most three lines")
    prose = normalized(caption)
    if prose in {"and", "but", "later", "meanwhile", "so", "then", "그래서", "그런데", "하지만", "일단", "이어서"}:
        failures.append(f"{at}.cap: use the connector to lead into a concrete action or observation")
    labels = row.get("labels", []) + [mark["text"] for mark in row.get("marks", [])]
    repeated = {normalized(text) for text in (*labels, visual.get("readWithoutCaption"), row.get("pic"))
                if isinstance(text, str)}
    if prose and prose in repeated:
        failures.append(f"{at}.cap: repeats the picture; use a connector, another fact, or no caption")
    return failures


def visual_problems(row, at, stage, change, cap, *, talking=False):
    visual = row.get("visual") or {}
    if not visual:
        return caption_problems(row, {}, change, at, cap)
    names = {prop["id"] for prop in stage.get("props", [])}
    failures = [f"{at}.visual.props: no prop {name!r} on this stage"
                for name in visual.get("props", []) if name not in names]
    for field in ("accent", "readWithoutCaption"):
        if field in visual and not is_line(visual[field]):
            failures.append(f"{at}.visual.{field}: write one line describing a visible target or cue")
    if talking != (visual.get("kind") == "dialogue"):
        failures.append(f"{at}.visual.kind: use dialogue only for a cut with dialogue")
    cue = normalized(visual.get("readWithoutCaption") or "")
    if cue and cue == normalized(change or ""):
        failures.append(f"{at}.visual.readWithoutCaption: name what is physically visible instead of repeating the change")
    if talking:
        failures += dialogue_problems(row, at, cap)
    failures += caption_problems(row, visual, change, at, cap)
    return failures


def dialogue_problems(row, at, cap):
    lines = row.get("lines") or []
    failures = [] if len(lines) <= 2 else [f"{at}.lines: use one or two brief utterances"]
    for j, line in enumerate(lines):
        failures += over(f"{at}.lines[{j}].say", line.get("say"), cap["say"])
    return failures


def cited_texts(ctx, facts):
    for fact in facts:
        kind, _, key = fact.partition(":")
        if kind == "source":
            record = ctx.metro.get("sources", {}).get(key, {})
            yield record.get("excerpt") or ""
        if kind == "claim":
            record = ctx.metro.get("claims", {}).get(key, {})
            if record.get("level") == "observed":
                yield record.get("text") or ""


def text_exception(beat, at, ctx):
    reason, why = beat.get("reason"), beat.get("why") or ""
    if reason not in {"unknown", "verbatim"} or not is_line(why, EXCEPTION_TEXT):
        return [f"{at}: text requires an unknown or verbatim exception and a one-line reason"]
    if reason == "unknown" and not any(fact.startswith("unknown:") for fact in beat["facts"]):
        return [f"{at}: an unknown exception must cite the recorded unknown"]
    if reason == "verbatim":
        exact = " ".join(beat["text"].split())
        if not exact or not any(exact in " ".join(value.split()) for value in cited_texts(ctx, beat["facts"])):
            return [f"{at}: a verbatim exception must reproduce wording from a cited source or observed claim"]
    if any(normalized(term) in normalized(why) for term in TRANSITION_REASONS):
        return [f"{at}.why: route setup or scene changes belong in a picture, date tag, or connector"]
    return []


def visual_event(script, event_id, event, ctx):
    at = f"events.{event_id}"
    failures = []
    change = event.get("change")
    if change is not None and not is_line(change):
        failures.append(f"{at}.change: state what changed from before to after in one line")
    face = event.get("face") or {}
    stage = script["stages"].get(event["route"], {})
    if face:
        failures += visual_problems(face, f"{at}.face", stage, change, ctx.limits, talking=bool(face.get("lines")))
    def scenes(beats, parent, path):
        if beats and sum(beat["kind"] != "text" for beat in beats) < 2:
            failures.append(f"{path}.beats: a split needs at least two illustrated scenes")
        previous = {normalized(parent["pic"])} if "pic" in parent else set()
        for index, beat in enumerate(beats):
            key = f"{path}.beats[{index}]"
            if beat["kind"] == "text":
                failures.extend(text_exception(beat, key, ctx))
            elif beat.get("use") == "face":
                failures.append(f"{key}: write a new evidence-backed detail scene instead of reusing the closed face")
            else:
                drawing = normalized(beat.get("pic", ""))
                if drawing in previous:
                    failures.append(f"{key}.pic: the detail scene repeats another drawing")
                previous.add(drawing)
                failures.extend(visual_problems(beat, key, stage, change, ctx.limits, talking=beat["kind"] == "talk"))
            scenes(beat.get("beats", []), beat, key)

    scenes(event.get("beats") or [], face, at)
    return failures


def visual_covers(script, ctx, owners):
    covers = script.get("covers") or {}
    failures = []
    routes = {route["id"] for route in ctx.metro["routes"]}
    for nid, cover in covers.items():
        owner = owners.get(nid)
        if owner is None and ctx.plan["nodes"].get(nid, {}).get("kind") == "group":
            owner = ctx.plan["nodes"][nid].get("route")
            if owner not in routes:
                owner = None
        if owner is None:
            failures.append(f"covers.{nid}: expected a chapter, route, or group node")
            continue
        if ctx.routes and cover["route"] not in ctx.routes:
            continue
        if cover["route"] != owner:
            failures.append(f"covers.{nid}.route: use the stage assigned to this chapter, route, or group")
        if "use" in cover:
            failures.append(f"covers.{nid}.use: write a distinct route or chapter overview")
        else:
            stage = script["stages"].get(cover["route"], {})
            failures += visual_problems(cover, f"covers.{nid}", stage, None, ctx.limits, talking=bool(cover.get("lines")))
            failures += cover_caption_problems(script, nid, cover, ctx)
    return failures


def cover_caption_problems(script, nid, cover, ctx):
    """A cover caption is a sentence that frames the reader's question, not a second copy of the heading."""
    if not isinstance(cover.get("cap"), str):
        return []
    caption = " ".join(cover["cap"].split())
    written = (script.get("texts") or {}).get(f"{nid}#head") or {}
    planned = text_slot(ctx.plan["nodes"][nid], "head") or {}
    route = next((route for route in ctx.metro["routes"] if route["id"] == cover.get("route")), {})
    head = written.get("text") or planned.get("text") or route.get("title") or ""
    failures = []
    prose = normalized(caption)
    if prose and prose in normalized(head):
        failures.append(f"covers.{nid}.cap: repeats the heading {head!r}; frame the reader's question or situation, "
                        "or delete cap to show the route question")
    shortest = scaled(COVER_CAP_MIN, ctx.lang)
    if len(caption) < shortest:
        failures.append(f"covers.{nid}.cap: {len(caption)} code points, under {shortest}; a cover caption is a "
                        "sentence, not a label")
    return failures


def check_visual_first(script, ctx):
    if not ctx.visual_first:
        return []
    covers = cover_owners(ctx.plan, ctx.metro)
    homes = {ctx.plan["homes"][e]["route"] for e in ctx.event_nodes}
    routes = (homes | (set(covers.values()) - {None}))
    active = routes & ctx.routes if ctx.routes else routes
    failures = visual_covers(script, ctx, covers)
    for event_id, event in items(script, "events"):
        if event.get("route") in active:
            failures += visual_event(script, event_id, event, ctx)
    return failures


def check_dialogue(script, ctx):
    """List a whole visual-first comic with opened events in which no cut uses dialogue."""
    events = [event for _, event in items(script, "events")]
    if not ctx.visual_first or ctx.routes or not any(event.get("beats") for event in events):
        return []
    if any(dialogue(script)):
        return []
    return ["no cut uses dialogue. Where a newcomer's question and a short answer would introduce a term, explain "
            "why a bug happened, show a user interaction, or weigh a tradeoff faster than narration, write that "
            "cut as kind \"talk\" with dramatized: true, anonymous figures from the stage cast, and a cited line each"]


CHECKS = [check_shape, check_code_owned, check_citations, check_scope, check_length, check_dramatized, check_texts,
          check_stages, check_beats, check_text_share, check_visual_first, check_dialogue]
ADVISORY = {"texts"}  # listed always, failing only with strict
WARNINGS = {"text-share", "dialogue"}  # listed always, never failing


UNFINISHED = {check_stages, check_beats}  # rules that fail only because a route is not written yet


def in_routes(line, ctx, routes, script):
    """Whether a rule 8 or 9 failure belongs to one of the routes being checked."""
    kind, _, rest = line.partition(".")
    if kind == "stages":
        return rest.split(":")[0] in routes
    if kind == "covers":
        return next((cover.get("route") in routes for nid, cover in items(script, "covers")
                     if rest.startswith(nid + ".")), True)
    event = next((e for e in ctx.plan["homes"] if rest.startswith((e + ".", e + ":"))), None)
    return event is None or ctx.plan["homes"][event].get("route") in routes


def check(script, plan, metro, sha, strings=STRINGS, strict=False, routes=None):
    """Run the rules; return {ok, checks: [{number, name, ok, count, failures}], stats}.

    `routes` limits rules 8 and 9 to those home routes, so one route can be checked while others are unwritten.
    """
    visual_first = isinstance(script, dict) and script.get("writing") == WRITING_MODE
    lang = script.get("lang") if isinstance(script, dict) else None
    lang = lang if isinstance(lang, str) else None  # rule 1 reports a malformed lang
    ctx = Context(plan, metro, sha, strings, routes, visual_first, lang)
    results = []
    for number, (name, fn) in enumerate(zip(NAMES, CHECKS), 1):
        try:
            bad = fn(script, ctx)
        except Exception as exc:  # a malformed script must report, not stop the other rules
            bad = [f"check crashed: {type(exc).__name__}: {exc}"]
        if routes and fn in UNFINISHED:
            bad = [line for line in bad if in_routes(line, ctx, routes, script)]
        ok = not bad or name in WARNINGS or (name in ADVISORY and not strict)
        results.append({"number": number, "name": name, "ok": ok, "count": len(bad), "failures": bad[:SHOWN]})
    events = {key: value for key, value in items(script, "events") if isinstance(value, dict)}
    stats = {"events": len(events), "faces": sum(1 for v in events.values() if v.get("face") is not None),
             "beats": sum(1 for _ in beats_of({"events": events})) if results[0]["ok"] else None,
             "texts": {"written": len(dict(items(script, "texts"))), "needed": len(ctx.needs)}}
    return {"ok": all(r["ok"] for r in results), "checks": results, "stats": stats}


class Context:
    def __init__(self, plan, metro, sha, strings, routes=None, visual_first=False, lang=None):
        self.plan, self.metro, self.sha, self.strings, self.routes = plan, metro, sha, strings, routes
        self.lang, self.limits = lang, limits(lang)
        self.needs = needs_text(plan)
        self.visual_first = visual_first
        self.event_nodes = event_nodes(plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", required=True, type=Path)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--metro", required=True, type=Path)
    parser.add_argument("--strings", type=Path, default=STRINGS)
    parser.add_argument("--strict", action="store_true", help="Fail rule 7 when a needsText slot has no text")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--route", action="append", default=[],
                        help="Only require a stage, faces and beats for this home route, and only warn about "
                             "its share of text beats (repeatable)")
    args = parser.parse_args()
    docs = {}
    for name in ("script", "plan", "metro", "strings"):
        path = getattr(args, name)
        if not path.is_file():
            parser.error(f"{path} does not exist")
        try:
            docs[name] = load_json(path)
        except ValueError as exc:
            parser.error(f"{path} is not valid JSON: {exc}")
    sha = {"plan": sha256_file(args.plan), "metro": sha256_file(args.metro)}
    result = check(docs["script"], docs["plan"], docs["metro"], sha, args.strings, args.strict, set(args.route))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for r in result["checks"]:
            word = "FAIL" if not r["ok"] else "WARN" if r["count"] and r["name"] in WARNINGS else "PASS"
            print(f"{word} {r['number']} {r['name']}" + (f" ({r['count']})" if r["count"] else ""))
            for line in r["failures"]:
                print(f"    {line}")
        print(json.dumps(result["stats"], ensure_ascii=False))
    sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
