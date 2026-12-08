# Manga

<p align="center"><img src="examples/requests-history/media/page.png" alt="A comic page about psf/requests with two chapter covers: a letter passing a proxy arch on its way to a packet, and a release bench holding an archive, Python versions, a file and a clock" width="420"></p>

**[psf/requests](https://github.com/psf/requests) `v2.25.1..v2.27.0`** · Generated from a four-line request: what changed between preparing a request and reading the reply, and what the project changed around it. · [Open the reader](https://sejongwang.github.io/manga-skill/examples/requests-history/reader/) · [Edition](examples/requests-history) · [One thread of the same range as a single story](examples/requests)

<p align="center"><img src="examples/requests-history/media/open-and-sources.gif" alt="Opening a chapter cut, then a route cut, then an event cut, then its Sources dialog" width="640"></p>

Manga is a Codex skill for reviewing how software was built. It turns a repository’s development records into an interactive comic so people who read code and people who don’t can review the same changes together. See what changed, what was tested or shipped, and what the available records leave open. Open a panel to see what happened in more detail, then follow its sources to the original records.

## Who it’s for

| If you’re… | Use Manga to… |
| --- | --- |
| Reviewing software without reading code | Follow a feature from request to release where the records cover it. Check what was tested and bring specific questions to the team. |
| An executive, founder, or product lead | Review progress on a feature or release. See what shipped, what was rolled back, and which questions still need an answer. |
| An engineer, maintainer, or new contributor | Reconstruct a migration or regression across PRs. Open the scenes that matter and trace them to commits, tests, and files. |
| Building with AI, including vibe coding | Review the changes an agent made in the selected range. Check which behaviors the tests cover and see where to inspect the work more closely. |
| Preparing a handoff or writing technical documentation | Turn release records or incident notes into a shareable account with supporting links and open questions. |

A single feature, regression, or release range gives readers a clear story to follow. For a source snapshot, Manga can explain how the current code fits together and cite file locations.

## Get started

Install the skill on a machine with Codex and Python 3.10 or later. Use Git for history-backed editions and Node.js when building the reader’s panel layout. Illustrated editions use Codex’s built-in ImageGen.

```sh
git clone https://github.com/sejongwang/manga-skill.git
cd manga-skill
mkdir -p ~/.agents/skills
ln -s "$PWD/.agents/skills/manga" ~/.agents/skills/manga

python3 -m venv .venv
.venv/bin/python -m pip install -r .agents/skills/manga/requirements-art.txt
```

For planning only, use [`requirements.txt`](.agents/skills/manga/requirements.txt) in the last command. Open Codex in the repository you want to examine and invoke the skill with a question or a range.

```text
$manga Make a zoomable comic about how export changed from v1.2 to v1.4.
Follow the commits and tests that show when the behavior changed.
```

```text
$manga Review the changes my coding agent made since the last release.
Show what changed, what the available tests confirm, and what still needs review.
```

Open the generated `reader/index.html` in your browser. Click a cut to open the next scenes in place. Use the toolbar or pinch to zoom, and drag to pan. The number in a panel’s lower-right corner shows how many levels are available. At the deepest available level, look for **Sources** to check the supporting records and open questions. You can share the HTML for offline reading. Opening an external source link requires access to that source.

The planning workflow also runs in Claude Code. Link the clone’s `.claude/skills/manga` into `~/.claude/skills/manga` and invoke `/manga`.

## How it works

```mermaid
flowchart TD
    Records["Pinned Git range, code snapshot, or supplied records"]
    Draft["Agent drafts routes, events, and citations"]
    Plan["Python prepare builds the cut hierarchy<br/>and assigns story roles and emphasis grades"]
    Script["Agent writes route fragments<br/>Python finish validates and merges"]
    Frames["Node.js matches panel layouts to<br/>the hierarchy, emphasis, and reading order"]
    Art["Python prepares art sheets<br/>ImageGen draws, then Python validates and imports"]
    Reader["Python builds the offline HTML reader"]

    Records --> Draft --> Plan --> Script
    Script --> Frames --> Art --> Reader
    Frames -.->|Reader draft while art is pending| Reader
```

**One event can appear in several stories.** The included example follows an export fix along two ordered routes. One goes from the bug report to the fix. The other goes from that same fix to the test that checked it. Both routes use the same event ID for the fix. [Export example](examples/metro-draft.json)

**The route structure is a sequence hypergraph.** Events are vertices and each route is an ordered hyperedge that groups the events needed to answer one question. Manga stores this structure in `development-metro.json`. Each route also stores a *leg* between neighboring events, with a relationship such as `tested_by` or `reverts` and its supporting evidence. [Metro contract](.agents/skills/manga/references/metro.md) · [Sequence hypergraphs](https://www.research-collection.ethz.ch/server/api/core/bitstreams/bf16440b-a4bd-46ec-a7c6-8ad9bea7f967/content#page=96)

**The story hierarchy guides the panel layout.** The placement planner groups events into cuts, assigns roles such as introduction, turning point, and ending, and ranks cuts within each group. A supported relationship such as a fix or a revert can add weight. The planner uses those weights to assign small, medium, or large grades and set text budgets. The layout engine chooses a panel arrangement from a library of layouts, matching the groups and grades as closely as the available space allows while preserving reading order. [Placement planner](.agents/skills/manga/scripts/plan_placement.py) · [Layout engine](.agents/skills/manga/scripts/choose_frames.cjs)

**Opening a panel reveals the next scenes.** The script defines what the closed panel shows, which scenes it opens into, and the facts each scene can depict. The script can nominate one of those scenes for more space. Reconstructed dialogue carries citations and is marked as dramatized in the script. [Script contract](.agents/skills/manga/references/script.md)

**The frame coordinates are set before illustration.** ImageGen draws inside prepared sheets. The importer checks the registration guides, then crops accepted artwork into the fixed rectangles. By default the reader typesets titles, captions, dialogue and tags from the script, one font size per role, and `check_reader.py` confirms they fit and stay readable; `--lettering integrated` has ImageGen draw the copy instead. [Illustration workflow](.agents/skills/manga/references/illustration.md)

## Files in an edition

| File | What it holds |
| --- | --- |
| `development-metro.json` | Ordered routes, shared events, evidence for relationships, and known gaps |
| `placement-plan.json` | Cut hierarchy, reading order, story roles, emphasis grades, lettering budgets, and fact positions |
| `script.json` | Drawing directions, captions, optional dramatized dialogue, and fact references |
| `script-fingerprints.json` | The visual fingerprints of each script `finish` replaced, so artwork drawn from it can still be matched |
| `illustration/frames.json` | Fixed cut rectangles and reserved picture areas |
| `illustration/art/manifest.json` | Paths to imported PNGs and original ImageGen sheets, the visual fingerprint of the script they were drawn from, plus artwork warnings |
| `reader/index.html` | Offline comic with zoom, in-place expansion, and source details |

Keep the event routes, cut plan, script, frames, and artwork together to revise or rebuild an edition.

## Develop the skill

Run the first planning step from the root of this repository. The included sample follows a change to an exporter and the test that checked it. Preparation writes the event routes, placement plan, and briefs into a temporary edition directory.

```sh
skill="$PWD/.agents/skills/manga"
edition="$(mktemp -d)"
.venv/bin/python "$skill/scripts/manga.py" prepare \
  --draft examples/metro-draft.json --out "$edition"
```

For a complete edition, fill in the route fragments under `script.parts/` using the generated briefs, then run `manga.py finish --out "$edition"`. The source files below are the main entry points when changing the pipeline.

| To change… | Start here |
| --- | --- |
| Git range indexing and source relationships | [`index_git.py`](.agents/skills/manga/scripts/index_git.py), [`compile_metro.py`](.agents/skills/manga/scripts/compile_metro.py) |
| Cut hierarchy, fact placement, and script checks | [`plan_placement.py`](.agents/skills/manga/scripts/plan_placement.py), [`check_script.py`](.agents/skills/manga/scripts/check_script.py) |
| Matching layouts to emphasis grades and reading order | [`frame_tree.py`](.agents/skills/manga/scripts/frame_tree.py), [`choose_frames.cjs`](.agents/skills/manga/scripts/choose_frames.cjs) |
| Art sheet preparation or artwork import | [`artwork.py`](.agents/skills/manga/scripts/artwork.py) |
| HTML assembly, zoom, and panel expansion | [`build_reader.py`](.agents/skills/manga/scripts/build_reader.py), [`reader.js`](.agents/skills/manga/assets/reader/reader.js) |

Run the test suite with Node.js on your path and the illustration requirements installed.

```sh
.venv/bin/python -m unittest discover -s tests -v
```

[Manga is MIT-licensed](LICENSE).
