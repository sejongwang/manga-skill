"""Prepare fixed reference sheets and import the images returned by ImageGen."""

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

from comic_lib import load_json, sha256_file, slug, write_json, write_json_atomically
from frame_tree import frame_tree, panel_entries, walk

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
    from art_sheets import REGISTRATION, draw_sheet

    script, plan, script_sha = inputs(args.edition)
    tree = frame_tree(plan, script)
    frames = choose_frames(tree)
    by_id = {node["id"]: node for node in walk(tree)}
    routes = set(args.route)
    known_routes = {home["route"] for home in plan["homes"].values()}
    if routes - known_routes:
        raise ValueError(f"Unknown routes: {', '.join(sorted(routes - known_routes))}")
    parents = set(args.parent)
    if parents - frames["nodes"].keys():
        raise ValueError(f"Unknown frame parents: {', '.join(sorted(parents - frames['nodes'].keys()))}")
    groups, unframed = {}, []
    for node_id, node in by_id.items():
        pic = node["picture"]
        if not pic or (routes and pic["route"] not in routes):
            continue
        frame = frames["nodes"].get(node_id)
        if frame is None:
            unframed.append(pic["id"])
        elif not parents or frame["parent"] in parents:
            groups.setdefault(frame["parent"], set()).add(node_id)

    out = args.out
    index_path = out / INDEX
    if index_path.exists():
        existing = load_json(index_path)
        if (existing["scriptSha256"], existing["routes"], existing.get("parents", []),
                existing.get("lettering", "overlay"), existing.get("registration"),
                existing.get("fullFrameGuides", False)) == (
                    script_sha, sorted(routes), sorted(parents), args.lettering, REGISTRATION, args.full_frame_guides):
            print(f"Using existing image jobs: {index_path}")
            return 0
        raise ValueError("This output folder already holds a different illustration run. Choose a new folder.")

    jobs, pictures = [], {}
    for parent, selected in groups.items():
        stem = f"{slug(parent)}-{hashlib.sha256(parent.encode()).hexdigest()[:8]}"
        reference = out / "sheets" / f"{stem}.png"
        reference.parent.mkdir(parents=True, exist_ok=True)
        sheet, prompt = draw_sheet(stem, parent, frames, by_id, selected, script["stages"], reference,
                                   integrated=args.lettering == "integrated", full_frame_guides=args.full_frame_guides)
        metadata = reference.with_suffix(".json")
        prompt_path = reference.with_suffix(".prompt.txt")
        write_json(metadata, sheet)
        prompt_path.write_text(prompt + "\n", encoding="utf-8", newline="\n")
        for item in sheet["cells"]:
            if item["picture"]:
                pictures[item["picture"]] = {"node": item["node"], "area": item["area"], "sheet": stem}
        jobs.append({
            "id": stem, "reference": reference.relative_to(out).as_posix(),
            "prompt": prompt_path.relative_to(out).as_posix(), "layout": metadata.relative_to(out).as_posix(),
        })

    frames["lettering"] = args.lettering
    frames["pictures"] = pictures
    frames["panels"] = panel_entries(by_id, frames["nodes"])
    write_json(out / "frames.json", frames)
    write_json(index_path, {"scriptSha256": script_sha, "routes": sorted(routes), "parents": sorted(parents),
                                 "registration": REGISTRATION, "fullFrameGuides": args.full_frame_guides,
                                 "jobs": jobs, "unframed": unframed, "lettering": args.lettering})
    print(f"Prepared {len(jobs)} ImageGen jobs for {len(pictures)} pictures: {index_path}")
    for warning in frames["warnings"]:
        print(f"Warning: {warning['id']}: {warning['note']}")
    if unframed:
        print(f"Pictures without a frame: {', '.join(unframed)}")
    return 0


def compose_sheet(sheet, result, path):
    """Fit finished panels into the layout dictionary's fixed rectangles."""
    from PIL import Image, ImageDraw
    from art_sheets import BORDER, REGISTRATION
    from cut_art import outer, panel_canvas

    page = Image.new("RGB", tuple(sheet["size"]), "white")
    draw = ImageDraw.Draw(page)
    registered = sheet.get("registration") == REGISTRATION
    for cell in sheet["cells"]:
        x, y, w, h = cell["rect"]
        if cell["picture"] in result:
            art, _ = result[cell["picture"]]
            if registered:
                page.paste(art, tuple(cell["output"][:2]))
            else:
                canvas, _ = panel_canvas(art, (w, h))
                page.paste(canvas, (x, y))
        left, top, right, bottom = outer(cell)
        draw.rectangle((left, top, right - 1, bottom - 1), outline="#111111", width=BORDER if registered else x - left)
    path.parent.mkdir(parents=True, exist_ok=True)
    page.save(path)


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
    if raw.resolve() != args.image.resolve():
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
        area = cell.get("output", cell["area"])
        expected_aspect = area[2] / area[3]
        actual_aspect = picture.width / picture.height
        warnings = []
        if entry.get("codeBandOverflowPixels"):
            warnings.append("Drawing overlapped the code lettering area; retained it proportionally inside the fixed art region")
        if entry.get("keptLetteringOverflow"):
            warnings.append("Artwork crossed the reserved lettering band; the crop keeps those strokes")
        if abs(math.log(actual_aspect / expected_aspect)) > DRIFT_LIMIT:
            warnings.append("Model crop aspect differs from the reference; the published canvas uses the fixed frame")
        if "heads" in entry and len(entry["heads"]) != len(cell["speakers"]):
            warnings.append("Speaker anchors need visual inspection")
        if cell.get("band"):
            entry["band"] = cell["band"]
        entry.update(file=file.relative_to(out).as_posix(), original=raw.relative_to(out).as_posix(),
                     expectedAspect=round(expected_aspect, 4), speakers=cell["speakers"], warnings=warnings)
        pictures[picture_id] = entry
        for warning in warnings:
            print(f"Warning: {picture_id}: {warning}")
    manifest["lettering"] = sheet.get("lettering", "overlay")
    manifest["pictures"] = pictures
    write_json_atomically(manifest_path, manifest)
    print(f"Imported {len(result)} pictures: {manifest_path}")
    if manifest["lettering"] == "integrated":
        page_path = out / "pages" / f"{args.job}.png"
        compose_sheet(sheet, result, page_path)
        print(f"Fixed-frame page: {page_path}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("prepare", help="Choose fixed frames and produce image jobs")
    first.add_argument("--edition", required=True, type=Path)
    first.add_argument("--out", required=True, type=Path)
    first.add_argument("--route", action="append", default=[], help="Illustrate a selected home route")
    first.add_argument("--parent", action="append", default=[], help="Keep the selected existing parent frame as one sheet")
    first.add_argument("--lettering", choices=("integrated", "overlay"), default="overlay",
                       help="overlay (default): the reader letters from the script; integrated: ImageGen draws the copy")
    first.add_argument("--full-frame-guides", action="store_true",
                       help="Mark the whole panel, including its code-lettering strip")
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
