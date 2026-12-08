"""Connect the storyboard's plot and evidence to the cut dictionary."""

MAX_DEPTH = 5


def scene_key(beat, index):
    return beat.get("id") or f"beat{index}"


def scene_rows(beats, at):
    """Walk every authored beat, reporting its location in the script."""
    for index, beat in enumerate(beats):
        path = f"{at}.beats[{index}]"
        yield path, beat
        yield from scene_rows(beat.get("beats", []), path)


def scene_problems(beats, path, parent_depth, *, event_face=False, legacy=False):
    if len(beats) not in (0, 2, 3) and not (legacy and event_face and len(beats) == 1):
        yield f"{path}.beats: use two or three ordered scenes for a split, or no expansion"
    if beats and parent_depth >= MAX_DEPTH:
        yield f"{path}.beats: page depth exceeds maximum {MAX_DEPTH}"
        return
    seen = {"face"} if event_face else set()
    for index, beat in enumerate(beats):
        key = scene_key(beat, index)
        if key in seen:
            yield f"{path}.beats[{index}].id: duplicate scene ID {key!r}"
        seen.add(key)
        yield from scene_problems(beat.get("beats") or [], f"{path}.beats[{index}]", parent_depth + 1)


def child_bands(node, nodes):
    for child_id in node["children"]:
        child = nodes[child_id]
        members = child["children"] if child["kind"] == "group" and child["children"] else [child_id]
        yield "small" if child["kind"] == "link" else child["grade"], members


def event_page_depths(plan):
    """Depth in the published tree, where a placement group occupies a band on its parent's page."""
    result = {}
    pending = [(plan["root"], 0)]
    while pending:
        node_id, depth = pending.pop()
        node = plan["nodes"][node_id]
        if node["kind"] == "event":
            result[node["event"]] = depth
        else:
            pending.extend((kid, depth + 1) for _, members in child_bands(node, plan["nodes"]) for kid in members)
    return result


def cell(node_id, grade, *, kind="structure", picture=None, letters=None, reuse=None, prefer_shape="any"):
    return {"id": node_id, "grade": grade, "kind": kind, "picture": picture,
            "letters": letters or [], "reuse": reuse, "preferShape": prefer_shape}


def heft(node):
    """How much a cut holds: the cuts nested in it, then the facts, lines and source cards it cites."""
    cited = node.get("facts") or [], node.get("dialogue") or [], (node.get("details") or {}).get("cards") or []
    return sum(1 for _ in walk(node)) - 1, sum(map(len, cited))


def separate_tie(kids, authored, requested, *, prefer_last):
    """Give the heaviest of equally graded siblings the focus, so a page never splits into equal halves by accident.

    Siblings keep their grades when they already differ, when every content cut's grade was written in the script,
    or when the parent requests an emphasis type (the dictionary then places the weight, and `flat` keeps them
    equal). A navigation link stays small. Equal heft goes to the last scene of a station or the first cut of a
    page. A changed cut keeps the grade it shared as `tiedGrade`, so the frame chooser draws the focus larger by the
    smallest step a frame allows rather than by a full grade. Every unwritten sibling the tie was settled among is
    marked `inTie`, since heft alone decides which of them changes."""
    content = [kid for kid in kids if kid["kind"] != "link"]
    free = [kid for kid in content if kid["id"] not in authored]
    if requested is not None or len(content) < 2 or len({kid["grade"] for kid in content}) > 1 or not free:
        return
    for kid in free:
        kid["inTie"] = True
    focal = max(range(len(free)), key=lambda i: (*heft(free[i]), i if prefer_last else -i))
    changed = [free[focal]] if free[focal]["grade"] != "large" else [kid for i, kid in enumerate(free) if i != focal]
    for kid in changed:
        kid["tiedGrade"] = kid["grade"]
        kid["grade"] = "large" if kid is free[focal] else "medium"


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


def event_cell(node, nodes, script, route_info):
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
    out = cell(node["id"], event.get("grade", node["grade"]), kind=face_kind,
               picture=picture(face_asset, route, face, stage, event.get("avoid", ())), letters=letters,
               prefer_shape=face.get("preferShape", "any"))
    out["head"] = head
    out["dialogue"] = face.get("lines", [])
    out["tag"] = face_tag
    out["caption"] = caption
    parts = {nodes[key]["part"]: nodes[key] for key in node["children"]}
    story_grade = parts.get("story", {}).get("grade", "medium")
    featured = event.get("featuredBeat")
    def scene(beat, node_id, asset, grade):
        visual = picture(asset, route, beat, stage, event.get("avoid", ())) if "pic" in beat else None
        tag = beat.get("tag")
        dialogue, caption = beat.get("lines", []), beat.get("cap")
        lettering = [tag, caption, *(line["say"] for line in dialogue)]
        if beat["kind"] == "text":
            lettering += [beat["text"], beat.get("why")]
        beat_cell = cell(node_id, beat.get("grade", grade), kind=beat["kind"], picture=visual, letters=lettering,
                         prefer_shape=beat.get("preferShape", "any"))
        beat_cell.update(route_info)
        for field in ("question", "emphasisType"):
            if field in beat:
                beat_cell[field] = beat[field]
        beat_cell.update(dialogue=dialogue, tag=tag, caption=caption, text=beat.get("text"), why=beat.get("why"))
        beat_cell["facts"] = beat.get("facts", [])
        children = []
        for idx, child in enumerate(beat.get("beats", [])):
            key = scene_key(child, idx)
            children.append(scene(child, f"{node_id}/{key}", f"{asset}/{key}", "medium"))
        separate_tie(children, written(beat.get("beats", []), children), beat.get("emphasisType"), prefer_last=False)
        if children:
            beat_cell["bands"] = [children]
        return beat_cell

    def written(rows, cells):
        return {made["id"] for row, made in zip(rows, cells) if "grade" in row}

    beats, rows = [], event["beats"] if len(event["beats"]) >= 2 else []
    for i, beat in enumerate(rows):
        name = scene_key(beat, i)
        grade = "large" if featured == i + 1 else "medium" if featured else story_grade
        beats.append(scene(beat, f"{node['id']}/{name}", f"{event_id}/{name}", grade))
    separate_tie(beats, written(rows, beats), event.get("emphasisType"), prefer_last=False)

    unknown = text_of(parts.get("unknown") or node, "unknown", script)
    cards = (parts.get("evidence") or node)["cards"]
    details = {"unknown": unknown, "cards": cards}
    out["details"] = details
    if "emphasisType" in event:
        out["emphasisType"] = event["emphasisType"]
    return dict(out, **route_info, bands=[beats], bandGrades=[story_grade])


def frame_tree(plan, script, metro=None):
    nodes = plan["nodes"]
    routes = {route["id"]: route for route in (metro or {}).get("routes", [])}

    def authored(node_id):
        """The script's own row for a cut: its event, or its cover."""
        node = nodes[node_id]
        if node["kind"] == "event":
            return script["events"].get(node["event"], {})
        return script.get("covers", {}).get(node_id, {})

    def visit(node_id, depth=0):
        node = nodes[node_id]
        route = routes.get(node.get("route"), {})
        legs = route.get("legs", [])
        if node.get("event"):
            legs = [leg for leg in legs if node["event"] in (leg["from"], leg["to"])]
        route_info = {"routeQuestion": route.get("question"), "legs": legs, "route": node.get("route")}
        if node["kind"] == "event":
            event = script["events"].get(node["event"], {})
            if event.get("face"):
                problem = next(scene_problems(event["beats"], f"events.{node['event']}", depth,
                                              event_face=True, legacy=True), None)
                if problem:
                    raise ValueError(problem)
                return event_cell(node, nodes, script, route_info)
            return dict(cell(node_id, event.get("grade", node["grade"]), kind="event"), **route_info)
        cover = script.get("covers", {}).get(node_id, {})
        bands, grades = [], []
        for grade, member_ids in child_bands(node, nodes):
            bands.append([visit(member, depth + 1) for member in member_ids])
            grades.append(grade)
        kids = [kid for band in bands for kid in band]
        separate_tie(kids, {kid["id"] for kid in kids if "grade" in authored(kid["id"])}, cover.get("emphasisType"),
                     prefer_last=False)
        # A band of one cut takes the grade that cut shares with its siblings; a placement group keeps the plan's.
        grades = [band[0].get("tiedGrade", band[0]["grade"]) if len(band) == 1 else grade
                  for band, grade in zip(bands, grades)]
        art = None
        if "pic" in cover:
            cover_route = cover["route"]
            avoid = dict.fromkeys(item for event in script["events"].values() if event["route"] == cover_route
                                  for item in event.get("avoid", []))
            art = picture(f"{node_id}/cover", cover_route, cover, script["stages"][cover_route], avoid)
        grade = "small" if node["kind"] == "link" else cover.get("grade", node["grade"])
        result = cell(node_id, grade, kind=node["kind"], picture=art,
                      reuse=cover.get("use"), prefer_shape=cover.get("preferShape", "any"))
        result["head"] = text_of(node, "head", script)
        result["caption"] = cover.get("cap") or text_of(node, "body", script)
        if cover or node["kind"] == "route":
            subject = routes.get(cover.get("route"), route)
            result["head"] = result["head"] or subject.get("title")
            # A cover without a caption of its own letters its question in its place.
            asked = None if result["caption"] else cover.get("question") or subject.get("question")
            result["caption"] = result["caption"] or asked
            if asked:
                result["standIn"] = True
        result["tag"] = cover.get("tag")
        result["dialogue"] = cover.get("lines", [])
        result["letters"] = [result["tag"], result["head"], result["caption"],
                             *(line["say"] for line in result["dialogue"])]
        if cover:
            result["facts"] = cover.get("facts", [])
            for field in ("question", "emphasisType"):
                if field in cover:
                    result[field] = cover[field]
        result.update(route_info, bands=bands, bandGrades=grades, goto=node.get("goto"))
        return result

    tree = visit(plan["root"])
    questions = {}
    for assignment in script.get("questions", (metro or {}).get("questions", [])):
        questions.setdefault(assignment["cut"], assignment["question"])
    for node in walk(tree):
        question = questions.get(node["id"]) or (node.get("routeQuestion") if node["kind"] == "route" else None)
        if question:
            node.setdefault("question", question)
    return tree


def walk(tree):
    yield tree
    for band in tree.get("bands", []):
        for child in band:
            yield from walk(child)


def sheet_box(frames, child):
    """The cut in the coordinate system used to draw its parent's sheet."""
    return frames["nodes"][child]["stageBox" if frames.get("pageMode") == "in-place" else "box"]


def panel_entries(by_id, nodes):
    """Expose the fixed nodes' artwork, lettering and source affordances."""
    assets = {node["picture"]["id"]: node["picture"] for node in by_id.values() if node["picture"]}
    entries = {}
    for node_id in nodes:
        node = by_id[node_id]
        asset = node["picture"]["id"] if node["picture"] else node["reuse"]
        art = assets.get(asset, {})
        entry = {key: node[key] for key in ("kind", "letters", "head", "tag", "caption", "dialogue",
                                             "text", "why", "details", "facts", "goto", "grade", "question",
                                             "route", "routeQuestion", "legs", "emphasisType", "preferShape", "standIn")
                 if key in node}
        if asset:
            entry.update(asset=asset, marks=art.get("marks", []), labels=art.get("labels", []))
        if node["reuse"]:
            entry["reuse"] = True
        entries[node_id] = entry
    return entries
