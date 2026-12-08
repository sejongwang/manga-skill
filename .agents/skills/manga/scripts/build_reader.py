"""Publish one offline, zoomable comic from a finished edition."""

import argparse
import base64
import html
import io
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from artwork import Drawing, choose_frames, drawn_for, drawn_nodes, inputs, kept_layout, layout_fingerprint
from comic_lib import SKILL, load_json, write_json_atomically
from frame_tree import frame_tree, panel_entries, scene_key, text_of, walk

ASSETS = SKILL / "assets" / "reader"
TEMPLATE_FIELD = re.compile(r"\{\{(lang|title|css|data|js)\}\}")


def edition_frames(plan, script, script_sha, art, *, metro=None, rebuild=False, edition=None):
    path = art / "frames.json" if art is not None else None
    cached = load_json(path) if path and path.is_file() else {}
    tree = frame_tree(plan, script, metro)
    lettering = cached.get("lettering", "overlay")
    fingerprint = layout_fingerprint(tree, script, script_sha, script["input"]["plan"]["sha256"], lettering)
    if kept_layout(cached, fingerprint, Drawing(edition, script, script_sha, tree), lettering, rebuild=rebuild):
        frames = cached
    else:
        frames = choose_frames(tree)
        frames["layoutFingerprint"] = fingerprint
        if "lettering" in cached:
            frames["lettering"] = cached["lettering"]
    frames["panels"] = panel_entries({node["id"]: node for node in walk(tree)}, frames["nodes"])
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json_atomically(path, frames)
    return frames


def source_card(source_id, source):
    url = source.get("url")
    if url:
        try:
            parsed = urlsplit(url)
            if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None:
                url = None
        except ValueError:
            url = None
    excerpt = source.get("excerpt")
    if excerpt and excerpt.lstrip().startswith("{"):
        try:
            record = json.loads(excerpt)
            excerpt = record.get("body") or record.get("summary")
        except (ValueError, AttributeError):
            excerpt = None
    return {
        "title": source.get("label") or source_id,
        "excerpt": excerpt,
        "locator": source.get("locator"),
        "kind": source.get("kind"),
        "time": source.get("time"),
        "url": url,
    }


def resolve_claims(refs, metro):
    """(ID, claim) for each reference that names a claim with text: a metro claim ID or an inline claim."""
    rows = []
    for ref in refs:
        if isinstance(ref, dict):
            cid, claim = ref.get("id"), ref
        else:
            cid, claim = ref, metro.get("claims", {}).get(ref)
        if isinstance(claim, str):
            claim = {"text": claim}
        if claim and claim.get("text"):
            rows.append((cid, claim))
    return rows


def get_details(panel, event, metro):
    """The evidence dialog of a cut. The sources and claims the cut cites itself come before its station's, so the
    scenes of one station open on their own evidence."""
    fields = panel.get("details") or {}
    unknown = fields.get("unknown") or event.get("unknown")
    facts = panel.get("facts", [])
    direct = [fact.removeprefix("source:") for fact in facts if fact.startswith("source:")]
    own = resolve_claims([fact.removeprefix("claim:") for fact in facts if fact.startswith("claim:")], metro)
    station = resolve_claims(event.get("claims", []), metro)
    evidence = direct + [card["source"] for card in fields.get("cards", [])]
    evidence += [key for _, claim in own for key in claim.get("evidence", [])] + event.get("evidence", [])
    evidence += [key for _, claim in station for key in claim.get("evidence", [])]
    claims, seen = [], set()
    for cid, claim in own + station:
        if cid is None or cid not in seen:
            seen.add(cid)
            claims.append({"id": cid, "level": claim.get("level"), "text": claim["text"]})
    unique = {}
    for key in dict.fromkeys(evidence):
        if key in metro.get("sources", {}):
            source = metro["sources"][key]
            card = source_card(key, source)
            location = card["url"] or card["locator"] or card["title"]
            unique.setdefault((location, source.get("excerpt")), card)
    details = {"unknown": unknown, "cards": list(unique.values())}
    detail, summary = event.get("detail"), event.get("summary")
    if isinstance(detail, str) and detail.strip():
        details["detail"] = detail
    if isinstance(summary, str) and summary.strip() and summary not in (detail, panel.get("caption")):
        details["summary"] = summary
    if claims:
        details["claims"] = claims
    return details if any(details.values()) else None


def art_band(entry, w, h, letters, talk):
    """The lettering band the picture was drawn around: stored at ingest, else recovered from the drawn aspect.

    The band is not recomputed from the text, so a later change to the estimate cannot squeeze an imported drawing."""
    if entry.get("band"):
        side, share = entry["band"]
        return side, share
    aspect = entry.get("expectedAspect")
    if aspect:
        share = 1 - w / aspect / h
        return "top", round(min(.58, share), 4) if share > .005 else 0
    from art_sheets import lettering_band
    return lettering_band(w, h, letters, talk)


def load_art(art, manifest, key, integrated):
    entry = manifest["pictures"].get(key)
    if not entry:
        return None
    # A manifest written on Windows before paths were stored with "/" may hold "\\".
    file = (art / entry["file"].replace("\\", "/")).resolve()
    if not file.is_relative_to(art.resolve()):
        raise ValueError(f"Artwork path for {key} escapes its edition.")
    if not file.is_file():
        return None
    from PIL import Image

    with Image.open(file) as picture:
        if picture.format != "PNG":
            raise ValueError(f"Artwork for {key} is not a PNG.")
        picture = picture.convert("RGB")
    from cut_art import clean, clear_halo

    # Art cut before the halo rule still carries the guide's pale pink line near its edges.
    pixels = clean(picture, (0, 0, *picture.size)) if integrated and not entry.get("cleanPaper") else clear_halo(picture)
    return Image.fromarray(pixels), entry


def plot_art(source, width, height):
    from cut_art import panel_canvas

    picture, entry = source
    ratio = width / height
    close_to_slot = abs(picture.width - picture.height * ratio) <= 1 + ratio
    if close_to_slot:
        canvas, anchors = picture, entry.get("heads", [])
    else:
        scale = max(picture.size) / max(width, height)
        size = max(1, round(width * scale)), max(1, round(height * scale))
        canvas, anchors = panel_canvas(picture, size, entry.get("heads", []))
    buffer = io.BytesIO()
    canvas.save(buffer, format="PNG")
    result = {"src": "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii"),
              "w": canvas.width, "h": canvas.height}
    speakers = entry.get("speakers", [])
    if len(speakers) == len(anchors):
        result["headAnchors"] = dict(zip(speakers, anchors))
    return result


def frame_scope(records, panels, root):
    if root not in records:
        raise ValueError(f"No fixed frame for {root!r}.")
    if root not in panels:
        raise ValueError("Prepare the illustration again to export reader panels.")
    queue, visible = [root], set()
    while queue:
        node_id = queue.pop()
        if node_id in visible:
            raise ValueError(f"The frame tree contains a repeated node: {node_id}")
        visible.add(node_id)
        queue.extend(records[node_id].get("kids", []))
    return visible


def asset_row(key, script):
    parent, _, last = key.rpartition("/")
    if last == "cover" and parent in script.get("covers", {}):
        return script["covers"][parent]
    event, *scenes = key.split("/")
    row = script["events"].get(event, {})
    if scenes == ["face"]:
        return row.get("face") or {}
    for name in scenes:
        row = next((beat for i, beat in enumerate(row.get("beats", [])) if scene_key(beat, i) == name), {})
    return row


def describe_asset(row, integrated):
    cue = (row.get("visual") or {}).get("readWithoutCaption") or row.get("pic")
    words = [row.get("tag"), row.get("cap"), *(line["say"] for line in row.get("lines", []))] if integrated else []
    words += [mark["text"] for mark in row.get("marks", [])] or row.get("labels", [])
    return " ".join(part for part in [cue, *words] if part)


def metro_payload(metro, script):
    payload = dict(metro)
    for key in ("mode", "depthProfile", "leafGrain", "questions"):
        default = "history" if key == "mode" else [] if key == "questions" else None
        payload.setdefault(key, script.get(key, default))
    transfers = metro.get("transfers", {})
    if isinstance(transfers, dict):
        transfers = [dict(record, station=station) for station, record in transfers.items()]
    payload["transfers"] = transfers
    coverage = dict(metro.get("coverage", {}))
    if payload["mode"] == "design" and metro.get("revision", {}).get("head"):
        coverage.setdefault("revision", metro["revision"]["head"])
    if "window" in metro:
        coverage.setdefault("window", metro["window"])
    payload["coverage"] = coverage
    payload.setdefault("claims", {})
    payload.setdefault("unknowns", [{"id": key, "text": event["unknown"]} for key, event in metro["events"].items()
                                   if event.get("unknown")])
    return payload


def reader_data(plan, metro, script, frames, manifest, art, root):
    records, panels = frames["nodes"], frames["panels"]
    scope = frame_scope(records, panels, root)
    page_mode = frames.get("pageMode")
    left, top, width, height = records[root]["box"]
    # A scoped in-place export translates the selected world rectangle to the origin.
    # Its scale and every descendant's gutters stay identical to the full edition.
    if page_mode == "independent":
        left, top = 0, 0
        width, height = records[root].get("stage", [276, 400])
    routes = {route["id"]: route for route in metro["routes"]}
    images, sources, variants, missing = {}, {}, {}, set()
    integrated = manifest.get("lettering", frames.get("lettering", "overlay")) == "integrated"
    design = metro.get("mode", script.get("mode")) == "design"
    revision = metro.get("revision") or {}
    snapshot = revision.get("head") if design else None

    # Map every shared station's home cut to the sibling cuts in other routes that connect to it,
    # so both ends of a connection show they are the same station rather than an empty transfer card.
    reverse_links = {}
    for cid in scope:
        p = panels.get(cid) or {}
        if p.get("kind") != "link":
            continue
        dst = p.get("goto")
        if dst not in scope:
            continue
        src_owner = plan["nodes"].get(cid.partition("/")[0], {})
        src_route = routes.get(src_owner.get("route"), {})
        if src_route.get("title"):
            entries = reverse_links.setdefault(dst, [])
            if not any(item["goto"] == cid for item in entries):
                entries.append({"route": src_route["title"], "goto": cid})

    def raw_art(source):
        picture, entry = source
        buffer = io.BytesIO()
        picture.save(buffer, format="PNG")
        result = {"src": "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii"),
                  "w": picture.width, "h": picture.height}
        speakers, anchors = entry.get("speakers", []), entry.get("heads", [])
        if len(speakers) == len(anchors):
            result["headAnchors"] = dict(zip(speakers, anchors))
        return result

    def transfer(target, head, route):
        """Where a connected cut leads: the destination's route, what waits there, and that route's question when it
        is not the question of the route the cut sits on. Empty when the destination is not a planned cut."""
        destination = plan["nodes"].get(target)
        if not destination:
            return {}
        home = routes.get(destination.get("route"), {})
        summary = (panels.get(target) or {}).get("caption") or metro["events"].get(destination.get("event"), {}).get("summary")
        question = home.get("question")
        out = {"linkKind": "transfer", "linkRoute": home.get("title"),
               "linkSummary": summary if summary != head else None,
               "linkQuestion": question if question != route.get("question") else None}
        if home.get("title") and target in scope:
            out["links"] = [{"route": home["title"], "goto": target}]
        return out

    def build(node_id, inherited=None, head_inherited=None):
        panel = panels[node_id]
        record = records[node_id]
        x, y, w, h = record["box"]
        plan_node = plan["nodes"].get(node_id, {})
        event = metro["events"].get(plan_node.get("event"), {})
        owner_id, _, beat_path = node_id.partition("/")
        owner = plan["nodes"].get(owner_id, {})
        route = routes.get(owner.get("route"), {})
        station = owner.get("event")
        legs = [leg for leg in route.get("legs", []) if not station or station in (leg["from"], leg["to"])]
        owner_event = metro["events"].get(station, {})
        if beat_path:
            # A scene of a station is named by its own caption or its station, never by the route around it.
            head = (panel.get("head") or event.get("title") or panel.get("caption") or owner_event.get("title")
                    or head_inherited or route.get("title") or metro["repository"])
        else:
            head = panel.get("head") or event.get("title") or route.get("title") or head_inherited or metro["repository"]
        target_panel, target_event = {}, {}
        if panel.get("kind") == "link":
            # A connected cut displays its station's own face (title, caption, tag, details, art) with a connection chip.
            target_id = panel.get("goto")
            destination = plan["nodes"].get(target_id, {})
            target_panel = panels.get(target_id, {})
            target_event = metro["events"].get(destination.get("event"), {})
            head = target_event.get("title") or head
        body = panel.get("caption") or target_panel.get("caption") or event.get("summary") or target_event.get("summary")
        if not body and plan_node:
            body = text_of(plan_node, "body", script)
        details = get_details(panel, event or owner_event, metro)
        if not details and target_panel:
            details = get_details(target_panel, target_event, metro)
        if details and snapshot and not any(snapshot in (card.get("locator") or "") and not card.get("url")
                                            for card in details["cards"]):
            details["cards"].append({"title": "검토한 리비전" if script.get("lang") == "ko" else "Examined revision",
                                     "locator": snapshot})
        details = details or inherited
        if details and inherited and not details["unknown"]:
            details = dict(details, unknown=inherited["unknown"])
        tag = panel.get("tag")
        if not tag and target_panel.get("tag"):
            candidate_tag = str(target_panel.get("tag")).strip()
            # Keep authored absolute dates (e.g. "Nov 9", "Oct 3 03:11") on connected cuts,
            # but never carry a relative time-gap tag (e.g. "3시간 뒤", "The next day:") from another route.
            if not re.fullmatch(r"(The next day:|\d+\s+(?:hours?|days?|weeks?)\s+later:|다음 날|\d+\s*(?:시간|일|주)\s*뒤)", candidate_tag):
                tag = target_panel.get("tag")
        if tag and station and beat_path:
            # Older cached frames copied the station's time gap into its opening beat.
            tag = asset_row(f"{station}/{beat_path}", script).get("tag")
        link_cap_override = (script.get("linkCaps") or {}).get(node_id, {}).get("cap") if panel.get("kind") == "link" else None
        cap = link_cap_override or panel.get("caption") or target_panel.get("caption")
        if panel.get("kind") == "link" and not link_cap_override and not panel.get("caption") and target_panel.get("caption"):
            from art_sheets import estimated_band_share
            stage_w, stage_h = record["stageBox"][2:] if page_mode == "in-place" and "stageBox" in record else (w, h)
            if estimated_band_share(stage_w, stage_h, [tag, cap], has_badge=bool(record.get("kids"))) > 0.58:
                cap = head
                if estimated_band_share(stage_w, stage_h, [tag, cap], has_badge=bool(record.get("kids"))) > 0.58:
                    tag = None
        entry = {
            "head": head, "body": body, "tag": tag, "cap": cap,
            "text": panel.get("text"), "details": details,
            "routeQuestion": route.get("question"), "legs": legs,
            "question": panel.get("question") or plan_node.get("question"),
        }
        if panel.get("standIn") or (body and not panel.get("caption")):
            # What the cut letters stands in for a missing caption: a cover's question, or its station's summary.
            entry["spare"] = True
        kind = panel.get("kind", "event")
        if kind in ("pic", "talk"):
            if node_id in plan["nodes"]:
                entry["beat"] = kind
                kind = "event" if integrated else "beat" if kind == "talk" else "event"
            else:
                entry["beat"] = kind
                kind = "beat"
        elif kind == "text":
            entry["beat"] = kind
            kind = "beat"
        elif kind == "link":
            entry.update(transfer(panel.get("goto"), head, route))
        elif kind == "route":
            entry["stops"] = [
                {"time": metro["events"][station_id].get("time"),
                 "label": metro["events"][station_id].get("label") or metro["events"][station_id].get("title")}
                for station_id in route.get("stops", []) if station_id in metro["events"]
            ]
        elif kind == "chapter":
            entry["routes"] = [
                {"title": routes[route_id].get("title"), "question": routes[route_id].get("question")}
                for route_id in plan_node.get("routes", []) if route_id in routes
            ]
        elif kind == "scene":
            entry["rows"] = []
            for element in plan_node.get("elements", []):
                if element.get("kind") != "row":
                    continue
                station = metro["events"].get(element.get("event"), {})
                text = station.get("title") or (element.get("text") or {}).get("text")
                if text:
                    goto = element.get("goto")
                    if isinstance(goto, list):
                        goto = next((item for item in goto if item in scope), None)
                    else:
                        goto = goto if goto in scope else None
                    entry["rows"].append({"text": text, "goto": goto})
        if kind != "link" and node_id in reverse_links:
            entry["links"] = reverse_links[node_id]
        show_art = not panel.get("reuse") and (node_id != root or not record.get("kids"))
        borrowed_asset = target_panel.get("asset") if kind == "link" and not panel.get("asset") else None
        asset = (panel.get("asset") or borrowed_asset) if show_art else None
        dialogue = panel.get("dialogue", [])
        if asset:
            if asset not in sources:
                sources[asset] = load_art(art, manifest, asset, integrated)
            source = sources[asset]
            if source:
                row = asset_row(asset, script)
                art_w, art_h = record["stageBox"][2:] if page_mode == "in-place" else (w, h)
                aw, ah = art_w, art_h
                cover = node_id in script.get("covers", {})
                baked = integrated and (not cover or source[1].get("bakedCoverText", False))
                if not baked:
                    if borrowed_asset:
                        from art_sheets import lettering_band
                        letters = [line for line in (tag, cap) if line]
                        side, share = lettering_band(art_w, art_h, letters, False)
                    else:
                        side, share = art_band(manifest["pictures"][asset], art_w, art_h, panel.get("letters", []), bool(dialogue))
                    # A pre-D001 cover has a full-frame drawing and no printed heading or caption.
                    if cover and (integrated or not share):
                        from art_sheets import lettering_band
                        side, share = lettering_band(art_w, art_h, panel.get("letters", []), bool(dialogue))
                    entry.update(side=side, letter=share)
                    if side == "left":
                        aw *= 1 - share
                    else:
                        ah *= 1 - share
                if borrowed_asset:
                    # Reuse the clean unpadded illustration directly; SVG meet preserves aspect without dead bands.
                    variant = (asset, "raw")
                    if variant not in variants:
                        image_key = f"image-{len(images)}"
                        images[image_key] = raw_art(source)
                        variants[variant] = image_key
                else:
                    variant = (asset, aw, ah)
                    if variant not in variants:
                        image_key = f"image-{len(images)}"
                        images[image_key] = plot_art(source, aw, ah)
                        variants[variant] = image_key
                entry.update(pic=variants[variant], baked=baked, alt=describe_asset(row, baked) or head)
            elif not borrowed_asset:
                missing.add(asset)
        if dialogue:
            cast_route = script.get("covers", {}).get(node_id, {}).get("route") or owner.get("route")
            cast = script["stages"].get(cast_route, {}).get("cast", [])
            order = {actor["id"]: index for index, actor in enumerate(cast)}
            entry["lines"] = [{"id": line["who"], "who": order.get(line["who"], position), "say": line["say"]}
                              for position, line in enumerate(dialogue)]
            entry["beat"] = "talk"
        if kind == "beat" and not entry.get("cap") and not entry.get("pic"):
            entry["cap"] = body or head
        box = [round(x - left, 4), round(y - top, 4), w, h]
        if node_id == root and page_mode == "independent":
            box = [0, 0, width, height]
        node = {"id": node_id, "kind": kind, "box": box, "stage": record.get("stage", [276, 400]), "cell": entry,
                "grade": record.get("grade", panel.get("grade", owner.get("grade", "medium"))),
                "emphasisType": record.get("emphasisType", panel.get("emphasisType")),
                "marks": record.get("marks", []), "sig": record.get("sig"), "pageMode": page_mode,
                "routeQuestion": entry["routeQuestion"], "legs": legs, "question": entry["question"]}
        if page_mode == "in-place":
            node["stageBox"] = record["stageBox"]
            if "gap" in record:
                node.update(gap=record["gap"], localGap=record["localGap"])
        children = [build(child, details, head) for child in record.get("kids", [])]
        if children:
            node["bands"] = [children]
        target = panel.get("goto")
        if target in scope:
            node["goto"] = target
        return node

    tree = build(root)
    root_plan = plan["nodes"].get(root, {})
    route = routes.get(root_plan.get("route"), {})
    title = route.get("title") if root_plan.get("kind") == "route" else None
    head = revision.get("head")
    base = revision.get("baseExclusive")
    suffix = f"  ·  {base[:12]} → {head[:12]}" if base and head else f"  ·  {head[:12]}" if head else ""
    window = metro.get("window") or {}
    if design:
        label = "설계 지도" if script.get("lang") == "ko" else "Architecture"
        subtitle = f"{metro['repository']} · {label}"
    elif window.get("from") and window.get("through"):
        dates = f"{window['from']} – {window['through']}"
        subtitle = "  ·  ".join((metro["repository"], f"{dates} {window.get('zone', '')}".rstrip()))
    else:
        subtitle = metro["repository"] + suffix
    return {
        "metro": metro_payload(metro, script),
        "lang": script.get("lang", "en"),
        "title": title or tree["cell"]["head"],
        "subtitle": subtitle,
        "pageMode": page_mode,
        "reader": {"pageMode": page_mode, "page": {"w": width, "h": height},
                   "maxDepth": max(1, max(records[key]["depth"] - records[root]["depth"] for key in scope))},
        "root": tree,
        "images": images,
        "lettering": "integrated" if integrated else "overlay",
        "strings": load_json(ASSETS / ("strings.ko.json" if script.get("lang") == "ko" else "strings.json")),
    }, sorted(missing)


def build_reader(edition, out, art=None, root=None, *, require_art=False, rebuild_frames=False):
    script, plan, script_sha = inputs(edition)
    metro = load_json(edition / "development-metro.json")
    art = art if art is not None else edition / "illustration"
    manifest_path = art / "art" / "manifest.json"
    manifest = load_json(manifest_path) if manifest_path.is_file() else {"pictures": {}}
    frames_path = art / "frames.json"
    nodes = drawn_nodes(load_json(frames_path)) if frames_path.is_file() else None
    if manifest_path.is_file() and not drawn_for(manifest, Drawing(edition, script, script_sha), nodes):
        raise ValueError("The artwork was generated for a different script.")
    frames = edition_frames(plan, script, script_sha, art, metro=metro, rebuild=rebuild_frames, edition=edition)
    data, missing = reader_data(plan, metro, script, frames, manifest, art, root or plan["root"])
    if require_art and missing:
        raise ValueError(f"Missing artwork for {len(missing)} pictures: {', '.join(missing)}")
    css = (ASSETS / "reader.css").read_text(encoding="utf-8")
    if data["lettering"] == "overlay":
        font = base64.b64encode((ASSETS / "gaegu-bold.woff2").read_bytes()).decode("ascii")
        css += ("\n@font-face{font-family:Gaegu;font-weight:700;"
                f'src:url("data:font/woff2;base64,{font}") format("woff2");font-display:swap}}')
    values = {
        "lang": html.escape(data["lang"], quote=True),
        "title": html.escape(data["title"]),
        "css": css,
        "js": (ASSETS / "reader.js").read_text(encoding="utf-8"),
        "data": json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c"),
    }
    template = (ASSETS / "reader.html").read_text(encoding="utf-8")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(TEMPLATE_FIELD.sub(lambda match: values[match[1]], template), encoding="utf-8", newline="\n")
    return missing, frames["warnings"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", required=True, type=Path)
    parser.add_argument("--art", type=Path, help="Illustration folder holding the fixed frames and artwork")
    parser.add_argument("--out", type=Path, help="Offline HTML file (default: EDITION/reader/index.html)")
    parser.add_argument("--root", help="Start at a route or chapter while keeping its fixed frame")
    parser.add_argument("--require-art", action="store_true",
                        help="Build only if every planned picture in the selected reader has artwork")
    parser.add_argument("--rebuild-frames", action="store_true", help="Recompute the edition's fixed frames")
    args = parser.parse_args()
    out = args.out or args.edition / "reader" / "index.html"
    try:
        missing, warnings = build_reader(args.edition, out, args.art, args.root,
                                         require_art=args.require_art, rebuild_frames=args.rebuild_frames)
    except (OSError, ValueError, KeyError) as error:
        print(f"reader: {error}", file=sys.stderr)
        return 2
    print(f"Reader: {out}")
    for warning in warnings:
        print(f"Frame warning: {warning['id']}: {warning['note']}")
    if missing:
        print(f"{len(missing)} pictures use script text while artwork is missing: {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
