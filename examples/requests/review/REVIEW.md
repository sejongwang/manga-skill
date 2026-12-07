# Composed reader review

Reviewed on 2026-12-07 following [Review the composed reader](../../../.agents/skills/manga/references/illustration.md#review-the-composed-reader). The screenshots in this folder come from `check_reader.py --edition examples/requests --screenshots examples/requests/review`.

## How the art was made

The six jobs were run with Codex CLI 0.174.0 (`codex exec`, built-in `image_gen`), with each sheet attached and its `.prompt.txt` as the instructions. Codex reported that it placed the generated drawing into the paint regions of the reference sheet before saving, so the files given to `ingest` are Codex's composed pages, not untouched model returns. The registration result below therefore measures that pipeline, not raw ImageGen output.

## Registration

| Job | First return | Second return | Used |
| --- | --- | --- | --- |
| `cut_root-3f6f1067` | accepted, 0 px | | first |
| `cut_route_regression-6f6761c9` | accepted, 0 px | | first |
| `cut_event_send-rebuilds-proxies-f33cf724` | accepted, 1.0 / 0.5 px | | first |
| `cut_event_header-stripped-7ad29798` | accepted, 0 px | | first |
| `cut_route_repair-3ea97cfa` | accepted, 0 px | accepted, 0 px | second |
| `cut_event_resolve-proxies-fix-50f78fcd` | accepted, 0 px | accepted, 0 px | second |

8 of 8 returns registered (6 of 6 jobs on the first return). Both returns of the redrawn jobs are kept in `illustration/returns/`.

## Composition

`check_reader.py` passes all six views at 1280 × 800: Gaegu and the system face only, captions and dialogue at 13.65 px, tags and labels at 10.92 px, nothing clipped.

| View | Result |
| --- | --- |
| Page fit (two route covers) | Pass. The conveyor, crates and the badge carry each timeline. Needs work: the covers have no route title at page fit, and the regression cover shows the badge in the machine tray at the start of the line instead of only at the end. |
| `regression` opened (four faces) | Pass. The badge in the tray reads in the last face without its caption. The first face draws the old route as a rail track, which is a looser match to "dashed old track". |
| `send-rebuilds-proxies` opened | Pass with a note: the first scene's machine sits low in a tall cell and leaves white space above. |
| `header-stripped` opened | Pass. The claw holding the badge and the dialogue pointing at the tray read clearly; speech leaders reach both figures. |
| `repair` opened (three faces) | Needs work on the first return: blue, green and wood fills broke the black-and-white style. Pass on the second return, which is line art with orange only on the badge and lamp. |
| `resolve-proxies-fix` opened | Needs work on the first return: the first scene was small in its cell and a faint red line remained at the cell edge. Pass on the second return. |

## Still open

- Two or more people should confirm that most cuts read with the captions covered. This has not been done yet.
- Route titles on the page-fit covers.
