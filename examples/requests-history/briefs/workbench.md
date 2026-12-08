# Script brief: route `workbench`

Write `script.parts/workbench.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "workbench": {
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
    "test-fixtures": {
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
    "test-budget": {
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
    "thread-lock": {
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
    "cut:route:workbench": {
      "route": "workbench",
      "pic": "<new route overview>",
      "facts": []
    }
  },
  "texts": {
    "cut:route:workbench#head": {
      "text": "",
      "facts": []
    },
    "cut:event:test-fixtures#head": {
      "text": "",
      "facts": []
    },
    "cut:event:test-budget#head": {
      "text": "",
      "facts": []
    },
    "cut:event:thread-lock#head": {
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

- id `workbench`, number (none), color (none)
- title: The maintenance clock
- question: How did the project make recurring work more predictable?
- path from the top: `cut:root` (root) > `cut:chapter:workshop` (chapter) > `cut:route:workbench` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:test-fixtures` 2021-07-12T09:44:43-05:00, home here: A test server of its own (label "(none)")
  - `event:test-budget` 2021-08-27T11:49:51-07:00, home here: A bounded test run (label "(none)")
  - `event:thread-lock` 2021-08-25T13:21:35-05:00, home here: A clock for stale discussions (label "(none)")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `proxy` (The proxy detour): How did a prepared request get the right detour?
  - `json` (JSON both ways): What can a caller catch when JSON goes wrong?
  - `wire` (On the wire): What changed when Requests handed bytes to the network?
  - `files` (Files and archives): Where did file handling stall or race?
  - `runtime` (Keeping Python compatibility): Which Python versions and dependencies did the releases support?

## Stage and covers

`stages.workbench`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:workbench"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (3)

### 1. `test-fixtures`: A test server of its own

- lead: none, first stop of the route
- node `cut:event:test-fixtures`, time 2021-07-12T09:44:43-05:00, grade medium, role intro (first), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:test-fixtures#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["test-fixtures"].face.cap`, at most 84 code points
- part `cut:part:test-fixtures:story` (story, grade medium) shows title, summary, detail
- part `cut:part:test-fixtures:evidence` (evidence, grade large) shows 5 cards

Story fields (cite the id in brackets):

- title [`event:test-fixtures`]: A test server of its own
- label [`event:test-fixtures`]: (none)
- summary [`event:test-fixtures`]: TLS tests need a server whose certificate the test controls.
- detail [`claim:test-fixtures-record`]: A local certificate fixture replaces the old pytest-httpbin common-name setup. The test changes also pin Flask below 2.0, fix a non-listening socket on affected platforms, and defer importing trustme until the fixture runs.
- unknown [`unknown:test-fixtures`]: (none)

Other facts housed in this event:

- `source:e253eba5` source, kind git, label "Quentin Pradet · e253eba5", locator e253eba5ed8922affe50089548a15fbda298fefd, url (none)
  excerpt: Stop abusing pytest-httpbin to test commonName support
- `source:33d448eb` source, kind git, label "TAHRI Ahmed R · 33d448eb", locator 33d448eb21bbbf643cc1f61493b0b606d8352aea, url (none)
  excerpt: Pin Flask to <2.0 to fix the test suite
- `source:b227e3cb` source, kind git, label "Michał Górny · b227e3cb", locator b227e3cb82c8d42ea27790d615ecafe12528d3bc, url (none)
  excerpt: Fix creating non-listening sockets in tests on some platforms (#5890)
- `source:55da533a` source, kind git, label "Michał Górny · 55da533a", locator 55da533a87afe188282b7f8dfbadeb30c21743d8, url (none)
  excerpt: Defer the trustme import until inside the fixture
- `source:e77dd8de` source, kind git, label "Ian Stapleton Cordasco · e77dd8de", locator e77dd8de6e3b8df024550c02cd041823c4243043, url (none)
  excerpt: Merge pull request #5990 from mgorny/trustme-test-dep

Legs that touch this event (citable here):

- `leg:test-fixtures>same_surface>test-budget` leg: `test-fixtures` same_surface `test-budget`

### 2. `test-budget`: A bounded test run

- lead: from `test-fixtures` (A test server of its own), leg kind same_surface (`leg:test-fixtures>same_surface>test-budget`), 1108.09 hours, tag "6 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `test-fixtures` using a narrative transition such as "In the same place")
  previous stop summary: TLS tests need a server whose certificate the test controls.
- node `cut:event:test-budget`, time 2021-08-27T11:49:51-07:00, grade medium, role development (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:test-budget#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["test-budget"].face.cap`, at most 84 code points
- part `cut:part:test-budget:story` (story, grade medium) shows title, summary, detail
- part `cut:part:test-budget:unknown` (unknown, grade medium) shows unknown
- part `cut:part:test-budget:evidence` (evidence, grade large) shows 5 cards
- do not assert (this stays unknown): The configuration shows the limits. The window contains no hosted elapsed-time data.

Story fields (cite the id in brackets):

- title [`event:test-budget`]: A bounded test run
- label [`event:test-budget`]: (none)
- summary [`event:test-budget`]: The fixture runs in a suite that also needed a time limit.
- detail [`claim:test-budget-record`]: The Tests workflow gives the job ten minutes and runs on pushes and pull requests. CodeQL’s branch target changes to main. The local Makefile moves parallel execution from detox to tox -p.
- unknown [`unknown:test-budget`]: The configuration shows the limits. The window contains no hosted elapsed-time data.

Other facts housed in this event:

- `source:aae78010` source, kind git, label "Ben Li-Sauerwine · aae78010", locator aae78010e987a414c176bddbf474cd554505219c, url (none)
  excerpt: Time out requests' tests after 10 minutes. (#5916)
- `source:b351e906` source, kind git, label "Nate Prewitt · b351e906", locator b351e906b62083b1dcfdb7a6c8aa8a4d3fb55ff4, url (none)
  excerpt: Update codeql branch target (#5913)
- `source:8e764f35` source, kind git, label "David Glick · 8e764f35", locator 8e764f355da30bbbb5906fc5927d77d1a636fe37, url (none)
  excerpt: Run tox in parallel using -p instead of detox
- `source:c193d974` source, kind git, label "Ian Stapleton Cordasco · c193d974", locator c193d9742ed58d41252e65a4f57a936683bb8dbd, url (none)
  excerpt: Merge pull request #5993 from davisagli/tox-parallel
- `source:ci-timeout` source, kind git, label "Nate Prewitt · .github/workflows/run-tests.yml", locator 0192aac24123735b3eaf9b08df46429bb770c283:.github/workflows/run-tests.yml#L8-L8, url (none)
  excerpt: timeout-minutes: 10

Legs that touch this event (citable here):

- `leg:test-fixtures>same_surface>test-budget` leg: `test-fixtures` same_surface `test-budget`
- `leg:test-budget>cross_reference>thread-lock` leg: `test-budget` cross_reference `thread-lock`

### 3. `thread-lock`: A clock for stale discussions

- lead: from `test-budget` (A bounded test run), leg kind cross_reference (`leg:test-budget>cross_reference>thread-lock`), -48.47 hours, tag "(none)" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `test-budget` using a narrative transition such as "Then")
  previous stop summary: The fixture runs in a suite that also needed a time limit.
- node `cut:event:thread-lock`, time 2021-08-25T13:21:35-05:00, grade medium, role aside (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:thread-lock#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["thread-lock"].face.cap`, at most 84 code points
- part `cut:part:thread-lock:story` (story, grade medium) shows title, summary, detail
- part `cut:part:thread-lock:unknown` (unknown, grade medium) shows unknown
- part `cut:part:thread-lock:evidence` (evidence, grade large) shows 5 cards
- do not assert (this stays unknown): No historical action runs or lock outcomes were reviewed.

Story fields (cite the id in brackets):

- title [`event:thread-lock`]: A clock for stale discussions
- label [`event:thread-lock`]: (none)
- summary [`event:thread-lock`]: Tests got a time limit, and old project threads got a clock of their own.
- detail [`claim:thread-lock-record`]: The workflow evolved from its first scheduled locker to a corrected permissions and input configuration. At the head it is scheduled hourly and asks the action to lock issues and pull requests after 90 inactive days.
- unknown [`unknown:thread-lock`]: No historical action runs or lock outcomes were reviewed.

Other facts housed in this event:

- `source:7adb8686` source, kind git, label "Ian Stapleton Cordasco · 7adb8686", locator 7adb8686ac011d2172a47d2e777ee1d9b5b9907b, url (none)
  excerpt: Add thread locker workflow (#5909)
- `source:8ea90a5c` source, kind git, label "Ian Stapleton Cordasco · 8ea90a5c", locator 8ea90a5ce7b085449a2b5c61743574bf911733ee, url (none)
  excerpt: Shorten the window before we lock threads
- `source:70a13e2a` source, kind git, label "Nate Prewitt · 70a13e2a", locator 70a13e2a263983ac3a3e93591e8cebcf8a2169b1, url (none)
  excerpt: Fix syntax error in lock action (#5912)
- `source:1e5fad74` source, kind git, label "Ian Stapleton Cordasco · 1e5fad74", locator 1e5fad7433772b648fcbc921e2a79de5c4c6be8b, url (none)
  excerpt: Update lock-issues.yml (#5930)
- `source:thread-clock` source, kind git, label "Nate Prewitt · .github/workflows/lock-issues.yml", locator 0192aac24123735b3eaf9b08df46429bb770c283:.github/workflows/lock-issues.yml#L17-L17, url (none)
  excerpt: issue-lock-inactive-days: 90

Legs that touch this event (citable here):

- `leg:test-budget>cross_reference>thread-lock` leg: `test-budget` cross_reference `thread-lock`

## Texts for upper cells (1)

### `cut:route:workbench` (route, grade medium, role ending, depth 2)

- write `texts["cut:route:workbench#head"]`, at most 15 code points (plan says: title longer than 15 characters)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:test-fixtures` title: A test server of its own (label "(none)"), time 2021-07-12T09:44:43-05:00
- `event:test-budget` title: A bounded test run (label "(none)"), time 2021-08-27T11:49:51-07:00
- `event:thread-lock` title: A clock for stale discussions (label "(none)"), time 2021-08-25T13:21:35-05:00

Facts housed on this node itself:

- `leg:test-fixtures>same_surface>test-budget` leg: `test-fixtures` same_surface `test-budget`
- `leg:test-budget>cross_reference>thread-lock` leg: `test-budget` cross_reference `thread-lock`
