"""Prepare fixed reference sheets and import the images returned by ImageGen."""

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

from comic_lib import load_json, sha256_file, slug, write_json, write_json_atomically
from frame_tree import frame_tree, walk

CHOOSER = Path(__file__).with_name("choose_frames.cjs")
INDEX = "image-jobs.json"
FRAME_SCHEMA = "manga/metro-comic-frames/v1"
MANIFEST_SCHEMA = "manga/artwork/v1"
DRIFT_LIMIT = 0.10


def choose_frames(tree):
    result = subprocess.run(["node", str(CHOOSER)], input=json.dumps({"root": tree}),
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise ValueError(f"The cut dictionary could not choose frames: {result.stderr.strip()}")
    frames = json.loads(result.stdout)
    if frames.get("schema") != FRAME_SCHEMA:
        raise ValueError("The frame chooser returned an unknown schema")
    return frames


def inputs(edition):
    script_path, plan_path = (edition / name for name in ("script.json", "placement-plan.json"))
    metro_path = edition / "development-metro.json"
    script, plan = load_json(script_path), load_json(plan_path)
    for key, path in (("plan", plan_path), ("metro", metro_path)):
        if sha256_file(path) != script["input"][key]["sha256"]:
            raise ValueError(f"{path.name} differs from the input recorded in script.json")
    return script, plan, sha256_file(script_path)


def prepare(args):
    from art_sheets import draw_sheet

    script, plan, script_sha = inputs(args.edition)
    tree = frame_tree(plan, script)
    frames = choose_frames(tree)
    by_id = {node["id"]: node for node in walk(tree)}
    routes = set(args.route)
    known_routes = {home["route"] for home in plan["homes"].values()}
    if routes - known_routes:
        raise ValueError(f"Unknown routes: {', '.join(sorted(routes - known_routes))}")
    groups, unframed = {}, []
    for node_id, node in by_id.items():
        pic = node["picture"]
        if not pic or (routes and pic["route"] not in routes):
            continue
        frame = frames["nodes"].get(node_id)
        if frame is None:
            unframed.append(pic["id"])
        else:
            groups.setdefault(frame["parent"], set()).add(node_id)

    out = args.out
    index_path = out / INDEX
    if index_path.exists():
        existing = load_json(index_path)
        if (existing["scriptSha256"], existing["routes"]) == (script_sha, sorted(routes)):
            print(f"Using existing image jobs: {index_path}")
            return 0
        raise ValueError("This output folder already holds a different illustration run. Choose a new folder.")

    jobs, pictures = [], {}
    for parent, selected in groups.items():
        stem = f"{slug(parent)}-{hashlib.sha256(parent.encode()).hexdigest()[:8]}"
        reference = out / "sheets" / f"{stem}.png"
        reference.parent.mkdir(parents=True, exist_ok=True)
        sheet, prompt = draw_sheet(stem, parent, frames, by_id, selected, script["stages"], reference)
        metadata = reference.with_suffix(".json")
        prompt_path = reference.with_suffix(".prompt.txt")
        write_json(metadata, sheet)
        prompt_path.write_text(prompt + "\n", encoding="utf-8")
        for item in sheet["cells"]:
            if item["picture"]:
                pictures[item["picture"]] = {"node": item["node"], "area": item["area"], "sheet": stem}
        jobs.append({
            "id": stem, "reference": str(reference.relative_to(out)),
            "prompt": str(prompt_path.relative_to(out)), "layout": str(metadata.relative_to(out)),
        })

    frames["pictures"] = pictures
    write_json(out / "frames.json", frames)
    write_json(index_path, {"scriptSha256": script_sha, "routes": sorted(routes), "jobs": jobs, "unframed": unframed})
    print(f"Prepared {len(jobs)} ImageGen jobs for {len(pictures)} pictures: {index_path}")
    for warning in frames["warnings"]:
        print(f"Warning: {warning['id']}: {warning['note']}")
    if unframed:
        print(f"Pictures without a frame: {', '.join(unframed)}")
    return 0


def ingest(args):
    from cut_art import cut

    out = args.out
    index = load_json(out / INDEX)
    job = next((job for job in index["jobs"] if job["id"] == args.job), None)
    if job is None:
        raise ValueError(f"Unknown image job: {args.job}")
    sheet = load_json(out / job["layout"])
    image_sha = sha256_file(args.image)
    raw = out / "returns" / f"{args.job}-{image_sha[:12]}{args.image.suffix.lower()}"
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_bytes(args.image.read_bytes())
    result, error = cut(sheet, raw)
    if error:
        raise ValueError(f"{error}. Raw sheet saved at {raw}")

    manifest_path = out / "art" / "manifest.json"
    manifest = (load_json(manifest_path) if manifest_path.exists() else
                {"schema": MANIFEST_SCHEMA, "scriptSha256": index["scriptSha256"], "pictures": {}})
    if manifest.get("scriptSha256") != index["scriptSha256"]:
        raise ValueError("The artwork manifest belongs to another script")
    pictures = dict(manifest["pictures"])
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    by_picture = {item["picture"]: item for item in sheet["cells"] if item["picture"]}
    for picture_id, (picture, entry) in result.items():
        cell = by_picture[picture_id]
        picture_key = hashlib.sha256(picture_id.encode()).hexdigest()[:8]
        file = manifest_path.parent / f"{slug(picture_id)}-{picture_key}-{image_sha[:12]}.png"
        picture.save(file)
        expected_aspect = cell["area"][2] / cell["area"][3]
        actual_aspect = picture.width / picture.height
        warnings = []
        if abs(math.log(actual_aspect / expected_aspect)) > DRIFT_LIMIT:
            warnings.append("Artwork aspect differs from the reference")
        if "heads" in entry and len(entry["heads"]) != len(cell["speakers"]):
            warnings.append("Speaker anchors need visual inspection")
        entry.update(file=str(file.relative_to(out)), original=str(raw.relative_to(out)),
                     expectedAspect=round(expected_aspect, 4), speakers=cell["speakers"], warnings=warnings)
        pictures[picture_id] = entry
        for warning in warnings:
            print(f"Warning: {picture_id}: {warning}")
    manifest["pictures"] = pictures
    write_json_atomically(manifest_path, manifest)
    print(f"Imported {len(result)} pictures without resizing: {manifest_path}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("prepare", help="Choose fixed frames and produce image jobs")
    first.add_argument("--edition", required=True, type=Path)
    first.add_argument("--out", required=True, type=Path)
    first.add_argument("--route", action="append", default=[], help="Illustrate a selected home route")
    final = commands.add_parser("ingest", help="Import and crop an ImageGen return")
    final.add_argument("--out", required=True, type=Path)
    final.add_argument("--job", required=True)
    final.add_argument("--image", required=True, type=Path)
    args = parser.parse_args()
    try:
        return prepare(args) if args.command == "prepare" else ingest(args)
    except (ValueError, OSError, KeyError, ImportError) as error:
        print(f"illustration: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
