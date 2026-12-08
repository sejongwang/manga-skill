"""Draw one ImageGen reference sheet from each selected parent frame."""

import json
import math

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
    "tall": ("Use vertical staging inside the safe 6% white inner margin. Stack 2-3 visual elements top-to-bottom "
             "along the tall axis — avoid placing a short horizontal icon strip under an empty white band."),
    "wide": ("Use horizontal staging inside the safe 6% white inner margin. Spread the contrast or flow "
             "left-to-right across the width — avoid floating a thin ribbon between tall empty bands."),
    "square": ("Use a balanced focal composition inside the safe 6% white inner margin with clear silhouettes "
               "and bold legible labels (omit tiny unreadable sub-label text)."),
}
STYLE = """[Drawing style]
- One house style on every sheet of this comic: a flat explanatory webcomic drawn with one round-tip black marker on pure white. Every line has the same medium weight. Shapes are closed outlines, left white inside.
- People are stick figures with a round blank head, a line body and line limbs. Show reactions through posture and gesture.
- Draw each object as a simple icon: its outline plus the few interior lines that make it recognizable. Flat front or side views only. Leave out material texture, ornament and perspective rendering; a wooden drawer is a box with a handle.
- Never shade. No hatching, cross-hatching, stippling, engraving or woodcut lines, grey tones, gradients, cast shadows, ground lines or background scenery. Solid black fills only small marks such as an arrowhead.
- Orange is the only accent. Apply it flat to the single named point of attention in each illustrated cell. Keep all other objects black and white, using shapes or positions to show their states.
- Omit cute mascot styling, emoji-like icons, check marks, X stamps and sparkle lines.
- Preserve each named prop's shape, relative proportions and usual position across the route. Show the difference through the named visible change.
- Every red guide MUST remain a strict 90-degree axis-aligned rectangle with perfectly straight horizontal top/bottom and vertical left/right lines — NEVER slant, tilt, curve, or taper any panel edge into a trapezoid.
- Compose for each supplied rectangle. Stack related elements in tall areas and arrange them side by side in shallow ones.
- Keep all ink at least 6% inside every red guide edge, never crop figures or objects against the bottom border, and keep the bottom 12% corners clear of corner controls.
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


def sheet_box(frames, child):
    """The cut in the coordinate system used to draw its parent's sheet."""
    return frames["nodes"][child]["stageBox" if frames.get("pageMode") == "in-place" else "box"]


def sheet_stage(frames, parent):
    """Sheet bounds and output pixels for one opened cut."""
    page = frames.get("page") or {"w": 276, "h": 400}
    node = frames["nodes"][parent]
    if frames.get("pageMode") == "in-place":
        pw, ph = node["stage"]
    elif "stage" in node or frames.get("pageMode") == "independent":
        pw, ph = node.get("stage", [page["w"], page["h"]])
    else:
        return node["box"], EDIT_SIZE
    return (0, 0, pw, ph), ((1536, 1024) if pw > ph * 1.15 else EDIT_SIZE)


def letter_px(frames, parent, size):
    """Scale fixed world-unit lettering to the same pixels as the sheet's cuts."""
    (_, _, pw, ph), _ = sheet_stage(frames, parent)
    width, height = size
    scale = min((width - 2 * MARGIN) / pw, (height - 2 * MARGIN) / ph)
    if "stage" not in frames["nodes"][parent] and frames.get("pageMode") != "independent":
        page = frames.get("page") or {"w": 276, "h": 400}
        scale *= min(pw / page["w"], ph / page["h"])
    return READER_FONT * scale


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
            f"Return the same {'landscape' if size[0] > size[1] else 'portrait'} canvas at exactly {size[0]} by {size[1]} px. "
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


def lettering_band(w, h, letters, talk=False):
    """Return the side and share of the frame reserved for code-set lettering."""
    if not any(isinstance(line, str) and line for line in letters):
        return "top", 0
    per_row = max(8, math.floor((w - 1.4 * READER_FONT) / (0.62 * READER_FONT)))
    rows = sum(wrapped_rows(paragraph, per_row) for line in letters if line for paragraph in str(line).splitlines())
    band_h = READER_FONT + rows * (1.28 * READER_FONT)
    return "top", round(min(.55, max(.14, band_h / h)), 4)


def estimated_band_share(w, h, letters, *, has_badge=False):
    """Realistic band-height share using measured Gaegu advances (Latin ~0.45em, Hangul ~0.72em)."""
    lines = [str(line) for line in letters if isinstance(line, str) and line]
    if not lines:
        return 0.0
    pad_w = (3.8 if has_badge else 1.4) * READER_FONT
    usable_w = max(w - pad_w, 4 * READER_FONT)
    per_row = max(6.0, usable_w / (0.45 * READER_FONT))
    rows = sum(wrapped_rows(p, per_row) for line in lines for p in line.splitlines())
    pad_h = (2.3 if has_badge else 0.7) * READER_FONT
    band_h = pad_h + rows * (1.24 * READER_FONT)
    return band_h / max(h, 1.0)


def caption_capacity(w, h, *, lang="en", has_badge=False, has_tag=False):
    """Estimated max caption code points that fit cleanly inside LETTER_MAX (0.58) for this cut's geometry."""
    from lettering import limits
    cap_limit = limits(lang)["caption"]
    max_band_h = 0.56 * h
    top_pad = 0.7 * READER_FONT + (1.2 * READER_FONT if has_tag else 0.0)
    # Try beside badge first (3.1em right reserve), then under badge (1.7em top reserve).
    best = 0
    attempts = [((3.8 * READER_FONT), top_pad), ((1.4 * READER_FONT), top_pad + 1.7 * READER_FONT)] if has_badge else [((1.4 * READER_FONT), top_pad)]
    char_em = 0.72 if lang == "ko" else 0.45
    for pad_w, pad_h in attempts:
        avail_h = max_band_h - pad_h
        max_rows = min(3 if lang != "ko" else 4, math.floor(avail_h / (1.24 * READER_FONT)))
        if max_rows <= 0:
            continue
        usable_w = max(0.0, w - pad_w)
        chars_per_row = max(1, math.floor((usable_w / (char_em * READER_FONT)) * 0.88))
        best = max(best, max_rows * chars_per_row)
    return min(cap_limit, max(12, best))


def area_for(rect, letters, talk=False):
    x, y, w, h = rect
    _, share = lettering_band(w, h, letters, talk)
    band = h * share
    return [x, y + band, w, h * (1 - share)]


def art_geometry(box, letters, talk=False, *, integrated=False):
    """Measure the art region in the frame's own units, before rasterizing the sheet."""
    if integrated:
        letters = ()
    band = lettering_band(*box[2:], letters, talk)
    aw, ah = box[2], box[3] * (1 - band[1])
    art_ar = aw / ah
    bucket = "tall" if art_ar < 0.7 else "wide" if art_ar > 1.4 else "square"
    return {"band": band, "aw": aw, "ah": ah, "art_ar": art_ar, "bucket": bucket}


def sheet_geometry(frames, parent):
    (px, py, pw, ph), (width, height) = sheet_stage(frames, parent)
    scale = min((width - 2 * MARGIN) / pw, (height - 2 * MARGIN) / ph)
    ox, oy = (width - pw * scale) / 2, (height - ph * scale) / 2
    boxes = {}
    for child in frames["nodes"][parent]["kids"]:
        x, y, w, h = sheet_box(frames, child)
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
        if node.get("kind") in ("route", "chapter", "group") and node.get("head"):
            lines.append(f"Panel head: {quote(node['head'])}.")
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
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    cells, layout, directions = [], [], []
    routes, boundaries = {}, {}
    for node_id, (left, top, right, bottom) in boxes.items():
        node = by_id[node_id]
        frame = [left, top, right - left, bottom - top]
        art = node["picture"] if node_id in selected else None
        geometry = art_geometry(sheet_box(frames, node_id), node["letters"], integrated=integrated)
        band_px = round(frame[3] * geometry["band"][1]) if art else 0
        output = [left, top + band_px, frame[2], frame[3] - band_px]
        guide = frame if full_frame_guides else output
        ox, oy, ow, oh = guide
        draw.rectangle((ox, oy, ox + ow - 1, oy + oh - 1), outline="#ff0000", width=BORDER)
        cell = {"node": node_id, "frame": frame, "guide": guide, "rect": guide, "picture": None, "kind": "blank"}
        cells.append(cell)
        outer = tuple(guide)
        if art is None:
            layout.append(f"- Cell {outer}: blank, keep white.")
            continue
        padx, pady = max(8, math.ceil(ow * .06)), max(8, math.ceil(oh * .06))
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
        if integrated and node.get("kind") in ("route", "chapter", "group"):
            cell["bakedCoverText"] = True
        elif not integrated:
            cell["band"] = list(geometry["band"])
    image.save(reference)
    prompt = artwork_prompt(size, layout, directions, routes, stages, boundaries, integrated,
                            letter_px(frames, parent, size) if integrated else None)
    return {"sheet": name, "node": parent, "size": size, "cells": cells, "registration": REGISTRATION,
            "lettering": "integrated" if integrated else "overlay"}, prompt
