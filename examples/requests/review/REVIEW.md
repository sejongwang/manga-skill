# Composed reader review

Reviewed on 2026-12-08 after the cuts were redrawn for the in-place reader, following [Review the composed reader](../../../.agents/skills/manga/references/illustration.md#review-the-composed-reader). The script, its fragments, the metro and the placement plan are the ones the earlier artwork was drawn for. The frames changed: the in-place reader sizes each cut by its grade, so 16 of the 17 cut rectangles moved and the earlier drawings no longer matched their cells.

## Gates

- `manga.py finish`, then `build_reader.py --edition examples/requests --require-art`, built the reader with all 15 pictures.
- `check_invariants.py --edition examples/requests` passed.
- `check_reader.py --edition examples/requests --min-px 16` passed all 62 views at 1280 × 800, 1440 × 900, 1920 × 1080, 390 × 844 and 320 × 568. The screenshots in this folder are the 1280 × 800 views of that run.

## How the art was made

The six jobs were drawn with Codex's built-in `image_gen`, each sheet attached with its `.prompt.txt` as the instructions. Fourteen returns were made across the six jobs. `illustration/returns/` keeps the one each job was imported from.

| Job | Returns | Import |
| --- | --- | --- |
| `cut_root-3f6f1067` | 2 | The first return broke the lower guide where the date labels spilled. The second registered as drawn. |
| `cut_route_regression-6f6761c9` | 1 | The bottom edge of one cell had shifted. Guide recovery registered all four pictures; the recovered sheet is in `illustration/registered/`. |
| `cut_event_send-rebuilds-proxies-f33cf724` | 2 | The first return needed guide recovery. The second registered as drawn, within 1 px. |
| `cut_event_header-stripped-7ad29798` | 3 | The first two returns moved or joined the guides. The third registered as drawn, within 1 px. |
| `cut_route_repair-3ea97cfa` | 5 | Four returns moved borders, lost a guide or left the test bench too narrow. The fifth registered after guide recovery; the recovered sheet is in `illustration/registered/`. |
| `cut_event_resolve-proxies-fix-50f78fcd` | 1 | Registered as drawn, within 1 px. |

The picture directions ask for an orange-only accent and also for a green test lamp. The lamp is green, as the passing test was recorded; everything else coloured is orange.

## Composition

| View | Result |
| --- | --- |
| Page fit (two route covers) | Pass with a note: "Header lost" is the larger cover and its drawing sits at the bottom of the cell, which leaves white paper between the question and the conveyor. |
| `regression` opened (four faces) | Pass with a note: the link chip to the shared station is cut short as "How the heade…". |
| `send-rebuilds-proxies` opened | Pass. |
| `header-stripped` opened | Pass with a note: the first scene's machine is small in a tall cell. Speech leaders reach both figures in the second. |
| `repair` opened (three faces) | Pass. |
| `resolve-proxies-fix` opened | Pass. |

## Still open

- Labels drawn inside the pictures ("send", "sorter", the dates) are in the illustrator's hand and do not match the reader's lettering.
- Two or more people should confirm that most cuts read with the captions covered. This has not been done yet.
