---
name: manga
description: Create an illustrated, zoomable comic from a codebase, a bounded Git history, or a collection of records. Preserve source links and use fixed panels as readers zoom and open details.
license: MIT
---

# Manga

Deliver an offline, zoomable comic. Its outer cuts carry the story. Opening a cut reveals its next scenes inside the same rectangle. The number in the lower-right corner shows how many more levels the reader can open from that cut. At the deepest available cut, the corner source link opens records and unknowns in a dialog at the current zoom. A request for a plan, script, or data ends at the corresponding JSON output.

## Build the story

1. Resolve the repository and scope from the request. With no repository argument, use the current project and its committed HEAD. Write to a new edition directory outside the analyzed checkout unless the user supplies a destination. Follow [Evidence and metro drafting](references/metro.md) for a local or hosted repository, source snapshot, or collection of records. Pin the requested boundaries before selecting the story.
2. Write an English metro draft with a question for each route and evidence for every station and leg. Reuse a station ID when routes share an event. An existing logical metro can serve as the draft. Run `prepare` and check the placement warnings.
3. Reuse existing route fragments, scene directions, captions, and dialogue where the records support them. Define recurring props for new scenes. Write the route fragments under `script.parts/` using the generated briefs and [Writing the script](references/script.md). Run `finish` to validate and merge them. Read the page with each expanded sequence in place of its closed face. The preceding and following panels should still connect. Give each split two or three consecutive scenes.

Set `skill` to the absolute directory containing the loaded `SKILL.md` and `edition` to the output directory.

```sh
python3 "$skill/scripts/manga.py" prepare --draft "$edition/metro-draft.json" --out "$edition"
python3 "$skill/scripts/manga.py" finish --out "$edition"
```

Pass `--git-index "$edition/git-index.json"` and `--repository <checkout>` to `prepare` for Git-backed editions and `--lang ko` for a Korean reader. A Korean edition's lettering budget is 60% of the English one, since a Hangul syllable sets about 1.7 times as wide; the brief states the numbers and `finish` enforces them. Install the [planning requirements](requirements.txt) into a virtual environment when needed.

## Illustrate the panels

For a complete comic, follow [Illustrating fixed cuts](references/illustration.md). Choose the frames, then edit the fixed portrait template with ImageGen. Preserve the red registration edges and keep the artwork inside the requested areas. Import only successful registrations. Give opened cuts new scenes from the route's sources and compose them in their own fixed rectangles. By default the reader sets the lettering (`--lettering overlay`): ImageGen receives only the scripted in-drawing labels, and the reader draws the remaining lettering and final borders. `--lettering integrated` has ImageGen draw lettering and art together at stated sizes, which the reader cannot check.

## Publish the reader

After importing the art, build the reader. For an existing illustrated edition, reuse its frames and panel images. When ImageGen is unavailable or images are pending, publish a readable draft from the available script and sources and identify the missing art.

```sh
python3 "$skill/scripts/build_reader.py" --edition "$edition"
```

The default file is `reader/index.html` inside the edition. Use `--art PATH` for a separately stored illustration directory and `--root CUT_ID` to start with one chapter or route. Then check the lettering in a headless Chromium (Node.js 22 or later):

```sh
python3 "$skill/scripts/check_reader.py" --edition "$edition"
```

It fails when a cell clips its text, a role has two sizes, the page uses more than two font families, or the smallest reading text is under 12 px, measured in a 1280 × 800 viewport at the default page-fit zoom and with each cut that has children opened. The reader never shrinks text to fit, so shorten the named text and rebuild. Open the result and verify zoom, one in-place split, and its source links. Compare the SVG image bounds to their intended frame or reserved art area and inspect for residual model borders or seams. Before delivering an illustrated edition, [review the composition at reading size](references/illustration.md#review-the-composed-reader). Deliver the reader, the covered range, and any material gaps. Keep the metro, script, placement plan, frames, and generated artwork with the edition.
