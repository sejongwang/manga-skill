# Script brief: route `files`

Write `script.parts/files.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "files": {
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
    "archive-write": {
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
    "archive-walk": {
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
    "archive-length": {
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
    "cut:chapter:workshop": {
      "route": "files",
      "pic": "<new route overview>",
      "facts": []
    },
    "cut:route:files": {
      "route": "files",
      "pic": "<new route overview>",
      "facts": []
    }
  },
  "texts": {
    "cut:chapter:workshop#head": {
      "text": "",
      "facts": []
    },
    "cut:route:files#head": {
      "text": "",
      "facts": []
    },
    "cut:event:archive-write#head": {
      "text": "",
      "facts": []
    },
    "cut:event:archive-walk#head": {
      "text": "",
      "facts": []
    },
    "cut:event:archive-length#head": {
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

- id `files`, number (none), color (none)
- title: Files and archives
- question: Where did file handling stall or race?
- path from the top: `cut:root` (root) > `cut:chapter:workshop` (chapter) > `cut:route:files` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:archive-write` 2021-07-06T19:14:51-05:00, home here: Two readers, one extracted file (label "(none)")
  - `event:archive-walk` 2021-08-02T19:40:34-05:00, home here: The path that stood still (label "(none)")
  - `event:archive-length` 2021-11-28T12:04:49-08:00, home here: A file without a descriptor (label "(none)")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `proxy` (The proxy detour): How did a prepared request get the right detour?
  - `json` (JSON both ways): What can a caller catch when JSON goes wrong?
  - `wire` (On the wire): What changed when Requests handed bytes to the network?
  - `runtime` (Keeping Python compatibility): Which Python versions and dependencies did the releases support?
  - `workbench` (The maintenance clock): How did the project make recurring work more predictable?

## Stage and covers

`stages.files`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:chapter:workshop"]`: illustrate this chapter with a timeline or a newly composed representative scene that belongs to it.
- `covers["cut:route:files"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (3)

### 1. `archive-write`: Two readers, one extracted file

- lead: none, first stop of the route
- node `cut:event:archive-write`, time 2021-07-06T19:14:51-05:00, grade medium, role intro (first), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:archive-write#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["archive-write"].face.cap`, at most 84 code points
- part `cut:part:archive-write:story` (story, grade medium) shows title, summary, detail
- part `cut:part:archive-write:evidence` (evidence, grade medium) shows 2 cards

Story fields (cite the id in brackets):

- title [`event:archive-write`]: Two readers, one extracted file
- label [`event:archive-write`]: (none)
- summary [`event:archive-write`]: A file inside a zip must reach disk before a caller can use its path.
- detail [`claim:archive-write-record`]: The helper stopped using zipfile.extract to create a shared nested directory. It reads the member into a temporary file and renames or replaces it at a basename-only destination.
- unknown [`unknown:archive-write`]: (none)

Other facts housed in this event:

- `source:24630743` source, kind git, label "Bernát Gábor · 24630743", locator 24630743cecd3d0e9db7bee7e47381dbadf2d789, url (none)
  excerpt: Avoid zip extract racing condition by using read+write instead extract (#5707)
- `source:atomic-write` source, kind git, label "Bernát Gábor · requests/utils.py", locator 24630743cecd3d0e9db7bee7e47381dbadf2d789:requests/utils.py#L275-L275, url (none)
  excerpt: replacer(tmp_name, filename)

Legs that touch this event (citable here):

- `leg:archive-write>same_surface>archive-walk` leg: `archive-write` same_surface `archive-walk`

### 2. `archive-walk`: The path that stood still

- lead: from `archive-write` (Two readers, one extracted file), leg kind same_surface (`leg:archive-write>same_surface>archive-walk`), 648.43 hours, tag "3 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `archive-write` using a narrative transition such as "In the same place")
  previous stop summary: A file inside a zip must reach disk before a caller can use its path.
- node `cut:event:archive-walk`, time 2021-08-02T19:40:34-05:00, grade medium, role development (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:archive-walk#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["archive-walk"].face.cap`, at most 84 code points
- part `cut:part:archive-walk:story` (story, grade medium) shows title, summary, detail
- part `cut:part:archive-walk:evidence` (evidence, grade medium) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:archive-walk`]: The path that stood still
- label [`event:archive-walk`]: (none)
- summary [`event:archive-walk`]: Before extraction can happen, the helper has to find the zip.
- detail [`claim:archive-walk-record`]: A Windows network-share root can stop changing when split. The new empty-prefix guard breaks the parent search, allowing the helper to return the original path if no zip is found. A Windows-only test covers the non-progress case.
- unknown [`unknown:archive-walk`]: (none)

Other facts housed in this event:

- `source:d8829f9f` source, kind git, label "Thomas Lam · d8829f9f", locator d8829f9f242149174e50f45e021ffb81fbbced70, url (none)
  excerpt: Fix extract_zipped_paths infinite loop when provided invalid unc path (#5851)

Legs that touch this event (citable here):

- `leg:archive-write>same_surface>archive-walk` leg: `archive-write` same_surface `archive-walk`
- `leg:archive-walk>same_surface>archive-length` leg: `archive-walk` same_surface `archive-length`

### 3. `archive-length`: A file without a descriptor

- lead: from `archive-walk` (The path that stood still), leg kind same_surface (`leg:archive-walk>same_surface>archive-length`), 2827.4 hours, tag "16 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `archive-walk` using a narrative transition such as "In the same place")
  previous stop summary: Before extraction can happen, the helper has to find the zip.
- node `cut:event:archive-length`, time 2021-11-28T12:04:49-08:00, grade medium, role ending (last), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:archive-length#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["archive-length"].face.cap`, at most 84 code points
- part `cut:part:archive-length:story` (story, grade medium) shows title, summary, detail
- part `cut:part:archive-length:evidence` (evidence, grade medium) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:archive-length`]: A file without a descriptor
- label [`event:archive-length`]: (none)
- summary [`event:archive-length`]: An archive member can also be the body of a request.
- detail [`claim:archive-length-record`]: A tar member object can expose fileno but raise AttributeError when called. super_len now catches that error along with UnsupportedOperation and can proceed through its other length checks. A tarfile test exercises the case.
- unknown [`unknown:archive-length`]: (none)

Other facts housed in this event:

- `source:2d2447e2` source, kind git, label "David Hotham · 2d2447e2", locator 2d2447e210cf0b9e8c7484bfc6f158de9b24c171, url (none)
  excerpt: Catch AttributeError in utils.super_len (#5239)

Legs that touch this event (citable here):

- `leg:archive-walk>same_surface>archive-length` leg: `archive-walk` same_surface `archive-length`

## Texts for upper cells (2)

### `cut:chapter:workshop` (chapter, grade medium, role ending, depth 1)

- write `texts["cut:chapter:workshop#head"]`, at most 15 code points (plan says: chapter title)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:archive-write` title: Two readers, one extracted file (label "(none)"), time 2021-07-06T19:14:51-05:00
- `event:archive-walk` title: The path that stood still (label "(none)"), time 2021-08-02T19:40:34-05:00
- `event:archive-length` title: A file without a descriptor (label "(none)"), time 2021-11-28T12:04:49-08:00
- `event:runtime-codecs` title: Choosing a text detector (label "(none)"), time 2021-07-06T18:55:02-05:00
- `event:runtime-26` title: The v2.26.0 release (label "(none)"), time 2021-07-13T07:52:02-07:00
- `event:runtime-matrix` title: Testing Python 3.10 (label "(none)"), time 2021-09-03T19:03:15-07:00
- `event:release-27` title: The v2.27.0 release (label "(none)"), time 2022-01-03T07:59:10-07:00
- `event:test-fixtures` title: A test server of its own (label "(none)"), time 2021-07-12T09:44:43-05:00
- `event:test-budget` title: A bounded test run (label "(none)"), time 2021-08-27T11:49:51-07:00
- `event:thread-lock` title: A clock for stale discussions (label "(none)"), time 2021-08-25T13:21:35-05:00

### `cut:route:files` (route, grade medium, role intro, depth 2)

- write `texts["cut:route:files#head"]`, at most 15 code points (plan says: title longer than 15 characters)
- its body already reads "Where did file handling stall or race?"

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:archive-write` title: Two readers, one extracted file (label "(none)"), time 2021-07-06T19:14:51-05:00
- `event:archive-walk` title: The path that stood still (label "(none)"), time 2021-08-02T19:40:34-05:00
- `event:archive-length` title: A file without a descriptor (label "(none)"), time 2021-11-28T12:04:49-08:00

Facts housed on this node itself:

- `leg:archive-write>same_surface>archive-walk` leg: `archive-write` same_surface `archive-walk`
- `leg:archive-walk>same_surface>archive-length` leg: `archive-walk` same_surface `archive-length`
