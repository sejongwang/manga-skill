# Script brief: route `repair`

Write `script.parts/repair.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "repair": {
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
    "resolve-proxies-fix": {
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
    "preserved-test": {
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
    "shipped-2-27": {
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
    "cut:route:repair": {
      "route": "repair",
      "pic": "<new route overview>",
      "facts": []
    }
  },
  "texts": {
    "cut:route:repair#head": {
      "text": "",
      "facts": []
    },
    "cut:link:repair:header-stripped#head": {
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

- id `repair`, number (none), color (none)
- title: How the header came back
- question: How was Proxy-Authorization kept on Session.send, tested, and released in 2.27.0?
- path from the top: `cut:root` (root) > `cut:route:repair` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:header-stripped` (none), connected cut (home on `regression`, shown here with a route link — bridge the next cut from it): Header removed on send (label "Header lost")
  - `event:resolve-proxies-fix` 2021-11-24T11:21:01-08:00, home here: Resolve without stripping (label "Fix")
  - `event:preserved-test` 2021-11-24T11:21:01-08:00, home here: Header kept in test (label "Test")
  - `event:shipped-2-27` 2022-01-03T07:59:10-07:00, home here: Requests 2.27.0 (label "2.27.0")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `regression` (How the header went missing): How did a proxy fix in 2.26.0 start removing the Proxy-Authorization header?

## Stage and covers

`stages.repair`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:repair"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (3)

### 1. `resolve-proxies-fix`: Resolve without stripping

- lead: from `header-stripped` (Header removed on send), leg kind fixes (`leg:header-stripped>fixes>resolve-proxies-fix`), None hours, tag "(none)" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `header-stripped` using a narrative transition such as "Then")
  previous stop summary: rebuild_proxies deletes any Proxy-Authorization header before it re-reads credentials from the proxy URL, and in 2.26.0 every Session.send call runs it.
- node `cut:event:resolve-proxies-fix`, time 2021-11-24T11:21:01-08:00, grade large, role turn (in-leg), budget head 20 / body 64
- planned face head: "Fix" [event:resolve-proxies-fix]
- planned face body: needsText (summary longer than 64 characters), write it as the face caption `events["resolve-proxies-fix"].face.cap`, at most 84 code points
- part `cut:part:resolve-proxies-fix:story` (story, grade small) shows title, summary, detail
- part `cut:part:resolve-proxies-fix:evidence` (evidence, grade large) shows 4 cards

Story fields (cite the id in brackets):

- title [`event:resolve-proxies-fix`]: Resolve without stripping
- label [`event:resolve-proxies-fix`]: Fix
- summary [`event:resolve-proxies-fix`]: Commit 99b3b492 (#5924) moved the proxy lookup into a new resolve_proxies function, and Session.send calls it instead of rebuild_proxies.
- detail [`event:resolve-proxies-fix`]: resolve_proxies holds the environment lookup that rebuild_proxies used to do inline. Redirects still go through rebuild_proxies and its header handling; Session.send no longer touches the header.
- unknown [`unknown:resolve-proxies-fix`]: (none)

Other facts housed in this event:

- `source:fix-message` source, kind git, label "Commit 99b3b492 message", locator 99b3b492418d0751ca960178d274f89805095e4c, url https://github.com/psf/requests/commit/99b3b492418d0751ca960178d274f89805095e4c
  excerpt: Refactor rebuild_proxies to allow proxy resolution (#5924) without stripping Proxy-Authorization header
- `source:fix-send` source, kind git, label "Session.send after 99b3b492", locator 99b3b492418d0751ca960178d274f89805095e4c:requests/sessions.py#L623-L626, url https://github.com/psf/requests/blob/99b3b492418d0751ca960178d274f89805095e4c/requests/sessions.py#L623-L626
  excerpt: if 'proxies' not in kwargs: kwargs['proxies'] = resolve_proxies( request, self.proxies, self.trust_env )
- `source:fix-util` source, kind git, label "resolve_proxies in 99b3b492", locator 99b3b492418d0751ca960178d274f89805095e4c:requests/utils.py#L833-L858, url https://github.com/psf/requests/blob/99b3b492418d0751ca960178d274f89805095e4c/requests/utils.py#L833-L858
  excerpt: def resolve_proxies(request, proxies, trust_env=True):
- `source:fix-redirect` source, kind git, label "Redirects after 99b3b492", locator 99b3b492418d0751ca960178d274f89805095e4c:requests/sessions.py#L215-L215, url https://github.com/psf/requests/blob/99b3b492418d0751ca960178d274f89805095e4c/requests/sessions.py#L215
  excerpt: proxies = self.rebuild_proxies(prepared_request, proxies)

Legs that touch this event (citable here):

- `leg:header-stripped>fixes>resolve-proxies-fix` leg: `header-stripped` fixes `resolve-proxies-fix`
- `leg:resolve-proxies-fix>tested_by>preserved-test` leg: `resolve-proxies-fix` tested_by `preserved-test`

### 2. `preserved-test`: Header kept in test

- lead: from `resolve-proxies-fix` (Resolve without stripping), leg kind tested_by (`leg:resolve-proxies-fix>tested_by>preserved-test`), 0.0 hours, tag "(none)" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `resolve-proxies-fix` using a narrative transition such as "Then")
  previous stop summary: Commit 99b3b492 (#5924) moved the proxy lookup into a new resolve_proxies function, and Session.send calls it instead of rebuild_proxies.
- node `cut:event:preserved-test`, time 2021-11-24T11:21:01-08:00, grade medium, role development (in-leg), budget head 15 / body 40
- planned face head: "Test" [event:preserved-test]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["preserved-test"].face.cap`, at most 84 code points
- part `cut:part:preserved-test:story` (story, grade medium) shows title, summary
- part `cut:part:preserved-test:evidence` (evidence, grade large) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:preserved-test`]: Header kept in test
- label [`event:preserved-test`]: Test
- summary [`event:preserved-test`]: The same commit adds a test that sets Proxy-Authorization on a session, sends a request, and checks that the server received the header unchanged.
- detail [`event:preserved-test`]: (none)
- unknown [`unknown:preserved-test`]: (none)

Other facts housed in this event:

- `source:fix-test` source, kind git, label "Proxy-Authorization test in 99b3b492", locator 99b3b492418d0751ca960178d274f89805095e4c:tests/test_requests.py#L593-L600, url https://github.com/psf/requests/blob/99b3b492418d0751ca960178d274f89805095e4c/tests/test_requests.py#L593-L600
  excerpt: def test_proxy_authorization_preserved_on_request(self, httpbin):

Legs that touch this event (citable here):

- `leg:resolve-proxies-fix>tested_by>preserved-test` leg: `resolve-proxies-fix` tested_by `preserved-test`
- `leg:preserved-test>published_in>shipped-2-27` leg: `preserved-test` published_in `shipped-2-27`

### 3. `shipped-2-27`: Requests 2.27.0

- lead: from `preserved-test` (Header kept in test), leg kind published_in (`leg:preserved-test>published_in>shipped-2-27`), 955.64 hours, tag "5 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `preserved-test` using a narrative transition such as "And")
  previous stop summary: The same commit adds a test that sets Proxy-Authorization on a session, sends a request, and checks that the server received the header unchanged.
- node `cut:event:shipped-2-27`, time 2022-01-03T07:59:10-07:00, grade small, role ending (in-leg), budget head 10 / body 0
- planned face head: "2.27.0" [event:shipped-2-27]
- planned face body: no slot
- part `cut:part:shipped-2-27:story` (story, grade medium) shows title, summary
- part `cut:part:shipped-2-27:evidence` (evidence, grade large) shows 2 cards

Story fields (cite the id in brackets):

- title [`event:shipped-2-27`]: Requests 2.27.0
- label [`event:shipped-2-27`]: 2.27.0
- summary [`event:shipped-2-27`]: The 2.27.0 release notes list the fix for the 2.26.0 regression that stripped Proxy-Authorization from Session.send.
- detail [`event:shipped-2-27`]: (none)
- unknown [`unknown:shipped-2-27`]: (none)

Other facts housed in this event:

- `source:notes-2-27` source, kind git, label "2.27.0 release notes", locator 0192aac24123735b3eaf9b08df46429bb770c283:HISTORY.md#L41-L42, url https://github.com/psf/requests/blob/v2.27.0/HISTORY.md#L41-L42
  excerpt: - Fixed regression in Requests 2.26.0 where `Proxy-Authorization` was incorrectly stripped from all requests sent with `Session.send`. (#5924)
- `source:release-2-27` source, kind git, label "v2.27.0 release commit", locator 0192aac24123735b3eaf9b08df46429bb770c283, url https://github.com/psf/requests/releases/tag/v2.27.0
  excerpt: v2.27.0

Legs that touch this event (citable here):

- `leg:preserved-test>published_in>shipped-2-27` leg: `preserved-test` published_in `shipped-2-27`

## Texts for upper cells (2)

### `cut:route:repair` (route, grade medium, role ending, depth 1)

- write `texts["cut:route:repair#head"]`, at most 15 code points (plan says: title longer than 15 characters)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:resolve-proxies-fix` title: Resolve without stripping (label "Fix"), time 2021-11-24T11:21:01-08:00
- `event:preserved-test` title: Header kept in test (label "Test"), time 2021-11-24T11:21:01-08:00
- `event:shipped-2-27` title: Requests 2.27.0 (label "2.27.0"), time 2022-01-03T07:59:10-07:00

Facts housed on this node itself:

- `leg:header-stripped>fixes>resolve-proxies-fix` leg: `header-stripped` fixes `resolve-proxies-fix`
- `leg:resolve-proxies-fix>tested_by>preserved-test` leg: `resolve-proxies-fix` tested_by `preserved-test`
- `leg:preserved-test>published_in>shipped-2-27` leg: `preserved-test` published_in `shipped-2-27`

Linked stops (their `event:` fact and narrated claims are citable here):

- `event:header-stripped` title: Header removed on send (label "Header lost")

### `cut:link:repair:header-stripped` (link, grade small, role intro, depth 2)

- write `texts["cut:link:repair:header-stripped#head"]`, at most 10 code points (plan says: no title or label within 10 characters)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- none

Linked stops (their `event:` fact and narrated claims are citable here):

- `event:header-stripped` title: Header removed on send (label "Header lost")
