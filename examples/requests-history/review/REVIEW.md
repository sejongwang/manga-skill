# Composed reader review

Reviewed on 2026-12-08, following [Review the composed reader](../../../.agents/skills/manga/references/illustration.md#review-the-composed-reader). The screenshots in this folder are the 1280 × 800 views of the `check_reader.py` run below.

## Gates

- `manga.py finish`, then `build_reader.py --edition examples/requests-history --require-art`, built the reader with all 44 pictures.
- `check_invariants.py --edition examples/requests-history` passed with one warning: the drawing of the `test-fixtures` face spans 44.5% of its panel's width.
- `check_reader.py --edition examples/requests-history --min-px 16` passed all 175 views at 1280 × 800, 1440 × 900, 1920 × 1080, 390 × 844 and 320 × 568.

## What was done by hand

- The script was edited after the drawings were made (words the reader letters, not picture directions). The sheet prompts and sheet layouts regenerated from the final script are byte-identical to the 17 the drawings were made from, and the artwork records carry the fingerprint of the final script on that basis.
- The three `workbench` faces come from a second run on a sheet prepared with `--full-frame-guides`. Their entries were merged into `illustration/art/manifest.json` by the agent, not by `ingest`.
- One speech-leader anchor in the manifest was corrected by the agent after the importer took the proxy arch for a speaker.

## Composition

| View | Result |
| --- | --- |
| Page fit (two chapter covers) | Pass with a note: "The HTTP trip" is the larger cover and its drawing leaves white paper above and below it. |
| `network` opened (three route covers) | Pass. Each cover says what its term means before any change to it. |
| `proxy` opened | Pass with a note: the link chip to the shared station is cut short as "Keeping Pytho…". |
| `proxy-entry` opened | Pass. The one dialogue cut: a question and its answer about why a request goes through a proxy. |
| `proxy-split`, `json`, `wire`, `files`, `runtime`, `workbench` opened | Pass. |
| `workshop` opened (three route covers) | Pass. |

## Still open

- The page title is the repository's name alone.
- Entries in the Sources dialog name the commit and path without a link to the host.
- Labels drawn inside the pictures ("Proxy", "Map", "Letter") are in the illustrator's hand and do not match the reader's lettering.
- Two or more people should confirm that most cuts read with the captions covered. This has not been done yet.
