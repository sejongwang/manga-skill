"""Check independent-page invariants and panel ink coverage in a published manga edition."""

import argparse
import base64
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from zipfile import is_zipfile

SCRIPT = Path(__file__).resolve()
SPEC_DIR = SCRIPT.parents[4] / "specs"
PAGE = (0, 0, 276, 400)
# Frames serialize coordinates to four decimal places.
BOX_TOL = 0.0001
GRADES = ("small", "medium", "large")
# Integer weights of cutdict RAT[0..9], in dictionary order.
RAT = ((1, 1), (1, 2), (2, 1), (1, 3), (3, 1), (1, 1, 1),
       (2, 1, 1), (1, 1, 2), (1, 2, 1), (1, 1, 1, 1))


class Violation(ValueError):
    def __init__(self, path, reason):
        self.path = path
        super().__init__(reason)


def require(condition, path, reason):
    if not condition:
        raise Violation(path, reason)


def read_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def comic_data(edition):
    html = (edition / "reader/index.html").read_text(encoding="utf-8")
    assignment = re.search(r"<script\b[^>]*>\s*window\.COMIC_DATA\s*=\s*", html)
    require(assignment, "reader/index.html", "missing window.COMIC_DATA assignment")
    return json.JSONDecoder().raw_decode(html, assignment.end())[0]


def includes(actual, expected, at):
    """Match source fields structurally, including empty fields and list order."""
    if isinstance(expected, dict):
        require(isinstance(actual, dict), at, "expected an object")
        for key, value in expected.items():
            path = f"{at}.{key}"
            require(key in actual, path, "required field is missing")
            includes(actual[key], value, path)
    elif isinstance(expected, list):
        require(isinstance(actual, list) and len(actual) == len(expected), at,
                f"expected {len(expected)} ordered entries")
        for i, value in enumerate(expected):
            includes(actual[i], value, f"{at}[{i}]")
    else:
        require(actual == expected, at, f"expected {expected!r}, found {actual!r}")


def reader_children(node):
    return [child for band in node.get("bands", []) for child in band]


def metro_lossless(metro, data):
    target = data.get("metro")
    require(isinstance(target, dict), "COMIC_DATA.metro", "reader has no metro index")
    includes(target, {"routes": metro["routes"], "claims": metro.get("claims", {})}, "metro")
    transfers = metro.get("transfers", {})
    if isinstance(transfers, dict):
        transfers = [dict(station=station, routes=row["routes"]) for station, row in transfers.items()]
    actual = {row["station"]: row for row in target.get("transfers", [])}
    for row in transfers:
        key = row["station"]
        require(key in actual, f"metro.transfers.{key}", "shared station missing")
        includes(actual[key], row, f"metro.transfers.{key}")
    memberships = {}
    for route in metro["routes"]:
        for stop in route.get("stops", []):
            memberships.setdefault(stop, set()).add(route["id"])
    for stop, routes in memberships.items():
        if len(routes) > 1:
            require(set(actual.get(stop, {}).get("routes", [])) == routes, f"metro.transfers.{stop}",
                    f"shared station must connect routes {sorted(routes)}")
    coverage = dict(metro.get("coverage", {}))
    if "window" in metro:
        coverage.setdefault("window", metro["window"])
    includes(target, {"coverage": coverage}, "metro")
    if "window" in metro and coverage["window"] != metro["window"]:
        includes(target, {"window": metro["window"]}, "metro")
    if "unknowns" in metro:
        includes(target, {"unknowns": metro["unknowns"]}, "metro")
    unknowns = {row["id"]: row["text"] for row in target.get("unknowns", [])}
    for key, event in metro.get("events", {}).items():
        if event.get("unknown"):
            includes(unknowns, {key: event["unknown"]}, "metro.unknowns")
        # Compiled entries normally refer to a global claim by ID. Older
        # editions can also attach the complete claim directly to a station.
        for claim in event.get("claims", []):
            if isinstance(claim, str) and claim in target.get("claims", {}):
                continue
            actual_event = target.get("events", {}).get(key, {})
            require(claim in actual_event.get("claims", []), f"metro.events.{key}.claims",
                    f"missing claim {claim!r}")

    # Some editions expose source locators only on the reachable evidence cards.
    locators = {s.get("locator") for s in target.get("sources", {}).values()}
    pending = [data["root"]]
    while pending:
        node = pending.pop()
        details = node.get("cell", {}).get("details") or {}
        locators.update(card.get("locator") for card in details.get("cards", []))
        pending.extend(reader_children(node))
    for key, source in metro.get("sources", {}).items():
        if source.get("locator"):
            require(source["locator"] in locators, f"metro.sources.{key}.locator",
                    "no reachable evidence card or metadata entry carries this locator")


def frame_boxes(code, gap=0):
    """Parse exactly one cutdict tree and return its ordered leaves (exact 276x400 partition, inset by half-gap)."""
    require(isinstance(code, str), "frame", "expected a cutdict code string")
    if isinstance(gap, bool) or not isinstance(gap, (int, float)) or not math.isfinite(gap) or gap < 0:
        raise ValueError(f"invalid gutter gap {gap!r}")
    pos = 0
    leaves = []

    def parse(box, eg, parent=None, last=True):
        nonlocal pos
        token = code[pos:pos + 1]
        pos += 1
        if token == "L":
            x, y, w, h = box
            leaves.append([x + eg[0] / 2, y + eg[1] / 2, w - (eg[0] + eg[2]) / 2, h - (eg[1] + eg[3]) / 2])
            return
        if token not in ("r", "c"):
            raise ValueError(f"expected r, c or L at offset {pos-1}")
        if token == parent:
            raise ValueError(f"same-direction {token} split at offset {pos-1}")
        if parent == "c" and not last:
            raise ValueError("stacked rows are only legal in the last column")
        index = code[pos:pos + 1]
        if not index or index not in "0123456789" or code[pos+1:pos+2] != "(":
            raise ValueError(f"invalid RAT index or opening delimiter at offset {pos}")
        pos += 2
        weights = RAT[int(index)]
        axis = 1 if token == "r" else 0
        offset = 0
        end = len(weights) - 1
        for i, weight in enumerate(weights):
            cell = list(box)
            cell[axis] += offset
            cell[axis + 2] = box[axis + 2] * (weight / sum(weights))
            offset += cell[axis + 2]
            if token == "r":
                child_eg = [eg[0], gap if i else eg[1], eg[2], gap if i < end else eg[3]]
            else:
                child_eg = [gap if i else eg[0], eg[1], gap if i < end else eg[2], eg[3]]
            parse(cell, child_eg, token, i == end)
        if code[pos:pos + 1] != ")":
            raise ValueError(f"RAT[{index}] takes {len(weights)} children (offset {pos})")
        pos += 1

    parse(PAGE, [0, 0, 0, 0])
    if pos != len(code):
        raise ValueError(f"trailing frame text at offset {pos}")
    return leaves


def check_box(actual, expected, at):
    require(isinstance(actual, list) and len(actual) == 4 and
            all(type(v) in (int, float) and math.isfinite(v) for v in actual),
            at, "expected four finite coordinates")
    x, y, w, h = actual
    require(w > 0 and h > 0 and x >= -BOX_TOL and y >= -BOX_TOL and
            x+w <= PAGE[2]+BOX_TOL and y+h <= PAGE[3]+BOX_TOL, at,
            f"box {actual} lies outside the 276×400 page or has no area")
    require(all(abs(a-b) <= BOX_TOL for a, b in zip(actual, expected)), at,
            f"box {actual} does not tile the ordered frame slot {list(expected)}")


def z_order(frames, data):
    records = frames["nodes"]
    require(frames.get("page") == {"w": 276, "h": 400}, "frames.page", "expected 276×400")
    if "page" in data.get("reader", {}):
        require(data["reader"]["page"] == frames["page"], "reader.page", "expected 276×400")
    roots = [key for key, record in records.items() if record.get("parent") is None]
    require(len(roots) == 1, "frames.nodes", "expected exactly one root")
    seen = set()

    def visit(key, depth, parent, box):
        at = f"frames.nodes.{key}"
        require(key in records and key not in seen, at, "missing, repeated or cyclic frame node")
        seen.add(key)
        row = records[key]
        require(depth <= 5 and row.get("depth") == depth, at + ".depth",
                f"tree depth {depth}, recorded {row.get('depth')!r}, maximum 5")
        require(row.get("parent") == parent, at + ".parent", f"expected {parent!r}")
        check_box(row.get("box"), box, at + ".box")
        kids = row.get("kids", [])
        if not kids:
            require(row.get("frame") is None, at + ".frame", "a leaf cannot declare a frame")
            return
        try:
            boxes = frame_boxes(row.get("frame"), row.get("gap") or 0)
        except ValueError as error:
            raise Violation(at + ".frame", str(error)) from error
        require(len(kids) == len(boxes), at + ".kids", f"frame has {len(boxes)} leaf slots")
        for child, rect in zip(kids, boxes):
            visit(child, depth+1, key, rect)

    visit(roots[0], 0, None, PAGE)
    require(seen == set(records), "frames.nodes", f"unreachable nodes {sorted(set(records)-seen)}")
    # A route-only reader can choose a subroot. All of its children must still
    # agree with the fixed edition, down to the final ordered leaf.
    root = data["root"]
    pending = [root]
    while pending:
        node = pending.pop()
        key = node["id"]
        require(key in records, key, "reader references an unknown frame node")
        row = records[key]
        check_box(node.get("box"), PAGE if node is root else row["box"], f"reader.{key}.box")
        children = reader_children(node)
        require([c["id"] for c in children] == row.get("kids", []), f"reader.{key}.bands",
                "visible children differ from the frame's ordered cuts")
        pending.extend(children)


def artwork_samples(file):
    import numpy as np
    from PIL import Image
    with Image.open(file) as image:
        require(image.format == "PNG", str(file), "expected a PNG picture")
        rgba = image.convert("RGBA")
        gray = Image.new("L", image.size, "white")
        gray.paste(rgba.convert("L"), mask=rgba.getchannel("A"))
    # Test both a stretched full cut and a re-registered, paper-padded cut.
    ink = gray.point(lambda v: 255 if v < 224 else 0).getbbox()
    content = gray.crop(ink) if ink else gray
    return tuple(np.asarray(im.resize((32, 32), Image.Resampling.LANCZOS), dtype=float)
                 for im in (gray, content))


def clone_mae(first, second):
    import numpy as np
    for a, b in zip(first, second):
        mae = float(np.abs(a - b).mean())
        if mae == 0 or (mae <= 8 and a.std() and b.std() and
                         np.corrcoef(a.ravel(), b.ravel())[0, 1] >= .97):
            return mae
    return None


def panel_pngs(edition, frames, manifest, data):
    """Measure each crop once, falling back to the embedded PNG for panels missing their crop."""
    art = (edition / "illustration").resolve()
    pictures = manifest.get("pictures", {})
    sources, available = {}, set()
    for asset, entry in pictures.items():
        path = (art / entry["file"].replace("\\", "/")).resolve()
        require(path.is_relative_to(art), asset, "artwork path escapes edition")
        if path.is_file():
            sources[str(path.relative_to(edition.resolve()))] = path
            available.add(asset)
    if not pictures:
        for path in sorted((art / "art").glob("*.png")):
            sources[str(path.relative_to(edition.resolve()))] = path
    covered_images = set()
    pending = [data["root"]]
    while pending:
        node = pending.pop()
        panel = frames.get("panels", {}).get(node["id"], {})
        if panel.get("asset") in available:
            covered_images.add(node.get("cell", {}).get("pic"))
        pending.extend(reader_children(node))
    for key, image in data.get("images", {}).items():
        src = image["src"]
        if key not in covered_images and src.startswith("data:image/png;base64,"):
            sources[f"reader.images.{key}"] = src
    return sources


def dead_band(path, source):
    from PIL import Image
    from cut_art import ink_fill

    try:
        if isinstance(source, str):
            source = io.BytesIO(base64.b64decode(source.split(",", 1)[1], validate=True))
        with Image.open(source) as image:
            require(image.format == "PNG", path, "expected a PNG picture")
            fill = ink_fill(image)
    except (OSError, ValueError) as error:
        raise Violation(path, f"dead-band check could not read panel: {error}") from error
    require(fill["widthFill"] and fill["heightFill"], path, "dead-band: blank panel has no visible ink")
    axis = fill["longAxis"]
    if axis:
        share = fill["longAxisFill"]
        reason = f"dead-band: ink spans {share:.1%} of panel {axis} (aspect {fill['ar']:g})"
        require(share >= .30, path, f"{reason}, below 30%")
        if share <= .48:
            return {"invariant": "DeadBand", "path": path, "reason": f"{reason}, in the 30–48% warning range"}


def dedicated(edition, frames, data, manifest):
    records = frames["nodes"]
    panels = frames.get("panels", {})
    require(frames.get("pageMode") == "independent", "frames.pageMode", "expected independent")
    require(data.get("reader", {}).get("pageMode", "independent") == "independent",
            "reader.pageMode", "expected independent")
    reader = {}
    pending = [data["root"]]
    while pending:
        node = pending.pop()
        key = node["id"]
        require(key not in reader, f"reader.{key}", "cut appears on more than one page")
        require(node.get("pageMode") == "independent", f"reader.{key}.pageMode", "expected independent")
        reader[key] = node
        pending.extend(reader_children(node))

    art = (edition / "illustration").resolve()
    pictures = manifest.get("pictures", {})
    samples = lru_cache(maxsize=128)(artwork_samples)
    by_node = {}
    for asset, picture in frames.get("pictures", {}).items():
        by_node.setdefault(picture.get("node"), set()).add(asset)

    def sources(key):
        panel = panels.get(key, {})
        node = reader.get(key, {})
        cell = node.get("cell", {})
        assets = {a for a in (panel.get("asset"), records[key].get("asset"),
                              node.get("asset"), cell.get("asset")) if a}
        images = {cell["pic"]} if cell.get("pic") else set()
        return assets | by_node.get(key, set()), images

    for key, record in records.items():
        require(record.get("pageMode", "independent") == "independent",
                f"frames.{key}.pageMode", "expected independent")
        assets, images = sources(key)
        ancestor = record.get("parent")
        seen = {key}
        while ancestor is not None:
            require(ancestor not in seen and ancestor in records, key, "invalid ancestor chain")
            seen.add(ancestor)
            above, image_ids = sources(ancestor)
            require(not (assets & above or images & image_ids), f"frames.{key}.asset",
                    f"shares an artwork ID with ancestor {ancestor}")
            if ancestor == record.get("parent"):
                for child_asset in sorted(assets & pictures.keys()):
                    for parent_asset in sorted(above & pictures.keys()):
                        paths = [(art / pictures[a]["file"].replace("\\", "/")).resolve()
                                 for a in (child_asset, parent_asset)]
                        require(all(p.is_relative_to(art) for p in paths), key, "artwork path escapes edition")
                        if all(p.is_file() for p in paths):
                            error = clone_mae(*(samples(p) for p in paths))
                            if error is not None:
                                raise Violation(f"frames.{key}.asset", f"{child_asset} duplicates "
                                                f"{parent_asset} (32×32 grayscale MAE {error:.3f}/255)")
            ancestor = records[ancestor].get("parent")


def size_importance(frames, data, script):
    records = frames["nodes"]

    def check_beats(parent, beats):
        for i, beat in enumerate(beats):
            key = f"{parent}/{beat.get('id') or f'beat{i}'}"
            if key in records:
                for source, field in (("grade", "grade"), ("emphasisType", "requestedType")):
                    if source in beat:
                        require(records[key].get(field) == beat[source], f"frames.{key}.{field}",
                                f"script requests {beat[source]!r}")
            check_beats(key, beat.get("beats", []))

    for key, event in script.get("events", {}).items():
        check_beats(f"cut:event:{key}", event.get("beats", []))
    pages = {}
    for key, row in records.items():
        kids = row.get("kids", [])
        require(row.get("grade") in GRADES, f"frames.{key}.grade", "invalid importance grade")
        if not kids:
            continue
        at = f"frames.{key}"
        grades = [GRADES.index(records[kid]["grade"]) for kid in kids]
        areas = [records[kid]["box"][2] * records[kid]["box"][3] for kid in kids]
        for i, area in enumerate(areas):
            for j, other in enumerate(areas):
                require(grades[i] <= grades[j] or area >= other-0.001, at + ".grade",
                        f"{kids[i]} has higher grade but smaller area ({area:g} < {other:g}) than {kids[j]}")
        if row.get("requestedType") is not None:
            require(row["requestedType"] == row.get("emphasisType"), at + ".emphasisType",
                    f"requested {row['requestedType']!r}, found {row.get('emphasisType')!r}")
        # Classify exact partition geometry, before the four-decimal serialization.
        pages[key] = [w*h for _, _, w, h in frame_boxes(row["frame"], row.get("gap") or 0)]

    # Use the dictionary's classifier, including its tie/peak rules. A single
    # batch covers every page; the checker independently parses the frames.
    dictionary = SCRIPT.parents[1] / "assets/cutdict/layout-logic.js"
    js = """
const L = require(process.argv[1]), pages = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const result = Object.fromEntries(Object.entries(pages).map(([key, areas]) => {
    const total = areas.reduce((a,b) => a+b, 0);
    const {type,marks} = L.classify(areas.map(a => a/total));
    const sig = areas.map(a => 12*a/(L.PW*L.PH)).map(u => u<1.6 ? 0 : u<3.4 ? 1 : 2).join('');
    return [key, {emphasisType:type, marks, sig}];
}));
process.stdout.write(JSON.stringify(result));
"""
    run = subprocess.run(["node", "-e", js, str(dictionary)], input=json.dumps(pages),
                         text=True, capture_output=True)
    require(run.returncode == 0, str(dictionary), run.stderr.strip())
    for key, expected in json.loads(run.stdout).items():
        includes(records[key], expected, f"frames.{key}")
    pending = [data["root"]]
    while pending:
        node = pending.pop()
        row = records[node["id"]]
        fields = ["grade"]
        if node.get("requestedType") is not None:
            require(node["requestedType"] == node.get("emphasisType"), f"reader.{node['id']}.requestedType",
                    "reader emphasis disagrees with the requested story emphasis")
        if row.get("kids"):
            fields.extend(("emphasisType", "marks", "sig"))
        includes(node, {field: row[field] for field in fields}, f"reader.{node['id']}")
        pending.extend(reader_children(node))


def tla_jar():
    override = os.environ.get("TLA2TOOLS_JAR")
    mise = Path(os.environ.get("MISE_DATA_DIR") or Path.home() / ".local/share/mise")
    candidates = [override] if override else [
        shutil.which("tla2tools.jar"), mise / "installs/http-tla2tools/1.7.4/tla2tools.jar",
        Path.cwd() / "tla2tools.jar",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file() and is_zipfile(candidate):
            return Path(candidate).resolve()
    raise Violation("TLC", "set TLA2TOOLS_JAR to the TLC2 JAR (TLA+ tools 1.7.4)")


def check_tla(spec_dir=SPEC_DIR):
    with tempfile.TemporaryDirectory(prefix="manga-tlc-") as tmp:
        spec = spec_dir.resolve() / "MangaSplit.tla"
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-cp", str(tla_jar()), "tlc2.TLC",
                              "-workers", "auto", "-metadir", str(Path(tmp) / "states"),
                              "-config", str(spec.with_suffix(".cfg")), str(spec)],
                             capture_output=True, text=True, cwd=tmp)
    log = run.stdout + run.stderr
    if run.returncode or "Model checking completed. No error has been found." not in log:
        raise Violation("TLC", log.strip())
    counts = re.search(r"(\d+) states generated, (\d+) distinct states found, (\d+) states left on queue", log)
    require(counts and counts[3] == "0", "TLC", "incomplete state exploration")
    return dict(version=log.splitlines()[0], generated=int(counts[1]), distinct=int(counts[2]), queued=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", type=Path, required=True)
    parser.add_argument("--check-tla", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    edition = args.edition
    failures, warnings = [], []
    result = {"failures": failures, "warnings": warnings}

    def check(name, func, *params):
        try:
            return func(*params)
        except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError,
                ImportError, RecursionError, OverflowError) as error:
            failures.append({"invariant": name, "path": getattr(error, "path", name), "reason": str(error)})

    metro = check("Input", read_json, edition / "development-metro.json")
    frames = check("Input", read_json, edition / "illustration/frames.json")
    script = check("Input", read_json, edition / "script.json")
    data = check("Input", comic_data, edition)
    manifest_file = edition / "illustration/art/manifest.json"
    manifest = check("Input", read_json, manifest_file) if manifest_file.exists() else {}
    if not failures:
        check("MetroLossless", metro_lossless, metro, data)
        check("DedicatedReplacement", dedicated, edition, frames, data, manifest)
        check("ZOrderPreserved", z_order, frames, data)
        check("SizeMatchesImportance", size_importance, frames, data, script)
        sources = check("DeadBand", panel_pngs, edition, frames, manifest, data) or {}
        for path, source in sources.items():
            warning = check("DeadBand", dead_band, path, source)
            if warning:
                warnings.append(warning)
    if args.check_tla:
        result["tlc"] = check("TLC", check_tla)
    result["ok"] = not failures
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        for error in failures:
            print("{invariant} [{path}] {reason}".format(**error))
        for warning in warnings:
            print("WARN {invariant} [{path}] {reason}".format(**warning))
        if result.get("tlc"):
            print("TLC passed ({distinct} distinct states, {queued} queued)".format(**result["tlc"]))
        if not failures:
            print("Edition invariants passed.")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
