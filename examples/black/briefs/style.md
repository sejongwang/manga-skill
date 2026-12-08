# Script brief: route `style`

Write `script.parts/style.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "style": {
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
    "preview": {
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
    "two-pass": {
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
    "comma": {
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
    "cut:route:style": {
      "route": "style",
      "pic": "<new route overview>",
      "facts": []
    }
  },
  "texts": {
    "cut:event:preview#head": {
      "text": "",
      "facts": []
    },
    "cut:event:two-pass#head": {
      "text": "",
      "facts": []
    },
    "cut:event:comma#head": {
      "text": "",
      "facts": []
    },
    "cut:link:style:stable#head": {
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

- id `style`, number (none), color (none)
- title: Stable style
- question: Where could Black change its formatting safely?
- path from the top: `cut:root` (root) > `cut:route:style` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:preview` 2022-01-19T17:34:52-08:00, home here: A switch for experiments (label "(none)")
  - `event:two-pass` 2022-01-25T15:58:58-08:00, home here: Which pass gets saved? (label "(none)")
  - `event:comma` 2022-01-28T18:13:18-08:00, home here: The comma that changed its mind (label "(none)")
  - `event:stable` 2022-01-29T14:30:25-05:00, connected cut (home on `checks`, shown here with a route link — bridge the next cut from it): Black 22.1.0 (label "(none)")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `syntax` (Python syntax): How did Black learn to read Python 3.10 patterns?
  - `checks` (Release checks): How did the team look for formatting surprises?

## Stage and covers

`stages.style`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:style"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (3)

### 1. `preview`: A switch for experiments

- lead: none, first stop of the route
- node `cut:event:preview`, time 2022-01-19T17:34:52-08:00, grade small, role intro (first), budget head 10 / body 0
- planned face head: needsText (no title or label within 10 characters), write `texts["cut:event:preview#head"]`, at most 10 code points
- planned face body: no slot
- part `cut:part:preview:story` (story, grade medium) shows title, summary, detail
- part `cut:part:preview:evidence` (evidence, grade large) shows 5 cards

Story fields (cite the id in brackets):

- title [`event:preview`]: A switch for experiments
- label [`event:preview`]: (none)
- summary [`claim:preview`]: Black put experimental style behind an explicit preview flag and moved string processing there.
- detail [`event:preview`]: The new switch is deliberately outside the documented same-year stability policy. Improved string processing is an example: it can split long quoted strings and join short ones. This is a route for feedback on potential future style changes.
- unknown [`unknown:preview`]: (none)

Other facts housed in this event:

- `source:8c22d232` source, kind git, label "Felix Hildén — Create --preview CLI flag (#2752)", locator 8c22d232b56104376a12d1e68eaf216d04979830, url https://github.com/psf/black/commit/8c22d232b56104376a12d1e68eaf216d04979830
  excerpt: Create --preview CLI flag (#2752)
- `source:6e97c5f4` source, kind git, label "Felix Hildén — Deprecate ESP and move the functionality under --preview (#2789)", locator 6e97c5f47cbec72c72c27aefb206589dd84707a7, url https://github.com/psf/black/commit/6e97c5f47cbec72c72c27aefb206589dd84707a7
  excerpt: Deprecate ESP and move the functionality under --preview (#2789)
- `source:df0aeeee` source, kind git, label "Felix Hildén — Formalise style preference description (#2818)", locator df0aeeeee0378f2d2cdc33cbb38e17c3b8b53bde, url https://github.com/psf/black/commit/df0aeeeee0378f2d2cdc33cbb38e17c3b8b53bde
  excerpt: Formalise style preference description (#2818)
- `source:preview-strings` source, kind git, label "Preview string formatting behavior", locator 6e97c5f47cbec72c72c27aefb206589dd84707a7:docs/the_black_code_style/future_style.md#L46-L46, url https://github.com/psf/black/blob/6e97c5f47cbec72c72c27aefb206589dd84707a7/docs/the_black_code_style/future_style.md#L46-L46
  excerpt: _Black_ will split long string literals and merge short ones.
- `source:year-policy` source, kind git, label "Published stability policy", locator d038a24ca200da9dacc1dcb05090c9e5b45b7869:docs/the_black_code_style/index.rst#L27-L27, url https://github.com/psf/black/blob/d038a24ca200da9dacc1dcb05090c9e5b45b7869/docs/the_black_code_style/index.rst#L27-L27
  excerpt: output for all releases in a given calendar year.

Legs that touch this event (citable here):

- `leg:preview>followup>two-pass` leg: `preview` followup `two-pass`

### 2. `two-pass`: Which pass gets saved?

- lead: from `preview` (A switch for experiments), leg kind followup (`leg:preview>followup>two-pass`), 142.4 hours, tag "6 days later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `preview` using a narrative transition such as "Then")
  previous stop summary: Black put experimental style behind an explicit preview flag and moved string processing there.
- node `cut:event:two-pass`, time 2022-01-25T15:58:58-08:00, grade medium, role development (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:two-pass#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["two-pass"].face.cap`, at most 84 code points
- part `cut:part:two-pass:story` (story, grade medium) shows title, summary, detail
- part `cut:part:two-pass:evidence` (evidence, grade large) shows 4 cards

Story fields (cite the id in brackets):

- title [`event:two-pass`]: Which pass gets saved?
- label [`event:two-pass`]: (none)
- summary [`claim:two-pass`]: Black moved the conditional second formatting pass into the code that returns the output.
- detail [`event:two-pass`]: Earlier the stability check could use an extra pass while the caller still received the first result. format_str now returns pass two if pass one changes the input. The stability assertion uses a single pass so it can detect a cycle that would disappear when viewed two passes at a time.
- unknown [`unknown:two-pass`]: (none)

Other facts housed in this event:

- `source:32dd9ecb` source, kind git, label "Jelle Zijlstra — properly run ourselves twice (#2807)", locator 32dd9ecb2e9dec8b29c07726d5713ed5b4c36547, url https://github.com/psf/black/commit/32dd9ecb2e9dec8b29c07726d5713ed5b4c36547
  excerpt: properly run ourselves twice (#2807)
- `source:b92822af` source, kind git, label "Jelle Zijlstra — more trailing comma tests (#2810)", locator b92822afeedd45daa3b1d094a502daf936f7fa9d, url https://github.com/psf/black/commit/b92822afeedd45daa3b1d094a502daf936f7fa9d
  excerpt: more trailing comma tests (#2810)
- `source:second-output` source, kind git, label "Changed files return a second pass", locator 32dd9ecb2e9dec8b29c07726d5713ed5b4c36547:src/black/__init__.py#L1136-L1136, url https://github.com/psf/black/blob/32dd9ecb2e9dec8b29c07726d5713ed5b4c36547/src/black/__init__.py#L1136-L1136
  excerpt: return _format_str_once(dst_contents, mode=mode)
- `source:one-pass-check` source, kind git, label "Stability is checked one pass at a time", locator 32dd9ecb2e9dec8b29c07726d5713ed5b4c36547:src/black/__init__.py#L1373-L1373, url https://github.com/psf/black/blob/32dd9ecb2e9dec8b29c07726d5713ed5b4c36547/src/black/__init__.py#L1373-L1373
  excerpt: newdst = _format_str_once(dst, mode=mode)

Legs that touch this event (citable here):

- `leg:preview>followup>two-pass` leg: `preview` followup `two-pass`
- `leg:two-pass>fixes>comma` leg: `two-pass` fixes `comma`

### 3. `comma`: The comma that changed its mind

- lead: from `two-pass` (Which pass gets saved?), leg kind fixes (`leg:two-pass>fixes>comma`), 74.24 hours, tag "3 days later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `two-pass` using a narrative transition such as "Then")
  previous stop summary: Black moved the conditional second formatting pass into the code that returns the output.
- node `cut:event:comma`, time 2022-01-28T18:13:18-08:00, grade large, role turn (in-leg), budget head 20 / body 64
- planned face head: needsText (no title or label within 20 characters), write `texts["cut:event:comma#head"]`, at most 20 code points
- planned face body: needsText (summary longer than 64 characters), write it as the face caption `events["comma"].face.cap`, at most 84 code points
- part `cut:part:comma:story` (story, grade medium) shows title, summary, detail
- part `cut:part:comma:unknown` (unknown, grade medium) shows unknown
- part `cut:part:comma:evidence` (evidence, grade large) shows 3 cards
- do not assert (this stays unknown): The fixture and implementation are present at the tag. This audit did not run the historical Black test suite.

Story fields (cite the id in brackets):

- title [`event:comma`]: The comma that changed its mind
- label [`event:comma`]: (none)
- summary [`claim:comma`]: Black removed a special case that could discard optional parentheses around a trailing-comma split.
- detail [`event:comma`]: A comma created on the first run could become a signal to expand a bracketed group on the next run. The fix removes the special rule that treated the remaining comma as a reason to omit optional parentheses. The max(...) + 1 regression fixture records the extra enclosing parentheses in expected output. The separate arithmetic patch handles statements after a semicolon.
- unknown [`unknown:comma`]: The fixture and implementation are present at the tag. This audit did not run the historical Black test suite.

Other facts housed in this event:

- `source:a24e1f79` source, kind git, label "Nipunn Koorapati — Fix instability due to trailing comma logic (#2572)", locator a24e1f795975350f7b1d8898d831916a9f6dbc6a, url https://github.com/psf/black/commit/a24e1f795975350f7b1d8898d831916a9f6dbc6a
  excerpt: Fix instability due to trailing comma logic (#2572)
- `source:95e77cb5` source, kind git, label "Shantanu — Fix arithmetic stability issue (#2817)", locator 95e77cb5590a1499d3aa4cf7fe60481347191c35, url https://github.com/psf/black/commit/95e77cb5590a1499d3aa4cf7fe60481347191c35
  excerpt: Fix arithmetic stability issue (#2817)
- `source:comma-fixture` source, kind git, label "Regression fixture with max(...) plus one", locator a24e1f795975350f7b1d8898d831916a9f6dbc6a:tests/data/trailing_comma_optional_parens1.py#L8-L8, url https://github.com/psf/black/blob/a24e1f795975350f7b1d8898d831916a9f6dbc6a/tests/data/trailing_comma_optional_parens1.py#L8-L8
  excerpt: Mineral.objects.order_by('-id')[0].id) + 1

Legs that touch this event (citable here):

- `leg:two-pass>fixes>comma` leg: `two-pass` fixes `comma`
- `leg:comma>published_in>stable` leg: `comma` published_in `stable`

## Texts for upper cells (1)

### `cut:link:style:stable` (link, grade small, role ending, depth 2)

- write `texts["cut:link:style:stable#head"]`, at most 10 code points (plan says: no title or label within 10 characters)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- none

Linked stops (their `event:` fact and narrated claims are citable here):

- `event:stable` title: Black 22.1.0 (label "(none)")
