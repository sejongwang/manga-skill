"""The lettering budget in one place: the brief states it, check_script enforces it, check_reader measures it.

The reader sets every role at one fixed size and never shrinks text to fit, so these counts are what keep a
cell from overflowing. A Hangul syllable in the embedded Gaegu face is about 1.7 times as wide as an average
Latin letter (14.5 px against 8.6 px at 20 px), so a Korean edition gets KO_SCALE of each English count.
"""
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


def caption_capacity(w, h, *, lang="en", has_badge=False, has_tag=False):
    """Estimated max caption code points that fit cleanly inside LETTER_MAX (0.58) for this cut's geometry."""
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
