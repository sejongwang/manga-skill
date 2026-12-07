---
name: manga
description: Create an illustrated, zoomable comic that audits a repository’s development history or explains a system’s product and architecture design. Preserves 100% of the metro graph, replaces opened cuts with dedicated child pages, and verifies reading order, emphasis, and legibility.
license: MIT
---

# Manga

Deliver an offline, zoomable comic grounded in repository records. Opening a cut zooms into a dedicated full-size child page (276 × 400) whose new cuts completely replace the parent and neighbors, preserving Z-shaped reading order and narrative emphasis at every depth up to 5. The corner number shows remaining depth; at the deepest cut, the source link opens verified evidence and unknowns. A request for a plan, script, or data ends at the corresponding JSON output.

## 1. Set scope, mode, and depth contract

Choose the mode and two-axis depth contract before drafting:

- **Mode**:
  - `history` (default for repository/commit audits): show before-state or problem, decisive change, evidence, and verification boundary.
  - `design` (for architecture, product design, or TLA+ specs without commit drama): show components, data/control flow, invariants, tradeoffs, and `HEAD:path#Lfirst-Llast` citations.
- **Depth profile & leaf grain**:
  - Whole-repo history map: `depthProfile: "deep"` (4–5 levels), high `leafGrain` (architecture/module shifts; delegate raw lines to evidence dialogs).
  - Bounded PR/bug audit: `depthProfile: "asymmetric"` (3–5 levels on causal branches, 0–1 on simple ones), concrete `leafGrain` (branch conditions, storage slots, queries).
  - Architecture / TLA+ design: `depthProfile: "shallow"` (1–2 levels), `leafGrain` at model concepts (states, guards, invariants, counterexamples).
- **Reader questions first**: list the essential questions the reader must answer from the comic alone (`questions`), assign each to a cut, and mark unverified facts as `unknown`. Never bury a core answer inside a source dialog.

## 2. Build the story and lossless metro

1. Resolve the repository and scope from the request. With no repository argument, use the current project and its committed `HEAD`. Write to a new edition directory outside the analyzed checkout unless the user supplies a destination. Follow [Evidence and metro drafting](references/metro.md).
2. Write `metro-draft.json` with `mode`, `depthProfile`, `leafGrain`, a `question` for every route, typed `legs`, shared station IDs for transfers, `coverage` boundaries (`window`, `examined`, `gap`, `omitted`), and `sources` (for line-range citations `#Lfirst-Llast`, the `excerpt` must come from those exact lines).
3. Run `prepare` and inspect placement warnings:

```sh
python3 "$skill/scripts/manga.py" prepare --draft "$edition/metro-draft.json" --out "$edition"
```

Pass `--git-index "$edition/git-index.json"` and `--repository <checkout>` for Git-backed editions (`--repository <checkout>` also verifies `HEAD:path#Lfirst-Llast` in `design` mode), and `--lang ko` for a Korean reader (60% character budget per line).

4. Write route fragments under `script.parts/` using the generated briefs and [Writing the script](references/script.md) in two explicit passes:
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

Then follow [Illustrating fixed cuts](references/illustration.md). Each openable node has its own independent 276 × 400 portrait template (1024 × 1536 PNG). Edit each job in place with ImageGen (`--lettering overlay` default), preserve `#FF0000` guides, and import via `artwork.py ingest` (with `--recover-guides` when a returned guide drifts slightly). Never reuse or clone a parent image for a child cut; ingest rejects cloned child artwork and washed-out non-red guides.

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

- `check_invariants.py` fails on any Metro loss (omitted route questions, legs, transfers, claims, unknowns, or `coverage`), parent/child art cloning, illegal `cutdict` Z-order framing, or `small > medium > large` area inversions.
- `check_reader.py` clicks every openable cut with real pointer events at every viewport, checks `Escape` round-trip, fails parent/neighbor bleed, HUD collisions, text clipping, or desktop reading text under 16 px (and mobile focused-cut text under 16 px).

Before delivering, [review the composed screenshots](references/illustration.md#review-the-composed-reader) for visual clarity, Z-order eye flow, and size-importance alignment. Deliver the reader, the covered range, and any material gaps. Keep the metro, script, placement plan, frames, and generated artwork with the edition.
