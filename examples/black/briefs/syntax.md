# Script brief: route `syntax`

Write `script.parts/syntax.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "syntax": {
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
    "case-bindings": {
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
    "lookahead": {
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
    "default-syntax": {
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
    "cut:route:syntax": {
      "route": "syntax",
      "pic": "<new route overview>",
      "facts": []
    }
  },
  "texts": {
    "cut:root#head": {
      "text": "",
      "facts": []
    },
    "cut:root#body": {
      "text": "",
      "facts": []
    },
    "cut:event:case-bindings#head": {
      "text": "",
      "facts": []
    },
    "cut:event:lookahead#head": {
      "text": "",
      "facts": []
    },
    "cut:link:syntax:stable#head": {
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

- id `syntax`, number (none), color (none)
- title: Python syntax
- question: How did Black learn to read Python 3.10 patterns?
- path from the top: `cut:root` (root) > `cut:route:syntax` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:case-bindings` 2021-12-12T16:10:22-05:00, home here: Patterns can bind names (label "(none)")
  - `event:lookahead` 2022-01-10T10:22:00-08:00, home here: A lighter parser trial (label "(none)")
  - `event:default-syntax` 2022-01-22T12:05:26-08:00, home here: Match by default (label "(none)")
  - `event:stable` 2022-01-29T14:30:25-05:00, connected cut (home on `checks`, shown here with a route link — bridge the next cut from it): Black 22.1.0 (label "(none)")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `style` (Stable style): Where could Black change its formatting safely?
  - `checks` (Release checks): How did the team look for formatting surprises?

## Stage and covers

`stages.syntax`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:syntax"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (3)

### 1. `case-bindings`: Patterns can bind names

- lead: none, first stop of the route
- node `cut:event:case-bindings`, time 2021-12-12T16:10:22-05:00, grade medium, role intro (first), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:case-bindings#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["case-bindings"].face.cap`, at most 84 code points
- part `cut:part:case-bindings:story` (story, grade medium) shows title, summary, detail
- part `cut:part:case-bindings:evidence` (evidence, grade large) shows 5 cards

Story fields (cite the id in brackets):

- title [`event:case-bindings`]: Patterns can bind names
- label [`event:case-bindings`]: (none)
- summary [`claim:case-bindings`]: Black extended its grammar to accept captures inside Python 3.10 patterns.
- detail [`event:case-bindings`]: A case can both check a value and keep it under a name. The same grammar surface received fixes for mapping items, multiple top-level captures and keyword argument patterns. The selected fixtures record accepted input, not execution of that input.
- unknown [`unknown:case-bindings`]: (none)

Other facts housed in this event:

- `source:1c6b3a3a` source, kind git, label "Batuhan Taskaya — Support as-expressions on dict items (GH-2686)", locator 1c6b3a3a6fbc50b651d4ac34247903041d3f6329, url https://github.com/psf/black/commit/1c6b3a3a6fbc50b651d4ac34247903041d3f6329
  excerpt: Support as-expressions on dict items (GH-2686)
- `source:3fafd806` source, kind git, label "Batuhan Taskaya — Support multiple top-level as-expressions on case statements (#2716)", locator 3fafd806b30cbff5788525f050a635639d97b11c, url https://github.com/psf/black/commit/3fafd806b30cbff5788525f050a635639d97b11c
  excerpt: Support multiple top-level as-expressions on case statements (#2716)
- `source:e64949ee` source, kind git, label "Batuhan Taskaya — Fix call patterns that contain as-expression on the kwargs (#2749)", locator e64949ee69e2a7e7f1d96331f50e801c0979a866, url https://github.com/psf/black/commit/e64949ee69e2a7e7f1d96331f50e801c0979a866
  excerpt: Fix call patterns that contain as-expression on the kwargs (#2749)
- `source:mapping-case` source, kind git, label "Regression case for binding a mapping value", locator 1c6b3a3a6fbc50b651d4ac34247903041d3f6329:tests/data/pattern_matching_extras.py#L89-L89, url https://github.com/psf/black/blob/1c6b3a3a6fbc50b651d4ac34247903041d3f6329/tests/data/pattern_matching_extras.py#L89-L89
  excerpt: "key": key as key_1,
- `source:call-case` source, kind git, label "Regression case for a keyword argument", locator e64949ee69e2a7e7f1d96331f50e801c0979a866:tests/data/pattern_matching_extras.py#L109-L109, url https://github.com/psf/black/blob/e64949ee69e2a7e7f1d96331f50e801c0979a866/tests/data/pattern_matching_extras.py#L109-L109
  excerpt: case Foo(aa=Callable() as aa, bb=int()):

Legs that touch this event (citable here):

- `leg:case-bindings>same_surface>lookahead` leg: `case-bindings` same_surface `lookahead`

### 2. `lookahead`: A lighter parser trial

- lead: from `case-bindings` (Patterns can bind names), leg kind same_surface (`leg:case-bindings>same_surface>lookahead`), 693.19 hours, tag "4 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `case-bindings` using a narrative transition such as "In the same place")
  previous stop summary: Black extended its grammar to accept captures inside Python 3.10 patterns.
- node `cut:event:lookahead`, time 2022-01-10T10:22:00-08:00, grade medium, role development (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:lookahead#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["lookahead"].face.cap`, at most 84 code points
- part `cut:part:lookahead:story` (story, grade medium) shows title, summary, detail
- part `cut:part:lookahead:evidence` (evidence, grade large) shows 5 cards

Story fields (cite the id in brackets):

- title [`event:lookahead`]: A lighter parser trial
- label [`event:lookahead`]: (none)
- summary [`claim:lookahead`]: Black stopped building syntax nodes when trying out possible meanings for match and case.
- detail [`event:lookahead`]: The recorder tries candidate token interpretations against temporary stacks. The patch uses placeholder nodes in those trials and restores the original stack. Follow-ups skip non-significant tokens during lookahead and avoid redundant state-table copies. The release notes report a speedup, which this audit did not reproduce.
- unknown [`unknown:lookahead`]: (none)

Other facts housed in this event:

- `source:3e731527` source, kind git, label "Batuhan Taskaya — Speed up new backtracking parser (#2728)", locator 3e731527e4418b0b6d9791d6e32caee9227ba69d, url https://github.com/psf/black/commit/3e731527e4418b0b6d9791d6e32caee9227ba69d
  excerpt: Speed up new backtracking parser (#2728)
- `source:0f26a036` source, kind git, label "Batuhan Taskaya — Fix handling of standalone match/case with newlines/comments (#2760)", locator 0f26a0369efc7305a1a0120355f78d85b3030e56, url https://github.com/psf/black/commit/0f26a0369efc7305a1a0120355f78d85b3030e56
  excerpt: Fix handling of standalone match/case with newlines/comments (#2760)
- `source:7a295681` source, kind git, label "Batuhan Taskaya — Don't make redundant copies of the DFA (#2763)", locator 7a2956811534d7d20128ba6e911721749052b627, url https://github.com/psf/black/commit/7a2956811534d7d20128ba6e911721749052b627
  excerpt: Don't make redundant copies of the DFA (#2763)
- `source:dummy-stack` source, kind git, label "Speculative stack skips tree nodes", locator 3e731527e4418b0b6d9791d6e32caee9227ba69d:src/blib2to3/pgen2/parse.py#L56-L56, url https://github.com/psf/black/blob/3e731527e4418b0b6d9791d6e32caee9227ba69d/src/blib2to3/pgen2/parse.py#L56-L56
  excerpt: """Nodeless stack copy."""
- `source:call-lookahead` source, kind git, label "Speculative lookahead skips comments and non-significant newlines", locator 0f26a0369efc7305a1a0120355f78d85b3030e56:src/blib2to3/pgen2/parse.py#L272-L272, url https://github.com/psf/black/blob/0f26a0369efc7305a1a0120355f78d85b3030e56/src/blib2to3/pgen2/parse.py#L272-L272
  excerpt: if next_token_type in (tokenize.COMMENT, tokenize.NL):

Legs that touch this event (citable here):

- `leg:case-bindings>same_surface>lookahead` leg: `case-bindings` same_surface `lookahead`
- `leg:lookahead>same_surface>default-syntax` leg: `lookahead` same_surface `default-syntax`

### 3. `default-syntax`: Match by default

- lead: from `lookahead` (A lighter parser trial), leg kind same_surface (`leg:lookahead>same_surface>default-syntax`), 289.72 hours, tag "12 days later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `lookahead` using a narrative transition such as "In the same place")
  previous stop summary: Black stopped building syntax nodes when trying out possible meanings for match and case.
- node `cut:event:default-syntax`, time 2022-01-22T12:05:26-08:00, grade large, role development (in-leg), budget head 20 / body 64
- planned face head: "Match by default" [event:default-syntax]
- planned face body: needsText (summary longer than 64 characters), write it as the face caption `events["default-syntax"].face.cap`, at most 84 code points
- part `cut:part:default-syntax:story` (story, grade medium) shows summary, detail
- part `cut:part:default-syntax:evidence` (evidence, grade large) shows 6 cards

Story fields (cite the id in brackets):

- title [`event:default-syntax`]: Match by default
- label [`event:default-syntax`]: (none)
- summary [`claim:default-syntax`]: When no target version is specified, Black now tries the Python 3.10 grammar too.
- detail [`event:default-syntax`]: Before this change a valid match statement could return a hint to choose py310. The default grammar list adds the soft-keyword grammar after the older grammars. Explicit target versions still constrain grammar selection. This window also retires Python 2 formatting and refines detection of syntax that requires Python 3.7 or 3.8.
- unknown [`unknown:default-syntax`]: (none)

Other facts housed in this event:

- `source:022f8962` source, kind git, label "Batuhan Taskaya — Enable pattern matching by default (#2758)", locator 022f89625f9bb33ab55c82c45ec0eb8512623fd3, url https://github.com/psf/black/commit/022f89625f9bb33ab55c82c45ec0eb8512623fd3
  excerpt: Enable pattern matching by default (#2758)
- `source:e401b6bb` source, kind git, label "Richard Si — Remove Python 2 support (#2740)", locator e401b6bb1e1c0ed534bba59d9dc908caf7ba898c, url https://github.com/psf/black/commit/e401b6bb1e1c0ed534bba59d9dc908caf7ba898c
  excerpt: Remove Python 2 support (#2740)
- `source:ab865137` source, kind git, label "Batuhan Taskaya — `from __future__ import annotations` now implies 3.7+ (#2690)", locator ab8651371075ced6f58f519e48fc4e8ac529e8ce, url https://github.com/psf/black/commit/ab8651371075ced6f58f519e48fc4e8ac529e8ce
  excerpt: `from __future__ import annotations` now implies 3.7+ (#2690)
- `source:dc90d495` source, kind git, label "Batuhan Taskaya — Unpacking on flow constructs (return/yield) now implies 3.8+ (#2700)", locator dc90d4951f66ac665582159537b902017d9a0361, url https://github.com/psf/black/commit/dc90d4951f66ac665582159537b902017d9a0361
  excerpt: Unpacking on flow constructs (return/yield) now implies 3.8+ (#2700)
- `source:b97ec623` source, kind git, label "Batuhan Taskaya — Imply 3.8+ when annotated assigments used with unparenthesized tuples (#2708)", locator b97ec62368ac57b29a0ccd5fc68ba875418eb8cc, url https://github.com/psf/black/commit/b97ec62368ac57b29a0ccd5fc68ba875418eb8cc
  excerpt: Imply 3.8+ when annotated assigments used with unparenthesized tuples (#2708)
- `source:default-grammar` source, kind git, label "Default grammar list includes soft keywords", locator 022f89625f9bb33ab55c82c45ec0eb8512623fd3:src/black/parsing.py#L61-L61, url https://github.com/psf/black/blob/022f89625f9bb33ab55c82c45ec0eb8512623fd3/src/black/parsing.py#L61-L61
  excerpt: pygram.python_grammar_soft_keywords,

Legs that touch this event (citable here):

- `leg:lookahead>same_surface>default-syntax` leg: `lookahead` same_surface `default-syntax`
- `leg:default-syntax>published_in>stable` leg: `default-syntax` published_in `stable`

## Texts for upper cells (3)

### `cut:root` (root, grade large, role intro, depth 0)

- write `texts["cut:root#head"]`, at most 20 code points (plan says: root title)
- write `texts["cut:root#body"]`, at most 64 code points (plan says: root sentence)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:case-bindings` title: Patterns can bind names (label "(none)"), time 2021-12-12T16:10:22-05:00
- `event:lookahead` title: A lighter parser trial (label "(none)"), time 2022-01-10T10:22:00-08:00
- `event:default-syntax` title: Match by default (label "(none)"), time 2022-01-22T12:05:26-08:00
- `event:preview` title: A switch for experiments (label "(none)"), time 2022-01-19T17:34:52-08:00
- `event:two-pass` title: Which pass gets saved? (label "(none)"), time 2022-01-25T15:58:58-08:00
- `event:comma` title: The comma that changed its mind (label "(none)"), time 2022-01-28T18:13:18-08:00
- `event:cross-repo` title: Two versions, same projects (label "(none)"), time 2022-01-13T18:50:02-08:00
- `event:regression` title: A drawer of hard cases (label "(none)"), time 2022-01-28T16:48:38-08:00
- `event:stable` title: Black 22.1.0 (label "(none)"), time 2022-01-29T14:30:25-05:00

### `cut:link:syntax:stable` (link, grade small, role ending, depth 2)

- write `texts["cut:link:syntax:stable#head"]`, at most 10 code points (plan says: no title or label within 10 characters)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- none

Linked stops (their `event:` fact and narrated claims are citable here):

- `event:stable` title: Black 22.1.0 (label "(none)")
