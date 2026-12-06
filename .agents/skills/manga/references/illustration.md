# Illustrating fixed cuts

Start with the finished metro and script. Use Node.js and a Python environment with [illustration requirements](../requirements-art.txt).

```sh
python3 "$skill/scripts/artwork.py" prepare --edition "$edition" --out "$edition/illustration"
```

Use `--route ROUTE_ID` for one route or `--parent CUT_ID` for that parent's exact sheet. The cut dictionary chooses the rectangles. Its `innerOptions`, `dist`, and `nbPen` stay the same throughout illustration and when the reader opens a panel.

Edit each job's PNG from `image-jobs.json` in place with Codex's built-in `image_gen` and its matching prompt. Every job uses a 1024 × 1536 portrait template. The overview uses the complete route page, and opening scenes get their own template with the chosen child rectangles. The pure red `#FF0000` edges are removable registration guides. Ask the model to preserve their geometry and draw inside the numbered areas. With integrated lettering the model also draws the script's panel lettering. A separate style reference can guide the drawing.

Pass `--lettering overlay` to prepare a code-lettered edition. The red guides enclose the actual art regions so the reserved lettering strips stay outside them. The model draws the figures, objects, and quoted words attached to the drawing, such as part names or a diagram's dates. The reader draws the title, borders, text-only panels, date tags, captions, dialogue and speech leaders from the script. The embedded Gaegu font is distributed under its [SIL Open Font License](../assets/reader/gaegu-OFL.txt).

Use simple black stick figures and recurring props on white. Dialogue goes directly on the paper with a thin line to the speaker. Use the script's copy verbatim, with clear glyphs, even spacing and upright baselines. Show only the relationships and outcomes supported by the cited records. Keep unclear outcomes visually open.

```sh
python3 "$skill/scripts/artwork.py" ingest --out "$edition/illustration" \
  --job "$job_id" --image "$generated_image"
```

Ingest retains the original return. It checks page size, red guide coverage near the expected edges, and stray ink. Accepted returns are cut at the original template coordinates. The importer erases the red guides and the reader draws the final borders at the fixed frame coordinates. A rejected return stays out of the artwork manifest. Keep the return with its diagnostic and report any genuinely missing art in the reader. Deliver the composed page or reader. The edit template and raw return are process files.

Use `--full-frame-guides` with code-set lettering when the model needs the complete page grid as a stencil. The guide includes the text reservation, and the fixed art area still has its own coordinates. If an illustration spills into its text reservation, ingest logs the spill and fits the whole drawing proportionally inside the art area. The frame coordinates stay fixed.

For a one-call draft, keep the first return. Read its text and inspect the geometry before delivery. Report any substantive change introduced by the model and link the raw return alongside the assembled page.
