# Illustrating fixed cuts

Illustration runs on a finished edition. Use Node.js and a Python environment with [illustration requirements](../requirements-art.txt).

```sh
python3 "$skill/scripts/artwork.py" prepare --edition "$edition" --out "$edition/illustration"
```

Pass `--route ROUTE_ID` to illustrate one home route first. The command writes `frames.json` and `image-jobs.json`. The frames come from the existing cut dictionary's ratio table, seeds, and ranking functions including `innerOptions`, `dist`, and `nbPen`. The cut tree supplies reading order and emphasis grades. The geometry stays fixed during illustration and when a reader later opens the cut.

## Run ImageGen

1. For each selected job in `image-jobs.json`, read the prompt and inspect the reference PNG. The PNG is the exact parent cut's child layout with reserved lettering and evidence areas. Read any deliberate words inside a picture from the script when composing the later lettering. Keep source excerpts, credentials, and private identifiers out of prompts. Edit scene directions that include unnecessary identifiers into generic visual descriptions.
2. Send the PNG as a layout reference and its prompt to Codex's built-in `image_gen` tool. The tool writes the image and gives its path. Use the built-in tool for each selected sheet. If it is unavailable, deliver the prepared image jobs so the user can see where illustration stopped. The workflow uses the signed-in Codex tool and needs no separate image API key.
3. Inspect the returned sheet. Check the number and location of cuts, the decisive visual action, and the space for lettering. Import it with the exact job ID. Run imports sequentially for a shared manifest.

```sh
python3 "$skill/scripts/artwork.py" ingest --out "$edition/illustration" \
  --job "$job_id" --image "$generated_image"
```

The importer matches cells by position, crops the drawing areas without stretching them, and saves the original and the separate panel PNGs. It records aspect drift and candidate speaker anchors in `art/manifest.json`. Use the original script for captions and plain dialogue with short leader lines aimed at the speakers. Treat a speaker-anchor warning as a cue to check the artwork visually. Keep the fixed geometry from `frames.json`; if the returned picture differs slightly, fit it proportionally in the picture area. When a sheet cannot be matched, keep the original outside the crop manifest and report the missing panels. An additional model call is optional when its result is wanted.

The artwork pack is suitable for a later reader that pairs the fixed rectangles with code-set text and panel images.
