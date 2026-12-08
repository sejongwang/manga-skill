# Composed reader review

Reviewed on 2026-12-08, following [Review the composed reader](../../../.agents/skills/manga/references/illustration.md#review-the-composed-reader). The screenshots in this folder are the 1280 × 800 views of the `check_reader.py` run below.

## Gates

- `manga.py finish`, then `build_reader.py --edition examples/black --require-art`, built the reader with all 34 pictures.
- `check_invariants.py --edition examples/black` passed with no warnings.
- `check_reader.py --edition examples/black --min-px 16` passed all 147 views at 1280 × 800, 1440 × 900, 1920 × 1080, 390 × 844 and 320 × 568.

## How the art was made

The edition was made in one run. ImageGen returned 27 sheets for the 15 jobs: the importer rejected seven returns, and five more were redrawn for stray status marks, extra figures or labels, or a preview symbol drawn in an ordinary formatter pass. One sheet was imported through guide recovery. Every artwork record is as the importer wrote it, and the manifest carries no importer warnings.

## Composition

| View | Result |
| --- | --- |
| Page fit (three route covers) | Pass with a note: the covers carry the routes' words, but their drawings are plain shapes (a file, an arch, a fork; trays and commas; stacked pages) rather than scenes. |
| `syntax` opened | Pass. Stick figures hand a pattern to the parser; the last face points to the shared release station. |
| `default-syntax` opened | Pass with a note: the word "Switch" drawn under the first scene's switch is cut by the cell's lower edge. |
| `style` opened | Pass with a note: the release face is narrow and its drawing small. |
| `two-pass` opened | Pass. The second pass going back into the formatter reads without the caption. |
| `checks` opened | Pass with a note: the first face's five props are small in a wide cell. |
| Other events opened | Pass. |

## Still open

- The drawings lean on icons more than on people doing things; the requests edition has more figures per cut.
- Entries in the Sources dialog name the commit without a link checked against the host.
- Two or more people should confirm that most cuts read with the captions covered. This has not been done yet.
