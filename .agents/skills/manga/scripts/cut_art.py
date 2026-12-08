"""Crop registered sheets at their original coordinates and support older unregistered layouts."""
import math

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from art_sheets import BORDER, REGISTRATION
from comic_lib import slug
CELL_DARK = 110      # border lines are darker than this; the grey numbers and the reserved marks are lighter
INK_DARK = 150       # line art for erasing remnants and finding figures
WHITE_SNAP = 235     # a pixel whose every channel is at least this after normalising is paper
REMNANT = 0.35       # a row or column along the edge with this share of grey pixels is left of a border
# Grey enough to be a border's anti-aliased fringe. On the stored model returns 3 to 4% of light pixels fall below
# this after normalising, so a row that is 35% below it is a border remnant, not paper noise.
REMNANT_GREY = 245
# A returned guide pixel counts as #FF0000 when red is within this of 255 and green and blue within this of 0.
# JPEG quality 95 leaves 0.01% of guide pixels outside it; 0.3px blur and resampling leave none.
GUIDE_TOLERANCE = 96
# Codex ImageGen returns redraw each guide edge up to 1px from its place (4 of 4 returns, 2026-12-07), so an edge
# may sit this far from the guide. A 2px offset is a misregistration.
GUIDE_SHIFT = 1.0
# Share of the sample lines across one guide edge that may show no red before the edge counts as missing.
GUIDE_SLACK = 0.02
GUIDE_HALO = 2       # pixels around a guide where blur, compression and the allowed shift leave red
REDDISH = 64         # red above both green and blue by this much is a recoloured guide rather than paper or ink
STRAY_RED = 24       # red this close to #FF0000 away from every guide is a stray guide mark, not drawn red
# A guide's anti-aliased halo is pale pink: red at least PINK_RED, above the lower of green and blue by PINK_TINT and
# above the higher by PINK_LIFT, green and blue at least PINK_FLOOR and within PINK_HUE of each other. Drawn red is
# darker or more saturated, skin and orange keep green well above blue, and pale yellow has no red lift. Stored
# returns leave such a 1px line 5px inside the crop, apart from the edge, where the guide's inner edge was (2026-12-08).
PINK_RED, PINK_TINT, PINK_LIFT, PINK_FLOOR, PINK_HUE = 210, 14, 8, 130, 24


def runs(mask, min_len):
    out, start = [], None
    for i, v in enumerate(list(mask) + [False]):
        if v and start is None:
            start = i
        if not v and start is not None:
            if i - start >= min_len:
                out.append((start, i))
            start = None
    return out


def xy(dark, x0, y0, x1, y1, axis, tried=0):
    """Recursive XY cut on dark pixels. Returns cell boxes (x0, y0, x1, y1) in reading order."""
    sub = dark[y0:y1, x0:x1]
    count = sub.sum(axis=1 if axis == 0 else 0)
    span = (x1 - x0) if axis == 0 else (y1 - y0)
    rs = runs(count > max(2, span * 0.004), 30)
    if not rs:
        return []
    if len(rs) == 1:
        a, b = rs[0]
        box = (x0, y0 + a, x1, y0 + b) if axis == 0 else (x0 + a, y0, x0 + b, y1)
        return [box] if tried else xy(dark, *box, 1 - axis, 1)
    out = []
    for a, b in rs:
        box = (x0, y0 + a, x1, y0 + b) if axis == 0 else (x0 + a, y0, x0 + b, y1)
        out += xy(dark, *box, 1 - axis, 0)
    return out


def detect(im):
    return xy(np.asarray(im.convert("L")) < CELL_DARK, 0, 0, im.width, im.height, 0)


def outer(cell):
    """A sheet cell's outer border box (x0, y0, x1, y1), which is what the detector finds."""
    if "guide" in cell:
        x, y, w, h = cell["guide"]
        return x, y, x + w, y + h
    x, y, w, h = cell["rect"]
    return x - BORDER, y - BORDER, x + w + BORDER, y + h + BORDER


def match(cells, boxes):
    """Found boxes in the sheet's cell order, each the one whose centre is nearest the cell's centre once both sets
    are scaled to their own bounding box. None when two cells claim one box. The detector reads rows first, so a
    frame of columns whose rows line up is found in another order than the frame's reading order."""
    def norm(bs):
        x0, y0 = min(b[0] for b in bs), min(b[1] for b in bs)
        x1, y1 = max(b[2] for b in bs), max(b[3] for b in bs)
        return [(((b[0] + b[2]) / 2 - x0) / (x1 - x0), ((b[1] + b[3]) / 2 - y0) / (y1 - y0)) for b in bs]
    want, found = norm([outer(c) for c in cells]), norm(boxes)
    picks = [min(range(len(boxes)), key=lambda j: (found[j][0] - cx) ** 2 + (found[j][1] - cy) ** 2) for cx, cy in want]
    return [boxes[j] for j in picks] if len(set(picks)) == len(picks) else None


def area_box(cell, box, region):
    """The picture area in the returned picture: the same share of the found cell as the named region."""
    ox0, oy0, ox1, oy1 = outer(cell)
    x0, y0, x1, y1 = box
    sx, sy = (x1 - x0) / (ox1 - ox0), (y1 - y0) / (oy1 - oy0)
    ax, ay, aw, ah = cell[region]
    return (round(x0 + (ax - ox0) * sx), round(y0 + (ay - oy0) * sy),
            round(x0 + (ax + aw - ox0) * sx), round(y0 + (ay + ah - oy0) * sy))


def erase_edge(a, grey, fringe, reach):
    """Erase border remnants along the top edge of `a` (callers pass flipped and transposed views for the other
    edges): everything above the deepest grey row within reach, then on each column the fringe run that starts at
    the edge, up to reach deep, which is where a slightly tilted border crosses the crop edge for part of its length."""
    hit = [i for i in range(reach) if grey[i].mean() > REMNANT]
    if hit:
        a[:max(hit) + 1] = 255
        grey[:max(hit) + 1] = fringe[:max(hit) + 1] = False
    run = np.cumprod(fringe[:reach], axis=0).astype(bool)
    a[:reach][run] = 255


def guide_halo(a):
    """Pale pink pixels: a red guide's anti-aliased halo, never drawn red, skin or orange (see PINK_RED)."""
    r, g, b = (a[..., i].astype(int) for i in range(3))
    low = np.minimum(g, b)
    return ((r >= PINK_RED) & (r - low >= PINK_TINT) & (r - np.maximum(g, b) >= PINK_LIFT) & (low >= PINK_FLOOR)
            & (np.abs(g - b) <= PINK_HUE))


def edge_reach(width, height):
    """How deep from each edge a crop may hold a border or guide remnant."""
    return min(max(10, round(min(width, height) * 0.03)), width, height)


def edge_strip(shape, reach):
    strip = np.zeros(shape[:2], dtype=bool)
    strip[:reach] = strip[-reach:] = True
    strip[:, :reach] = strip[:, -reach:] = True
    return strip


def clear_halo(a):
    """`a` with the guide halo erased from its edge strip, where it shows as faint pink ticks and seams."""
    a = np.array(a)
    a[guide_halo(a) & edge_strip(a.shape, edge_reach(a.shape[1], a.shape[0]))] = 255
    return a


def clean(im, box):
    """The area on pure white paper with border remnants and the guide halo along its edges erased. The crop keeps
    its size."""
    x0, y0, x1, y1 = box
    a = np.asarray(im.crop(box)).astype(float)
    light = a[a.mean(axis=2) > 180]
    paper = np.median(light, axis=0) if len(light) else np.full(3, 255.0)
    a = np.clip(a * (255 / np.maximum(paper, 1)), 0, 255)
    # A row counts as a border remnant by its mean; an edge run also takes faintly tinted fringe, and the halo's
    # pale pink, which may sit apart from the edge, goes anywhere in the strip.
    grey = a.mean(axis=2) < REMNANT_GREY
    fringe = a.min(axis=2) < REMNANT_GREY
    reach = edge_reach(x1 - x0, y1 - y0)
    a = clear_halo(a)
    for view, rows, mask in ((a, grey, fringe), (a[::-1], grey[::-1], fringe[::-1]),
                             (a.transpose(1, 0, 2), grey.T, fringe.T),
                             (a.transpose(1, 0, 2)[::-1], grey.T[::-1], fringe.T[::-1])):
        erase_edge(view, rows, mask, reach)
    a[(a >= WHITE_SNAP).all(axis=2)] = 255
    return a.astype(np.uint8)


def panel_canvas(picture, size, anchors=()):
    """Compose a target-sized sheet of white paper, scaling the ink uniformly."""
    width, height = size
    pw, ph = picture.size
    ink = picture.convert("L").point(lambda value: 255 if value < WHITE_SNAP else 0).getbbox()
    left = top = 0
    right, bottom = pw, ph
    if ink:
        ix, iy, ir, ib = ink
        margin = max(1, round(min(picture.size) * .025))
        # Use any safely trimmable paper on the axis that would otherwise limit the drawing.
        if pw * height > ph * width:
            left, right = trim_paper(pw, round(ph * width / height), ix - margin, ir + margin)
        else:
            top, bottom = trim_paper(ph, round(pw * height / width), iy - margin, ib + margin)
    drawing = picture.crop((left, top, right, bottom))
    scale = min(width / drawing.width, height / drawing.height)
    draw_size = (max(1, round(drawing.width * scale)), max(1, round(drawing.height * scale)))
    art = drawing.resize(draw_size, Image.Resampling.LANCZOS)
    x, y = (width - art.width) // 2, (height - art.height) // 2
    page = Image.new("RGB", size, "white")
    page.paste(art, (x, y))
    points = [[(x + (hx * pw - left) * art.width / (right - left)) / width,
               (y + (hy * ph - top) * art.height / (bottom - top)) / height] for hx, hy in anchors]
    return page, points


def trim_paper(length, target, ink_start, ink_end):
    near, far = max(0, ink_start), max(0, length - ink_end)
    trim = min(max(0, length - target), near + far)
    first = min(near, max(trim - far, trim // 2))
    return first, length - (trim - first)


def picture_pixels(im, cell, box):
    """Keep drawing strokes that crossed into a reserved band without moving the cut."""
    left, top, right, bottom = area_box(cell, box, "rect")
    x0, y0, x1, y1 = area_box(cell, box, "area")
    full = clean(im, (left, top, right, bottom))
    x_offset, y_offset = x0 - left, y0 - top
    planned = full[y_offset:y1 - top, x_offset:x1 - left]
    if (x_offset, y_offset) == (0, 0):
        return planned, False
    ink = (full < INK_DARK).any(axis=2)
    ink[y_offset:, x_offset:] = False
    seen_y, seen_x = np.nonzero(ink)
    if len(seen_y) < 30:
        return planned, False
    kept_y = max(0, min(y_offset, int(seen_y.min()) - 3))
    kept_x = max(0, min(x_offset, int(seen_x.min()) - 3))
    return full[kept_y:, kept_x:], True


def heads(picture):
    """Top of each standing figure's head, left to right, as pixel (x, y). A figure is a connected blob of ink at
    least half as tall as all the ink whose top is near the top of all the ink (the order asks for heads to be the
    highest thing in a dialogue cell, so a prop between the figures starts lower); its head top is the blob's
    highest row, x the mean of its top 12%.
    Returns every figure found, so a count that differs from the speakers shows up instead of being guessed."""
    a = np.asarray(picture.convert("L")) < INK_DARK
    if not a.any():
        return []
    lab, _ = ndimage.label(ndimage.binary_dilation(a, iterations=3), structure=np.ones((3, 3)))
    ys = np.nonzero(a)[0]
    tall = ys.max() - ys.min() + 1
    found = []
    for i, sl in enumerate(ndimage.find_objects(lab)):
        h = sl[0].stop - sl[0].start
        if h < 0.5 * tall:
            continue
        comp = (lab[sl] == i + 1) & a[sl]
        top_row = int(np.nonzero(comp)[0].min())
        if sl[0].start + top_row - ys.min() > 0.3 * tall:
            continue
        xs = np.nonzero(comp[top_row:top_row + max(4, int(h * 0.12))])[1]
        found.append((sl[1].start + float(xs.mean()), sl[0].start + top_row))
    return sorted(found)


def guide_red(r, g, b):
    return (r >= 255 - GUIDE_TOLERANCE) & (g <= GUIDE_TOLERANCE) & (b <= GUIDE_TOLERANCE)


def guide_edges(cell, red, stroke, reddish, guides):
    """Yield (edge, lines, lines with red, lines with reddish, median offset in px, lines far off) for each side
    of a cell's guide. Each line crosses the edge within GUIDE_HALO of the guide stroke; its offset compares the
    centre of the returned red with the centre of the expected guide on the same line. A touching neighbour's
    guide enters both centres, which dilutes a shift measured there. A side too short to sample yields 0 lines."""
    x0, y0, x1, y1 = outer(cell)
    height, width = guides.shape
    w = GUIDE_HALO
    sides = (("top", y0, x0, x1, False), ("bottom", y1 - BORDER, x0, x1, False),
             ("left", x0, y0, y1, True), ("right", x1 - BORDER, y0, y1, True))
    for edge, at, start, end, vertical in sides:
        across = np.arange(max(at - w, 0), min(at + BORDER + w, width if vertical else height))
        along = np.arange(start + BORDER + w, end - BORDER - w)
        if not len(along) or not len(across):
            yield edge, 0, 0, 0, 0.0, 0
            continue
        pick = np.ix_(along, across) if vertical else np.ix_(across, along)
        core, got, want, hue = (mask[pick] for mask in (red, stroke, guides, reddish))
        if vertical:
            core, got, want, hue = core.T, got.T, want.T, hue.T
        counts = got.sum(axis=0)
        seen = core.any(axis=0)
        place, far = 0.0, 0
        if seen.any():
            centre = (got * across[:, None]).sum(axis=0)[seen] / counts[seen]
            expected = (want * across[:, None]).sum(axis=0)[seen] / np.maximum(want.sum(axis=0)[seen], 1)
            place = float(np.median(centre - expected))
            far = int(np.count_nonzero(np.abs(centre - expected) > GUIDE_SHIFT + 1))
        yield edge, len(along), int(np.count_nonzero(seen)), int(np.count_nonzero(hue.any(axis=0))), place, far


def registered_cut(sheet, image):
    """Require each guide edge within GUIDE_SHIFT of its place, in red within GUIDE_TOLERANCE of #FF0000, before
    cropping at the original coordinates. Position errors and colour errors get different messages."""
    if image.size != tuple(sheet["size"]):
        return None, f"page size mismatch: {image.size}; expected {tuple(sheet['size'])}"
    pixels = np.array(image)
    channels = pixels.astype(int)
    r, g, b = channels[..., 0], channels[..., 1], channels[..., 2]
    red = guide_red(r, g, b)
    # JPEG chroma subsampling can darken just one side of a stroke. Its fringe contributes to
    # position only on sample lines that also contain a strongly red core.
    stroke = (r >= 159) & (g <= 96) & (b <= 96)
    reddish = r - np.maximum(g, b) >= REDDISH
    stencil = Image.new("1", image.size)
    draw = ImageDraw.Draw(stencil)
    art = np.zeros_like(red)
    for cell in sheet["cells"]:
        x0, y0, x1, y1 = outer(cell)
        draw.rectangle((x0, y0, x1 - 1, y1 - 1), outline=1, width=BORDER)
        if cell["picture"]:
            art[y0:y1, x0:x1] = True
    guides = np.asarray(stencil)
    halo = ndimage.binary_dilation(guides, iterations=GUIDE_HALO)
    offsets = {}
    for cell in sheet["cells"]:
        offsets[cell["node"]] = 0.0
        for edge, lines, found, hue, place, far in guide_edges(cell, red, stroke, reddish, guides):
            if not lines:
                return None, f"the {edge} edge of {cell['node']} is too short to check its red guide"
            if found < lines * (1 - GUIDE_SLACK):
                if hue >= lines * (1 - GUIDE_SLACK):
                    return None, (f"red guide for {cell['node']} is in place but off colour along its {edge} edge: "
                                  f"every line across it is reddish, but {lines - found} of {lines} have no red "
                                  f"within {GUIDE_TOLERANCE} per channel of #FF0000")
                return None, (f"red guide does not align with the fixed frame for {cell['node']}: "
                              f"{lines - found} of {lines} lines across its {edge} edge find no red guide")
            if abs(place) > GUIDE_SHIFT:
                return None, (f"red guide does not align with the fixed frame for {cell['node']}: its {edge} edge "
                              f"is {place:+.1f}px from its place, more than the {GUIDE_SHIFT:g}px allowed")
            if far > lines * GUIDE_SLACK:
                return None, (f"red guide does not align with the fixed frame for {cell['node']}: {far} of {lines} "
                              f"lines across its {edge} edge put it more than {GUIDE_SHIFT + 1:g}px from its place")
            offsets[cell["node"]] = max(offsets[cell["node"]], round(abs(place), 1))
    stray = (r >= 255 - STRAY_RED) & (g <= STRAY_RED) & (b <= STRAY_RED)
    extra = np.count_nonzero(stray & ~halo)
    if extra:
        return None, f"{extra} unexpected #FF0000 pixels outside the registration guides"
    dark = (pixels.sum(axis=2) < 570) & ~halo
    if np.count_nonzero(dark & ~art) > 64:
        return None, "visible ink crossed a fixed art region or filled a blank panel"
    # Red and pink fringe only: orange and skin tones (green well above blue) beside a frame are art.
    fringe = halo & ((r - np.maximum(g, b) >= REDDISH // 2) & (np.abs(g - b) <= REDDISH // 2) | guide_halo(pixels))
    pixels[guides | fringe] = 255
    pixels[(pixels >= WHITE_SNAP).all(axis=2)] = 255
    out = {}
    for index, cell in enumerate(sheet["cells"]):
        if not cell["picture"]:
            continue
        x, y, w, h = cell["output"]
        cut_pixels = pixels[y:y+h, x:x+w]
        x0, y0, x1, y1 = outer(cell)
        entire = pixels[y0:y1, x0:x1]
        ink_count = np.count_nonzero((entire < INK_DARK).any(axis=2))
        if ink_count < 30:
            return None, f"{cell['picture']} has no visible ink"
        overlap = ink_count - np.count_nonzero((cut_pixels < INK_DARK).any(axis=2))
        if overlap:
            picture, _ = panel_canvas(Image.fromarray(entire), (w, h))
        else:
            picture = Image.fromarray(cut_pixels)
        row = {"w": w, "h": h, "sheet": sheet["sheet"], "index": index,
               "registration": REGISTRATION, "crop": cell["output"], "guideOffsetPx": offsets[cell["node"]],
               "cleanPaper": True, "drift": 0}
        if overlap:
            row["codeBandOverflowPixels"] = int(overlap)
        if cell["kind"] == "talk" and sheet.get("lettering") != "integrated":
            row["heads"] = [[round(hx / w, 3), round(hy / h, 3)] for hx, hy in heads(picture)]
        out[cell["picture"]] = (picture, row)
    return out, None


def on_white(source):
    if "A" not in source.getbands() and "transparency" not in source.info:
        return source.convert("RGB")
    layer = source.convert("RGBA")
    page = Image.new("RGB", source.size, "white")
    page.paste(layer, mask=layer.getchannel("A"))
    return page


def open_sheet(path):
    with Image.open(path) as source:
        return on_white(source)


def ink_fill(image):
    """Measure the bounding box of visible ink on the cropped panel's white paper."""
    mask = (np.asarray(on_white(image)) < 232).any(axis=2)
    left, top, right, bottom = Image.fromarray(mask).getbbox() or (0, 0, 0, 0)
    width_fill = round((right - left) / image.width, 4)
    height_fill = round((bottom - top) / image.height, 4)
    ar = image.width / image.height
    axis = "height" if ar <= 0.67 else "width" if ar >= 1.5 else None
    return {"widthFill": width_fill, "heightFill": height_fill, "ar": round(ar, 4), "longAxis": axis,
            "longAxisFill": {"height": height_fill, "width": width_fill}.get(axis)}


def guide_boxes(pixels):
    """Locate complete red rectangular outlines and the inner edges of their strokes."""
    r, g, b = pixels.transpose(2, 0, 1)
    red = guide_red(r, g, b)
    components, _ = ndimage.label(red)
    boxes = {}
    for index, (rows, cols) in enumerate(ndimage.find_objects(components), 1):
        height, width = rows.stop - rows.start, cols.stop - cols.start
        if min(height, width) < 2 * BORDER + 32:
            continue
        outline = components[rows, cols] == index
        strokes = []
        for edge in (outline, outline[::-1], outline.T, outline.T[::-1]):
            edge_width = min(2 * BORDER + 2, edge.shape[0] // 4)
            band = edge[:edge_width]
            # Every column/row along an axis-aligned rectangular edge must stay inside the thin border band;
            # slanted/trapezoidal edges drop below 98% coverage and spill red into the interior.
            if band.any(axis=0).mean() < .98:
                break
            inner = np.flatnonzero(band.mean(axis=1) >= .95)
            if not len(inner):
                break
            strokes.append(int(inner[-1]) + 1)
        if len(strokes) != 4:
            continue
        top, bottom, left, right = strokes
        interior = outline[top:height - bottom, left:width - right]
        if interior.size and (interior.mean() > .002 or int(interior.sum()) > 24):
            continue
        box = (cols.start, rows.start, cols.stop, rows.stop)
        boxes[box] = (cols.start + left + 2, rows.start + top + 2,
                      cols.stop - right - 2, rows.stop - bottom - 2)
    return boxes


def recover_registration(sheet, raw, template):
    """Fit artwork from unambiguous returned guide interiors onto the original stencil."""
    image = open_sheet(raw)
    reference = open_sheet(template)
    if image.size != reference.size or reference.size != tuple(sheet["size"]):
        raise ValueError("Guide recovery requires the original canvas size")

    pixels = np.asarray(image)
    cells = sheet["cells"]
    boxes = guide_boxes(pixels)
    pairs = match(cells, list(boxes)) if len(boxes) == len(cells) else None
    if pairs is None:
        raise ValueError(f"Expected {len(cells)} unambiguous red outlines, found {len(boxes)}")
    outside = pixels.sum(axis=2) < 570
    page = Image.new("RGB", reference.size, "white")
    for cell, box in zip(cells, pairs):
        left, top, right, bottom = box
        x, y, ex, ey = outer(cell)
        # A modest change in aspect can result from a redrawn guide. Larger
        # changes or shifts can indicate a rearranged page or a red object.
        aspect_change = abs(math.log((right - left) * (ey - y) / ((bottom - top) * (ex - x))))
        edge_drift = max(abs(a - b) for a, b in zip(box, (x, y, ex, ey)))
        if aspect_change > .30 or edge_drift > .08 * max(reference.size):
            raise ValueError(f"Returned guide diverges from the fixed layout for {cell['node']}")
        # Include the antialiased outer fringe in the area assigned to the outline.
        outside[max(0, top - 2):bottom + 2, max(0, left - 2):right + 2] = False
        art = image.crop(boxes[box])
        if not cell["picture"]:
            if np.count_nonzero(np.asarray(art).sum(axis=2) < 570) > 64:
                raise ValueError(f"Returned ink fills the blank cell {cell['node']}")
            continue
        # Fit once, directly into the output region. Full-frame guides may
        # enclose art extending into the reserved overlay lettering strip.
        ox, oy, w, h = cell["output"]
        pad = BORDER + 3
        fitted, _ = panel_canvas(art, (w - 2 * pad, h - 2 * pad))
        page.paste(fitted, (ox + pad, oy + pad))

    if np.count_nonzero(outside) > 64:
        raise ValueError("Returned ink crosses the red guides; cropping would discard artwork")
    stencil = (np.asarray(reference) == (255, 0, 0)).all(axis=2)
    page.paste(reference, mask=Image.fromarray(stencil))
    return page


def cut(sheet, picture_path):
    """Return ({picture id: (image, entry)}, None) or (None, refusal message). Writes nothing."""
    registered = sheet.get("registration") == REGISTRATION
    if registered:
        im = open_sheet(picture_path)
    else:
        with Image.open(picture_path) as source:
            im = source.convert("RGB")
    if registered:
        return registered_cut(sheet, im)
    boxes = detect(im)
    cells = sheet["cells"]
    if len(boxes) != len(cells):
        return None, f"cell count mismatch: picture has {len(boxes)} cells, sheet {sheet['sheet']} has {len(cells)}"
    boxes = match(cells, boxes)
    if boxes is None:
        return None, f"the cells found do not line up with the cells of sheet {sheet['sheet']}"
    out = {}
    for index, (cell, box) in enumerate(zip(cells, boxes)):
        if cell["picture"] is None:
            continue
        ox0, oy0, ox1, oy1 = outer(cell)
        model_aspect = (box[2] - box[0]) / (box[3] - box[1])
        integrated = sheet.get("lettering") == "integrated"
        if integrated:
            pixels, overflow = clean(im, area_box(cell, box, "rect")), False
        else:
            pixels, overflow = picture_pixels(im, cell, box)
        if np.count_nonzero((pixels < INK_DARK).any(axis=2)) < 30:
            return None, f"{cell['picture']} has no visible ink"
        picture = Image.fromarray(pixels)
        entry = {"file": f"art/{slug(cell['picture'])}.png", "w": picture.width, "h": picture.height,
                 "sheet": sheet["sheet"], "index": index,
                 "drift": round(abs(math.log(model_aspect / ((ox1 - ox0) / (oy1 - oy0)))), 3)}
        if integrated:
            entry["cleanPaper"] = True
        if overflow:
            entry["keptLetteringOverflow"] = True
        if cell["kind"] == "talk" and not integrated:
            entry["heads"] = [[round(hx / picture.width, 3), round(hy / picture.height, 3)] for hx, hy in heads(picture)]
        out[cell["picture"]] = (picture, entry)
    return out, None
