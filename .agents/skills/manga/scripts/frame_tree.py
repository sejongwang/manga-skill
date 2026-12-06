"""Connect the storyboard's plot and evidence to the cut dictionary."""

GRADES = ["small", "medium", "large"]


def cell(node_id, grade, *, picture=None, letters=None):
    return {"id": node_id, "grade": grade, "picture": picture, "letters": letters or []}


def text_of(node, slot, script):
    authored = script["texts"].get(f"{node['id']}#{slot}")
    if authored:
        return authored["text"]
    return next((item.get("text") for item in node["texts"] if item["slot"] == slot), None)


def picture(event_id, event, row, name, kind="pic"):
    return {
        "id": f"{event_id}/{name}",
        "route": event["route"],
        "kind": kind,
        "direction": row["pic"],
        "speakers": list(dict.fromkeys(line["who"] for line in row.get("lines", []))),
    }


def event_cell(node, nodes, script):
    event_id = node["event"]
    event = script["events"][event_id]
    lead_tag = (event.get("lead") or {}).get("tag")
    out = cell(node["id"], node["grade"], picture=picture(event_id, event, event["face"], "face"),
               letters=[lead_tag, text_of(node, "head", script), text_of(node, "body", script)])
    parts = {nodes[key]["part"]: nodes[key] for key in node["children"]}
    story_grade = parts.get("story", {}).get("grade", "medium")
    beats, supports = [], []
    for i, beat in enumerate(event["beats"]):
        name = f"beat{i}"
        visual = picture(event_id, event, beat, name, beat["kind"]) if "pic" in beat else None
        letters = [(lead_tag if i == 0 else None) or beat.get("tag"), beat.get("cap")]
        letters += [line["say"] for line in beat.get("lines", [])]
        beats.append(cell(f"{node['id']}/{name}", story_grade, picture=visual, letters=letters))
    for kind in ("unknown", "evidence"):
        holder = parts.get(kind) or node
        has_content = holder["cards"] if kind == "evidence" else text_of(holder, "unknown", script)
        if has_content:
            supports.append(cell(f"cut:part:{event_id}:{kind}", parts.get(kind, {}).get("grade", "medium")))
    grades = [story_grade] + [part["grade"] for part in supports]
    if any(beat["kind"] != "text" for beat in event["beats"]):
        grades[0] = max(grades, key=GRADES.index)
    return dict(out, bands=[beats] + [[part] for part in supports], bandGrades=grades)


def frame_tree(plan, script):
    nodes = plan["nodes"]

    def visit(node_id):
        node = nodes[node_id]
        if node["kind"] == "event":
            return event_cell(node, nodes, script)
        bands, grades = [], []
        for child_id in node["children"]:
            child = nodes[child_id]
            member_ids = child["children"] if child["kind"] == "group" and child["children"] else [child_id]
            bands.append([visit(member) for member in member_ids])
            grades.append(child["grade"])
        return dict(cell(node_id, node["grade"]), bands=bands, bandGrades=grades)

    return visit(plan["root"])


def walk(tree):
    yield tree
    for band in tree.get("bands", []):
        for child in band:
            yield from walk(child)
