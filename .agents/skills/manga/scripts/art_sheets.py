"""Draw one ImageGen reference sheet from each selected parent frame."""

import math
import textwrap

from PIL import Image, ImageDraw, ImageFont

BORDER = 5
MARGIN = 24
MIN_GAP = 14
PIXELS = 1536 * 1024
STYLE = (
    "Thin black hand-drawn lines on white, with one small orange accent per drawing. "
    "Use simple props and anonymous stick figures with round heads. Separate silhouettes clearly. "
    "Use every reference border and preserve the cells, their order, proportions, gaps and margins. "
    "Keep gray areas and unnumbered cells white and empty. Replace each number with its drawing. "
    "Keep a little space between the ink and the border. Use no lettering, speech bubbles, "
    "labels, numbers, logos, decoration, or watermarks."
)


def area_for(rect, letters, talk=False):
    """Reserve space for code-set lettering before fitting any image."""
    x, y, w, h = rect
    if not any(letters):
        return rect
    on_left = not talk and w / h >= 1.65
    text_width = w * 0.37 if on_left else w
    rows = sum(len(textwrap.wrap(line, width=max(8, round(text_width / (h * 0.039)))))
               for line in letters if line)
    if on_left:
        return [x + round(w * 0.39), y, w - round(w * 0.39), h]
    lines = min(0.52, max(0.18, 0.06 + rows * 0.089))
    band = round(h * lines)
    return [x, y + band, w, h - band]


def sheet_geometry(frames, parent):
    nodes = frames["nodes"]
    px, py, pw, ph = nodes[parent]["box"]
    ratio = pw / ph
    base_w = math.sqrt(PIXELS * ratio)
    base_h = base_w / ratio
    width = 16 * math.ceil((base_w + 2 * MARGIN) / 16)
    height = 16 * math.ceil((base_h + 2 * MARGIN) / 16)
    scale = min((width - 2 * MARGIN) / pw, (height - 2 * MARGIN) / ph)
    ox, oy = (width - pw * scale) / 2, (height - ph * scale) / 2
    inset = max(0, (MIN_GAP - nodes[parent].get("gap", 0) * scale) / 2)
    boxes = {}
    for child in nodes[parent]["kids"]:
        x, y, w, h = nodes[child]["box"]
        left = round(ox + (x - px) * scale + inset)
        top = round(oy + (y - py) * scale + inset)
        right = round(ox + (x + w - px) * scale - inset)
        bottom = round(oy + (y + h - py) * scale - inset)
        boxes[child] = left, top, right, bottom
    return (width, height), boxes


def draw_sheet(name, parent, frames, by_id, selected, stages, reference):
    size, boxes = sheet_geometry(frames, parent)
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    cells, directions = [], []
    for node_id, (left, top, right, bottom) in boxes.items():
        node = by_id[node_id]
        rect = [left + BORDER, top + BORDER, right - left - 2 * BORDER, bottom - top - 2 * BORDER]
        if min(rect[2:]) < 32:
            raise ValueError(f"{node_id} is too small for reliable artwork extraction")
        draw.rectangle((left, top, right - 1, bottom - 1), fill="#e8e8e8", outline="#111111", width=BORDER)
        art = node["picture"] if node_id in selected else None
        cell = {"node": node_id, "rect": rect, "picture": None, "kind": "blank"}
        cells.append(cell)
        if art is None:
            continue
        ax, ay, aw, ah = area_for(rect, node["letters"], art["kind"] == "talk")
        if min(aw, ah) < 32:
            raise ValueError(f"{node_id} has too little space left for artwork")
        number = len(directions) + 1
        label = ImageFont.load_default(size=min(50, max(16, round(min(aw, ah) * 0.18))))
        draw.rectangle((ax, ay, ax + aw - 1, ay + ah - 1), fill="white")
        draw.text((ax + aw / 2, ay + ah / 2), str(number), font=label, fill="#999999", anchor="mm")
        stage = stages[art["route"]]
        props = " ".join(prop["look"] for prop in stage["props"])
        cast = {person["id"]: person["look"] for person in stage["cast"]}
        speakers = [cast[who] for who in art["speakers"]]
        if speakers:
            arrangement = " from left to right: " if len(speakers) > 1 else ": "
            people = f" Show exactly {len(speakers)} figure(s){arrangement}{'; '.join(speakers)}."
        else:
            people = ""
        directions.append(f"{number}. Picture area {aw}:{ah}. {art['direction']} Props: {props}{people}")
        cell.update(picture=art["id"], area=[ax, ay, aw, ah], kind=art["kind"], speakers=art["speakers"])
    image.save(reference)
    prompt = "\n\n".join([
        "Use case: illustration-story. Fill the numbered areas on reference image 1.",
        f"The reference canvas is {size[0]}:{size[1]}. {STYLE}",
        "\n".join(directions),
    ])
    return {"sheet": name, "node": parent, "size": size, "cells": cells}, prompt
