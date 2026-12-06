"""Cut what the image model returned for one sheet into one clean picture per picture cell.

Finds the cells in the returned picture itself (the model picks its own output size and draws each cell a little
off the sheet's proportions), refuses a cell count that differs from the sheet, matches each found cell to the
sheet cell at the same place, takes each picture cell's picture area (the same share of the found cell that `area`
is of `rect` on the sheet), turns the paper pure white, erases border remnants along the edges, finds the figures'
heads in dialogue cells. The area is kept
whole, not trimmed to its ink, so each picture keeps the aspect of the area it was drawn for."""
import math

import numpy as np
from PIL import Image
from scipy import ndimage

from art_sheets import BORDER
from comic_lib import slug
CELL_DARK = 110      # border lines are darker than this; the grey numbers and the reserved marks are lighter
INK_DARK = 150       # line art for erasing remnants and finding figures
WHITE_SNAP = 235     # a pixel whose every channel is at least this after normalising is paper
REMNANT = 0.35       # a row or column along the edge with this share of grey pixels is left of a border
# Grey enough to be a border's anti-aliased fringe. On the stored model returns 3 to 4% of light pixels fall below
# this after normalising, so a row that is 35% below it is a border remnant, not paper noise.
REMNANT_GREY = 245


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


def area_box(cell, box):
    """The picture area in the returned picture: the same share of the found cell that `area` is of its outer box."""
    ox0, oy0, ox1, oy1 = outer(cell)
    x0, y0, x1, y1 = box
    sx, sy = (x1 - x0) / (ox1 - ox0), (y1 - y0) / (oy1 - oy0)
    ax, ay, aw, ah = cell["area"]
    return (round(x0 + (ax - ox0) * sx), round(y0 + (ay - oy0) * sy),
            round(x0 + (ax + aw - ox0) * sx), round(y0 + (ay + ah - oy0) * sy))


def erase_edge(a, grey, reach):
    """Erase border remnants along the top edge of `a` (callers pass flipped and transposed views for the other
    edges): everything above the deepest grey row within reach, then on each column the grey run that starts at
    the edge, up to reach deep, which is where a slightly tilted border crosses the crop edge for part of its length."""
    hit = [i for i in range(reach) if grey[i].mean() > REMNANT]
    if hit:
        a[:max(hit) + 1] = 255
        grey[:max(hit) + 1] = False
    run = np.cumprod(grey[:reach], axis=0).astype(bool)
    a[:reach][run] = 255


def clean(im, box):
    """The area on pure white paper with border remnants along its edges erased. The crop keeps its size."""
    x0, y0, x1, y1 = box
    a = np.asarray(im.crop(box)).astype(float)
    light = a[a.mean(axis=2) > 180]
    paper = np.median(light, axis=0) if len(light) else np.full(3, 255.0)
    a = np.clip(a * (255 / np.maximum(paper, 1)), 0, 255)
    grey = a.mean(axis=2) < REMNANT_GREY
    reach = max(10, round(min(x1 - x0, y1 - y0) * 0.03))
    reach = min(reach, a.shape[0], a.shape[1])
    for view, mask in ((a, grey), (a[::-1], grey[::-1]), (a.transpose(1, 0, 2), grey.T),
                       (a.transpose(1, 0, 2)[::-1], grey.T[::-1])):
        erase_edge(view, mask, reach)
    a[(a >= WHITE_SNAP).all(axis=2)] = 255
    return a.astype(np.uint8)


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


def cut(sheet, picture_path):
    """Return ({picture id: (image, entry)}, None) or (None, refusal message). Writes nothing."""
    im = Image.open(picture_path).convert("RGB")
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
        pixels = clean(im, area_box(cell, box))
        if np.count_nonzero((pixels < INK_DARK).any(axis=2)) < 30:
            return None, f"{cell['picture']} has no visible ink"
        picture = Image.fromarray(pixels)
        entry = {"file": f"art/{slug(cell['picture'])}.png", "w": picture.width, "h": picture.height,
                 "sheet": sheet["sheet"], "index": index,
                 "drift": round(abs(math.log(model_aspect / ((ox1 - ox0) / (oy1 - oy0)))), 3)}
        if cell["kind"] == "talk":
            entry["heads"] = [[round(hx / picture.width, 3), round(hy / picture.height, 3)] for hx, hy in heads(picture)]
        out[cell["picture"]] = (picture, entry)
    return out, None
