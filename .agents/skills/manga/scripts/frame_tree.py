"""Connect the storyboard's plot and evidence to the cut dictionary."""

def cell(node_id, grade, *, kind="structure", picture=None, letters=None, reuse=None):
    return {"id": node_id, "grade": grade, "kind": kind, "picture": picture,
            "letters": letters or [], "reuse": reuse}


def text_of(node, slot, script):
    authored = script["texts"].get(f"{node['id']}#{slot}")
    if authored:
        return authored["text"]
    return next((item.get("text") for item in node["texts"] if item["slot"] == slot), None)


def picture(asset, route, row, stage, avoid=()):
    actors = {line["who"] for line in row.get("lines", [])}
    return {
        "id": asset,
        "route": route,
        "kind": "talk" if actors else "pic",
        "direction": row["pic"],
        "visual": row.get("visual") or {},
        "avoid": list(avoid),
        "marks": row.get("marks", []),
        "labels": row.get("labels", []),
        "speakers": [member["id"] for member in stage["cast"] if member["id"] in actors],
    }


def event_cell(node, nodes, script):
    event_id = node["event"]
    event = script["events"][event_id]
    route = event["route"]
    stage = script["stages"][route]
    face, face_asset = event["face"], f"{event_id}/face"
    face_kind = "talk" if face.get("lines") else "pic"
    lead_tag = (event.get("lead") or {}).get("tag")
    # A visual-first face uses the event title as navigation metadata. The caption and art carry the page.
    head = text_of(node, "head", script)
    face_tag = face.get("tag")
    if not face_tag and (face.get("visual") or {}).get("kind") != "timeline":
        face_tag = lead_tag
    caption = face.get("cap")
    if script.get("writing") != "visual-first" and not caption:
        caption = text_of(node, "body", script)
    letters = [face_tag, caption]
    letters += [line["say"] for line in face.get("lines", [])]
    if script.get("writing") != "visual-first":
        letters += [head]
    out = cell(node["id"], node["grade"], kind=face_kind,
               picture=picture(face_asset, route, face, stage, event.get("avoid", ())), letters=letters)
    out["head"] = head
    out["dialogue"] = face.get("lines", [])
    out["tag"] = face_tag
    out["caption"] = caption
    parts = {nodes[key]["part"]: nodes[key] for key in node["children"]}
    story_grade = parts.get("story", {}).get("grade", "medium")
    featured = event.get("featuredBeat")
    scenes = event["beats"]
    beats = []
    for i, beat in enumerate(scenes if len(scenes) >= 2 else []):
        name = f"beat{i}"
        visual = picture(f"{event_id}/{name}", route, beat, stage, event.get("avoid", ())) if "pic" in beat else None
        tag = beat.get("tag") or (lead_tag if i == 0 else None)
        dialogue, caption = beat.get("lines", []), beat.get("cap")
        lettering = [tag, caption, *(line["say"] for line in dialogue)]
        if beat["kind"] == "text":
            lettering += [beat["text"], beat.get("why")]
        grade = "large" if featured == i + 1 else "medium" if featured else story_grade
        beat_cell = cell(f"{node['id']}/{name}", grade, kind=beat["kind"], picture=visual,
                         letters=lettering)
        beat_cell.update(dialogue=dialogue, tag=tag, caption=caption, text=beat.get("text"), why=beat.get("why"))
        beat_cell["facts"] = beat.get("facts", [])
        beats.append(beat_cell)

    unknown = text_of(parts.get("unknown") or node, "unknown", script)
    cards = (parts.get("evidence") or node)["cards"]
    details = {"unknown": unknown, "cards": cards}
    out["details"] = details
    return dict(out, bands=[beats], bandGrades=[story_grade])


def frame_tree(plan, script):
    nodes = plan["nodes"]

    def visit(node_id):
        node = nodes[node_id]
        if node["kind"] == "event":
            event = script["events"].get(node["event"], {})
            if event.get("face"):
                return event_cell(node, nodes, script)
            return cell(node_id, node["grade"], kind="event")
        bands, grades = [], []
        for child_id in node["children"]:
            child = nodes[child_id]
            member_ids = child["children"] if child["kind"] == "group" and child["children"] else [child_id]
            bands.append([visit(member) for member in member_ids])
            grades.append(child["grade"])
        cover = script.get("covers", {}).get(node_id)
        art = None
        if cover and "pic" in cover:
            route = cover["route"]
            avoid = dict.fromkeys(item for event in script["events"].values() if event["route"] == route
                                  for item in event.get("avoid", []))
            art = picture(f"{node_id}/cover", route, cover, script["stages"][route], avoid)
        result = cell(node_id, node["grade"], kind=node["kind"], picture=art,
                      reuse=cover.get("use") if cover else None)
        result["head"] = text_of(node, "head", script)
        # A cover's drawing replaces the body text; its title is still lettered above the drawing.
        result["letters"] = [result["head"]] if cover else [result["head"], text_of(node, "body", script)]
        result.update(bands=bands, bandGrades=grades, goto=node.get("goto"))
        return result

    return visit(plan["root"])


def walk(tree):
    yield tree
    for band in tree.get("bands", []):
        for child in band:
            yield from walk(child)


def panel_entries(by_id, nodes):
    """Expose the fixed nodes' artwork, lettering and source affordances."""
    assets = {node["picture"]["id"]: node["picture"] for node in by_id.values() if node["picture"]}
    entries = {}
    for node_id in nodes:
        node = by_id[node_id]
        asset = node["picture"]["id"] if node["picture"] else node["reuse"]
        art = assets.get(asset, {})
        entry = {key: node[key] for key in ("kind", "letters", "head", "tag", "caption", "dialogue",
                                             "text", "why", "details", "facts", "goto") if node.get(key)}
        if asset:
            entry.update(asset=asset, marks=art.get("marks", []), labels=art.get("labels", []))
        if node["reuse"]:
            entry["reuse"] = True
        entries[node_id] = entry
    return entries
