"""Check a comic script against its placement plan and metro: the rules of the script contract."""
import argparse
import json
import sys
from pathlib import Path

from comic_lib import (SKILL, STRINGS, event_nodes, event_scope_problem, linked_events, load_json, load_strings,
                       needs_text, sha256_file, text_scope_problem)
from scaffold_script import scaffold

SCHEMA = SKILL / "assets" / "script.schema.json"
NAMES = ["shape", "code-owned", "citations", "scope", "length", "dramatized", "texts", "stages", "beats",
         "text-share"]
CODE_FIELDS = ("route", "lead", "avoid")
TEXT_BEAT, TEXT_BEAT_LINES, CAP, SAY, SAY_LINES, SPEAKERS, LABELS, LABEL, PIC = 70, 4, 64, 30, 3, 2, 4, 14, 400
TAG = 12
TEXT_SHARE = 0.25  # of a route's beats; more lettered cells than this and the route reads as a document
SHOWN = 30


def items(doc, key):
    value = doc.get(key) if isinstance(doc, dict) else None
    return value.items() if isinstance(value, dict) else []


def beats_of(script):
    for e, event in items(script, "events"):
        for i, beat in enumerate(event.get("beats") or []):
            yield e, f"events.{e}.beats[{i}]", beat


def sentences(script):
    """(event id or None, key, facts, text node id or None) for every sentence that must cite facts."""
    for key, entry in items(script, "texts"):
        yield None, f"texts.{key}", entry.get("facts"), key.rpartition("#")[0]
    for e, event in items(script, "events"):
        if event.get("face") is not None:
            yield e, f"events.{e}.face", event["face"].get("facts"), None
    for e, at, beat in beats_of(script):
        if beat.get("kind") == "talk":
            for j, line in enumerate(beat.get("lines") or []):
                yield e, f"{at}.lines[{j}]", line.get("facts"), None
            if "cap" in beat or "tag" in beat:  # the writer's own words on a dialogue cell
                yield e, at, beat.get("facts"), None
        else:
            yield e, at, beat.get("facts"), None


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


def picture(key, pic):
    labels = pic.get("labels") or []
    bad = over(f"{key}.pic", pic.get("pic"), PIC)
    bad += [f"{key}.labels: {len(labels)} labels, over {LABELS}"] if len(labels) > LABELS else []
    for i, label in enumerate(labels):
        bad += over(f"{key}.labels[{i}]", label, LABEL)
    return bad


def check_length(script, ctx):
    bad = []
    for key, entry in items(script, "texts"):
        nid, _, slot = key.rpartition("#")
        node = ctx.plan["nodes"].get(nid)
        if node and slot in node.get("budget", {}):
            bad += over(f"texts.{key}", entry.get("text"), node["budget"][slot])
    for e, event in items(script, "events"):
        if event.get("face") is not None:
            bad += picture(f"events.{e}.face", event["face"])
    for _, at, beat in beats_of(script):
        kind = beat.get("kind")
        if kind == "text":
            text = beat.get("text") or ""
            bad += over(f"{at}.text", text, TEXT_BEAT)
            lines = len(text.split("\n"))
            bad += [f"{at}.text: {lines} lines, over {TEXT_BEAT_LINES}"] if lines > TEXT_BEAT_LINES else []
        elif kind == "talk":
            lines = beat.get("lines") or []
            speakers = {line.get("who") for line in lines}
            bad += [f"{at}.lines: {len(lines)} lines, over {SAY_LINES}"] if len(lines) > SAY_LINES else []
            bad += [f"{at}.lines: {len(speakers)} speakers, over {SPEAKERS}"] if len(speakers) > SPEAKERS else []
            for j, line in enumerate(lines):
                bad += over(f"{at}.lines[{j}].say", line.get("say"), SAY)
            bad += over(f"{at}.pic", beat.get("pic"), PIC)
            bad += over(f"{at}.cap", beat.get("cap"), CAP)
        elif kind == "pic":
            bad += over(f"{at}.cap", beat.get("cap"), CAP)
            bad += picture(at, beat) if "pic" in beat else []
        bad += over(f"{at}.tag", beat.get("tag"), TAG)
    return bad


def check_dramatized(script, ctx):
    return [f"{at}.dramatized: a talk beat must say true" for _, at, beat in beats_of(script)
            if beat.get("kind") == "talk" and beat.get("dramatized") is not True]


def check_texts(script, ctx):
    written = dict(items(script, "texts"))
    return [f"texts.{nid}#{slot}: not written ({reason})" for nid, slot, reason in ctx.needs
            if f"{nid}#{slot}" not in written]


def check_stages(script, ctx):
    stages = dict(items(script, "stages"))
    bad = []
    for rid in sorted({ctx.plan["homes"][e]["route"] for e in ctx.event_nodes}):
        if not (stages.get(rid) or {}).get("props"):
            bad.append(f"stages.{rid}: a home route needs a stage with at least one prop")
    for e, at, beat in beats_of(script):
        if beat.get("kind") != "talk":
            continue
        rid = ctx.plan["homes"].get(e, {}).get("route")
        cast = {member.get("id") for member in (stages.get(rid) or {}).get("cast") or []}
        bad += [f"{at}.lines[{j}].who: {line.get('who')!r} is not in stages.{rid}.cast"
                for j, line in enumerate(beat.get("lines") or []) if line.get("who") not in cast]
    return bad


def check_beats(script, ctx):
    bad = []
    for e, event in items(script, "events"):
        if event.get("face") is None:
            bad.append(f"events.{e}.face: missing")
        n = len(event.get("beats") or [])
        if not 1 <= n <= 3:
            bad.append(f"events.{e}.beats: {n} beats, need one to three")
        first = (event.get("beats") or [{}])[0]
        if isinstance(first, dict) and "tag" in first and (event.get("lead") or {}).get("tag"):
            bad.append(f"events.{e}.beats[0].tag: the lead's time tag sits on the first beat; say it in cap")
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


CHECKS = [check_shape, check_code_owned, check_citations, check_scope, check_length, check_dramatized, check_texts,
          check_stages, check_beats, check_text_share]
ADVISORY = {"texts"}  # listed always, failing only with strict
WARNINGS = {"text-share"}  # listed always, never failing


UNFINISHED = {check_stages, check_beats}  # rules that fail only because a route is not written yet


def in_routes(line, ctx, routes):
    """Whether a rule 8 or 9 failure belongs to one of the routes being checked."""
    kind, _, rest = line.partition(".")
    if kind == "stages":
        return rest.split(":")[0] in routes
    event = next((e for e in ctx.plan["homes"] if rest.startswith((e + ".", e + ":"))), None)
    return event is None or ctx.plan["homes"][event].get("route") in routes


def check(script, plan, metro, sha, strings=STRINGS, strict=False, routes=None):
    """Run the rules; return {ok, checks: [{number, name, ok, count, failures}], stats}.

    `routes` limits rules 8 and 9 to those home routes, so one route can be checked while others are unwritten.
    """
    ctx = Context(plan, metro, sha, strings, routes)
    results = []
    for number, (name, fn) in enumerate(zip(NAMES, CHECKS), 1):
        try:
            bad = fn(script, ctx)
        except Exception as exc:  # a malformed script must report, not stop the other rules
            bad = [f"check crashed: {type(exc).__name__}: {exc}"]
        if routes and fn in UNFINISHED:
            bad = [line for line in bad if in_routes(line, ctx, routes)]
        ok = not bad or name in WARNINGS or (name in ADVISORY and not strict)
        results.append({"number": number, "name": name, "ok": ok, "count": len(bad), "failures": bad[:SHOWN]})
    events = {key: value for key, value in items(script, "events") if isinstance(value, dict)}
    stats = {"events": len(events), "faces": sum(1 for v in events.values() if v.get("face") is not None),
             "beats": sum(len(v.get("beats") or []) for v in events.values()),
             "texts": {"written": len(dict(items(script, "texts"))), "needed": len(ctx.needs)}}
    return {"ok": all(r["ok"] for r in results), "checks": results, "stats": stats}


class Context:
    def __init__(self, plan, metro, sha, strings, routes=None):
        self.plan, self.metro, self.sha, self.strings, self.routes = plan, metro, sha, strings, routes
        self.needs = needs_text(plan)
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
