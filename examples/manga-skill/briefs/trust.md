# Script brief: route `trust`

Write `script.parts/trust.json`. Every sentence is in language `ko`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "trust": {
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
    "first-skill": {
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
    "source-check": {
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
    "requests-edition": {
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
    "line-fix": {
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
    "cut:route:trust": {
      "route": "trust",
      "pic": "<new route overview>",
      "facts": []
    }
  },
  "texts": {}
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
Caption: at most 50 code points in up to three lines. Dialogue: up to two lines of 30 each. A short `tag`
is at most 9 code points. The event face can show the gap from the previous stop. Give a beat
its own tag only when the record dates the step it depicts.
Each authored claim or depiction must carry fact IDs. Cite only the brief's scoped facts. Keep
the do-not-assert boundaries intact even if leaving the outcome unresolved makes the story less tidy.
A `texts` entry is `{"text":"<text>","facts":["<fact id>"]}` and obeys the budget in the brief.
When a shared station's home caption does not fit this route's flow, set an optional route-local
caption in `linkCaps["cut:link:<route>:<station>"] = {"cap":"<text>","facts":["event:<station>"]}`.


## Route

- id `trust`, number (none), color (none)
- title: 근거를 믿을 수 있게
- question: 만화 속 이야기가 지어낸 것이 아니라는 걸 어떻게 확인할까?
- path from the top: `cut:root` (root) > `cut:route:trust` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:first-skill` 2026-12-06T23:59:34+09:00, home here: 근거로 만드는 만화 (label "첫 버전")
  - `event:source-check` 2026-12-07T16:36:46+09:00, home here: 출처 검사 (label "출처 검사")
  - `event:requests-edition` 2026-12-07T21:34:32+09:00, home here: 실제 저장소로 시험 (label "requests 예시")
  - `event:line-fix` 2026-12-07T21:44:46+09:00, home here: 한 줄 어긋난 인용 (label "인용 수정")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `fit` (그림이 칸에 맞게): AI가 그린 그림은 어떻게 만화 칸에 딱 맞게 들어가게 됐을까?
  - `read` (누구나 읽을 수 있게): 작은 글자와 제목 없는 표지는 어떻게 사라졌을까?

## Stage and covers

`stages.trust`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:trust"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (4)

### 1. `first-skill`: 근거로 만드는 만화

- lead: none, first stop of the route
- node `cut:event:first-skill`, time 2026-12-06T23:59:34+09:00, grade small, role intro (first), budget head 6 / body 0
- planned face head: "근거로 만드는 만화" [event:first-skill]
- planned face body: no slot
- part `cut:part:first-skill:story` (story, grade medium) shows summary
- part `cut:part:first-skill:evidence` (evidence, grade large) shows 2 cards

Story fields (cite the id in brackets):

- title [`event:first-skill`]: 근거로 만드는 만화
- label [`event:first-skill`]: 첫 버전
- summary [`event:first-skill`]: 저장소와 기록으로 근거 있는 만화 계획을 만드는 스킬을 처음 올렸다.
- detail [`event:first-skill`]: (none)
- unknown [`unknown:first-skill`]: (none)

Other facts housed in this event:

- `source:skill-commit` source, kind git, label "첫 커밋", locator b02d1bab18d5332a4f686799219431af9e8319586d6fa26af861f231fc28f38a, url (none)
  excerpt: Add the Manga repository storytelling skill
- `source:skill-readme` source, kind git, label "첫 README의 소개", locator b02d1bab18d5332a4f686799219431af9e8319586d6fa26af861f231fc28f38a:README.md#L3-L3, url (none)
  excerpt: turns a codebase and its available history into an evidence-backed manga plan

Legs that touch this event (citable here):

- `leg:first-skill>followup>source-check` leg: `first-skill` followup `source-check`

### 2. `source-check`: 출처 검사

- lead: from `first-skill` (근거로 만드는 만화), leg kind followup (`leg:first-skill>followup>source-check`), 16.62 hours, tag "다음 날" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `first-skill` using a narrative transition such as "이어서")
  previous stop summary: 저장소와 기록으로 근거 있는 만화 계획을 만드는 스킬을 처음 올렸다.
- node `cut:event:source-check`, time 2026-12-07T16:36:46+09:00, grade small, role development (in-leg), budget head 6 / body 0
- planned face head: "출처 검사" [event:source-check]
- planned face body: no slot
- part `cut:part:source-check:story` (story, grade medium) shows summary
- part `cut:part:source-check:evidence` (evidence, grade large) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:source-check`]: 출처 검사
- label [`event:source-check`]: 출처 검사
- summary [`event:source-check`]: 커밋을 가리키는 출처마다 그 커밋과 파일, 줄 범위가 실제로 있는지 확인하고 문제를 한 번에 알리게 했다.
- detail [`event:source-check`]: (none)
- unknown [`unknown:source-check`]: (none)

Other facts housed in this event:

- `source:source-commit` source, kind git, label "출처 검사 추가", locator 1077280bab7fdfd8fe37e3f02ed1776651277f5b6953352a682c1c5ea966023b, url (none)
  excerpt: compile_metro reports every source problem in one error.

Legs that touch this event (citable here):

- `leg:first-skill>followup>source-check` leg: `first-skill` followup `source-check`
- `leg:source-check>followup>requests-edition` leg: `source-check` followup `requests-edition`

### 3. `requests-edition`: 실제 저장소로 시험

- lead: from `source-check` (출처 검사), leg kind followup (`leg:source-check>followup>requests-edition`), 4.96 hours, tag "4시간 뒤" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `source-check` using a narrative transition such as "이어서")
  previous stop summary: 커밋을 가리키는 출처마다 그 커밋과 파일, 줄 범위가 실제로 있는지 확인하고 문제를 한 번에 알리게 했다.
- node `cut:event:requests-edition`, time 2026-12-07T21:34:32+09:00, grade medium, role development (in-leg), budget head 9 / body 24
- planned face head: "실제 저장소로 시험" [event:requests-edition]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["requests-edition"].face.cap`, at most 50 code points
- part `cut:part:requests-edition:story` (story, grade medium) shows summary
- part `cut:part:requests-edition:evidence` (evidence, grade large) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:requests-edition`]: 실제 저장소로 시험
- label [`event:requests-edition`]: requests 예시
- summary [`event:requests-edition`]: psf/requests의 실제 Git 기록으로 프록시 헤더 이야기를 만들었다.
- detail [`event:requests-edition`]: (none)
- unknown [`unknown:requests-edition`]: (none)

Other facts housed in this event:

- `source:requests-commit` source, kind git, label "requests 예시 추가", locator 9c21169e7f896fd8d1fa19621034c1e8fd593d635871e5a11073a6eacdf4a835, url (none)
  excerpt: add a psf/requests edition built from Git records

Legs that touch this event (citable here):

- `leg:source-check>followup>requests-edition` leg: `source-check` followup `requests-edition`
- `leg:requests-edition>fixes>line-fix` leg: `requests-edition` fixes `line-fix`

### 4. `line-fix`: 한 줄 어긋난 인용

- lead: from `requests-edition` (실제 저장소로 시험), leg kind fixes (`leg:requests-edition>fixes>line-fix`), 0.17 hours, tag "(none)" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `requests-edition` using a narrative transition such as "이어서")
  previous stop summary: psf/requests의 실제 Git 기록으로 프록시 헤더 이야기를 만들었다.
- node `cut:event:line-fix`, time 2026-12-07T21:44:46+09:00, grade medium, role turn (in-leg), budget head 9 / body 24
- planned face head: "한 줄 어긋난 인용" [event:line-fix]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["line-fix"].face.cap`, at most 50 code points
- part `cut:part:line-fix:story` (story, grade medium) shows summary
- part `cut:part:line-fix:evidence` (evidence, grade large) shows 2 cards

Story fields (cite the id in brackets):

- title [`event:line-fix`]: 한 줄 어긋난 인용
- label [`event:line-fix`]: 인용 수정
- summary [`event:line-fix`]: 리다이렉트 출처가 가리키던 214번 줄을 실제 코드가 있는 215번 줄로 고쳤다.
- detail [`event:line-fix`]: (none)
- unknown [`unknown:line-fix`]: (none)

Other facts housed in this event:

- `source:line-commit` source, kind git, label "인용 줄 수정", locator 2f37940926b9e19e88a0f57161fb87264261a21a5f3d96ce08eba5002b01d6d9, url (none)
  excerpt: point the redirect source at its line and name the proxy URL
- `source:line-locator` source, kind git, label "고친 뒤의 인용 위치", locator 2f37940926b9e19e88a0f57161fb87264261a21a5f3d96ce08eba5002b01d6d9:examples/requests/metro-draft.json#L290-L290, url (none)
  excerpt: "locator": "99b3b492418d0751ca960178d274f89805095e4c:requests/sessions.py#L215-L215",

Legs that touch this event (citable here):

- `leg:requests-edition>fixes>line-fix` leg: `requests-edition` fixes `line-fix`

## Texts for upper cells (0)

None. Every upper cell on this route already has its text or belongs to another brief.
