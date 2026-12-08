# Script brief: route `checks`

Write `script.parts/checks.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "checks": {
      "props": [
        {
          "id": "",
          "name": "",
          "look": "",
          "states": {
            "": ""
          }
        }
      ],
      "cast": [
        {
          "id": "A",
          "look": ""
        }
      ]
    }
  },
  "events": {
    "cross-repo": {
      "change": "",
      "face": {
        "pic": "",
        "cap": "",
        "labels": [],
        "facts": [],
        "visual": {
          "kind": "",
          "props": [],
          "accent": "",
          "readWithoutCaption": ""
        }
      },
      "beats": []
    },
    "regression": {
      "change": "",
      "face": {
        "pic": "",
        "cap": "",
        "labels": [],
        "facts": [],
        "visual": {
          "kind": "",
          "props": [],
          "accent": "",
          "readWithoutCaption": ""
        }
      },
      "beats": []
    },
    "stable": {
      "change": "",
      "face": {
        "pic": "",
        "cap": "",
        "labels": [],
        "facts": [],
        "visual": {
          "kind": "",
          "props": [],
          "accent": "",
          "readWithoutCaption": ""
        }
      },
      "beats": []
    }
  },
  "covers": {
    "cut:route:checks": {
      "route": "checks",
      "pic": "<new route overview>",
      "facts": []
    }
  },
  "texts": {
    "cut:event:cross-repo#head": {
      "text": "",
      "facts": []
    },
    "cut:event:regression#head": {
      "text": "",
      "facts": []
    },
    "cut:event:stable#head": {
      "text": "",
      "facts": []
    }
  }
}
```

Use the route and fact order below. Keep a small stage of reusable props and let their visible
states carry the story. Carry forward event faces and beats from an existing route script. A new
event can use `change` for one working line about its before and after.

Use the optional `visual` fields when they help direct the illustration:

- `kind`: `structure`, `comparison`, `before-after`, `timeline`, or `dialogue`. Vary formats as the
  route moves between revealing a structure, comparing outcomes, and showing state changes.
- `props`: IDs from this stage. `accent`: one target for orange. `readWithoutCaption`: the visible
  cue that lets a reader recover the idea with the caption covered. Describe the cue, not the caption.
- `pic`: draw concrete objects and their arrangement. `labels` names the parts. Optional `marks`
  carry exact label text. Their coordinates are useful when editing or reusing the panel.
- `face.cap`: the caption shown with the closed face. An event's body text goes here, not in `texts`.
- `cast`: at most two anonymous figures, each `{"id": "A", "look": "<fixed appearance>"}`. Add them
  when a person uses the thing or a question and answer explains it; otherwise use an empty list.
  Delete any optional field you leave empty.

`covers` can add a new drawing to a chapter or route. Give `route`, `pic`, `visual`, and `facts`.
Use a dated timeline or a representative scene that has its own composition.

Use two or three ordered `beats` for an expansion. Use an empty list when the records do not
support a sequence. Read the preceding face, the entire expansion in place of this face, and
the following face as one story. Start where the preceding cut leaves the reader, show the
key observed action, and end with the outcome needed for the next cut. When one beat carries
the main change, set `featuredBeat` to its one-based position so the cut dictionary can give it weight.
An illustrated beat can open another two or three scenes when they answer a more specific question.
Count page depth from the root at zero and stop by depth five. Give a beat a stable sibling `id`
when referring to it by name. A beat may specify its `question`, `grade`, and requested `emphasisType`.

`beats` accepts:

- `{"kind":"pic","pic":"<new close-up or action>","facts":["source:<id>"]}` for a fresh scene
  that reveals a specific observation, action, or consequence from the route's records.
  Keep the recurring props. Give each opened cut its own drawing directions. Add optional
  `cap` and `tag` if either performs a distinct job.
- `{"kind":"talk","pic":"<stage action>","visual":{...},"dramatized":true,"facts":[...],"lines":[...]}`.
  A line is `{"who":"A","say":"<short line>","facts":[...]}`. A dialogue face uses the same `lines`
  and `dramatized` fields plus `visual.kind:"dialogue"`.
- `{"kind":"text","text":"<exact wording>","reason":"verbatim","why":"<one-line reason>","facts":[...]}`.
  Default to zero text beats. Use `reason:"unknown"` for the unavoidable wording of an unknown.
  Put scene transitions and setup in the illustrated scene's caption, dialogue, or date tag.
  Sources open from the source link on the panel.

Write captions and dialogue for a reader who has never opened the repository. Every caption should
read as a natural, self-contained sentence stating what problem or situation triggered the step,
what changed, and what effect it had—never a cryptic commit-title fragment or unexplained code
token (for example, do not write "rev 0" or "returns 409"; explain why it resets or rejects).
Make every page (both a route's stops and an event's opened beats) read top-to-bottom as ONE
continuous story, never as isolated changelog bullets. Each caption after the first must visibly
bridge from the previous cut's state, cause, or shared subsystem thread (for example: "이 병합 직후...",
"하지만...", "같은 동기화 단계에서 이번엔...", "그 결과...") so a reader feels the handoff between panels.
Apply the shuffle test: if shuffling the captions on a page leaves every sentence unchanged, they lack
narrative flow—rewrite them to connect. Reuse at least one stage prop or visual anchor across adjacent
cuts on a route so the drawings also read as one evolving world.
Connectors such as "But" introduce concrete actions or observations. Existing storyboard captions
and lines can carry forward when the records support them.
Introduce before you change: the first cut on a route where a domain term appears (a module, a
protocol, a setting) says in plain words what it does for the user, the next what went wrong for
them, and only then what changed. A route never opens on the change itself.
Dramatized dialogue is an explanation device, not a transcript. Use a `talk` cut when a newcomer's
question and a short answer would introduce an unfamiliar term, explain why a bug happened, show a
user interaction, or weigh a tradeoff faster than narration. Mark it `dramatized: true`, cite the
facts each line rests on, keep the figures anonymous, and never put an invented claim in a named
real person's mouth.
Caption: at most 84 code points in up to three lines. Dialogue: up to two lines of 50 each. A short `tag`
is at most 15 code points. The event face can show the gap from the previous stop. Give a beat
its own tag only when the record dates the step it depicts.
Each authored claim or depiction must carry fact IDs. Cite only the brief's scoped facts. Keep
the do-not-assert boundaries intact even if leaving the outcome unresolved makes the story less tidy.
A `texts` entry is `{"text":"<text>","facts":["<fact id>"]}` and obeys the budget in the brief.
When a shared station's home caption does not fit this route's flow, set an optional route-local
caption in `linkCaps["cut:link:<route>:<station>"] = {"cap":"<text>","facts":["event:<station>"]}`.


## Route

- id `checks`, number (none), color (none)
- title: Release checks
- question: How did the team look for formatting surprises?
- path from the top: `cut:root` (root) > `cut:route:checks` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:cross-repo` 2022-01-13T18:50:02-08:00, home here: Two versions, same projects (label "(none)")
  - `event:regression` 2022-01-28T16:48:38-08:00, home here: A drawer of hard cases (label "(none)")
  - `event:stable` 2022-01-29T14:30:25-05:00, home here: Black 22.1.0 (label "(none)")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `syntax` (Python syntax): How did Black learn to read Python 3.10 patterns?
  - `style` (Stable style): Where could Black change its formatting safely?

## Stage and covers

`stages.checks`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:checks"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (3)

### 1. `cross-repo`: Two versions, same projects

- lead: none, first stop of the route
- node `cut:event:cross-repo`, time 2022-01-13T18:50:02-08:00, grade medium, role intro (first), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:cross-repo#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["cross-repo"].face.cap`, at most 84 code points
- part `cut:part:cross-repo:story` (story, grade medium) shows title, summary, detail
- part `cut:part:cross-repo:unknown` (unknown, grade medium) shows unknown
- part `cut:part:cross-repo:evidence` (evidence, grade large) shows 6 cards
- do not assert (this stays unknown): No hosted diff-shades run, result artifact or pull request comment was verified.

Story fields (cite the id in brackets):

- title [`event:cross-repo`]: Two versions, same projects
- label [`event:cross-repo`]: (none)
- summary [`claim:cross-repo`]: The diff-shades workflow compares the files formatted by two Black revisions on the same projects.
- detail [`event:cross-repo`]: For a pull request, documented inputs are main and the pull request with main merged. For a push to main, the baseline is the latest PyPI version and the target is the pushed revision. The repository records the switch away from black-primer and changes to the new workflow. The comparison is intended to reveal style changes across revisions.
- unknown [`unknown:cross-repo`]: No hosted diff-shades run, result artifact or pull request comment was verified.

Other facts housed in this event:

- `source:565f9c92` source, kind git, label "Richard Si — CI: add diff-shades integration (#2725)", locator 565f9c92b79a72deb7faec7503749979c791b6e1, url https://github.com/psf/black/commit/565f9c92b79a72deb7faec7503749979c791b6e1
  excerpt: CI: add diff-shades integration (#2725)
- `source:98db4abc` source, kind git, label "Jelle Zijlstra — Fix typo in diff_shades.yml workflow (#2778)", locator 98db4abc21477cbd247c8fbd4cf9e8d1cf61ca0f, url https://github.com/psf/black/commit/98db4abc21477cbd247c8fbd4cf9e8d1cf61ca0f
  excerpt: Fix typo in diff_shades.yml workflow (#2778)
- `source:9bd4134f` source, kind git, label "Richard Si — Fix and speedup diff-shades integration  (#2773)", locator 9bd4134f3138448eb92af7031d994b2cec7d08ad, url https://github.com/psf/black/commit/9bd4134f3138448eb92af7031d994b2cec7d08ad
  excerpt: Fix and speedup diff-shades integration  (#2773)
- `source:b517dfb3` source, kind git, label "Jelle Zijlstra — black-primer: stop running it (#2809)", locator b517dfb396a82ef263f0d366c4dc107451cf0c3c, url https://github.com/psf/black/commit/b517dfb396a82ef263f0d366c4dc107451cf0c3c
  excerpt: black-primer: stop running it (#2809)
- `source:pr-baseline` source, kind git, label "Documented pull request comparison", locator d038a24ca200da9dacc1dcb05090c9e5b45b7869:docs/contributing/gauging_changes.md#L34-L34, url https://github.com/psf/black/blob/d038a24ca200da9dacc1dcb05090c9e5b45b7869/docs/contributing/gauging_changes.md#L34-L34
  excerpt: | On PRs                | latest commit on `main` | PR commit with `main` merged |
- `source:old-primer` source, kind git, label "Old impact check is retired", locator b517dfb396a82ef263f0d366c4dc107451cf0c3c:docs/contributing/gauging_changes.md#L12-L12, url https://github.com/psf/black/blob/b517dfb396a82ef263f0d366c4dc107451cf0c3c/docs/contributing/gauging_changes.md#L12-L12
  excerpt: `black-primer` is an obsolete tool (now replaced with `diff-shades`)

Legs that touch this event (citable here):

- `leg:cross-repo>same_surface>regression` leg: `cross-repo` same_surface `regression`

### 2. `regression`: A drawer of hard cases

- lead: from `cross-repo` (Two versions, same projects), leg kind same_surface (`leg:cross-repo>same_surface>regression`), 357.98 hours, tag "2 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `cross-repo` using a narrative transition such as "In the same place")
  previous stop summary: The diff-shades workflow compares the files formatted by two Black revisions on the same projects.
- node `cut:event:regression`, time 2022-01-28T16:48:38-08:00, grade large, role development (in-leg), budget head 20 / body 64
- planned face head: needsText (no title or label within 20 characters), write `texts["cut:event:regression#head"]`, at most 20 code points
- planned face body: needsText (summary longer than 64 characters), write it as the face caption `events["regression"].face.cap`, at most 84 code points
- part `cut:part:regression:story` (story, grade medium) shows title, summary, detail
- part `cut:part:regression:evidence` (evidence, grade large) shows 6 cards

Story fields (cite the id in brackets):

- title [`event:regression`]: A drawer of hard cases
- label [`event:regression`]: (none)
- summary [`claim:regression`]: Black added a multi-case fixture to catch previously reported unstable formatting.
- detail [`event:regression`]: The torture fixture collects reproductions for several reported issues and is named in the formatter test list. One specimen starts as two statements on one line, separated by a semicolon. The arithmetic patch handles such statement boundaries before wrapping. The fuzz changes exercise formatting options and a separate fixture covers Unicode identifiers.
- unknown [`unknown:regression`]: (none)

Other facts housed in this event:

- `source:4ce049db` source, kind git, label "Jelle Zijlstra — torture test (#2815)", locator 4ce049dbfa8ddd00bff3656cbca6ecf5f85c413e, url https://github.com/psf/black/commit/4ce049dbfa8ddd00bff3656cbca6ecf5f85c413e
  excerpt: torture test (#2815)
- `source:a4992b4d` source, kind git, label "Shantanu — Add a test case to torture.py (#2822)", locator a4992b4d50d6efa41b49ed0f804c5ed3723399db, url https://github.com/psf/black/commit/a4992b4d50d6efa41b49ed0f804c5ed3723399db
  excerpt: Add a test case to torture.py (#2822)
- `source:fda2561f` source, kind git, label "Shantanu — Tests for unicode identifiers (#2816)", locator fda2561f79e10826dbdeb900b6124d642766229f, url https://github.com/psf/black/commit/fda2561f79e10826dbdeb900b6124d642766229f
  excerpt: Tests for unicode identifiers (#2816)
- `source:3905173c` source, kind git, label "Nikita Sobolev — Use `magic_trailing_comma` and `preview` for `FileMode` in `fuzz` (#2802)", locator 3905173cb32922b580bad184e724586f359c8c7e, url https://github.com/psf/black/commit/3905173cb32922b580bad184e724586f359c8c7e
  excerpt: Use `magic_trailing_comma` and `preview` for `FileMode` in `fuzz` (#2802)
- `source:arithmetic-fixture` source, kind git, label "Small input from the multi-case regression fixture", locator 4ce049dbfa8ddd00bff3656cbca6ecf5f85c413e:tests/data/torture.py#L11-L11, url https://github.com/psf/black/blob/4ce049dbfa8ddd00bff3656cbca6ecf5f85c413e/tests/data/torture.py#L11-L11
  excerpt: 0;0^0#
- `source:fixture-registration` source, kind git, label "Regression fixture is on the format test list", locator 4ce049dbfa8ddd00bff3656cbca6ecf5f85c413e:tests/test_format.py#L56-L56, url https://github.com/psf/black/blob/4ce049dbfa8ddd00bff3656cbca6ecf5f85c413e/tests/test_format.py#L56-L56
  excerpt: "torture",

Legs that touch this event (citable here):

- `leg:cross-repo>same_surface>regression` leg: `cross-repo` same_surface `regression`
- `leg:regression>published_in>stable` leg: `regression` published_in `stable`

### 3. `stable`: Black 22.1.0

- lead: from `regression` (A drawer of hard cases), leg kind published_in (`leg:regression>published_in>stable`), 18.7 hours, tag "The next day:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `regression` using a narrative transition such as "And")
  previous stop summary: Black added a multi-case fixture to catch previously reported unstable formatting.
- node `cut:event:stable`, time 2022-01-29T14:30:25-05:00, grade small, role ending (in-leg), budget head 10 / body 0
- planned face head: needsText (no title or label within 10 characters), write `texts["cut:event:stable#head"]`, at most 10 code points
- planned face body: no slot
- part `cut:part:stable:story` (story, grade small) shows title, summary, detail
- part `cut:part:stable:unknown` (unknown, grade small) shows unknown
- part `cut:part:stable:evidence` (evidence, grade large) shows 12 cards
- do not assert (this stays unknown): The local tag, changelog and workflow are available. Hosted release runs, package upload and downstream adoption were not verified.

Story fields (cite the id in brackets):

- title [`event:stable`]: Black 22.1.0
- label [`event:stable`]: (none)
- summary [`claim:stable`]: The 22.1.0 tag records the first non-beta Black release and the start of its stability policy.
- detail [`event:stable`]: The README describes an opinionated Python formatter and documents Python 3.6.2+ for running it. The style policy applies to non-prereleases: the same code and options get the same style within a calendar year, and the first release of a new year may bring changes. Preview is exempt. The tag resolves to the selected head. The packaging workflow is configured to build and upload on a published release.
- unknown [`unknown:stable`]: The local tag, changelog and workflow are available. Hosted release runs, package upload and downstream adoption were not verified.

Other facts housed in this event:

- `transfer:stable` transfer to routes syntax, style, checks: (none)
- `source:d038a24c` source, kind git, label "Richard Si — Prepare docs for release 22.1.0 (GH-2826)", locator d038a24ca200da9dacc1dcb05090c9e5b45b7869, url https://github.com/psf/black/commit/d038a24ca200da9dacc1dcb05090c9e5b45b7869
  excerpt: Prepare docs for release 22.1.0 (GH-2826)
- `source:d2c938eb` source, kind git, label "Cooper Lees — Remove Beta mentions in README + Docs (#2801)", locator d2c938eb02c414057aa2186c7ae695d5d0d14377, url https://github.com/psf/black/commit/d2c938eb02c414057aa2186c7ae695d5d0d14377
  excerpt: Remove Beta mentions in README + Docs (#2801)
- `source:e1506769` source, kind git, label "Felix Hildén — Elaborate on Python support policy (#2819)", locator e1506769a428889bc66964edabf76476433c031a, url https://github.com/psf/black/commit/e1506769a428889bc66964edabf76476433c031a
  excerpt: Elaborate on Python support policy (#2819)
- `source:5f01b872` source, kind git, label "Jelle Zijlstra — reorganize release notes for 22.1.0 (#2790)", locator 5f01b872e0553e17af1543ea27e500f79f716a29, url https://github.com/psf/black/commit/5f01b872e0553e17af1543ea27e500f79f716a29
  excerpt: reorganize release notes for 22.1.0 (#2790)
- `source:8acb8548` source, kind git, label "Richard Si — Update classifiers to reflect stable (#2823)", locator 8acb8548c36882a124127d25287f4f38de3c2ff8, url https://github.com/psf/black/commit/8acb8548c36882a124127d25287f4f38de3c2ff8
  excerpt: Update classifiers to reflect stable (#2823)
- `source:c5f8e8bd` source, kind git, label "Jelle Zijlstra — Fix changelog entries in the wrong release (#2825)", locator c5f8e8bd5904ed21742b28afd7b1d84782a6a6e9, url https://github.com/psf/black/commit/c5f8e8bd5904ed21742b28afd7b1d84782a6a6e9
  excerpt: Fix changelog entries in the wrong release (#2825)
- `source:dea2f94e` source, kind git, label "Jelle Zijlstra — Fix changelog entries in the wrong release (#2825)", locator dea2f94ebd33081bdf8fa75611424890fcb3cace, url https://github.com/psf/black/commit/dea2f94ebd33081bdf8fa75611424890fcb3cace
  excerpt: Fix changelog entries in the wrong release (#2825)
- `source:61fe8418` source, kind git, label "Mike Taves — Use 'python -m build' to build wheel and source distributions (#2701)", locator 61fe8418cc868723759fb08d76adab1542bb7630, url https://github.com/psf/black/commit/61fe8418cc868723759fb08d76adab1542bb7630
  excerpt: Use 'python -m build' to build wheel and source distributions (#2701)
- `source:0d768e58` source, kind git, label "Jelle Zijlstra — Remove test suite from setup.py (#2824)", locator 0d768e58f42d9aec20637d21ad261f7f9eaacae8, url https://github.com/psf/black/commit/0d768e58f42d9aec20637d21ad261f7f9eaacae8
  excerpt: Remove test suite from setup.py (#2824)
- `source:stable-note` source, kind git, label "22.1.0 changelog marks the stable release", locator d038a24ca200da9dacc1dcb05090c9e5b45b7869:CHANGES.md#L5-L5, url https://github.com/psf/black/blob/d038a24ca200da9dacc1dcb05090c9e5b45b7869/CHANGES.md#L5-L5
  excerpt: At long last, _Black_ is no longer a beta product!
- `source:black-purpose` source, kind git, label "Black README at the release tag", locator d038a24ca200da9dacc1dcb05090c9e5b45b7869:README.md#L18-L18, url https://github.com/psf/black/blob/d038a24ca200da9dacc1dcb05090c9e5b45b7869/README.md#L18-L18
  excerpt: _Black_ is the uncompromising Python code formatter.
- `source:upload-trigger` source, kind git, label "Package upload workflow trigger", locator d038a24ca200da9dacc1dcb05090c9e5b45b7869:.github/workflows/pypi_upload.yml#L5-L5, url https://github.com/psf/black/blob/d038a24ca200da9dacc1dcb05090c9e5b45b7869/.github/workflows/pypi_upload.yml#L5-L5
  excerpt: types: [published]

Legs that touch this event (citable here):

- `leg:default-syntax>published_in>stable` leg: `default-syntax` published_in `stable`
- `leg:comma>published_in>stable` leg: `comma` published_in `stable`
- `leg:regression>published_in>stable` leg: `regression` published_in `stable`

## Texts for upper cells (0)

None. Every upper cell on this route already has its text or belongs to another brief.
