# Script brief: route `runtime`

Write `script.parts/runtime.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "runtime": {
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
    "runtime-codecs": {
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
    "runtime-26": {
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
    "runtime-matrix": {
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
    "release-27": {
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
    "cut:route:runtime": {
      "route": "runtime",
      "pic": "<new route overview>",
      "facts": []
    }
  },
  "texts": {
    "cut:route:runtime#head": {
      "text": "",
      "facts": []
    },
    "cut:event:runtime-codecs#head": {
      "text": "",
      "facts": []
    },
    "cut:event:runtime-26#head": {
      "text": "",
      "facts": []
    },
    "cut:event:runtime-matrix#head": {
      "text": "",
      "facts": []
    },
    "cut:event:release-27#head": {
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

- id `runtime`, number (none), color (none)
- title: Keeping Python compatibility
- question: Which Python versions and dependencies did the releases support?
- path from the top: `cut:root` (root) > `cut:chapter:workshop` (chapter) > `cut:route:runtime` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:runtime-codecs` 2021-07-06T18:55:02-05:00, home here: Choosing a text detector (label "(none)")
  - `event:runtime-26` 2021-07-13T07:52:02-07:00, home here: The v2.26.0 release (label "(none)")
  - `event:runtime-matrix` 2021-09-03T19:03:15-07:00, home here: Testing Python 3.10 (label "(none)")
  - `event:release-27` 2022-01-03T07:59:10-07:00, home here: The v2.27.0 release (label "(none)")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `proxy` (The proxy detour): How did a prepared request get the right detour?
  - `json` (JSON both ways): What can a caller catch when JSON goes wrong?
  - `wire` (On the wire): What changed when Requests handed bytes to the network?
  - `files` (Files and archives): Where did file handling stall or race?
  - `workbench` (The maintenance clock): How did the project make recurring work more predictable?

## Stage and covers

`stages.runtime`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:runtime"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (4)

### 1. `runtime-codecs`: Choosing a text detector

- lead: none, first stop of the route
- node `cut:event:runtime-codecs`, time 2021-07-06T18:55:02-05:00, grade medium, role intro (first), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:runtime-codecs#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["runtime-codecs"].face.cap`, at most 84 code points
- part `cut:part:runtime-codecs:story` (story, grade medium) shows title, summary, detail
- part `cut:part:runtime-codecs:evidence` (evidence, grade large) shows 3 cards

Story fields (cite the id in brackets):

- title [`event:runtime-codecs`]: Choosing a text detector
- label [`event:runtime-codecs`]: (none)
- summary [`event:runtime-codecs`]: A detector guesses the encoding when a reply leaves it unspecified.
- detail [`claim:runtime-codecs-record`]: Python 3 installs charset_normalizer by default to reduce licensing ambiguity. The compatibility layer still prefers chardet when present. Python 2 retains chardet and the idna 2.x line, while Python 3 can install idna 3.x.
- unknown [`unknown:runtime-codecs`]: (none)

Other facts housed in this event:

- `source:2ed84f55` source, kind git, label "Ash Berlin-Taylor · 2ed84f55", locator 2ed84f55b22f19a1e1e8eea2e50963dce62052d3, url (none)
  excerpt: Switch LGPL'd chardet for MIT licensed charset_normalizer (#5797)
- `source:33cf965f` source, kind git, label "Naor Livne · 33cf965f", locator 33cf965f7271ab4978ed551754db37865c4085db, url (none)
  excerpt: Allow idna 3.x to be installed on Python 3.x
- `source:2c2138e8` source, kind git, label "Hans96 · 2c2138e8", locator 2c2138e811487b13020eb331482fb991fd399d4e, url (none)
  excerpt: Update setup.py (#5780)

Legs that touch this event (citable here):

- `leg:runtime-codecs>published_in>runtime-26` leg: `runtime-codecs` published_in `runtime-26`

### 2. `runtime-26`: The v2.26.0 release

- lead: from `runtime-codecs` (Choosing a text detector), leg kind published_in (`leg:runtime-codecs>published_in>runtime-26`), 158.95 hours, tag "7 days later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `runtime-codecs` using a narrative transition such as "And")
  previous stop summary: A detector guesses the encoding when a reply leaves it unspecified.
- node `cut:event:runtime-26`, time 2021-07-13T07:52:02-07:00, grade medium, role ending (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:runtime-26#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["runtime-26"].face.cap`, at most 84 code points
- part `cut:part:runtime-26:story` (story, grade medium) shows title, summary, detail
- part `cut:part:runtime-26:evidence` (evidence, grade large) shows 3 cards

Story fields (cite the id in brackets):

- title [`event:runtime-26`]: The v2.26.0 release
- label [`event:runtime-26`]: (none)
- summary [`event:runtime-26`]: The new dependency defaults met a smaller support floor.
- detail [`claim:runtime-26-record`]: The release notes are dated July 13, 2021. Python 3.5 support was dropped, and requests[security] became a no-op. Python 2.7 and 3.6+ remained in the documented floor.
- unknown [`unknown:runtime-26`]: (none)

Other facts housed in this event:

- `source:a1a6a549` source, kind git, label "Nate Prewitt · a1a6a549", locator a1a6a549a0143d9b32717dbe3d75cd543ae5a4f6, url (none)
  excerpt: v2.26.0
- `source:f6c0619d` source, kind git, label "Nate Prewitt · f6c0619d", locator f6c0619d892a41dcf84933810ffda89e9f6b10d4, url (none)
  excerpt: Disable requests[security] and remove 3.5 support references
- `source:94f9f735` source, kind git, label "Борис Верховский · 94f9f735", locator 94f9f7357e50f6accf1ec1a87fd3223981e68003, url (none)
  excerpt: Don't mention pip as the reason for supporting py2 (#5940)

Legs that touch this event (citable here):

- `leg:runtime-codecs>published_in>runtime-26` leg: `runtime-codecs` published_in `runtime-26`
- `leg:runtime-26>followup>runtime-matrix` leg: `runtime-26` followup `runtime-matrix`

### 3. `runtime-matrix`: Testing Python 3.10

- lead: from `runtime-26` (The v2.26.0 release), leg kind followup (`leg:runtime-26>followup>runtime-matrix`), 1259.19 hours, tag "7 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `runtime-26` using a narrative transition such as "Then")
  previous stop summary: The new dependency defaults met a smaller support floor.
- node `cut:event:runtime-matrix`, time 2021-09-03T19:03:15-07:00, grade medium, role development (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:runtime-matrix#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["runtime-matrix"].face.cap`, at most 84 code points
- part `cut:part:runtime-matrix:story` (story, grade medium) shows title, summary, detail
- part `cut:part:runtime-matrix:unknown` (unknown, grade medium) shows unknown
- part `cut:part:runtime-matrix:evidence` (evidence, grade large) shows 5 cards
- do not assert (this stays unknown): This is the configured matrix, and no hosted job logs were examined.

Story fields (cite the id in brackets):

- title [`event:runtime-matrix`]: Testing Python 3.10
- label [`event:runtime-matrix`]: (none)
- summary [`event:runtime-matrix`]: The next test matrix added a newer Python alongside older ones.
- detail [`claim:runtime-matrix-record`]: The test workflow adds Python 3.10 and a Linux-only PyPy 3.7 lane. At the head it lists CPython 2.7 and 3.6–3.10 on Ubuntu, macOS and Windows, with PyPy lanes on Linux.
- unknown [`unknown:runtime-matrix`]: This is the configured matrix, and no hosted job logs were examined.

Other facts housed in this event:

- `source:248122a6` source, kind git, label "Nate Prewitt · 248122a6", locator 248122a69787651ce157ba3b4cac49c3e827ed98, url (none)
  excerpt: Add support for 3.10 (#5928)
- `source:b0829a86` source, kind git, label "Ian Stapleton Cordasco · b0829a86", locator b0829a869081c2a6180db2cdc41a5676922becd0, url (none)
  excerpt: Merge pull request #6020 from nateprewitt/pypy_37
- `source:86bbee71` source, kind git, label "Nate Prewitt · 86bbee71", locator 86bbee71b286d6d6e968381a7a49a0831d3ab67b, url (none)
  excerpt: Update 3.10-dev to 3.10 and add pypy-3.7
- `source:17e6e27a` source, kind git, label "Nate Prewitt · 17e6e27a", locator 17e6e27a93131b7295165408e69b4cadb098b0d7, url (none)
  excerpt: General cleanup for 2.27.0
- `source:ci-matrix` source, kind git, label "Nate Prewitt · .github/workflows/run-tests.yml", locator 0192aac24123735b3eaf9b08df46429bb770c283:.github/workflows/run-tests.yml#L12-L12, url (none)
  excerpt: python-version: ["2.7", "3.6", "3.7", "3.8", "3.9", "3.10"]

Legs that touch this event (citable here):

- `leg:runtime-26>followup>runtime-matrix` leg: `runtime-26` followup `runtime-matrix`
- `leg:runtime-matrix>published_in>release-27` leg: `runtime-matrix` published_in `release-27`

### 4. `release-27`: The v2.27.0 release

- lead: from `runtime-matrix` (Testing Python 3.10), leg kind published_in (`leg:runtime-matrix>published_in>release-27`), 2916.93 hours, tag "17 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `runtime-matrix` using a narrative transition such as "And")
  previous stop summary: The next test matrix added a newer Python alongside older ones.
- node `cut:event:release-27`, time 2022-01-03T07:59:10-07:00, grade small, role ending (in-leg), budget head 10 / body 0
- planned face head: needsText (no title or label within 10 characters), write `texts["cut:event:release-27#head"]`, at most 10 code points
- planned face body: no slot
- part `cut:part:release-27:story` (story, grade medium) shows title, summary, detail
- part `cut:part:release-27:unknown` (unknown, grade medium) shows unknown
- part `cut:part:release-27:evidence` (evidence, grade large) shows 3 cards
- do not assert (this stays unknown): Package publication, hosted workflow outcomes, and downstream uptake were outside the local records.

Story fields (cite the id in brackets):

- title [`event:release-27`]: The v2.27.0 release
- label [`event:release-27`]: (none)
- summary [`event:release-27`]: The January release notes collected the fixes and signaled a support change.
- detail [`claim:release-27-record`]: The version and history commit records January 3, 2022, officially adds Python 3.10 support and forecasts the end of Python 2.7 and 3.6 support in 2022 without committing to dates. It records the proxy, JSON, adapter and file fixes.
- unknown [`unknown:release-27`]: Package publication, hosted workflow outcomes, and downstream uptake were outside the local records.

Other facts housed in this event:

- `transfer:release-27` transfer to routes proxy, runtime: (none)
- `source:0192aac2` source, kind git, label "Nate Prewitt · 0192aac2", locator 0192aac24123735b3eaf9b08df46429bb770c283, url (none)
  excerpt: v2.27.0
- `source:release-header` source, kind git, label "Nate Prewitt · HISTORY.md", locator 0192aac24123735b3eaf9b08df46429bb770c283:HISTORY.md#L9-L9, url (none)
  excerpt: 2.27.0 (2022-01-03)
- `source:readme-purpose` source, kind git, label "Nate Prewitt · README.md", locator 0192aac24123735b3eaf9b08df46429bb770c283:README.md#L3-L3, url (none)
  excerpt: **Requests** is a simple, yet elegant, HTTP library.

Legs that touch this event (citable here):

- `leg:proxy-url>published_in>release-27` leg: `proxy-url` published_in `release-27`
- `leg:runtime-matrix>published_in>release-27` leg: `runtime-matrix` published_in `release-27`

## Texts for upper cells (1)

### `cut:route:runtime` (route, grade medium, role development, depth 2)

- write `texts["cut:route:runtime#head"]`, at most 15 code points (plan says: title longer than 15 characters)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:runtime-codecs` title: Choosing a text detector (label "(none)"), time 2021-07-06T18:55:02-05:00
- `event:runtime-26` title: The v2.26.0 release (label "(none)"), time 2021-07-13T07:52:02-07:00
- `event:runtime-matrix` title: Testing Python 3.10 (label "(none)"), time 2021-09-03T19:03:15-07:00
- `event:release-27` title: The v2.27.0 release (label "(none)"), time 2022-01-03T07:59:10-07:00

Facts housed on this node itself:

- `leg:runtime-codecs>published_in>runtime-26` leg: `runtime-codecs` published_in `runtime-26`
- `leg:runtime-26>followup>runtime-matrix` leg: `runtime-26` followup `runtime-matrix`
- `leg:runtime-matrix>published_in>release-27` leg: `runtime-matrix` published_in `release-27`
