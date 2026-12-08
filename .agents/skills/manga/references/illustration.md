# Illustrating fixed cuts

Start with the finished metro and script. Use Node.js and a Python environment with [illustration requirements](../requirements-art.txt). Follow the locked order: **beats (`grade` + `preferShape`) → `artwork.py geometry` (`panel-geometry.json`, pure art `art_ar` & `tall`/`square`/`wide` bucket) → axis-tailored `pic` directions → `artwork.py prepare` sheets → ImageGen**.

```sh
python3 "$skill/scripts/artwork.py" geometry --edition "$edition" --out "$edition/illustration"
# Tailor script.parts pic directions to each cut's tall/square/wide bucket and re-run finish, then:
python3 "$skill/scripts/artwork.py" prepare --edition "$edition" --out "$edition/illustration"
```

Use `--route ROUTE_ID` for one route or `--parent CUT_ID` for that parent's exact sheet. The cut dictionary chooses the rectangles. Its `innerOptions`, `dist`, and `nbPen` stay the same throughout illustration and when the reader opens a panel. Once `artwork.py prepare` has drawn the sheets, the rectangles stay where the art was drawn: editing captions, dialogue words or cited facts, preparing again for a metro edit that changes no picture, or a new cut dictionary never moves a cut, with or without `--rebuild-frames`. The artwork belongs to the script whose visual fingerprint the run recorded: the stages it is drawn on, and each picture's direction, visual, marks, labels, speakers and evidence restrictions (`avoid`), grade, emphasis, shape and scene list, plus every word its sheet tells the model to draw with `--lettering integrated`, including a route question a cover letters in place of a caption. Changing any of them needs a new illustration folder; `prepare` refuses the old folder and the reader refuses its artwork.

Edit each job's PNG from `image-jobs.json` in place with Codex's built-in `image_gen` and its matching prompt. The comic page uses 276 × 400 world units, and each openable cut splits in-place inside its world rectangle while preparing its illustration sheet on an aspect-matched full-area stage (110,400 world units, ratio clamped to 0.45–3.0). A stage wider than 1.15 times its height uses a 1536 × 1024 landscape sheet. The other stages use 1024 × 1536 sheets. Preserve every opaque `#FF0000` guide pixel at its original coordinate as a strict 90° axis-aligned rectangle; slanted, tilted, or trapezoidal red frames are forbidden and rejected at ingest. Keep all ink at least 6% inside every guide edge, show entire figures and objects above the bottom border, and leave the bottom-right 14% corner clear for the depth badge. With `--lettering integrated` the model draws the panel lettering at the font sizes given in the prompt.

Code-set lettering (`--lettering overlay`) is the default. The red guides enclose the actual art regions so the reserved lettering strips stay outside them. The model draws the figures, objects, and quoted words attached to the drawing, such as part names or a diagram's dates. The reader draws the title, borders, text-only panels, date tags, captions, dialogue and speech leaders from the script. The comic's words (titles, heads, captions, dialogue and date tags) use the embedded Gaegu face and prose and labels use the system face, so a page has two families. Each role has one size, a fixed multiple of the cell's base size, collected as variables at the top of `reader.css`. The embedded Gaegu font is distributed under its [SIL Open Font License](../assets/reader/gaegu-OFL.txt).

Use simple black stick figures and recurring props on white. Dialogue goes directly on the paper with a thin line to the speaker. Use the script's copy verbatim, with clear glyphs, even spacing and upright baselines. Show only the relationships and outcomes supported by the cited records. Keep unclear outcomes visually open.

Give each state on a map its own visible shape, fill, or line pattern. Show a compact legend or a labeled side-by-side contrast in the cut. Keep each symbol and color tied to one meaning throughout the sequence. A solid checkmark asserts completion. Draw an open outline or a partial fill for a partial or unverified result and label what remains open.

```sh
python3 "$skill/scripts/artwork.py" ingest --out "$edition/illustration" \
  --job "$job_id" --image "$generated_image"
```

Ingest retains the original return. It checks page size, the red guides, and stray ink. Each guide edge must sit within 1px of its place in red within 96 per channel of #FF0000; image models redraw edges about that far, and compression and light blur stay inside the colour tolerance. A guide edge that is missing, more than 1px from its place along most of its length, or more than 2px off along over 2% of it fails as a position error, and a guide in place but outside the colour tolerance fails as a colour error. Pure red away from every guide fails as a stray mark. The manifest records each picture's largest edge offset as `guideOffsetPx`. Accepted returns are cut at the original template coordinates. The importer erases the red guides and the reader draws the final borders at the fixed frame coordinates. A rejected return stays out of the artwork manifest. Keep the return and diagnostic and identify any missing art in the reader.

Use `--full-frame-guides` with code-set lettering when the model needs the complete page grid as a stencil. The guide includes the text reservation, and the fixed art area still has its own coordinates. If an illustration spills into its text reservation, ingest logs the spill and fits the whole drawing proportionally inside the art area. The frame coordinates stay fixed.

## Review the composed reader

1. Build the selected scope with `--require-art --rebuild-frames`. Run both deterministic gates first:
   - `python3 "$skill/scripts/check_invariants.py" --edition "$edition"` (verifies Metro 100% coverage, dedicated replacement, legal `cutdict` Z-order, and size-importance monotonicity; add the build's `--art DIR` when the artwork lives outside `$edition/illustration`).
   - `python3 "$skill/scripts/check_reader.py" --edition "$edition" --min-px 16 --viewport 1280x800 --viewport 1440x900 --viewport 1920x1080 --viewport 390x844 --viewport 320x568 --screenshots "$edition/review"` (clicks every openable cut at every viewport, checks `Escape` round-trip, dynamic zoom, clean dimmed neighbor context, zero parent-face show-through, zero HUD overlap, zero clipping, desktop `>= 16px`, and mobile focused-cut `>= 16px`).
2. Inspect the rendered screenshots at overview and every opened level:
   - **One style**: every sheet uses the same flat, single-weight outline style. Regenerate with ImageGen any sheet that comes back hatched, shaded, or engraved.
   - Read the Korean or English heading and caption on every first-page cover. Check that the drawing shows what the group contains and each opened page asks a distinct question.
   - **Z-order eye flow**: verify the eye naturally travels `1 → 2 → ... → N` without hesitating or backtracking.
   - **Size-importance match**: verify the largest cut on each page is genuinely the most important concept for understanding.
   - **Caption-covered check**: confirm prop states, transitions, and before/after contrasts read visually without relying on captions or decorative stick figures.
   - **Visual hygiene**: check for clipped ink, blurry raster artifacts, leftover model borders/numbers, seams, and wasted empty bands. On recovered sheets (`--recover-guides`), compare against the raw return at matched display width.
3. Fix only the failing sheet or script beat. When an ImageGen return fails strict 1px registration only because a red guide shifted or nicked slightly while the drawing itself is accurate and legible, re-run `artwork.py ingest --recover-guides` to snap the guide cleanly rather than discarding the illustration. When the drawing itself has a factual, composition, or legibility defect, regenerate or edit that job with ImageGen — never substitute programmatic PIL/SVG box-and-arrow diagrams for ImageGen comic art. Re-ingest, rebuild with `--rebuild-frames`, and re-run both gates until all checks pass. Keep both raw and replacement returns for comparison.
