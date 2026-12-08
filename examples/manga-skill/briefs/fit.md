# Script brief: route `fit`

Write `script.parts/fit.json`. Every sentence is in language `ko`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "fit": {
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
    "imagegen": {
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
    "exact-check": {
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
    "tolerance": {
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
    "partial-edge": {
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
    "cut:route:fit": {
      "route": "fit",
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
Caption: at most 50 code points in up to three lines. Dialogue: up to two lines of 30 each. A short `tag`
is at most 9 code points. The event face can show the gap from the previous stop. Give a beat
its own tag only when the record dates the step it depicts.
Each authored claim or depiction must carry fact IDs. Cite only the brief's scoped facts. Keep
the do-not-assert boundaries intact even if leaving the outcome unresolved makes the story less tidy.
A `texts` entry is `{"text":"<text>","facts":["<fact id>"]}` and obeys the budget in the brief.
When a shared station's home caption does not fit this route's flow, set an optional route-local
caption in `linkCaps["cut:link:<route>:<station>"] = {"cap":"<text>","facts":["event:<station>"]}`.


## Route

- id `fit`, number (none), color (none)
- title: 그림이 칸에 맞게
- question: AI가 그린 그림은 어떻게 만화 칸에 딱 맞게 들어가게 됐을까?
- path from the top: `cut:root` (root) > `cut:route:fit` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:imagegen` 2026-12-07T00:02:35+09:00, home here: ImageGen이 그린다 (label "그림 생성")
  - `event:exact-check` 2026-12-07T01:01:49+09:00, home here: 빨간 안내선 검사 (label "정합 검사")
  - `event:tolerance` 2026-12-07T03:05:00+09:00, home here: 1px 허용 오차 (label "허용 오차")
  - `event:partial-edge` 2026-12-07T03:12:36+09:00, home here: 일부만 어긋난 변 (label "부분 거부")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `trust` (근거를 믿을 수 있게): 만화 속 이야기가 지어낸 것이 아니라는 걸 어떻게 확인할까?
  - `read` (누구나 읽을 수 있게): 작은 글자와 제목 없는 표지는 어떻게 사라졌을까?

## Stage and covers

`stages.fit`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:fit"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (4)

### 1. `imagegen`: ImageGen이 그린다

- lead: none, first stop of the route
- node `cut:event:imagegen`, time 2026-12-07T00:02:35+09:00, grade small, role intro (first), budget head 6 / body 0
- planned face head: "그림 생성" [event:imagegen]
- planned face body: no slot
- part `cut:part:imagegen:story` (story, grade medium) shows title, summary
- part `cut:part:imagegen:evidence` (evidence, grade large) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:imagegen`]: ImageGen이 그린다
- label [`event:imagegen`]: 그림 생성
- summary [`event:imagegen`]: 칸에 들어갈 그림을 Codex의 ImageGen이 그리게 했다.
- detail [`event:imagegen`]: (none)
- unknown [`unknown:imagegen`]: (none)

Other facts housed in this event:

- `source:imagegen-commit` source, kind git, label "Codex와 ImageGen 도입", locator 9e5300528b5f9d18605239ea7b47b92acd3539b7a098e40990e93cd459ecad15, url (none)
  excerpt: Make Codex the primary Manga host and add ImageGen artwork

Legs that touch this event (citable here):

- `leg:imagegen>followup>exact-check` leg: `imagegen` followup `exact-check`

### 2. `exact-check`: 빨간 안내선 검사

- lead: from `imagegen` (ImageGen이 그린다), leg kind followup (`leg:imagegen>followup>exact-check`), 0.99 hours, tag "(none)" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `imagegen` using a narrative transition such as "이어서")
  previous stop summary: 칸에 들어갈 그림을 Codex의 ImageGen이 그리게 했다.
- node `cut:event:exact-check`, time 2026-12-07T01:01:49+09:00, grade medium, role development (in-leg), budget head 9 / body 24
- planned face head: "빨간 안내선 검사" [event:exact-check]
- planned face body: "돌려받은 그림의 빨간 안내선이 칸 자리와 정확히 맞아야 받도록 했다." [shown, no fact of its own]

Story fields (cite the id in brackets):

- title [`event:exact-check`]: 빨간 안내선 검사
- label [`event:exact-check`]: 정합 검사
- summary [`event:exact-check`]: 돌려받은 그림의 빨간 안내선이 칸 자리와 정확히 맞아야 받도록 했다.
- detail [`event:exact-check`]: (none)
- unknown [`unknown:exact-check`]: (none)

Other facts housed in this event:

- `source:exact-commit` source, kind git, label "정확한 정합 검사", locator 077fe62c4ed4bb9d69a092cee56a93cbd6f62bc01c7c888d19d6705a88bec5ec, url (none)
  excerpt: Check exact comic registration and review composition at reading size
- `source:exact-code` source, kind git, label "안내선 픽셀을 그대로 요구하는 코드", locator 077fe62c4ed4bb9d69a092cee56a93cbd6f62bc01c7c888d19d6705a88bec5ec:.agents/skills/manga/scripts/cut_art.py#L195-L195, url (none)
  excerpt: """Require exact guide pixels before cropping at the original coordinates."""

Legs that touch this event (citable here):

- `leg:imagegen>followup>exact-check` leg: `imagegen` followup `exact-check`
- `leg:exact-check>fixes>tolerance` leg: `exact-check` fixes `tolerance`

### 3. `tolerance`: 1px 허용 오차

- lead: from `exact-check` (빨간 안내선 검사), leg kind fixes (`leg:exact-check>fixes>tolerance`), 2.05 hours, tag "2시간 뒤" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `exact-check` using a narrative transition such as "이어서")
  previous stop summary: 돌려받은 그림의 빨간 안내선이 칸 자리와 정확히 맞아야 받도록 했다.
- node `cut:event:tolerance`, time 2026-12-07T03:05:00+09:00, grade medium, role turn (in-leg), budget head 9 / body 24
- planned face head: "1px 허용 오차" [event:tolerance]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["tolerance"].face.cap`, at most 50 code points
- part `cut:part:tolerance:story` (story, grade medium) shows summary
- part `cut:part:tolerance:evidence` (evidence, grade large) shows 2 cards

Story fields (cite the id in brackets):

- title [`event:tolerance`]: 1px 허용 오차
- label [`event:tolerance`]: 허용 오차
- summary [`event:tolerance`]: 실제 ImageGen 그림 4장이 모두 떨어지자, 안내선 위치가 1px 안이고 색이 #FF0000에서 채널당 96 안이면 받도록 바꿨다. 4장 모두 통과했다.
- detail [`event:tolerance`]: (none)
- unknown [`unknown:tolerance`]: (none)

Other facts housed in this event:

- `source:tolerance-commit` source, kind git, label "ImageGen 안내선 잡음 허용", locator dfd74c37f415feafc5aaecf30bebc5b3927749141f2d6c43f0116fbcc8642bec, url (none)
  excerpt: 0/4 passed before, 4/4 pass now.
- `source:tolerance-code` source, kind git, label "1px 허용 값", locator dfd74c37f415feafc5aaecf30bebc5b3927749141f2d6c43f0116fbcc8642bec:.agents/skills/manga/scripts/cut_art.py#L22-L22, url (none)
  excerpt: GUIDE_SHIFT = 1.0

Legs that touch this event (citable here):

- `leg:exact-check>fixes>tolerance` leg: `exact-check` fixes `tolerance`
- `leg:tolerance>followup>partial-edge` leg: `tolerance` followup `partial-edge`

### 4. `partial-edge`: 일부만 어긋난 변

- lead: from `tolerance` (1px 허용 오차), leg kind followup (`leg:tolerance>followup>partial-edge`), 0.13 hours, tag "(none)" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `tolerance` using a narrative transition such as "이어서")
  previous stop summary: 실제 ImageGen 그림 4장이 모두 떨어지자, 안내선 위치가 1px 안이고 색이 #FF0000에서 채널당 96 안이면 받도록 바꿨다. 4장 모두 통과했다.
- node `cut:event:partial-edge`, time 2026-12-07T03:12:36+09:00, grade small, role ending (last), budget head 6 / body 0
- planned face head: "일부만 어긋난 변" [event:partial-edge]
- planned face body: no slot
- part `cut:part:partial-edge:story` (story, grade medium) shows summary
- part `cut:part:partial-edge:evidence` (evidence, grade large) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:partial-edge`]: 일부만 어긋난 변
- label [`event:partial-edge`]: 부분 거부
- summary [`event:partial-edge`]: 변 위치의 중앙값은 맞아도, 그 변을 가로지르는 줄의 2% 넘게에서 안내선이 2px 넘게 벗어나면 다시 거부하게 했다.
- detail [`event:partial-edge`]: (none)
- unknown [`unknown:partial-edge`]: (none)

Other facts housed in this event:

- `source:partial-commit` source, kind git, label "일부만 어긋난 변 거부", locator 1361b6ca524b480e2c19d04a6266b53f09b9c3c07890e303de59f15a54517e7e, url (none)
  excerpt: Refuse an edge when more than 2% of the lines across it put the guide

Legs that touch this event (citable here):

- `leg:tolerance>followup>partial-edge` leg: `tolerance` followup `partial-edge`

## Texts for upper cells (2)

### `cut:root` (root, grade large, role intro, depth 0)

- write `texts["cut:root#head"]`, at most 12 code points (plan says: root title)
- write `texts["cut:root#body"]`, at most 38 code points (plan says: root sentence)

Citable: any fact housed in this subtree, which the event briefs list. Stops under it:

- `event:imagegen` title: ImageGen이 그린다 (label "그림 생성"), time 2026-12-07T00:02:35+09:00
- `event:exact-check` title: 빨간 안내선 검사 (label "정합 검사"), time 2026-12-07T01:01:49+09:00
- `event:tolerance` title: 1px 허용 오차 (label "허용 오차"), time 2026-12-07T03:05:00+09:00
- `event:partial-edge` title: 일부만 어긋난 변 (label "부분 거부"), time 2026-12-07T03:12:36+09:00
- `event:first-skill` title: 근거로 만드는 만화 (label "첫 버전"), time 2026-12-06T23:59:34+09:00
- `event:source-check` title: 출처 검사 (label "출처 검사"), time 2026-12-07T16:36:46+09:00
- `event:requests-edition` title: 실제 저장소로 시험 (label "requests 예시"), time 2026-12-07T21:34:32+09:00
- `event:line-fix` title: 한 줄 어긋난 인용 (label "인용 수정"), time 2026-12-07T21:44:46+09:00
- `event:panel-expansion` title: 칸을 열면 다음 장면 (label "칸 펼치기"), time 2026-12-07T00:46:58+09:00
- `event:lettering` title: 글자 크기 고정 (label "글자 검사"), time 2026-12-07T17:05:06+09:00
- `event:cover-titles` title: 표지 제목 (label "표지 제목"), time 2026-12-08T01:50:36+09:00
- `event:zoom-reader` title: 제자리 확대 리더 (label "확대 리더"), time 2026-12-08T23:24:07+09:00
