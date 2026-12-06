"""Prepare and finish an evidence-backed manga plan."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import check_placement
import check_script
from comic_lib import STRINGS, dumps, load_json, load_strings, sha256_file, write_json
from compile_metro import compile_metro
from merge_script import merge
from plan_placement import chapter_errors, editorial_errors, plan_placement
from scaffold_script import scaffold, write_briefs


def write_checked_script(path, script):
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        pending = Path(handle.name)
        try:
            handle.write(dumps(script))
            handle.close()
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def show_checks(result):
    for check in result["checks"]:
        label = "FAIL" if not check["ok"] else "WARN" if check["count"] else "PASS"
        print(f"{label} {check['name']}")
        for line in check["failures"]:
            print(f"  {line}")
    return result["ok"]


def prepare(args):
    draft = load_json(args.draft)
    git_index = load_json(args.git_index) if args.git_index else None
    metro_text = dumps(compile_metro(draft, git_index))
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
    strings = load_strings(STRINGS, "en")
    write_json(out / "development-metro.json", metro)
    write_json(out / "placement-plan.json", plan)
    script = scaffold(plan, metro, sha256_file(out / "placement-plan.json"), metro_sha, strings, "en")
    write_json(out / "script.scaffold.json", script)
    write_briefs(plan, metro, strings, "en", out / "briefs")
    (out / "script.parts").mkdir(exist_ok=True)
    print(f"Ready for writing: {out / 'briefs'}")
    print(f"Placement includes {len(plan['nodes'])} cuts and {len(plan['positions'])} fact positions.")
    for key in ("unplaced", "collapsedAtCap", "editorialRejected"):
        if plan["report"][key]:
            print(f"WARN {key}: {len(plan['report'][key])} (see placement-plan.json)")
    return 0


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
    path = out / "script.json"
    write_checked_script(path, script)
    print(f"Checked script: {path}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("prepare", help="Compile the metro, check cut placement and write briefs")
    first.add_argument("--draft", required=True, type=Path)
    first.add_argument("--git-index", type=Path)
    first.add_argument("--editorial", type=Path)
    first.add_argument("--out", required=True, type=Path)
    first.add_argument("--max-depth", type=int, default=5)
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
