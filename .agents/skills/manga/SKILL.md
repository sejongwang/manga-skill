---
name: manga
description: Create an illustrated, zoomable comic that audits a repository’s development history or explains a system’s product and architecture design. Preserves 100% of the metro graph, splits opened cuts in-place into dedicated child cuts while zooming cleanly into them, and verifies reading order, emphasis, and legibility.
license: MIT
---

# Manga

Deliver an offline, zoomable comic grounded in repository records. The comic page measures 276 × 400 world units. Opening a cut replaces its face in-place inside its exact rectangle with dedicated child cuts while surrounding cuts stay dimmed on the page as context, and the camera zooms in so the opened cut fills the viewport cleanly up to depth 5. The child cuts follow unbroken Z-shaped reading order inside the parent rectangle. The corner number shows remaining depth. At the deepest cut, the source link opens verified evidence and unknowns. A request for a plan, script, or data ends at the corresponding JSON output.

## 1. Set scope, mode, and depth contract

Choose the mode and two-axis depth contract before drafting:

- **Mode**:
  - `history` (default for repository/commit audits): show before-state or problem, decisive change, evidence, and verification boundary.
  - `design` (for architecture, product design, or TLA+ specs without commit drama): show components, data/control flow, invariants, tradeoffs, and `HEAD:path#Lfirst-Llast` citations.
- **Depth profile & leaf grain**:
  - Whole-repo history map: `depthProfile: "deep"` (4–5 levels), high `leafGrain` (architecture/module shifts; delegate raw lines to evidence dialogs).
  - Bounded PR/bug audit: `depthProfile: "asymmetric"` (3–5 levels on causal branches, 0–1 on simple ones), concrete `leafGrain` (branch conditions, storage slots, queries).
  - Architecture / TLA+ design: `depthProfile: "shallow"` (1–2 levels), `leafGrain` at model concepts (states, guards, invariants, counterexamples).
- Give each opened level a distinct `question` and assign it to that cut in `questions` or on its nested beat. State the answer in the story cuts. For example, name the verified author, write the model fallback order in sequence, and put limits such as “max 6” and “max 3” next to the operations they govern. Mark unverified facts as `unknown`.
- Letter every first-page route, chapter, or group cover with a crisp `head` and `cap` in the edition language. The heading names the subject and the caption tells readers what they will learn. Give groups a drawing that explains their relationship and keep navigation links `small`.
- Give each map state a distinct, consistent visible cue and show the contrast in a legend. Reserve a solid checkmark for a fully verified result. Use an open or partial mark for unfinished or unverified work.

## 2. Build the story and lossless metro

1. Resolve the repository and scope from the request. With no repository argument, use the current project and its committed `HEAD`. Write to a new edition directory outside the analyzed checkout unless the user supplies a destination. Follow [Evidence and metro drafting](references/metro.md).
   - For whole-repository editions, place every major pillar in a cut or its cited evidence dialog before developing a branch to depth four or five. Keep one canonical name per route and subsystem, and use each exact author label throughout the reader.
   - For history, use the Git index digest to account for the window and each author’s work. Cover product and team framing, intermediate architecture changes, runtime defaults and limits, security enforcement, and the CI and deployment record.
   - For design, cover the audience and runtime stack, all architectural layers and owning files, API boundaries, states and interpretation limits, processing and layout rules, and credential and data boundaries.
   - Complete the mode-specific [whole-repository audit](references/metro.md#whole-repository-audit). Identify peripheral items and secondary endpoints outside the edition in `coverage.omitted` with a reason.
   - Account for every contiguous stretch of time or commits in the window. Cover it in a cut, or name the skipped range and the reason in `coverage.omitted`. Check each commit or PR number against `git show --stat` before naming it.
   - Give each store, service or component one short label in the artwork and keep it at every level. Never rename the same box between a parent cut and its children.
2. Write `metro-draft.json` with `mode`, `depthProfile`, `leafGrain`, a `question` for every route, typed `legs`, shared station IDs for transfers, `coverage` boundaries (`window`, `examined`, `gap`, `omitted`), and `sources` (for line-range citations `#Lfirst-Llast`, the `excerpt` must come from those exact lines).
3. Run `prepare` and inspect placement warnings:

```sh
python3 "$skill/scripts/manga.py" prepare --draft "$edition/metro-draft.json" --out "$edition"
```

Pass `--git-index "$edition/git-index.json"` and `--repository <checkout>` for Git-backed editions (`--repository <checkout>` also verifies `HEAD:path#Lfirst-Llast` in `design` mode), and `--lang ko` for a Korean reader (60% character budget per line).

4. Write route fragments under `script.parts/` using the generated briefs and [Writing the script](references/script.md) in two explicit passes. Write captions and dialogue as natural, self-contained sentences for a reader who has never opened the repository—explain the cause, change, and user-visible effect rather than compressed commit-title fragments or unexplained raw constants:
   - **Pass 1 (structure & shape intent)**: assign `grade` (`small`, `medium`, `large`), `emphasisType` (`gi`, `seung`, `jeon`, `gyeol`, `ends`, `up`, `down`, `alt`, `flat`, `multi`), and optional `preferShape` (`wide`, `tall`, `square`, `any`) on beats/faces/covers so cut area reflects importance and soft aspect matches the scene. Nest recursive `beats` up to depth 5 where a branch introduces a new causal question, exception, or mechanism. Never repeat the parent’s drawing or conclusion.
   - **Pass 2 (geometry-aware blocking)**: run `finish` and `artwork.py geometry` to lock `frames.json` and each cut’s pure art rectangle (`aw`, `ah`, `art_ar`, `bucket`: `tall < 0.7`, `square`, `wide > 1.4`). Then refine each cut’s `pic` direction to stage along its actual axis (`tall` = vertical flow/hierarchy, `wide` = horizontal contrast/flow, `square` = centered balanced action), re-run `finish`, and ban decorative bystanders.
5. Run `finish` to validate citations, depth limit (≤ 5), unique IDs, and merge `script.json`:

```sh
python3 "$skill/scripts/manga.py" finish --out "$edition"
```

## 3. Draft gate, panel-geometry, then illustrate dedicated cuts

Before generating images, inspect pure art geometry and pass the structural draft gate so layout or framing bugs fail cheaply:

```sh
python3 "$skill/scripts/artwork.py" geometry --edition "$edition" --out "$edition/illustration"
# Refine script.parts pic directions for each tall/square/wide bucket, re-run finish, then prepare sheets:
python3 "$skill/scripts/artwork.py" prepare --edition "$edition" --out "$edition/illustration"
python3 "$skill/scripts/build_reader.py" --edition "$edition" --rebuild-frames
python3 "$skill/scripts/check_invariants.py" --edition "$edition"
```

Every openable cut maps its dedicated children in-place into its world rectangle on the 276 × 400 page, while drawing its illustration sheet on a matching full-area stage (110,400 world units, aspect clamped to 0.45–3.0). Sheets use 1536 × 1024 pixels for stages wider than 1.15 times their height and 1024 × 1536 pixels otherwise. Edit each job in place with ImageGen (`--lettering overlay` by default), keep every `#FF0000` guide a strict 90° axis-aligned rectangle (never slanted or trapezoidal), and import via `artwork.py ingest` (use `--recover-guides` if clean ImageGen art only drifted slightly at a red guide, or regenerate/edit the job with ImageGen — never substitute programmatic PIL/SVG box-and-arrow diagrams for ImageGen comic art). Each child cut needs a dedicated drawing. [Illustrating fixed cuts](references/illustration.md)

## 4. Publish and verify every gate

Build the illustrated reader with artwork required:

```sh
python3 "$skill/scripts/build_reader.py" --edition "$edition" --require-art --rebuild-frames
```

Run both deterministic gates (Node.js 22+ and headless Chromium):

```sh
python3 "$skill/scripts/check_invariants.py" --edition "$edition"
python3 "$skill/scripts/check_reader.py" --edition "$edition" --min-px 16 \
  --viewport 1280x800 --viewport 1440x900 --viewport 1920x1080 \
  --viewport 390x844 --viewport 320x568 --screenshots "$edition/review"
```

- `check_invariants.py` fails on any Metro loss (omitted route questions, legs, transfers, claims, unknowns, or `coverage`), parent/child art cloning, in-place tiling errors, illegal `cutdict` Z-order framing, `small > medium > large` area inversions, or severe Dead-Band waste.
- `check_reader.py` clicks every openable cut with real pointer events at every viewport, checks `Escape` round-trip, verifies dynamic zoom and dimmed neighbor context, and fails on parent-face show-through, HUD collisions, text clipping, or desktop reading text under 16 px (and mobile focused-cut text under 16 px).

Before delivering, [review the composed screenshots](references/illustration.md#review-the-composed-reader) for visual clarity, Z-order eye flow, and size-importance alignment. Deliver the reader, the covered range, and any material gaps. Keep the metro, script, placement plan, frames, and generated artwork with the edition.
