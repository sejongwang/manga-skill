"""Draw one ImageGen reference sheet from each selected parent frame."""

import json

from PIL import Image, ImageDraw, ImageFont

from lettering import wrapped_rows

BORDER = 5
MARGIN = 24
EDIT_SIZE = (1024, 1536)
REGISTRATION = "red-frames/v1"
# The reader's base lettering size in page units (reader.js CONFIG.font) and its role multiples (reader.css).
READER_FONT = 12.5
ROLE_SIZES = {"caption and dialogue": 1, "panel head": 1.2, "date tag": .8}
STAGING = {
    "tall": "Use vertical staging. Stack the sequence or visual hierarchy top-to-bottom to fill the tall axis.",
    "wide": "Use horizontal staging. Spread the contrast or flow left-to-right across the full width.",
    "square": "Use a balanced focal composition that fills the square art area evenly.",
}
STYLE = """[Drawing style]
- Draw an explanatory black-and-white science webcomic. People have round heads, line bodies and line limbs, with blank faces. Show reactions through posture and gesture.
- Use fine, slightly irregular black pen lines on pure white. Omit shading, gradients, textures and background decoration.
- Orange is the only accent. Apply it to the single named point of attention in each illustrated cell. Keep all other objects black and white, using shapes or positions to show their states.
- Draw recognizable objects with a few lines. Omit cute mascot styling, emoji-like icons, check marks, X stamps and sparkle lines.
- Preserve each named prop's shape, relative proportions and usual position across the route. Show the difference through the named visible change.
- Compose for each supplied rectangle. Stack related elements in tall areas and arrange them side by side in shallow ones.
- Make the figures, props and labels large enough to read on the whole page. Use white space to separate elements and keep the main action prominent."""

DIALOGUE = """[Dialogue cells]
- Leave all speech and speech leaders for the compositor. Only explicitly requested object labels belong in the drawing.
- Keep the figures apart and give them the same silhouettes in every dialogue cell. Place A on the left and B on the right. Follow the cast descriptions in [Stage].
- The tops of the heads are the highest ink in the picture area. Leave a little white above them and omit punctuation, effects, or speech balloons around the heads.
- Keep held objects below the heads and close to the body.
- Draw only the indicated figures and what they hold. Omit ground lines, shadows, scenery and furniture."""

LETTERING = """[Lettering]
Paint only the quoted in-drawing labels listed for the cell. Use clear upright glyphs, copy the exact spelling, and put each word on or beside its object. A thin line to a part and a date printed on a drawn timeline are part of the drawing when specifically requested.
Leave the reserved strip pure white. The compositor draws all page titles, panel borders, text-only panels, date tags, captions, dialogue and speech leaders. Omit template numbers, bubbles, unquoted writing, signatures, watermarks, and logos."""

INTEGRATED_LETTERING = """[Lettering with the drawing]
Compose each finished panel, including all the quoted copy, in one pass. Within the fixed frame, choose scale, placement and white space around the words to suit the scene.
Typeset the quoted Korean or Latin words verbatim, once per occurrence. Use precise regular-weight font glyphs, even spacing and straight baselines. Follow the supplied font specimen if present. The specimen supplies letterforms, and its sample words are printed only when that panel requests them.
Put short captions on open paper. Set dialogue as unboxed text near the speaker and connect it to the speaker with a single thin black line. Connect part labels to the object with the same fine line when it helps. Keep all ink inside its frame. Omit template numbers, speech balloons, decorative boxes, invented text and logos."""

INTEGRATED_DIALOGUE = """[People]
Use the same anonymous stick figures with blank round heads and line limbs across the route. Keep A on the left and B on the right when both speak. Gesture and the carried object should be as legible as the line of dialogue."""

LIMITS = """[Do not assert]
Show only the visible observations described for each panel. Use the illustrations to represent recorded contrasts, changes, or chronology. Leave the cause, scale, duration, and resolution of an unverified outcome visually open. Omit evidence-free mechanisms, effect arrows, and success or failure marks that would settle an open question."""


def letter_px(frames, parent, size):
    """Font size in sheet px at which the reader would letter this parent's children, opened about as large as the page."""
    page = frames.get("page") or {"w": 276, "h": 400}
    if frames.get("pageMode") == "independent":
        pw, ph = page["w"], page["h"]
    else:
        _, _, pw, ph = frames["nodes"][parent]["box"]
    width, height = size
    scale = min((width - 2 * MARGIN) / pw, (height - 2 * MARGIN) / ph)
    return READER_FONT * scale * min(pw / page["w"], ph / page["h"])


def integrated_sizes(px):
    sizes = ", ".join(f"{role} {round(px * k)} px" for role, k in ROLE_SIZES.items())
    return (f"Letter every panel at the same sizes, measured as font size: {sizes}. "
            "Use one regular font for all copy; do not enlarge or shrink copy to fill a panel.")


def artwork_prompt(size, layout, directions, routes, stages, boundaries, integrated, px=None):
    stage_lines = []
    for index, route in enumerate(routes, 1):
        stage = stages[route]
        stage_lines.append(f"Stage {index}. Keep every recurring silhouette consistent.")
        for prop in stage.get("props", []):
            stage_lines.append(f"- {prop['name']}: {prop['look']}")
            for state, look in (prop.get("states") or {}).items():
                stage_lines.append(f"  - {state}: {look}")
        for person in stage.get("cast", []):
            stage_lines.append(f"- Figure {person['id']}: {person['look']}")
    return "\n\n".join([
        (
            "Use case: precise-object-edit. Edit the supplied reference PNG in place. "
            f"Return the same portrait canvas at exactly {size[0]} by {size[1]} px. "
            "Preserve every opaque #FF0000 guide pixel exactly as supplied, including all four edges and corners. "
            "Keep all page margins, panel gaps, the white safety margin just inside each red guide, and blank panels white. "
            "Use red exclusively for those existing rectangle guides. Do not draw any black frames, extra red marks, "
            "additional boxes around panels, or a newly arranged page. Paint only inside the listed paint regions. "
            + ("Each numbered cell receives the whole finished panel, art and lettering together. "
               "Compose freely inside it. Use the white paper and proportions of the reference, and replace "
               "its gray numbers with the finished content. Keep blank cells and gutters white."
               if integrated else "Each numbered area receives a drawing. Replace the gray numbers with art. "
               "Keep reserved areas, blank cells and gutters white.")
        ),
        "[Fixed layout] Coordinates are x, y, width, height in reference pixels.\n" + "\n".join(layout),
        STYLE,
        INTEGRATED_DIALOGUE if integrated else DIALOGUE,
        "[Stage]\n" + "\n".join(stage_lines),
        "[Cell directions]\n" + "\n".join(directions),
        INTEGRATED_LETTERING + ("\n" + integrated_sizes(px) if px else "") if integrated else LETTERING,
        LIMITS + ("\n" + "\n".join(f"- {line}" for line in boundaries) if boundaries else ""),
    ])


TITLED = ("root", "chapter", "route")  # cells whose drawn cover keeps a head in the band (reader.js drawPicture)


def lettering_band(w, h, letters, talk=False, head=False, font=None):
    """Return the side and share of the frame reserved for code-set lettering.

    With head, the first letter is a cut head set at its larger size. font is the reader's base size in the
    frame's units (letter_px for a sheet); with it the band is at least tall enough for the text at that size."""
    if not any(letters):
        return "top", 0
    # Rows at the frame's letters per row, counting a Hangul or other wide character as 1 / KO_SCALE letters.
    per_row = max(8, round(w / (h * .039)))
    counts = [sum(wrapped_rows(paragraph, per_row) for paragraph in line.splitlines()) if line else 0 for line in letters]
    rows = sum(counts)
    share = .10 + rows * .105
    # The band must also hold the text at the reader's fixed size in a shallow frame: padding .65 em,
    # a gap of .2 em between blocks, 1.44 em a head line and 1.22 em any other line (reader.css .band, .head, .cap).
    head_rows = counts[0] if head and counts else 0
    blocks = sum(1 for count in counts if count)
    ems = .65 + .2 * max(0, blocks - 1) + 1.44 * head_rows + 1.22 * (rows - head_rows) + .1
    return "top", min(.58, max(.21, share, (font or 0) * ems / h))


def area_for(rect, letters, talk=False, head=False, font=None):
    x, y, w, h = rect
    side, share = lettering_band(w, h, letters, talk, head, font)
    if side == "left":
        band = round(w * share)
        return [x + band, y, w - band, h]
    band = round(h * share)
    return [x, y + band, w, h - band]


def art_geometry(box, letters, talk=False, *, integrated=False):
    """Measure the art region in the frame's own units, before rasterizing the sheet."""
    if integrated:
        letters = ()
    band = lettering_band(*box[2:], letters, talk)
    _, _, aw, ah = area_for(box, letters, talk)
    art_ar = aw / ah
    bucket = "tall" if art_ar < 0.7 else "wide" if art_ar > 1.4 else "square"
    return {"band": band, "aw": aw, "ah": ah, "art_ar": art_ar, "bucket": bucket}


def sheet_geometry(frames, parent):
    nodes = frames["nodes"]
    page = frames.get("page") or {"w": 276, "h": 400}
    if frames.get("pageMode") == "independent":
        px, py, pw, ph = 0, 0, page["w"], page["h"]
    else:
        px, py, pw, ph = nodes[parent]["box"]
    width, height = EDIT_SIZE
    scale = min((width - 2 * MARGIN) / pw, (height - 2 * MARGIN) / ph)
    ox, oy = (width - pw * scale) / 2, (height - ph * scale) / 2
    boxes = {}
    for child in nodes[parent]["kids"]:
        x, y, w, h = nodes[child]["box"]
        left = round(ox + (x - px) * scale)
        top = round(oy + (y - py) * scale)
        right = round(ox + (x + w - px) * scale)
        bottom = round(oy + (y + h - py) * scale)
        boxes[child] = left, top, right, bottom
    return (width, height), boxes


def letter_copy(node, art, integrated):
    """Quote the existing script's copy for the model's assigned text layer."""
    lines = []
    def quote(value):
        return json.dumps(value, ensure_ascii=False)
    if integrated:
        for field, label in (("tag", "Date tag"), ("caption", "Caption")):
            if node.get(field):
                lines.append(f"{label}: {quote(node[field])}.")
        for line in node.get("dialogue", []):
            lines.append(f"Figure {line['who']} says {quote(line['say'])}.")
    labels = [mark["text"] for mark in art.get("marks", [])]
    labels += [label for label in art.get("labels", []) if label not in labels]
    if labels:
        lines.append(f"Object labels or timeline lettering: {', '.join(map(quote, labels))}.")
    if not integrated:
        for mark in art.get("marks", []):
            lines.append(f"Place {quote(mark['text'])} near {mark['x']:.0%} across / {mark['y']:.0%} down "
                         "from the picture area's top left.")
    return lines


def draw_sheet(name, parent, frames, by_id, selected, stages, reference, *, integrated=True, full_frame_guides=False):
    size, boxes = sheet_geometry(frames, parent)
    font = letter_px(frames, parent, size)
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    cells, layout, directions = [], [], []
    routes, boundaries = {}, {}
    for node_id, (left, top, right, bottom) in boxes.items():
        node = by_id[node_id]
        frame = [left, top, right - left, bottom - top]
        art = node["picture"] if node_id in selected else None
        output = frame if not art or integrated else area_for(frame, node["letters"], art["kind"] == "talk",
                                                                     node.get("kind") in TITLED, font)
        guide = frame if full_frame_guides else output
        ox, oy, ow, oh = guide
        draw.rectangle((ox, oy, ox + ow - 1, oy + oh - 1), outline="#ff0000", width=BORDER)
        cell = {"node": node_id, "frame": frame, "guide": guide, "rect": guide, "picture": None, "kind": "blank"}
        cells.append(cell)
        outer = tuple(guide)
        if art is None:
            layout.append(f"- Cell {outer}: blank, keep white.")
            continue
        padx, pady = max(8, round(ow * .045)), max(8, round(oh * .045))
        ax, ay = max(ox + padx, output[0]), max(oy + pady, output[1])
        aw = min(ox + ow - padx, output[0] + output[2]) - ax
        ah = min(oy + oh - pady, output[1] + output[3]) - ay
        if min(aw, ah) < 32:
            raise ValueError(f"{node_id} has too little space left for artwork")
        number = len(directions) + 1
        label = ImageFont.load_default(size=min(50, max(16, round(min(aw, ah) * 0.18))))
        draw.rectangle((ax, ay, ax + aw - 1, ay + ah - 1), fill="white")
        draw.text((ax + aw / 2, ay + ah / 2), str(number), font=label, fill="#999999", anchor="mm")
        region = "Use the full cell for art and text." if integrated else "Keep the rest reserved."
        label_kind = "panel" if integrated else "picture"
        layout.append(f"- Cell {outer}: {label_kind} {number} at {(ax, ay, aw, ah)}. {region}")
        route = art["route"]
        stage_number = routes.setdefault(route, len(routes) + 1)
        for boundary in art.get("avoid") or ():
            boundaries[boundary] = None
        stage = stages[route]
        visual = art.get("visual") or {}
        props = {prop["id"]: prop["name"] for prop in stage.get("props", []) if "id" in prop}
        named_props = [props[prop] for prop in visual.get("props", []) if prop in props]
        cast = [person["id"] for person in stage.get("cast", [])]
        speakers = sorted(art["speakers"], key=lambda who: (
            ("A", "B").index(who) if who in ("A", "B") else 2 + cast.index(who)
        ))
        geometry = art_geometry(frames["nodes"][node_id]["box"], node["letters"], art["kind"] == "talk",
                                integrated=integrated)
        bucket = geometry["bucket"]
        notes = [f"{number}. Stage {stage_number}. {art['direction']}", f"Art region ({bucket}). {STAGING[bucket]}"]
        if visual.get("kind"):
            notes.append(f"Composition: {visual['kind']}.")
        if named_props:
            notes.append(f"Recurring props: {', '.join(named_props)}.")
        if visual.get("readWithoutCaption"):
            notes.append(f"Visible cue to preserve: {visual['readWithoutCaption']}")
        if visual.get("accent"):
            notes.append(f"The single orange accent goes on {props.get(visual['accent'], visual['accent'])}.")
        notes.extend(letter_copy(node, art, integrated))
        if speakers:
            notes.append(f"Show only figure{'s' if len(speakers) > 1 else ''} {', '.join(speakers)}"
                         + (" from left to right." if len(speakers) > 1 else "."))
        directions.append(" ".join(notes))
        cell.update(picture=art["id"], area=[ax, ay, aw, ah], output=output, kind=art["kind"], speakers=speakers)
        if not integrated:
            cell["band"] = list(lettering_band(frame[2], frame[3], node["letters"], art["kind"] == "talk",
                                                       node.get("kind") in TITLED, font))
    image.save(reference)
    prompt = artwork_prompt(size, layout, directions, routes, stages, boundaries, integrated,
                            letter_px(frames, parent, size) if integrated else None)
    return {"sheet": name, "node": parent, "size": size, "cells": cells, "registration": REGISTRATION,
            "lettering": "integrated" if integrated else "overlay"}, prompt
