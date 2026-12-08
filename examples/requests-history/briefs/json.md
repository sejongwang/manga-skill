# Script brief: route `json`

Write `script.parts/json.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "json": {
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
    "json-input": {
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
    "json-docs": {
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
    "json-error": {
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
    "cut:route:json": {
      "route": "json",
      "pic": "<new route overview>",
      "facts": []
    }
  },
  "texts": {
    "cut:event:json-input#head": {
      "text": "",
      "facts": []
    },
    "cut:event:json-error#head": {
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

- id `json`, number (none), color (none)
- title: JSON both ways
- question: What can a caller catch when JSON goes wrong?
- path from the top: `cut:root` (root) > `cut:chapter:network` (chapter) > `cut:route:json` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:json-input` 2021-05-06T13:18:58-05:00, home here: Writing JSON (label "(none)")
  - `event:json-docs` 2021-03-18T13:19:28+01:00, home here: Reading JSON (label "(none)")
  - `event:json-error` 2021-07-26T08:56:44-07:00, home here: One error at the boundary (label "(none)")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `proxy` (The proxy detour): How did a prepared request get the right detour?
  - `wire` (On the wire): What changed when Requests handed bytes to the network?
  - `files` (Files and archives): Where did file handling stall or race?
  - `runtime` (Keeping Python compatibility): Which Python versions and dependencies did the releases support?
  - `workbench` (The maintenance clock): How did the project make recurring work more predictable?

## Stage and covers

`stages.json`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:json"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (3)

### 1. `json-input`: Writing JSON

- lead: none, first stop of the route
- node `cut:event:json-input`, time 2021-05-06T13:18:58-05:00, grade small, role intro (first), budget head 10 / body 0
- planned face head: needsText (no title or label within 10 characters), write `texts["cut:event:json-input#head"]`, at most 10 code points
- planned face body: no slot
- part `cut:part:json-input:story` (story, grade medium) shows title, summary, detail
- part `cut:part:json-input:evidence` (evidence, grade large) shows 3 cards

Story fields (cite the id in brackets):

- title [`event:json-input`]: Writing JSON
- label [`event:json-input`]: (none)
- summary [`event:json-input`]: Python objects became JSON on the way out.
- detail [`claim:json-input-record`]: prepare_body serializes the json= argument with allow_nan=False and translates the encoder’s ValueError to InvalidJSONError. The later quickstart clarifies when data or files take precedence.
- unknown [`unknown:json-input`]: (none)

Other facts housed in this event:

- `source:05a1a215` source, kind git, label "tallalnparis4ev · 05a1a215", locator 05a1a21593c9c8e79393d35fae12c9c27a6f7605, url (none)
  excerpt: Throw value error when serializing JSON object with NaN value (#5810)
- `source:ab38e2c7` source, kind git, label "Greg Dubicki · ab38e2c7", locator ab38e2c72608b95b047b05ccfaca833edb9db1b1, url (none)
  excerpt: Make the `data` vs `json` parameters more clear (#5382)
- `source:json-writer` source, kind git, label "tallalnparis4ev · requests/models.py", locator 05a1a21593c9c8e79393d35fae12c9c27a6f7605:requests/models.py#L471-L471, url (none)
  excerpt: body = complexjson.dumps(json, allow_nan=False)

Legs that touch this event (citable here):

- `leg:json-input>same_surface>json-docs` leg: `json-input` same_surface `json-docs`

### 2. `json-docs`: Reading JSON

- lead: from `json-input` (Writing JSON), leg kind same_surface (`leg:json-input>same_surface>json-docs`), -1181.99 hours, tag "(none)" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `json-input` using a narrative transition such as "In the same place")
  previous stop summary: Python objects became JSON on the way out.
- node `cut:event:json-docs`, time 2021-03-18T13:19:28+01:00, grade medium, role development (in-leg), budget head 15 / body 40
- planned face head: "Reading JSON" [event:json-docs]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["json-docs"].face.cap`, at most 84 code points
- part `cut:part:json-docs:story` (story, grade medium) shows summary, detail
- part `cut:part:json-docs:evidence` (evidence, grade large) shows 6 cards

Story fields (cite the id in brackets):

- title [`event:json-docs`]: Reading JSON
- label [`event:json-docs`]: (none)
- summary [`event:json-docs`]: The quickstart listed different errors for the same bad body.
- detail [`claim:json-docs-record`]: The quickstart and Response.json docstring distinguished simplejson.JSONDecodeError, the Python 3 standard library’s JSONDecodeError, and Python 2 ValueError, depending on the decoder and interpreter.
- unknown [`unknown:json-docs`]: (none)

Other facts housed in this event:

- `source:f79d1ef4` source, kind git, label "Christian Clauss · f79d1ef4", locator f79d1ef42f646a1835eda6b1a50c54e7afe56784, url (none)
  excerpt: Also update requests.models.Response
- `source:06462a6e` source, kind git, label "Christian Clauss · 06462a6e", locator 06462a6e794b2d016368959e4efe72eb86b2baea, url (none)
  excerpt: quickstart.rst: r.json() can raise JSONDecodeError on Py3
- `source:4193b95d` source, kind git, label "Christian Clauss · 4193b95d", locator 4193b95db0e24b298b2c41d404c8b6e45c977ff5, url (none)
  excerpt: simplejson.JSONDecodeError may be raised on Py2 and Py3
- `source:54336568` source, kind git, label "Ian Stapleton Cordasco · 54336568", locator 54336568789e0ec41f70c800a96384e4fac58dd9, url (none)
  excerpt: Merge pull request #5777 from cclauss/patch-1
- `source:a5b45edf` source, kind git, label "Steve Berdy · a5b45edf", locator a5b45edf2f02e5c91daf0ff779bd5e48cf098a15, url (none)
  excerpt: Update api.rst (#5877)
- `source:827b87b9` source, kind git, label "Борис Верховский · 827b87b9", locator 827b87b9bee88793051b6c7bb6639bb6d72a0654, url (none)
  excerpt: Formatting (#5910)

Legs that touch this event (citable here):

- `leg:json-input>same_surface>json-docs` leg: `json-input` same_surface `json-docs`
- `leg:json-docs>fixes>json-error` leg: `json-docs` fixes `json-error`

### 3. `json-error`: One error at the boundary

- lead: from `json-docs` (Reading JSON), leg kind fixes (`leg:json-docs>fixes>json-error`), 3123.62 hours, tag "18 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `json-docs` using a narrative transition such as "Then")
  previous stop summary: The quickstart listed different errors for the same bad body.
- node `cut:event:json-error`, time 2021-07-26T08:56:44-07:00, grade medium, role turn (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:json-error#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["json-error"].face.cap`, at most 84 code points
- part `cut:part:json-error:story` (story, grade medium) shows title, summary, detail
- part `cut:part:json-error:unknown` (unknown, grade medium) shows unknown
- part `cut:part:json-error:evidence` (evidence, grade large) shows 3 cards
- do not assert (this stays unknown): The committed test and inheritance are visible. This audit did not run the historical interpreter and decoder matrix.

Story fields (cite the id in brackets):

- title [`event:json-error`]: One error at the boundary
- label [`event:json-error`]: (none)
- summary [`event:json-error`]: Requests gave callers a shared name for decoder failures.
- detail [`claim:json-error-record`]: The new JSONDecodeError inherits InvalidJSONError and the compatibility-selected decoder exception. The final text-parsing path wraps decoder errors, mapping Python 2 and 3 constructor arguments separately. The Unicode-sniffing path can still raise the wrapper earlier and takes its own constructor path. Tests assert the Requests exception for non-JSON content.
- unknown [`unknown:json-error`]: The committed test and inheritance are visible. This audit did not run the historical interpreter and decoder matrix.

Other facts housed in this event:

- `source:db575eee` source, kind git, label "Steve Berdy · db575eee", locator db575eeedcfdb03bf31285afd3033e301df8b685, url (none)
  excerpt: Fix inconsistent exception type in response.json() method (#5856)
- `source:decoder-wrapper` source, kind git, label "Steve Berdy · requests/exceptions.py", locator db575eeedcfdb03bf31285afd3033e301df8b685:requests/exceptions.py#L34-L34, url (none)
  excerpt: class JSONDecodeError(InvalidJSONError, CompatJSONDecodeError):
- `source:text-decoder` source, kind git, label "Steve Berdy · requests/models.py", locator db575eeedcfdb03bf31285afd3033e301df8b685:requests/models.py#L910-L910, url (none)
  excerpt: return complexjson.loads(self.text, **kwargs)

Legs that touch this event (citable here):

- `leg:json-docs>fixes>json-error` leg: `json-docs` fixes `json-error`

## Texts for upper cells (0)

None. Every upper cell on this route already has its text or belongs to another brief.
