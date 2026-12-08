# Script brief: route `regression`

Write `script.parts/regression.json`. Every sentence is in language `en`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "regression": {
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
    "send-rebuilds-proxies": {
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
    "merged-5681": {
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
    "shipped-2-26": {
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
    "header-stripped": {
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
    "cut:route:regression": {
      "route": "regression",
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
    "cut:route:regression#head": {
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

- id `regression`, number (none), color (none)
- title: How the header went missing
- question: How did a proxy fix in 2.26.0 start removing the Proxy-Authorization header?
- path from the top: `cut:root` (root) > `cut:route:regression` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:send-rebuilds-proxies` 2020-12-08T18:37:18+01:00, home here: Send reads proxy settings (label "Rebuild on send")
  - `event:merged-5681` 2021-01-24T16:59:46-06:00, home here: Proxy change merged (label "Merged")
  - `event:shipped-2-26` 2021-07-13T07:52:02-07:00, home here: Requests 2.26.0 (label "2.26.0")
  - `event:header-stripped` (none), home here: Header removed on send (label "Header lost")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `repair` (How the header came back): How was Proxy-Authorization kept on Session.send, tested, and released in 2.27.0?

## Stage and covers

`stages.regression`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:regression"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (4)

### 1. `send-rebuilds-proxies`: Send reads proxy settings

- lead: none, first stop of the route
- node `cut:event:send-rebuilds-proxies`, time 2020-12-08T18:37:18+01:00, grade medium, role intro (first), budget head 15 / body 40
- planned face head: "Rebuild on send" [event:send-rebuilds-proxies]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["send-rebuilds-proxies"].face.cap`, at most 84 code points
- part `cut:part:send-rebuilds-proxies:story` (story, grade small) shows title, summary, detail
- part `cut:part:send-rebuilds-proxies:evidence` (evidence, grade large) shows 4 cards

Story fields (cite the id in brackets):

- title [`event:send-rebuilds-proxies`]: Send reads proxy settings
- label [`event:send-rebuilds-proxies`]: Rebuild on send
- summary [`event:send-rebuilds-proxies`]: A contributor changed Session.send to rebuild its proxy settings for each request, so environment proxies applied to prepared requests too.
- detail [`event:send-rebuilds-proxies`]: Session.send had used the session's proxies as they were. The change routes them through rebuild_proxies, the method redirects already used. Five new tests send through an unreachable proxy set in the environment and expect a ProxyError.
- unknown [`unknown:send-rebuilds-proxies`]: (none)

Other facts housed in this event:

- `source:cause-message` source, kind git, label "Commit 60ea7f0c message", locator 60ea7f0c2def461a9ddc20e7af0fc90b68dbe0de, url https://github.com/psf/requests/commit/60ea7f0c2def461a9ddc20e7af0fc90b68dbe0de
  excerpt: #5677: Rebuild proxies on Session#send
- `source:cause-before` source, kind git, label "Session.send before 60ea7f0c", locator 60ea7f0c2def461a9ddc20e7af0fc90b68dbe0de, url https://github.com/psf/requests/commit/60ea7f0c2def461a9ddc20e7af0fc90b68dbe0de
  excerpt: kwargs.setdefault('proxies', self.proxies)
- `source:cause-line` source, kind git, label "Session.send after 60ea7f0c", locator 60ea7f0c2def461a9ddc20e7af0fc90b68dbe0de:requests/sessions.py#L636-L636, url https://github.com/psf/requests/blob/60ea7f0c2def461a9ddc20e7af0fc90b68dbe0de/requests/sessions.py#L636
  excerpt: kwargs.setdefault('proxies', self.rebuild_proxies(request, self.proxies))
- `source:cause-tests` source, kind git, label "Environment proxy tests in 60ea7f0c", locator 60ea7f0c2def461a9ddc20e7af0fc90b68dbe0de:tests/test_requests.py#L557-L562, url https://github.com/psf/requests/blob/60ea7f0c2def461a9ddc20e7af0fc90b68dbe0de/tests/test_requests.py#L557-L562
  excerpt: def test_respect_proxy_env_on_send_self_prepared_request(self, httpbin):

Legs that touch this event (citable here):

- `leg:send-rebuilds-proxies>merge_commit>merged-5681` leg: `send-rebuilds-proxies` merge_commit `merged-5681`

### 2. `merged-5681`: Proxy change merged

- lead: from `send-rebuilds-proxies` (Send reads proxy settings), leg kind merge_commit (`leg:send-rebuilds-proxies>merge_commit>merged-5681`), 1133.37 hours, tag "6 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `send-rebuilds-proxies` using a narrative transition such as "Then")
  previous stop summary: A contributor changed Session.send to rebuild its proxy settings for each request, so environment proxies applied to prepared requests too.
- node `cut:event:merged-5681`, time 2021-01-24T16:59:46-06:00, grade medium, role ending (in-leg), budget head 15 / body 40
- planned face head: "Merged" [event:merged-5681]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["merged-5681"].face.cap`, at most 84 code points
- part `cut:part:merged-5681:story` (story, grade medium) shows title, summary
- part `cut:part:merged-5681:evidence` (evidence, grade large) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:merged-5681`]: Proxy change merged
- label [`event:merged-5681`]: Merged
- summary [`event:merged-5681`]: The change entered the main line as pull request #5681.
- detail [`event:merged-5681`]: (none)
- unknown [`unknown:merged-5681`]: (none)

Other facts housed in this event:

- `source:cause-merge` source, kind git, label "Merge of pull request #5681", locator 8c211a96cdbe9fe320d63d9e1ae15c5c07e179f8, url https://github.com/psf/requests/commit/8c211a96cdbe9fe320d63d9e1ae15c5c07e179f8
  excerpt: Merge pull request #5681 from mateusduboli/5677

Legs that touch this event (citable here):

- `leg:send-rebuilds-proxies>merge_commit>merged-5681` leg: `send-rebuilds-proxies` merge_commit `merged-5681`
- `leg:merged-5681>published_in>shipped-2-26` leg: `merged-5681` published_in `shipped-2-26`

### 3. `shipped-2-26`: Requests 2.26.0

- lead: from `merged-5681` (Proxy change merged), leg kind published_in (`leg:merged-5681>published_in>shipped-2-26`), 4071.87 hours, tag "24 weeks later:" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `merged-5681` using a narrative transition such as "And")
  previous stop summary: The change entered the main line as pull request #5681.
- node `cut:event:shipped-2-26`, time 2021-07-13T07:52:02-07:00, grade medium, role ending (in-leg), budget head 15 / body 40
- planned face head: "Requests 2.26.0" [event:shipped-2-26]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["shipped-2-26"].face.cap`, at most 84 code points
- part `cut:part:shipped-2-26:story` (story, grade medium) shows summary
- part `cut:part:shipped-2-26:evidence` (evidence, grade large) shows 2 cards

Story fields (cite the id in brackets):

- title [`event:shipped-2-26`]: Requests 2.26.0
- label [`event:shipped-2-26`]: 2.26.0
- summary [`event:shipped-2-26`]: The 2.26.0 release notes say Session.send now resolves proxy configurations the same way Session.request does.
- detail [`event:shipped-2-26`]: (none)
- unknown [`unknown:shipped-2-26`]: (none)

Other facts housed in this event:

- `source:notes-2-26` source, kind git, label "2.26.0 release notes", locator a1a6a549a0143d9b32717dbe3d75cd543ae5a4f6:HISTORY.md#L17-L18, url https://github.com/psf/requests/blob/v2.26.0/HISTORY.md#L17-L18
  excerpt: - `Session.send` now correctly resolves proxy configurations from both the Session and Request. Behavior now matches `Session.request`. (#5681)
- `source:release-2-26` source, kind git, label "v2.26.0 release commit", locator a1a6a549a0143d9b32717dbe3d75cd543ae5a4f6, url https://github.com/psf/requests/releases/tag/v2.26.0
  excerpt: v2.26.0

Legs that touch this event (citable here):

- `leg:merged-5681>published_in>shipped-2-26` leg: `merged-5681` published_in `shipped-2-26`
- `leg:shipped-2-26>same_surface>header-stripped` leg: `shipped-2-26` same_surface `header-stripped`

### 4. `header-stripped`: Header removed on send

- lead: from `shipped-2-26` (Requests 2.26.0), leg kind same_surface (`leg:shipped-2-26>same_surface>header-stripped`), None hours, tag "(none)" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `shipped-2-26` using a narrative transition such as "In the same place")
  previous stop summary: The 2.26.0 release notes say Session.send now resolves proxy configurations the same way Session.request does.
  incoming leg question: What else does rebuild_proxies do to the request?
- node `cut:event:header-stripped`, time (none), grade medium, role ending (last), budget head 15 / body 40
- planned face head: "Header lost" [event:header-stripped]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["header-stripped"].face.cap`, at most 84 code points
- part `cut:part:header-stripped:story` (story, grade medium) shows title, summary, detail
- part `cut:part:header-stripped:unknown` (unknown, grade medium) shows unknown
- part `cut:part:header-stripped:evidence` (evidence, grade medium) shows 2 cards
- do not assert (this stays unknown): The Git records do not show who first reported the missing header or when.

Story fields (cite the id in brackets):

- title [`event:header-stripped`]: Header removed on send
- label [`event:header-stripped`]: Header lost
- summary [`event:header-stripped`]: rebuild_proxies deletes any Proxy-Authorization header before it re-reads credentials from the proxy URL, and in 2.26.0 every Session.send call runs it.
- detail [`event:header-stripped`]: A header set by the caller, such as a bearer token for the proxy, is removed. The header comes back only when the proxy URL itself carries a user name and password. The 2.27.0 notes later describe this as a regression in 2.26.0.
- unknown [`unknown:header-stripped`]: The Git records do not show who first reported the missing header or when.

Other facts housed in this event:

- `transfer:header-stripped` transfer to routes regression, repair: (none)
- `source:strip-code` source, kind git, label "rebuild_proxies in 2.26.0", locator a1a6a549a0143d9b32717dbe3d75cd543ae5a4f6:requests/sessions.py#L301-L310, url https://github.com/psf/requests/blob/v2.26.0/requests/sessions.py#L301-L310
  excerpt: if 'Proxy-Authorization' in headers: del headers['Proxy-Authorization']
- `source:send-call` source, kind git, label "Session.send in 2.26.0", locator a1a6a549a0143d9b32717dbe3d75cd543ae5a4f6:requests/sessions.py#L636-L636, url https://github.com/psf/requests/blob/v2.26.0/requests/sessions.py#L636
  excerpt: kwargs.setdefault('proxies', self.rebuild_proxies(request, self.proxies))

Legs that touch this event (citable here):

- `leg:shipped-2-26>same_surface>header-stripped` leg: `shipped-2-26` same_surface `header-stripped`
- `leg:header-stripped>fixes>resolve-proxies-fix` leg: `header-stripped` fixes `resolve-proxies-fix`

## Texts for upper cells (3)

### `cut:root` (root, grade large, role intro, depth 0)

- write `texts["cut:root#head"]`, at most 20 code points (plan says: root title)
- write `texts["cut:root#body"]`, at most 64 code points (plan says: root sentence)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:send-rebuilds-proxies` title: Send reads proxy settings (label "Rebuild on send"), time 2020-12-08T18:37:18+01:00
- `event:merged-5681` title: Proxy change merged (label "Merged"), time 2021-01-24T16:59:46-06:00
- `event:shipped-2-26` title: Requests 2.26.0 (label "2.26.0"), time 2021-07-13T07:52:02-07:00
- `event:header-stripped` title: Header removed on send (label "Header lost"), time (none)
- `event:resolve-proxies-fix` title: Resolve without stripping (label "Fix"), time 2021-11-24T11:21:01-08:00
- `event:preserved-test` title: Header kept in test (label "Test"), time 2021-11-24T11:21:01-08:00
- `event:shipped-2-27` title: Requests 2.27.0 (label "2.27.0"), time 2022-01-03T07:59:10-07:00

### `cut:route:regression` (route, grade medium, role intro, depth 1)

- write `texts["cut:route:regression#head"]`, at most 15 code points (plan says: title longer than 15 characters)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:send-rebuilds-proxies` title: Send reads proxy settings (label "Rebuild on send"), time 2020-12-08T18:37:18+01:00
- `event:merged-5681` title: Proxy change merged (label "Merged"), time 2021-01-24T16:59:46-06:00
- `event:shipped-2-26` title: Requests 2.26.0 (label "2.26.0"), time 2021-07-13T07:52:02-07:00
- `event:header-stripped` title: Header removed on send (label "Header lost"), time (none)

Facts housed on this node itself:

- `leg:send-rebuilds-proxies>merge_commit>merged-5681` leg: `send-rebuilds-proxies` merge_commit `merged-5681`
- `leg:merged-5681>published_in>shipped-2-26` leg: `merged-5681` published_in `shipped-2-26`
- `leg:shipped-2-26>same_surface>header-stripped` leg: `shipped-2-26` same_surface `header-stripped`
