# Script brief: route `wire`

Write `script.parts/wire.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "wire": {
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
    "wire-compress": {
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
    "wire-chunks": {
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
    "wire-header": {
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
    "wire-host": {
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
    "cut:route:wire": {
      "route": "wire",
      "pic": "<new route overview>",
      "facts": []
    }
  },
  "texts": {
    "cut:event:wire-compress#head": {
      "text": "",
      "facts": []
    },
    "cut:event:wire-chunks#head": {
      "text": "",
      "facts": []
    },
    "cut:event:wire-header#head": {
      "text": "",
      "facts": []
    },
    "cut:event:wire-host#head": {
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

- id `wire`, number (none), color (none)
- title: On the wire
- question: What changed when Requests handed bytes to the network?
- path from the top: `cut:root` (root) > `cut:chapter:network` (chapter) > `cut:route:wire` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:wire-compress` 2021-07-07T08:16:28-05:00, home here: Accepting compressed replies (label "(none)")
  - `event:wire-chunks` 2021-08-24T19:00:17-07:00, home here: Framing a streamed reply (label "(none)")
  - `event:wire-header` 2021-08-26T20:11:30-05:00, home here: The error that crossed layers (label "(none)")
  - `event:wire-host` 2021-11-29T07:58:31-08:00, home here: One destination label (label "(none)")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `proxy` (The proxy detour): How did a prepared request get the right detour?
  - `json` (JSON both ways): What can a caller catch when JSON goes wrong?
  - `files` (Files and archives): Where did file handling stall or race?
  - `runtime` (Keeping Python compatibility): Which Python versions and dependencies did the releases support?
  - `workbench` (The maintenance clock): How did the project make recurring work more predictable?

## Stage and covers

`stages.wire`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:wire"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (4)

### 1. `wire-compress`: Accepting compressed replies

- lead: none, first stop of the route
- node `cut:event:wire-compress`, time 2021-07-07T08:16:28-05:00, grade medium, role intro (first), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:wire-compress#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["wire-compress"].face.cap`, at most 84 code points
- part `cut:part:wire-compress:story` (story, grade medium) shows title, summary, detail
- part `cut:part:wire-compress:evidence` (evidence, grade medium) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:wire-compress`]: Accepting compressed replies
- label [`event:wire-compress`]: (none)
- summary [`event:wire-compress`]: The client tells a server which compression it can read.
- detail [`claim:wire-compress-record`]: Requests began using urllib3’s generated Accept-Encoding value. Installed brotli or brotlicffi enables br support, and Requests keeps the existing comma-and-space formatting.
- unknown [`unknown:wire-compress`]: (none)

Other facts housed in this event:

- `source:53514694` source, kind git, label "Дилян Палаузов · 53514694", locator 5351469472eccee7ed1a6cae53341446c520d807, url (none)
  excerpt: Add support for brotli decoding (#5783)

Legs that touch this event (citable here):

- `leg:wire-compress>same_surface>wire-chunks` leg: `wire-compress` same_surface `wire-chunks`

### 2. `wire-chunks`: Framing a streamed reply

- lead: from `wire-compress` (Accepting compressed replies), leg kind same_surface (`leg:wire-compress>same_surface>wire-chunks`), 1164.73 hours, tag "6 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `wire-compress` using a narrative transition such as "In the same place")
  previous stop summary: The client tells a server which compression it can read.
- node `cut:event:wire-chunks`, time 2021-08-24T19:00:17-07:00, grade medium, role development (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:wire-chunks#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["wire-chunks"].face.cap`, at most 84 code points
- part `cut:part:wire-chunks:story` (story, grade medium) shows title, summary, detail
- part `cut:part:wire-chunks:evidence` (evidence, grade medium) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:wire-chunks`]: Framing a streamed reply
- label [`event:wire-chunks`]: (none)
- summary [`event:wire-chunks`]: The stream reader had to report a broken chunk clearly.
- detail [`claim:wire-chunks-record`]: A new low-level test checks that invalid chunked response framing surfaces as ChunkedEncodingError. This commit adds the test rather than implementing the behavior.
- unknown [`unknown:wire-chunks`]: (none)

Other facts housed in this event:

- `source:2d30aeb7` source, kind git, label "Ben Li-Sauerwine · 2d30aeb7", locator 2d30aeb7c6d7180b67e2bb01962f3383739a1c62, url (none)
  excerpt: Add a test which verifies that ChunkedEncodingError is emitted if an invalid Transfer-Encoding: chunked response is returned. (#5906)

Legs that touch this event (citable here):

- `leg:wire-compress>same_surface>wire-chunks` leg: `wire-compress` same_surface `wire-chunks`
- `leg:wire-chunks>same_surface>wire-header` leg: `wire-chunks` same_surface `wire-header`

### 3. `wire-header`: The error that crossed layers

- lead: from `wire-chunks` (Framing a streamed reply), leg kind same_surface (`leg:wire-chunks>same_surface>wire-header`), 47.19 hours, tag "2 days later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `wire-chunks` using a narrative transition such as "In the same place")
  previous stop summary: The stream reader had to report a broken chunk clearly.
- node `cut:event:wire-header`, time 2021-08-26T20:11:30-05:00, grade medium, role development (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:wire-header#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["wire-header"].face.cap`, at most 84 code points
- part `cut:part:wire-header:story` (story, grade medium) shows title, summary, detail
- part `cut:part:wire-header:evidence` (evidence, grade medium) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:wire-header`]: The error that crossed layers
- label [`event:wire-header`]: (none)
- summary [`event:wire-header`]: At the adapter, a bad response header could expose a lower-level error.
- detail [`claim:wire-header-record`]: The adapter catches urllib3’s InvalidHeader and raises Requests’ InvalidHeader with the request attached. A low-level test covers the translation.
- unknown [`unknown:wire-header`]: (none)

Other facts housed in this event:

- `source:10968357` source, kind git, label "Nate Prewitt · 10968357", locator 10968357a19a146332c8dfd8e6d17006d746e580, url (none)
  excerpt: Appropriately handle urllib3's InvalidHeader exception (#5914)

Legs that touch this event (citable here):

- `leg:wire-chunks>same_surface>wire-header` leg: `wire-chunks` same_surface `wire-header`
- `leg:wire-header>same_surface>wire-host` leg: `wire-header` same_surface `wire-host`

### 4. `wire-host`: One destination label

- lead: from `wire-header` (The error that crossed layers), leg kind same_surface (`leg:wire-header>same_surface>wire-host`), 2270.78 hours, tag "13 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `wire-header` using a narrative transition such as "In the same place")
  previous stop summary: At the adapter, a bad response header could expose a lower-level error.
- node `cut:event:wire-host`, time 2021-11-29T07:58:31-08:00, grade medium, role ending (last), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:wire-host#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["wire-host"].face.cap`, at most 84 code points
- part `cut:part:wire-host:story` (story, grade medium) shows title, summary, detail
- part `cut:part:wire-host:evidence` (evidence, grade large) shows 4 cards

Story fields (cite the id in brackets):

- title [`event:wire-host`]: One destination label
- label [`event:wire-host`]: (none)
- summary [`event:wire-host`]: On the way out, a streamed request could send two Host labels.
- detail [`claim:wire-host-record`]: The chunked send path tells the underlying connection to skip its automatic Host header only if the prepared request already carries one. Low-level tests cover the caller-provided and default cases.
- unknown [`unknown:wire-host`]: (none)

Other facts housed in this event:

- `source:7556ea42` source, kind git, label "Nate Prewitt · 7556ea42", locator 7556ea421387e7738464b88e0a8c67e0d953ea11, url (none)
  excerpt: Merge pull request #5391 from hodbn/fix-5274
- `source:6fbfca90` source, kind git, label "hodbn · 6fbfca90", locator 6fbfca90b6029c22da90902e950edd9f6d37a838, url (none)
  excerpt: Send only one Host header in chunked request
- `source:4ab2550d` source, kind git, label "Nate Prewitt · 4ab2550d", locator 4ab2550d667651e11229cf7e0489755fe6d998cc, url (none)
  excerpt: Add test for default chunked Host header
- `source:host-guard` source, kind git, label "Nate Prewitt · requests/adapters.py", locator 4ab2550d667651e11229cf7e0489755fe6d998cc:requests/adapters.py#L461-L461, url (none)
  excerpt: skip_host = 'Host' in request.headers

Legs that touch this event (citable here):

- `leg:wire-header>same_surface>wire-host` leg: `wire-header` same_surface `wire-host`

## Texts for upper cells (0)

None. Every upper cell on this route already has its text or belongs to another brief.
