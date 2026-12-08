"""The lettering budget in one place: the brief states it, check_script enforces it, check_reader measures it.

The reader sets every role at one fixed size and never shrinks text to fit, so these counts are what keep a
cell from overflowing. A Hangul syllable in the embedded Gaegu face is about 1.7 times as wide as an average
Latin letter (14.5 px against 8.6 px at 20 px), so a Korean edition gets KO_SCALE of each English count.
"""
import json
import math
import unicodedata

# English counts in code points. Captions carry a complete plain-language explanation (up to three lines);
# dialogue carries one or two natural utterances per beat in visual-first mode.
LIMITS = {"caption": 84, "say": 50, "tag": 15, "textBeat": 110}
# A route or chapter cover must hold COVER_ROOM caption code points, room for one sentence, and an authored
# cover caption has at least COVER_CAP_MIN; both are English counts, scaled like LIMITS.
COVER_ROOM = 30
COVER_CAP_MIN = 20
KO_SCALE = 0.6
SCALES = {"ko": KO_SCALE}
# Smallest body lettering, in screen px, at the page fit of a desktop viewport (the reference one or larger).
MIN_BODY_PX = 12
REFERENCE_VIEWPORT = (1280, 800)
# At or under this viewport width the page fit is an overview; reading happens one cut at a time in focused
# reading (reader.js CONFIG.narrow), whose reading text is at least FOCUS_MIN_PX.
NARROW_PX = 480
FOCUS_MIN_PX = 16
# Width of a wide (East Asian) character in units of an average Latin letter, for band estimates.
WIDE = 1 / KO_SCALE
# The reader's base lettering size in page units (reader.js CONFIG.font).
READER_FONT = 12.5


def scale(lang):
    return SCALES.get(lang, 1.0)


def scaled(count, lang):
    """A code-point budget for writing in lang; zero stays zero, any positive budget keeps at least one."""
    return count if count <= 0 else max(1, round(count * scale(lang)))


def limits(lang):
    return {name: scaled(count, lang) for name, count in LIMITS.items()}


def text_width(text):
    """Width of text in average Latin letters."""
    return sum(WIDE if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def wrapped_rows(text, per_row):
    """Rows text needs at per_row Latin letters per row, breaking at spaces and inside long words."""
    rows = 0
    for paragraph in text.splitlines() or [""]:
        line = 0.0
        rows += 1
        for word in paragraph.split(" "):
            width = text_width(word)
            need = width + (1 if line else 0)
            if line and line + need > per_row:
                rows += 1
                line = 0.0
                need = width
            while need > per_row:
                rows += 1
                need -= per_row
            line += need
    return rows


# How the reader sets a cut's words (reader.css, reader.js layoutCell), in lettering bases. A drawn cut letters in a
# band over its picture that grows up to LETTER_MAX of the cut's height; a cut without a picture letters in the
# whole cut. A cut that opens keeps a BADGE_W x BADGE_H corner at its top right for its "+N" badge.
LETTER_MAX = 0.58
BADGE_W, BADGE_H = 2.7, 1.7
# An average letter's advance in ems of its own size, a little over the embedded Gaegu and the system face (measured
# 0.43 and 0.39 for Latin prose); a Hangul syllable is WIDE of these. ROW_FILL is the share of a row's letters a
# caption keeps after breaking at word ends, and a caption takes at most MAX_ROWS rows.
LATIN_EM = 0.45
ROW_FILL = 0.88
MAX_ROWS = {"en": 3, "ko": 4}
CAP_LINE, HEAD_LINE, BODY_LINE, TAG_BOX = 1.22, 1.2, 1.3, 1.22  # caption, heading, prose and date-tag rows


def per_row(width, lang, size=1.0):
    """Code points of lang's prose that one row `width` bases wide holds at `size` bases."""
    em = LATIN_EM * size * (WIDE if lang == "ko" else 1)
    return max(0, math.floor(width / em * ROW_FILL))


def heading_height(head, width, size, line=HEAD_LINE):
    """Bases a heading takes: its rows at `width`, each `line` of its size, and one row when it is not known yet
    (the reader then letters a fallback title)."""
    return wrapped_rows(head or "", max(1.0, width / (LATIN_EM * size))) * size * line


def dialogue_height(lines, width):
    """Bases a talk cut's lines take, each in half the row as its speaker's lane."""
    return sum(wrapped_rows(say, max(1.0, width / 2 / LATIN_EM)) * CAP_LINE + 0.35 for say in lines)


def rows_in(room, line, lang):
    return max(0, min(MAX_ROWS.get(lang, 3), math.floor(room / line + 1e-9)))


def band_capacity(w, h, *, lang, has_badge, has_tag, head, cover, lines):
    """Caption code points the lettering band over a cut's picture holds once it has grown to LETTER_MAX: its tag,
    a cover's heading and a talk cut's lines take their rows first. A badge is tried beside the words, snug, then
    above them, as the reader does."""
    W, room = w / READER_FONT, LETTER_MAX * h / READER_FONT
    steps = ((3.1, 0.45), (BADGE_W, 0.45), (0.7, BADGE_H)) if has_badge else ((0.7, 0.45),)
    best = 0
    for right, top in steps:
        width = W - 0.7 - right
        left = room - top - 0.2 - (TAG_BOX + 0.2 if has_tag else 0)
        left -= heading_height(head, width, 1.2) + 0.2 if cover else 0
        if lines:
            left -= dialogue_height(lines, width) + 1.3
        best = max(best, rows_in(left, CAP_LINE, lang) * per_row(width, lang))
    return best


def text_capacity(w, h, *, lang, has_badge, has_tag, head, cover, lead, title, has_chip, lines):
    """Caption code points a cut holds without its picture. A cover sets its heading (a title for the root or a
    chapter) beside the badge and its caption as prose under it; code-drawn strips below give way. Any other cut
    centres its tag, heading and caption under the badge's strip, or beside the badge when a tag holds the top row."""
    W, room = w / READER_FONT - 1.4, h / READER_FONT - 0.55 - (BADGE_H if has_chip else 0.6)
    if cover:
        room -= heading_height(head, W - (BADGE_W if has_badge else 0), 1.5 if title else 1.2) + 0.35
        return rows_in(room, BODY_LINE, lang) * per_row(W, lang)
    if has_badge and not has_tag:
        room -= BADGE_H - 0.55
    room -= TAG_BOX + 0.35 if has_tag else 0
    room -= heading_height(head, W, 1.2, CAP_LINE) + 0.15 if lead else 0
    if lines:
        room -= dialogue_height(lines, W) + 0.35
    return rows_in(room, CAP_LINE, lang) * per_row(W, lang)


def caption_capacity(w, h, *, lang="en", has_badge=False, has_tag=False, head="", cover=False, lead=False,
                     title=False, has_chip=False, lines=()):
    """Caption code points a w x h cut (stage units) holds both drawn and without its picture, within the caption
    budget. A `cover` letters its heading `head` over its picture and without it, at the root or chapter title size
    when `title`; a station's face (`lead`) letters it only without its picture. `has_chip` reserves a connection
    chip's row; `lines` are a talk cut's dialogue."""
    drawn = band_capacity(w, h, lang=lang, has_badge=has_badge, has_tag=has_tag, head=head, cover=cover, lines=lines)
    plain = text_capacity(w, h, lang=lang, has_badge=has_badge, has_tag=has_tag, head=head, cover=cover, lead=lead,
                          title=title, has_chip=has_chip, lines=lines)
    return min(limits(lang)["caption"], drawn, plain)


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
