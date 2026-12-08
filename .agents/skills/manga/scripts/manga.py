"""Prepare and finish an evidence-backed manga plan."""

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

import check_placement
import check_script
from artwork import cover_room_problems, plan_frames, visual_script_sha
from comic_lib import STRINGS, dumps, load_json, load_strings, sha256_file, write_json, write_json_atomically
from compile_metro import compile_metro
from merge_script import merge
from plan_placement import chapter_errors, editorial_errors, plan_placement
from scaffold_script import scaffold, write_briefs


def show_checks(result):
    for check in result["checks"]:
        label = "FAIL" if not check["ok"] else "WARN" if check["count"] else "PASS"
        print(f"{label} {check['name']}")
        for line in check["failures"]:
            print(f"  {line}")
    return result["ok"]


def node_missing():
    """True, after saying so, when the frame chooser behind the cover-room check cannot run."""
    if shutil.which("node"):
        return False
    print("SKIP cover-room: Node.js is missing, so no cover was checked for caption room. Install Node.js to run it.")
    return True


def crowded_before_writing(out, plan, script, lang):
    """Covers the unwritten script's layout already starves. A hint only: the scaffold often has no legal layout
    until faces and grades are written, and `finish` holds the line on the written script."""
    try:
        frames, _ = plan_frames(out, plan, script)
    except (OSError, ValueError):
        return []
    return cover_room_problems(frames, lang)


def prepare(args):
    draft = load_json(args.draft)
    git_index = load_json(args.git_index) if args.git_index else None
    warnings = []
    try:
        metro_text = dumps(compile_metro(draft, git_index, args.repository, warnings))
    finally:
        for line in warnings:
            print(f"WARN {line}")
    metro = json.loads(metro_text)
    metro_sha = hashlib.sha256(metro_text.encode("utf-8")).hexdigest()
    editorial, editorial_sha = None, None
    if args.editorial:
        editorial = load_json(args.editorial)
        errors = editorial_errors(editorial)
        if not errors and "chapters" in editorial:
            errors = chapter_errors(editorial["chapters"], [route["id"] for route in metro["routes"]])
        if errors:
            raise ValueError("\n".join(errors))
        editorial_sha = sha256_file(args.editorial)
    plan = plan_placement(metro, editorial, args.max_depth, metro_sha, editorial_sha)
    if not show_checks(check_placement.check(plan, metro, editorial=editorial)):
        return 1
    out = args.out
    strings = load_strings(STRINGS, args.lang)
    write_json(out / "development-metro.json", metro)
    write_json(out / "placement-plan.json", plan)
    script = scaffold(plan, metro, sha256_file(out / "placement-plan.json"), metro_sha, strings, args.lang)
    write_json(out / "script.scaffold.json", script)
    write_briefs(plan, metro, strings, args.lang, out / "briefs")
    (out / "script.parts").mkdir(exist_ok=True)
    for problem in [] if node_missing() else crowded_before_writing(out, plan, script, args.lang):
        print(f"WARN {problem}: its page is too crowded for this cover. Before writing, group the routes into "
              "chapters in an editorial file and prepare again with --editorial.")
    print(f"Ready for writing: {out / 'briefs'}")
    print(f"Placement includes {len(plan['nodes'])} cuts and {len(plan['positions'])} fact positions.")
    for key in ("unplaced", "collapsedAtCap", "editorialRejected"):
        if plan["report"][key]:
            print(f"WARN {key}: {len(plan['report'][key])} (see placement-plan.json)")
    for kind, count in plan["report"]["unmappedKinds"].items():
        print(f"WARN unknown leg kind {kind!r} on {count} leg(s): placed as development in time order. "
              "Use a kind from the leg kind table in references/metro.md.")
    for route in metro.get("routes", []):
        legs = route.get("legs") or []
        if len(legs) >= 2 and all(leg.get("kind") in ("chronology", "cross_reference") for leg in legs):
            kinds = "/".join(sorted({leg.get("kind") for leg in legs}))
            print(f"WARN route {route['id']!r} links all {len(legs)} leg(s) with bare '{kinds}': "
                  "group stops by causal or subsystem arc (fixes, followup, same_surface, etc.) "
                  "so panels read as one continuous story rather than isolated changelog items.")
    return 0


def keep_artwork_fingerprint(manifest_path, script_path):
    """Artwork drawn before visual fingerprints names only the hash of the script file it was drawn from. Before
    that script is replaced, record its visual fingerprint, so a change no picture depends on keeps the artwork."""
    if not (manifest_path.is_file() and script_path.is_file()):
        return
    manifest = load_json(manifest_path)
    if "visualScriptSha256" in manifest or manifest.get("scriptSha256") != sha256_file(script_path):
        return
    manifest["visualScriptSha256"] = visual_script_sha(load_json(script_path))
    write_json_atomically(manifest_path, manifest)


def finish(args):
    out = args.out
    plan_path = out / "placement-plan.json"
    metro_path = out / "development-metro.json"
    plan, metro = load_json(plan_path), load_json(metro_path)
    sha = {"plan": sha256_file(plan_path), "metro": sha256_file(metro_path)}
    if plan["input"]["metro"]["sha256"] != sha["metro"]:
        raise ValueError("The metro changed since preparation. Prepare a new edition for the changed input.")
    script_scaffold = load_json(out / "script.scaffold.json")
    parts = sorted((out / "script.parts").glob("*.json"))
    script, errors = merge(script_scaffold, [(path.name, load_json(path)) for path in parts])
    if errors:
        raise ValueError("\n".join(errors))
    if not show_checks(check_script.check(script, plan, metro, sha, strict=True)):
        return 1
    if not node_missing():
        crowded = cover_room_problems(plan_frames(out, plan, script)[0], script["lang"])
        print(f"{'FAIL' if crowded else 'PASS'} cover-room")
        for problem in crowded:
            print(f"  {problem}. Bring sibling cover grades closer together, or group the routes into chapters "
                  "with prepare --editorial.")
        if crowded:
            return 1
    path = out / "script.json"
    keep_artwork_fingerprint(out / "illustration" / "art" / "manifest.json", path)
    write_json_atomically(path, script)
    print(f"Checked script: {path}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("prepare", help="Compile the metro, check cut placement and write briefs")
    first.add_argument("--draft", required=True, type=Path)
    first.add_argument("--git-index", type=Path)
    first.add_argument("--repository", type=Path, help="The checkout the Git index was read from, to check paths and diffs")
    first.add_argument("--editorial", type=Path)
    first.add_argument("--out", required=True, type=Path)
    first.add_argument("--max-depth", type=int, default=5)
    first.add_argument("--lang", choices=("en", "ko"), default="en")
    final = commands.add_parser("finish", help="Merge and validate the completed route fragments")
    final.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "prepare" and args.max_depth < 1:
        parser.error("--max-depth must be at least 1")
    try:
        import jsonschema  # noqa: F401
    except ModuleNotFoundError:
        parser.error("Install the dependencies from the skill's requirements.txt.")
    try:
        return prepare(args) if args.command == "prepare" else finish(args)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"manga: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
