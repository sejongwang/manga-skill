# Composed reader review

Reviewed on 2026-12-07, and again on 2026-12-08 after the cover redraw, following [Review the composed reader](../../../.agents/skills/manga/references/illustration.md#review-the-composed-reader). The screenshots in this folder come from `check_reader.py --edition examples/requests --screenshots examples/requests/review`.

## How the art was made

The six jobs were run with Codex CLI 0.174.0 (`codex exec`, built-in `image_gen`), with each sheet attached and its `.prompt.txt` as the instructions. Codex reported that it placed the generated drawing into the paint regions of the reference sheet before saving, so the files given to `ingest` are Codex's composed pages, not untouched model returns. The registration result below therefore measures that pipeline, not raw ImageGen output.

## Registration

| Job | First return | Second return | Used |
| --- | --- | --- | --- |
| `cut_root-3f6f1067` | accepted, 0 px | accepted, 0 px | second |
| `cut_route_regression-6f6761c9` | accepted, 0 px | | first |
| `cut_event_send-rebuilds-proxies-f33cf724` | accepted, 1.0 / 0.5 px | | first |
| `cut_event_header-stripped-7ad29798` | accepted, 0 px | | first |
| `cut_route_repair-3ea97cfa` | accepted, 0 px | accepted, 0 px | second |
| `cut_event_resolve-proxies-fix-50f78fcd` | accepted, 0 px | accepted, 0 px | second |

9 of 9 returns registered (6 of 6 jobs on the first return). The first `cut_root` return was drawn on the earlier sheet, before the covers reserved a band for their titles; its sheet was regenerated and redrawn. Every return of the redrawn jobs is kept in `illustration/returns/`.

## Composition

`check_reader.py` passes all six views at 1280 × 800: Gaegu and the system face only, route titles at 16.38 px, captions and dialogue at 13.65 px, tags and labels at 10.92 px, nothing clipped.

| View | Result |
| --- | --- |
| Page fit (two route covers) | Needs work on the first `cut_root` return: the covers had no route title at page fit, and the regression cover showed the badge in the machine tray at the start of the line instead of only at the end. Pass on the second return: "Header lost" and "Header restored" are lettered above each drawing, the badge stays clipped along the regression line and lies in the tray only at its end, and the last envelope of the repair line keeps it. |
| `regression` opened (four faces) | Pass. The badge in the tray reads in the last face without its caption. The first face draws the old route as a rail track, which is a looser match to "dashed old track". |
| `send-rebuilds-proxies` opened | Pass with a note: the first scene's machine sits low in a tall cell and leaves white space above. |
| `header-stripped` opened | Pass. The claw holding the badge and the dialogue pointing at the tray read clearly; speech leaders reach both figures. |
| `repair` opened (three faces) | Needs work on the first return: blue, green and wood fills broke the black-and-white style. Pass on the second return, which is line art with orange only on the badge and lamp. |
| `resolve-proxies-fix` opened | Needs work on the first return: the first scene was small in its cell and a faint red line remained at the cell edge. Pass on the second return. |

## Still open

- Two or more people should confirm that most cuts read with the captions covered. This has not been done yet.
