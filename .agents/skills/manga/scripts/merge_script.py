"""Merge the writers' per-route fragments into the scaffold to make script.json; two fragments may not set one key."""
import argparse
import copy
import sys
from pathlib import Path

from comic_lib import load_json, write_json

WRITER_EVENT_FIELDS = ("change", "face", "beats", "featuredBeat", "grade", "emphasisType")
SECTIONS = ("stages", "events", "texts", "covers", "linkCaps")
# Writers may call the cut dictionary's even emphasis "equal"; the script spells it as the dictionary does.
EMPHASIS_ALIASES = {"equal": "flat"}


def canonical_emphasis(row):
    """Rename an aliased emphasisType on a cover, event or scene and on every scene nested in it."""
    if not isinstance(row, dict):
        return
    if row.get("emphasisType") in EMPHASIS_ALIASES:
        row["emphasisType"] = EMPHASIS_ALIASES[row["emphasisType"]]
    for beat in row.get("beats") if isinstance(row.get("beats"), list) else []:
        canonical_emphasis(beat)


def merge(scaffold, fragments):
    """(script, errors). fragments is [(name, doc)] in the order to apply; every key is set by at most one."""
    script, setter, errors = copy.deepcopy(scaffold), {}, []

    def claim(name, key):
        """True when this fragment is the first to set key."""
        if key in setter:
            errors.append(f"{name}: {key} is also set by {setter[key]}")
            return False
        setter[key] = name
        return True

    for name, doc in fragments:
        doc = copy.deepcopy(doc)
        if not isinstance(doc, dict):
            errors.append(f"{name}: not a JSON object")
            continue
        errors += [f"{name}: {key}: not a fragment section (use {', '.join(SECTIONS)})" for key in doc if key not in SECTIONS]
        sections = {key: doc.get(key) or {} for key in SECTIONS}
        bad = [key for key, value in sections.items() if not isinstance(value, dict)]
        errors += [f"{name}: {key}: must be an object" for key in bad]
        if bad:
            continue
        for rid, stage in sections["stages"].items():
            if claim(name, f"stages.{rid}"):
                script["stages"][rid] = stage
        for e, fields in sections["events"].items():
            if e not in script["events"]:
                errors.append(f"{name}: events.{e}: no such event in the scaffold")
                continue
            if not isinstance(fields, dict):
                errors.append(f"{name}: events.{e}: must be an object")
                continue
            for field, value in fields.items():
                if field not in WRITER_EVENT_FIELDS:
                    errors.append(f"{name}: events.{e}.{field}: code owns this field")
                    continue
                if claim(name, f"events.{e}.{field}"):
                    script["events"][e][field] = value
        for section in ("texts", "covers", "linkCaps"):
            for key, entry in sections[section].items():
                if claim(name, f"{section}.{key}"):
                    script.setdefault(section, {})[key] = entry
    for row in [*script["events"].values(), *script.get("covers", {}).values()]:
        canonical_emphasis(row)
    return script, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scaffold", required=True, type=Path)
    parser.add_argument("--parts", required=True, type=Path, help="Folder of <route>.json fragments")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if not args.scaffold.is_file():
        parser.error(f"{args.scaffold} does not exist")
    if not args.parts.is_dir():
        parser.error(f"{args.parts} is not a folder")
    paths = sorted(args.parts.glob("*.json"), key=lambda p: p.name)
    if not paths:
        parser.error(f"{args.parts} holds no .json fragment")
    fragments = []
    for path in paths:
        try:
            fragments.append((path.name, load_json(path)))
        except ValueError as exc:
            print(f"{path.name}: not valid JSON: {exc}", file=sys.stderr)
            sys.exit(2)
    script, errors = merge(load_json(args.scaffold), fragments)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(2)
    write_json(args.out, script)


if __name__ == "__main__":
    sys.exit(main())
