# Script brief: route `proxy`

Write `script.parts/proxy.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "proxy": {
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
    "proxy-entry": {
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
    "proxy-split": {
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
    "proxy-url": {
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
    "cut:chapter:network": {
      "route": "proxy",
      "pic": "<new route overview>",
      "facts": []
    },
    "cut:route:proxy": {
      "route": "proxy",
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
    "cut:chapter:network#head": {
      "text": "",
      "facts": []
    },
    "cut:route:proxy#head": {
      "text": "",
      "facts": []
    },
    "cut:event:proxy-entry#head": {
      "text": "",
      "facts": []
    },
    "cut:event:proxy-split#head": {
      "text": "",
      "facts": []
    },
    "cut:event:proxy-url#head": {
      "text": "",
      "facts": []
    },
    "cut:link:proxy:release-27#head": {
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

- id `proxy`, number (none), color (none)
- title: The proxy detour
- question: How did a prepared request get the right detour?
- path from the top: `cut:root` (root) > `cut:chapter:network` (chapter) > `cut:route:proxy` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:proxy-entry` 2020-12-08T18:37:18+01:00, home here: The missing detour (label "(none)")
  - `event:proxy-split` 2021-11-24T13:21:01-06:00, home here: Mapping and credentials (label "(none)")
  - `event:proxy-url` 2021-12-28T21:12:00-07:00, home here: The address with no scheme (label "(none)")
  - `event:release-27` 2022-01-03T07:59:10-07:00, connected cut (home on `runtime`, shown here with a route link — bridge the next cut from it): The v2.27.0 release (label "(none)")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `json` (JSON both ways): What can a caller catch when JSON goes wrong?
  - `wire` (On the wire): What changed when Requests handed bytes to the network?
  - `files` (Files and archives): Where did file handling stall or race?
  - `runtime` (Keeping Python compatibility): Which Python versions and dependencies did the releases support?
  - `workbench` (The maintenance clock): How did the project make recurring work more predictable?

## Stage and covers

`stages.proxy`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:chapter:network"]`: illustrate this chapter with a timeline or a newly composed representative scene that belongs to it.
- `covers["cut:route:proxy"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (3)

### 1. `proxy-entry`: The missing detour

- lead: none, first stop of the route
- node `cut:event:proxy-entry`, time 2020-12-08T18:37:18+01:00, grade medium, role intro (first), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:proxy-entry#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["proxy-entry"].face.cap`, at most 84 code points
- part `cut:part:proxy-entry:story` (story, grade medium) shows title, summary, detail
- part `cut:part:proxy-entry:evidence` (evidence, grade large) shows 3 cards

Story fields (cite the id in brackets):

- title [`event:proxy-entry`]: The missing detour
- label [`event:proxy-entry`]: (none)
- summary [`event:proxy-entry`]: A prepared request could skip the proxy from its environment.
- detail [`claim:proxy-entry-record`]: Session.send previously defaulted to the session proxy map. The change calls rebuild_proxies, and added tests compare direct sending with Session.request.
- unknown [`unknown:proxy-entry`]: (none)

Other facts housed in this event:

- `source:60ea7f0c` source, kind git, label "Mateus Dubiela Oliveira · 60ea7f0c", locator 60ea7f0c2def461a9ddc20e7af0fc90b68dbe0de, url (none)
  excerpt: #5677: Rebuild proxies on Session#send
- `source:8c211a96` source, kind git, label "Ian Stapleton Cordasco · 8c211a96", locator 8c211a96cdbe9fe320d63d9e1ae15c5c07e179f8, url (none)
  excerpt: Merge pull request #5681 from mateusduboli/5677
- `source:proxy-call` source, kind git, label "Mateus Dubiela Oliveira · requests/sessions.py", locator 60ea7f0c2def461a9ddc20e7af0fc90b68dbe0de:requests/sessions.py#L636-L636, url (none)
  excerpt: kwargs.setdefault('proxies', self.rebuild_proxies(request, self.proxies))

Legs that touch this event (citable here):

- `leg:proxy-entry>fixes>proxy-split` leg: `proxy-entry` fixes `proxy-split`

### 2. `proxy-split`: Mapping and credentials

- lead: from `proxy-entry` (The missing detour), leg kind fixes (`leg:proxy-entry>fixes>proxy-split`), 8425.73 hours, tag "50 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `proxy-entry` using a narrative transition such as "Then")
  previous stop summary: A prepared request could skip the proxy from its environment.
- node `cut:event:proxy-split`, time 2021-11-24T13:21:01-06:00, grade medium, role turn (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:proxy-split#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["proxy-split"].face.cap`, at most 84 code points
- part `cut:part:proxy-split:story` (story, grade medium) shows title, summary, detail
- part `cut:part:proxy-split:unknown` (unknown, grade medium) shows unknown
- part `cut:part:proxy-split:evidence` (evidence, grade large) shows 6 cards
- do not assert (this stays unknown): The window contains regression tests and release notes. Throughput on large proxy maps is unmeasured here.

Story fields (cite the id in brackets):

- title [`event:proxy-split`]: Mapping and credentials
- label [`event:proxy-split`]: (none)
- summary [`event:proxy-split`]: The proxy lookup also touched the request’s credentials.
- detail [`claim:proxy-split-record`]: In 2.26.0, Python evaluated the default expression passed to setdefault even if proxies was supplied. The called rebuild_proxies deletes Proxy-Authorization before handling the redirect’s replacement credentials. The refactor uses resolve_proxies for direct sends and only when the argument is absent. Redirects retain the credential-rebuilding path. A follow-up short-circuits bypass lookup when trust_env is false.
- unknown [`unknown:proxy-split`]: The window contains regression tests and release notes. Throughput on large proxy maps is unmeasured here.

Other facts housed in this event:

- `source:99b3b492` source, kind git, label "Nate Prewitt · 99b3b492", locator 99b3b492418d0751ca960178d274f89805095e4c, url (none)
  excerpt: Refactor rebuild_proxies to allow proxy resolution (#5924)
- `source:0d5347e6` source, kind git, label "Nate Prewitt · 0d5347e6", locator 0d5347e6281c85059be176fe650b0aa7128f1dcb, url (none)
  excerpt: Only compute should_bypass_proxies if needed
- `source:77d1e9aa` source, kind git, label "Nate Prewitt · 77d1e9aa", locator 77d1e9aa3e000b40fdf93cfc355e1fe7cc52b6ac, url (none)
  excerpt: Merge pull request #5894 from dbaxa/do-not-re-build-proxies-when-proxies-have-been-provided
- `source:explicit-guard` source, kind git, label "Nate Prewitt · requests/sessions.py", locator 99b3b492418d0751ca960178d274f89805095e4c:requests/sessions.py#L623-L623, url (none)
  excerpt: if 'proxies' not in kwargs:
- `source:header-deletion` source, kind git, label "Nate Prewitt · requests/sessions.py", locator 99b3b492418d0751ca960178d274f89805095e4c:requests/sessions.py#L289-L289, url (none)
  excerpt: del headers['Proxy-Authorization']
- `source:trust-guard` source, kind git, label "Nate Prewitt · requests/utils.py", locator 0d5347e6281c85059be176fe650b0aa7128f1dcb:requests/utils.py#L853-L853, url (none)
  excerpt: if trust_env and not should_bypass_proxies(url, no_proxy=no_proxy):

Legs that touch this event (citable here):

- `leg:proxy-entry>fixes>proxy-split` leg: `proxy-entry` fixes `proxy-split`
- `leg:proxy-split>same_surface>proxy-url` leg: `proxy-split` same_surface `proxy-url`

### 3. `proxy-url`: The address with no scheme

- lead: from `proxy-split` (Mapping and credentials), leg kind same_surface (`leg:proxy-split>same_surface>proxy-url`), 824.85 hours, tag "4 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `proxy-split` using a narrative transition such as "In the same place")
  previous stop summary: The proxy lookup also touched the request’s credentials.
- node `cut:event:proxy-url`, time 2021-12-28T21:12:00-07:00, grade medium, role development (in-leg), budget head 15 / body 40
- planned face head: needsText (no title or label within 15 characters), write `texts["cut:event:proxy-url#head"]`, at most 15 code points
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["proxy-url"].face.cap`, at most 84 code points
- part `cut:part:proxy-url:story` (story, grade medium) shows title, summary, detail
- part `cut:part:proxy-url:evidence` (evidence, grade medium) shows 2 cards

Story fields (cite the id in brackets):

- title [`event:proxy-url`]: The address with no scheme
- label [`event:proxy-url`]: (none)
- summary [`event:proxy-url`]: Once selected, a bare proxy address still needed to parse.
- detail [`claim:proxy-url-record`]: The adapter’s URL helper switched from urlparse to urllib3.parse_url, supplies the requested default scheme when absent, and retained the older authority/path fallback. A test covers preserving an explicit scheme.
- unknown [`unknown:proxy-url`]: (none)

Other facts housed in this event:

- `source:ef59aa02` source, kind git, label "Nate Prewitt · ef59aa02", locator ef59aa0227bf463f0ed3d752b26db9b3acc64afb, url (none)
  excerpt: Move from urlparse to parse_url for prepending schemes
- `source:28d537dd` source, kind git, label "Ian Stapleton Cordasco · 28d537dd", locator 28d537dde33b35c3b7071afd99122eff3538b42c, url (none)
  excerpt: Merge pull request #5917 from nateprewitt/proxy_scheme_unknown_fix

Legs that touch this event (citable here):

- `leg:proxy-split>same_surface>proxy-url` leg: `proxy-split` same_surface `proxy-url`
- `leg:proxy-url>published_in>release-27` leg: `proxy-url` published_in `release-27`

## Texts for upper cells (5)

### `cut:root` (root, grade large, role intro, depth 0)

- write `texts["cut:root#head"]`, at most 20 code points (plan says: root title)
- write `texts["cut:root#body"]`, at most 64 code points (plan says: root sentence)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:proxy-entry` title: The missing detour (label "(none)"), time 2020-12-08T18:37:18+01:00
- `event:proxy-split` title: Mapping and credentials (label "(none)"), time 2021-11-24T13:21:01-06:00
- `event:proxy-url` title: The address with no scheme (label "(none)"), time 2021-12-28T21:12:00-07:00
- `event:json-input` title: Writing JSON (label "(none)"), time 2021-05-06T13:18:58-05:00
- `event:json-docs` title: Reading JSON (label "(none)"), time 2021-03-18T13:19:28+01:00
- `event:json-error` title: One error at the boundary (label "(none)"), time 2021-07-26T08:56:44-07:00
- `event:wire-compress` title: Accepting compressed replies (label "(none)"), time 2021-07-07T08:16:28-05:00
- `event:wire-chunks` title: Framing a streamed reply (label "(none)"), time 2021-08-24T19:00:17-07:00
- `event:wire-header` title: The error that crossed layers (label "(none)"), time 2021-08-26T20:11:30-05:00
- `event:wire-host` title: One destination label (label "(none)"), time 2021-11-29T07:58:31-08:00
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

### `cut:chapter:network` (chapter, grade medium, role intro, depth 1)

- write `texts["cut:chapter:network#head"]`, at most 15 code points (plan says: chapter title)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:proxy-entry` title: The missing detour (label "(none)"), time 2020-12-08T18:37:18+01:00
- `event:proxy-split` title: Mapping and credentials (label "(none)"), time 2021-11-24T13:21:01-06:00
- `event:proxy-url` title: The address with no scheme (label "(none)"), time 2021-12-28T21:12:00-07:00
- `event:json-input` title: Writing JSON (label "(none)"), time 2021-05-06T13:18:58-05:00
- `event:json-docs` title: Reading JSON (label "(none)"), time 2021-03-18T13:19:28+01:00
- `event:json-error` title: One error at the boundary (label "(none)"), time 2021-07-26T08:56:44-07:00
- `event:wire-compress` title: Accepting compressed replies (label "(none)"), time 2021-07-07T08:16:28-05:00
- `event:wire-chunks` title: Framing a streamed reply (label "(none)"), time 2021-08-24T19:00:17-07:00
- `event:wire-header` title: The error that crossed layers (label "(none)"), time 2021-08-26T20:11:30-05:00
- `event:wire-host` title: One destination label (label "(none)"), time 2021-11-29T07:58:31-08:00

Linked stops (their `event:` fact and narrated claims are citable here):

- `event:release-27` title: The v2.27.0 release (label "(none)")

### `cut:route:proxy` (route, grade medium, role intro, depth 2)

- write `texts["cut:route:proxy#head"]`, at most 15 code points (plan says: title longer than 15 characters)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:proxy-entry` title: The missing detour (label "(none)"), time 2020-12-08T18:37:18+01:00
- `event:proxy-split` title: Mapping and credentials (label "(none)"), time 2021-11-24T13:21:01-06:00
- `event:proxy-url` title: The address with no scheme (label "(none)"), time 2021-12-28T21:12:00-07:00

Facts housed on this node itself:

- `leg:proxy-entry>fixes>proxy-split` leg: `proxy-entry` fixes `proxy-split`
- `leg:proxy-split>same_surface>proxy-url` leg: `proxy-split` same_surface `proxy-url`
- `leg:proxy-url>published_in>release-27` leg: `proxy-url` published_in `release-27`

Linked stops (their `event:` fact and narrated claims are citable here):

- `event:release-27` title: The v2.27.0 release (label "(none)")

### `cut:link:proxy:release-27` (link, grade small, role ending, depth 3)

- write `texts["cut:link:proxy:release-27#head"]`, at most 10 code points (plan says: no title or label within 10 characters)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- none

Linked stops (their `event:` fact and narrated claims are citable here):

- `event:release-27` title: The v2.27.0 release (label "(none)")
