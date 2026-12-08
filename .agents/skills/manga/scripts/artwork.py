"""Prepare fixed reference sheets and import the images returned by ImageGen."""

import argparse
import hashlib
import json
import math
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from comic_lib import load_json, sha256_file, slug, write_json, write_json_atomically
from frame_tree import frame_tree, panel_entries, sheet_box, walk
from lettering import COVER_ROOM, caption_capacity, letter_copy, scaled

CHOOSER = Path(__file__).with_name("choose_frames.cjs")
INDEX = "image-jobs.json"
FINGERPRINTS = "script-fingerprints.json"
FRAME_SCHEMA = "manga/metro-comic-frames/v1"
MANIFEST_SCHEMA = "manga/artwork/v1"
# Prefixes every visual fingerprint this code computes. Earlier releases recorded bare digests of other payloads.
VISUAL_FORMAT = "v3"
DRIFT_LIMIT = 0.10


def visual_script_sha(tree, stages, lettering="overlay", nodes=None):
    """Hash what an illustration run draws for a resolved frame tree (frame_tree.frame_tree), and nothing else.

    It reads the objects draw_sheet turns into prompts, so a script or metro field reaches the hash exactly when it
    reaches them: each picture the run draws (the cuts `nodes`, or every picture), with its direction, visual, marks,
    labels, avoid list, speakers and route, the copy lettering.letter_copy quotes for it under this lettering (for
    integrated lettering every word its sheet letters, wherever frame_tree resolved it from), and the stages those
    pictures are drawn on. It also covers every cut's place in the tree (ID, planned grade, whether a tie between
    equal siblings settles it, emphasis type, preferred shape and children), since the run's sheets are cut from that
    one layout. Words the reader letters over overlay art, citations and cut geometry are not inputs.
    """
    integrated = lettering == "integrated"
    cuts, pictures = [], {}
    for node in walk(tree):
        # separate_tie moves the focus between the unwritten siblings of a tie by their citations, so a cut in a tie
        # is placed by the grade they share; any other cut by the grade it is drawn at.
        cuts.append({"id": node["id"], "grade": node.get("tiedGrade", node["grade"]), "inTie": node.get("inTie", False),
                     "bandGrades": node.get("bandGrades"), "emphasisType": node.get("emphasisType"),
                     "preferShape": node.get("preferShape"),
                     "bands": [[kid["id"] for kid in band] for band in node.get("bands", [])]})
        art = node["picture"]
        if art and (nodes is None or node["id"] in nodes):
            # letter_copy quotes the marks and labels as this lettering draws them.
            drawn = {key: value for key, value in art.items() if key not in ("marks", "labels")}
            pictures[node["id"]] = dict(drawn, copy=letter_copy(node, art, integrated))
    routes = sorted({art["route"] for art in pictures.values()})
    payload = {"lettering": lettering, "cuts": cuts, "pictures": pictures,
               "stages": {route: stages.get(route) for route in routes}}
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return f"{VISUAL_FORMAT}:{hashlib.sha256(raw).hexdigest()}"


def drawn_nodes(frames):
    """The cuts whose pictures the illustration run that saved `frames` draws, or None for frames without a run."""
    pictures = frames.get("pictures")
    if pictures is None:
        return None
    return {picture.get("node") for picture in pictures.values() if isinstance(picture, dict)}


def current_format(visual):
    """Whether a recorded visual fingerprint was computed the way visual_script_sha computes it now."""
    return isinstance(visual, str) and visual.startswith(f"{VISUAL_FORMAT}:")


def edition_tree(edition, script, plan=None):
    """The frame tree an edition's script resolves to with its plan and metro."""
    plan = plan if plan is not None else load_json(edition / "placement-plan.json")
    return frame_tree(plan, script, load_json(edition / "development-metro.json"))


class Drawing:
    """What an edition's current script draws, to judge the records of illustration runs against."""

    def __init__(self, edition, script, script_sha, tree=None):
        self.tree = tree if tree is not None else edition_tree(edition, script)
        self.stages, self.script_sha = script["stages"], script_sha
        store = edition / FINGERPRINTS if edition is not None else None
        self.known = load_json(store) if store is not None and store.is_file() else {}

    def sha(self, lettering, nodes=None):
        return visual_script_sha(self.tree, self.stages, lettering, nodes)

    def holds(self, visual, drawn_from, lettering, nodes=None):
        """Whether a run that recorded the visual fingerprint `visual` for `lettering` and the pictures of `nodes`
        (drawn_nodes), drawn from the script file hashed `drawn_from`, drew what this script draws.

        A fingerprint in the current format answers by equality. One in an older format, or none, leaves the script
        file: it is this script, or one whose current-format fingerprint the store kept (keep_fingerprints, which
        covers every picture) equals this script's."""
        if current_format(visual):
            return visual == self.sha(lettering, nodes)
        if drawn_from == self.script_sha:
            return True
        kept = self.known.get(drawn_from)
        return isinstance(kept, dict) and current_format(kept.get(lettering)) and kept[lettering] == self.sha(lettering)


def drawn_for(record, drawing, nodes=None):
    """Whether the artwork an illustration run recorded (its image-jobs.json or art manifest) for the pictures of
    `nodes` belongs to the script `drawing` describes. A hand-made record may name no script."""
    return drawing.holds(record.get("visualScriptSha256"), record.get("scriptSha256", drawing.script_sha),
                         record.get("lettering", "overlay"), nodes)


def keep_fingerprints(edition):
    """Record script.json's visual fingerprints under its file hash, for drawn_for.

    `finish` records each script it writes, while the plan and metro it was checked against are in place. Before
    `finish` or `prepare` replaces a script that no run recorded (one written before the store existed), they record
    it too when its plan and metro are still the ones it names; once they are missing or replaced, it cannot be
    resolved and stays unrecorded."""
    path, store = edition / "script.json", edition / FINGERPRINTS
    if not path.is_file():
        return
    known = load_json(store) if store.is_file() else {}
    if current_format((known.get(sha256_file(path)) or {}).get("overlay")):
        return
    try:
        script, plan, script_sha = inputs(edition)
    except (OSError, ValueError):
        return
    tree = edition_tree(edition, script, plan)
    known[script_sha] = {lettering: visual_script_sha(tree, script["stages"], lettering)
                         for lettering in ("overlay", "integrated")}
    write_json_atomically(store, known)


def layout_fingerprint(tree, script, script_sha, plan_sha, lettering="overlay"):
    """What a layout is computed from: the chooser, the whole script and its visual part, and the plan."""
    return {"chooseFramesSha256": sha256_file(CHOOSER), "scriptSha256": script_sha,
            "visualScriptSha256": visual_script_sha(tree, script["stages"], lettering), "planSha256": plan_sha,
            "pageMode": "in-place"}


def kept_layout(frames, fingerprint, drawing, lettering, *, rebuild=False):
    """Whether saved frames still give the edition's layout, for `lettering`.

    Frames that list an illustration run's pictures hold the rectangles that art was drawn for while `drawing` holds
    the visual fingerprint and script file they recorded. The fingerprint covers each cut's place in the tree, so
    words, citations, the plan's recorded input hashes and a new chooser never move a drawn cut; when it changes, the
    art no longer belongs to the script either (drawn_for). Frames without art hold only while the chooser, the whole
    script and the plan stay the same, and a rebuild recomputes them."""
    if frames.get("schema") != FRAME_SCHEMA or frames.get("pageMode") != fingerprint["pageMode"]:
        return False
    saved = frames.get("layoutFingerprint") or {}
    if "pictures" in frames:
        return drawing.holds(saved.get("visualScriptSha256"), saved.get("scriptSha256"), lettering,
                             drawn_nodes(frames))
    return all(saved.get(key) == value for key, value in fingerprint.items()) and not rebuild


def choose_frames(tree):
    result = subprocess.run(["node", str(CHOOSER), "--strict"], input=json.dumps({"root": tree}),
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


def plan_frames(edition, plan, script, saved=None):
    """The edition's frames with panels lettered from the current script: the saved frames' geometry when given,
    else frames freshly chosen."""
    tree = frame_tree(plan, script, load_json(edition / "development-metro.json"))
    frames = saved if saved is not None else choose_frames(tree)
    by_id = {node["id"]: node for node in walk(tree)}
    frames["panels"] = panel_entries(by_id, frames["nodes"])
    return frames, by_id


COVER_KINDS = ("root", "route", "chapter", "group")


def cut_capacity(frames, node, lang):
    """Caption code points the cut holds in the reader, drawn or not, after its badge, tag, heading, connection chip
    and dialogue take their room (lettering.caption_capacity)."""
    box, panel = sheet_box(frames, node), frames["panels"][node]
    kind = panel.get("kind")
    # a station's face and a connected station lead with a heading when they have no picture; a scene does not
    lead = kind == "link" or (kind == "pic" and "/" not in node)
    linked = kind == "link" or any(other.get("goto") == node for other in frames["panels"].values())
    return caption_capacity(box[2], box[3], lang=lang, has_badge=bool(frames["nodes"][node].get("kids")),
                            has_tag=bool(panel.get("tag")), head=panel.get("head") or "", cover=kind in COVER_KINDS,
                            lead=lead, title=kind in ("root", "chapter"), has_chip=linked,
                            lines=[line["say"] for line in panel.get("dialogue", [])])


def cover_room_problems(frames, lang):
    """One line for each route or chapter cover too small to letter a one-sentence caption beside its title."""
    need = scaled(COVER_ROOM, lang)
    rooms = {node: cut_capacity(frames, node, lang) for node, panel in sorted(frames["panels"].items())
             if panel.get("kind") in ("route", "chapter")}
    return [f"{node} holds about {room} caption code points, fewer than the {need} one cover sentence needs"
            for node, room in rooms.items() if room < need]


def drawn_bands(frames, folder):
    """The lettering band each drawn cut's sheet in `folder` reserved (its art is drawn around that band), by node."""
    bands = {}
    for stem in sorted({picture["sheet"] for picture in (frames.get("pictures") or {}).values()}):
        layout = folder / "sheets" / f"{stem}.json"
        for cell in load_json(layout)["cells"] if layout.is_file() else ():
            if cell.get("picture") and "band" in cell:
                bands[cell["node"]] = tuple(cell["band"])
    return bands


def write_geometry(frames, out, *, lang="en", folder=None):
    """Write each cut's art region: for a cut drawn on a sheet in `folder` (default `out`), the region that sheet
    reserved; for the rest, the one the current words leave. The caption estimate always follows the current words."""
    from art_sheets import art_geometry, sheet_stage

    integrated = frames.get("lettering") == "integrated"
    bands = drawn_bands(frames, folder or out)
    rows = []
    for node, panel in sorted(frames["panels"].items()):
        record = frames["nodes"][node]
        box = sheet_box(frames, node)
        (_, _, pw, ph), size = sheet_stage(frames, record.get("parent") or node)
        area = art_geometry(box, panel.get("letters", []), panel.get("kind") == "talk", integrated=integrated,
                            band=bands.get(node))
        rows.append({"node": node, "asset": panel.get("asset"), "box": record["box"],
                     **({"stageBox": box} if "stageBox" in record else {}), "parentStage": [pw, ph],
                     "sheetSize": size, **area, "estMaxChars": cut_capacity(frames, node, lang),
                     "preferShape": panel.get("preferShape", "any")})
    out.mkdir(parents=True, exist_ok=True)
    write_json_atomically(out / "panel-geometry.json", rows)
    for row in rows:
        print("{node}  {aw:g} × {ah:g}  {art_ar:.2f}  {bucket}  prefer={preferShape}  maxCap~{estMaxChars}".format(**row))


def geometry(args):
    frames, path = {}, args.out / "frames.json"
    for candidate in (path, args.edition / "illustration/frames.json"):
        if candidate.is_file():
            frames, path = load_json(candidate), candidate
            break
    lang = "en"
    if not frames or (args.edition / "script.json").is_file():
        script, plan, script_sha = inputs(args.edition)
        lang = script.get("lang", "en")
        lettering = frames.get("lettering", "overlay")
        drawing = Drawing(args.edition, script, script_sha, edition_tree(args.edition, script, plan))
        fingerprint = layout_fingerprint(drawing.tree, script, script_sha, script["input"]["plan"]["sha256"], lettering)
        if kept_layout(frames, fingerprint, drawing, lettering):
            # The kept layout, lettered from the current script.
            frames, _ = plan_frames(args.edition, plan, script, saved=frames)
        elif not frames or ("layoutFingerprint" in frames and not (path.parent / INDEX).is_file()):
            # Prepared sheets and returns refer to their saved frames. Refresh only a pre-export layout.
            frames, _ = plan_frames(args.edition, plan, script)
            frames.update(layoutFingerprint=fingerprint, lettering=lettering)
            args.out.mkdir(parents=True, exist_ok=True)
            write_json_atomically(args.out / "frames.json", frames)
    write_geometry(frames, args.out, lang=lang, folder=path.parent)
    return 0


def prepare(args):
    with folder_lock(args.out):
        return prepare_run(args)


def prepare_run(args):
    from art_sheets import REGISTRATION, draw_sheet

    script, plan, script_sha = inputs(args.edition)
    drawing = Drawing(args.edition, script, script_sha, edition_tree(args.edition, script, plan))
    fingerprint = layout_fingerprint(drawing.tree, script, script_sha, script["input"]["plan"]["sha256"],
                                     args.lettering)
    sheet_sha = sha256_file(Path(__file__).with_name("art_sheets.py"))
    routes = set(args.route)
    known_routes = {home["route"] for home in plan["homes"].values()}
    if routes - known_routes:
        raise ValueError(f"Unknown routes: {', '.join(sorted(routes - known_routes))}")
    parents = set(args.parent)
    out = args.out
    index_path = out / INDEX
    frames_path = out / "frames.json"
    rebuild = getattr(args, "rebuild_frames", False)
    cached = load_json(frames_path) if frames_path.is_file() else {}
    # The run this folder holds goes on while its artwork belongs to the script.
    run_sha = script_sha
    if index_path.exists():
        existing = load_json(index_path)
        if not drawn_for(existing, drawing, drawn_nodes(cached)) or (
                existing["routes"], existing.get("parents", []), existing.get("lettering", "overlay"),
                existing.get("registration"), existing.get("fullFrameGuides", False)) != (
                    sorted(routes), sorted(parents), args.lettering, REGISTRATION, args.full_frame_guides):
            raise ValueError("This output folder already holds a different illustration run. Choose a new folder.")
        run_sha = existing["scriptSha256"]
        if (not rebuild and "pictures" in cached and kept_layout(cached, fingerprint, drawing, args.lettering)
                and existing.get("artSheetsSha256") == sheet_sha):
            frames, _ = plan_frames(args.edition, plan, script, saved=cached)
            write_json_atomically(frames_path, frames)
            print(f"Using existing image jobs: {index_path}")
            write_geometry(frames, out, lang=script.get("lang", "en"))
            return 0

    drawn = "pictures" in cached and kept_layout(cached, fingerprint, drawing, args.lettering, rebuild=rebuild)
    frames, by_id = plan_frames(args.edition, plan, script, saved=cached if drawn else None)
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
        elif frame["parent"] is not None and (not parents or frame["parent"] in parents):
            groups.setdefault(frame["parent"], set()).add(node_id)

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

    # The run's fingerprint covers the pictures it draws; a kept layout holds for them while it stays the same.
    visual = drawing.sha(args.lettering, {picture["node"] for picture in pictures.values()})
    frames["layoutFingerprint"] = dict(frames["layoutFingerprint"] if drawn else fingerprint, visualScriptSha256=visual)
    frames["lettering"] = args.lettering
    frames["pictures"] = pictures
    out.mkdir(parents=True, exist_ok=True)
    write_json_atomically(frames_path, frames)
    write_geometry(frames, out, lang=script.get("lang", "en"))
    write_json_atomically(index_path, {
        "layoutFingerprint": frames["layoutFingerprint"], "scriptSha256": run_sha,
        "visualScriptSha256": visual, "routes": sorted(routes),
        "artSheetsSha256": sheet_sha,
        "parents": sorted(parents), "registration": REGISTRATION, "fullFrameGuides": args.full_frame_guides,
        "jobs": jobs, "unframed": unframed, "lettering": args.lettering,
    })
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


def ink_thumbnails(image):
    """Normalize margins and scale for both proportionally fitted and stretched copies."""
    import numpy as np
    from PIL import Image, ImageOps

    gray = image.convert("L")
    ink = gray.point(lambda v: 255 if v < 224 else 0).getbbox()
    drawing = gray.crop(ink) if ink else gray
    fitted = ImageOps.contain(drawing, (32, 32), Image.Resampling.LANCZOS)
    canvas = Image.new("L", (32, 32), 255)
    canvas.paste(fitted, ((32 - fitted.width) // 2, (32 - fitted.height) // 2))
    stretched = drawing.resize((32, 32), Image.Resampling.LANCZOS)
    return np.asarray(canvas, dtype=float), np.asarray(stretched, dtype=float)


def reject_clones(out, frames, existing, result):
    import numpy as np
    from PIL import Image

    panels = frames["panels"]
    thumbnails = {}

    def thumbnail(key):
        if key not in thumbnails:
            if key in result:
                thumbnails[key] = ink_thumbnails(result[key][0])
            else:
                path = (out / existing[key]["file"].replace("\\", "/")).resolve()
                if not path.is_relative_to(out.resolve()):
                    raise ValueError(f"Artwork path for {key} escapes its edition")
                with Image.open(path) as image:
                    thumbnails[key] = ink_thumbnails(image)
        return thumbnails[key]

    def matches(original, detail, max_error, min_correlation):
        if np.abs(original - detail).mean() > max_error or min(original.std(), detail.std()) == 0:
            return False
        return np.corrcoef(original.ravel(), detail.ravel())[0, 1] >= min_correlation

    for node, frame in frames["nodes"].items():
        child = panels[node].get("asset")
        parent = panels.get(frame.get("parent"), {}).get("asset")
        if not child or not parent or not (child in result or parent in result):
            continue
        if any(key not in existing and key not in result for key in (parent, child)):
            continue
        original, warped_original = thumbnail(parent)
        detail, warped_detail = thumbnail(child)
        # Stretching also turns independent outlines into the same shape. Require matching
        # interior detail as well before rejecting artwork on the stretched comparison alone.
        warped_match = (matches(warped_original, warped_detail, 4, .99)
                        and matches(warped_original[8:24, 8:24], warped_detail[8:24, 8:24], 4, .99))
        if (np.array_equal(original, detail) or matches(original, detail, 8, .97)
                or warped_match):
            raise ValueError(f"Child artwork {child} duplicates its parent {parent}. Draw a distinct child panel.")


@contextmanager
def folder_lock(out):
    """Let one prepare or ingest at a time write this illustration folder, so its sheets, prompts, frames, job index
    and manifest stay one run's and the clone check sees every imported picture."""
    out.mkdir(parents=True, exist_ok=True)
    with (out / ".ingest.lock").open("a+b") as handle:
        handle.seek(0)
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def ingest(args):
    with folder_lock(args.out):
        return ingest_job(args)


def ingest_job(args):
    from art_sheets import REGISTRATION
    from cut_art import cut, ink_fill, recover_registration, registered_cut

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
    registration = {}
    if error:
        if not getattr(args, "recover_guides", False) or sheet.get("registration") != REGISTRATION:
            raise ValueError(f"{error}. Raw sheet saved at {raw}")
        try:
            recovered = recover_registration(sheet, raw, out / job["reference"])
            result, failure = registered_cut(sheet, recovered)
            if failure:
                raise ValueError(failure)
        except ValueError as failure:
            raise ValueError(f"{error}. Guide recovery failed: {failure}. Raw sheet saved at {raw}") from failure
        registered = out / "registered" / f"{raw.stem}.png"
        registered.parent.mkdir(parents=True, exist_ok=True)
        recovered.save(registered)
        registration = {"registeredSheet": registered.relative_to(out).as_posix(), "rawRegistrationError": error}
        print(f"Recovered guides for {args.job}: {registered}")
        print(f"Original registration failure: {error}")

    manifest_path = out / "art" / "manifest.json"
    manifest = (load_json(manifest_path) if manifest_path.exists() else
                {"schema": MANIFEST_SCHEMA, "scriptSha256": index["scriptSha256"], "pictures": {}})
    # The manifest records one lettering for all its pictures; the reader bakes or letters each crop by it.
    lettering, held = sheet.get("lettering", "overlay"), manifest.get("lettering", "overlay")
    kept = sorted(set(manifest["pictures"]) - set(result))
    if kept and held != lettering:
        raise ValueError(f"This folder's artwork manifest holds {len(kept)} pictures drawn for {held} lettering, and "
                         f"this sheet is for {lettering} lettering. Prepare this folder with --lettering {held}, "
                         f"or illustrate with --lettering {lettering} in a new folder. Raw sheet saved at {raw}")
    # A manifest without a current-format fingerprint joins the run that started from the same script file.
    if (manifest["visualScriptSha256"] != index.get("visualScriptSha256")
            if current_format(manifest.get("visualScriptSha256"))
            else manifest.get("scriptSha256") != index["scriptSha256"]):
        raise ValueError("The artwork manifest belongs to another script")
    if "visualScriptSha256" in index:
        manifest["visualScriptSha256"] = index["visualScriptSha256"]
    pictures = dict(manifest["pictures"])
    reject_clones(out, load_json(out / "frames.json"), pictures, result)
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
        entry.update(registration)
        if cell.get("band"):
            entry["band"] = cell["band"]
        if cell.get("bakedCoverText"):
            entry["bakedCoverText"] = True
        entry.update(file=file.relative_to(out).as_posix(), original=raw.relative_to(out).as_posix(),
                     expectedAspect=round(expected_aspect, 4), speakers=cell["speakers"], warnings=warnings,
                     inkFill=ink_fill(picture))
        pictures[picture_id] = entry
        for warning in warnings:
            print(f"Warning: {picture_id}: {warning}")
    manifest["lettering"] = lettering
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
    measure = commands.add_parser("geometry", help="Export panel art regions in frame coordinates")
    measure.add_argument("--edition", required=True, type=Path)
    measure.add_argument("--out", required=True, type=Path)
    first = commands.add_parser("prepare", help="Choose fixed frames and produce image jobs")
    first.add_argument("--edition", required=True, type=Path)
    first.add_argument("--out", required=True, type=Path)
    first.add_argument("--rebuild-frames", action="store_true", help="Recompute frames and their reference sheets")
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
    final.add_argument("--recover-guides", action="store_true",
                       help="Fit identifiable panel interiors into the original stencil after a raw check fails")
    args = parser.parse_args()
    try:
        return {"geometry": geometry, "prepare": prepare, "ingest": ingest}[args.command](args)
    except (ValueError, OSError, KeyError, ImportError) as error:
        print(f"illustration: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
