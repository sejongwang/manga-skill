# Illustrating fixed cuts

Start with the finished metro and script. Use Node.js and a Python environment with [illustration requirements](../requirements-art.txt).

```sh
python3 "$skill/scripts/artwork.py" prepare --edition "$edition" --out "$edition/illustration"
```

Use `--route ROUTE_ID` for one route or `--parent CUT_ID` for that parent's exact sheet. The cut dictionary chooses the rectangles. Its `innerOptions`, `dist`, and `nbPen` stay the same throughout illustration and when the reader opens a panel.

Edit each job's PNG from `image-jobs.json` in place with Codex's built-in `image_gen` and its matching prompt. Every job uses a 1024 × 1536 portrait template. The overview uses the complete route page, and opening scenes get their own template with the chosen child rectangles. Ask the model to preserve every opaque `#FF0000` guide pixel at its original coordinate and draw inside the numbered areas. With `--lettering integrated` the model also draws the script's panel lettering, at the font sizes the prompt states for each role. A separate style reference can guide the drawing.

Code-set lettering (`--lettering overlay`) is the default. The red guides enclose the actual art regions so the reserved lettering strips stay outside them. The model draws the figures, objects, and quoted words attached to the drawing, such as part names or a diagram's dates. The reader draws the title, borders, text-only panels, date tags, captions, dialogue and speech leaders from the script. The comic's words (titles, heads, captions, dialogue and date tags) use the embedded Gaegu face and prose and labels use the system face, so a page has two families. Each role has one size, a fixed multiple of the cell's base size, collected as variables at the top of `reader.css`. The embedded Gaegu font is distributed under its [SIL Open Font License](../assets/reader/gaegu-OFL.txt).

Use simple black stick figures and recurring props on white. Dialogue goes directly on the paper with a thin line to the speaker. Use the script's copy verbatim, with clear glyphs, even spacing and upright baselines. Show only the relationships and outcomes supported by the cited records. Keep unclear outcomes visually open.

```sh
python3 "$skill/scripts/artwork.py" ingest --out "$edition/illustration" \
  --job "$job_id" --image "$generated_image"
```

Ingest retains the original return. It checks page size, the red guides, and stray ink. Each guide edge must sit within 1px of its place in red within 96 per channel of #FF0000; image models redraw edges about that far, and compression and light blur stay inside the colour tolerance. A guide edge that is missing, more than 1px from its place along most of its length, or more than 2px off along over 2% of it fails as a position error, and a guide in place but outside the colour tolerance fails as a colour error. Pure red away from every guide fails as a stray mark. The manifest records each picture's largest edge offset as `guideOffsetPx`. Accepted returns are cut at the original template coordinates. The importer erases the red guides and the reader draws the final borders at the fixed frame coordinates. A rejected return stays out of the artwork manifest. Keep the return and diagnostic and identify any missing art in the reader.

Use `--full-frame-guides` with code-set lettering when the model needs the complete page grid as a stencil. The guide includes the text reservation, and the fixed art area still has its own coordinates. If an illustration spills into its text reservation, ingest logs the spill and fits the whole drawing proportionally inside the art area. The frame coordinates stay fixed.

## Review the composed reader

Use the intended viewport at the default page-fit zoom and open a representative split at its normal reading zoom. Check that the main subject and its state are easy to see, the lettering can be read, and the white space separates elements without pushing the action into a small strip. Check code-set lettering and speech leaders in the final reader. Run `check_reader.py --edition "$edition" --screenshots "$edition/review"` first: it measures the page-fit view and every opened cut, fails clipped cells, mixed sizes within a role, more than two families and reading text under 12 px, and saves a screenshot of each view for this review. Judge each composition by its own rectangle. A tall cell can stack a sequence or show a close-up. A shallow cell can place the same objects side by side.

Before replacing a generated sheet, keep the first return and compare it beside the candidate reader. Match the displayed width of the panel grid and keep both images proportional. Use the first raw sheet as the reference if registration failed. Compare the overview and each changed split page. Look for smaller subjects, newly empty bands, and smaller or weaker lettering. Keep the comparison and record which panels pass or need work. Lay out the subject and lettering for each native art rectangle before drawing a correction.

If a correction makes a scene harder to read, revise its composition before using it in the illustrated edition. Report registration and composition as separate results. If no registered, readable version is available, deliver the readable script draft and identify the missing or provisional art. For a one-call draft, review the first return, report any substantive issues, and link it alongside the assembled page.
