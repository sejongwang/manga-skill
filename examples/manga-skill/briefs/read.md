# Script brief: route `read`

Write `script.parts/read.json`. Every sentence is in language `ko`. Write the stage, each event's change, face and beats, the assigned covers, and the text slots. Fill in this skeleton:

```json
{
  "stages": {
    "read": {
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
    "panel-expansion": {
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
    "lettering": {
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
    "cover-titles": {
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
    "zoom-reader": {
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
    "cut:route:read": {
      "route": "read",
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

- id `read`, number (none), color (none)
- title: 누구나 읽을 수 있게
- question: 작은 글자와 제목 없는 표지는 어떻게 사라졌을까?
- path from the top: `cut:root` (root) > `cut:route:read` (route)
- stops in order (an `event:` fact of any stop is citable inside this route's events):

  - `event:panel-expansion` 2026-12-07T00:46:58+09:00, home here: 칸을 열면 다음 장면 (label "칸 펼치기")
  - `event:lettering` 2026-12-07T17:05:06+09:00, home here: 글자 크기 고정 (label "글자 검사")
  - `event:cover-titles` 2026-12-08T01:50:36+09:00, home here: 표지 제목 (label "표지 제목")
  - `event:zoom-reader` 2026-12-08T23:24:07+09:00, home here: 제자리 확대 리더 (label "확대 리더")

- other routes in this comic (for whole-story continuity; cite only facts scoped to this brief):
  - `fit` (그림이 칸에 맞게): AI가 그린 그림은 어떻게 만화 칸에 딱 맞게 들어가게 됐을까?
  - `trust` (근거를 믿을 수 있게): 만화 속 이야기가 지어낸 것이 아니라는 걸 어떻게 확인할까?

## Stage and covers

`stages.read`: define the objects that come back in later cuts. Each prop's `look` names a plain silhouette (a box, a disc, a lever), never a material or ornament. `cast` lists anonymous figures in fixed left-to-right order.

- `covers["cut:route:read"]`: illustrate this route with a timeline or a newly composed representative scene that belongs to it.

## Events in story order (4)

### 1. `panel-expansion`: 칸을 열면 다음 장면

- lead: none, first stop of the route
- node `cut:event:panel-expansion`, time 2026-12-07T00:46:58+09:00, grade medium, role intro (first), budget head 9 / body 24
- planned face head: "칸을 열면 다음 장면" [event:panel-expansion]
- planned face body: "칸을 누르면 그 자리에서 다음 장면으로 펼쳐지는 그림 만화를 만들었다." [shown, no fact of its own]

Story fields (cite the id in brackets):

- title [`event:panel-expansion`]: 칸을 열면 다음 장면
- label [`event:panel-expansion`]: 칸 펼치기
- summary [`event:panel-expansion`]: 칸을 누르면 그 자리에서 다음 장면으로 펼쳐지는 그림 만화를 만들었다.
- detail [`event:panel-expansion`]: (none)
- unknown [`unknown:panel-expansion`]: (none)

Other facts housed in this event:

- `source:expansion-commit` source, kind git, label "칸 펼치기", locator 36e811807bdeb0cbdb6ae4d0afeb8227a7fd4604586df59855304e8258210968, url (none)
  excerpt: Build illustrated comics with in-place panel expansion

Legs that touch this event (citable here):

- `leg:panel-expansion>followup>lettering` leg: `panel-expansion` followup `lettering`

### 2. `lettering`: 글자 크기 고정

- lead: from `panel-expansion` (칸을 열면 다음 장면), leg kind followup (`leg:panel-expansion>followup>lettering`), 16.3 hours, tag "16시간 뒤" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `panel-expansion` using a narrative transition such as "이어서")
  previous stop summary: 칸을 누르면 그 자리에서 다음 장면으로 펼쳐지는 그림 만화를 만들었다.
- node `cut:event:lettering`, time 2026-12-07T17:05:06+09:00, grade medium, role development (in-leg), budget head 9 / body 24
- planned face head: "글자 크기 고정" [event:lettering]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["lettering"].face.cap`, at most 50 code points
- part `cut:part:lettering:story` (story, grade medium) shows summary
- part `cut:part:lettering:evidence` (evidence, grade large) shows 2 cards

Story fields (cite the id in brackets):

- title [`event:lettering`]: 글자 크기 고정
- label [`event:lettering`]: 글자 검사
- summary [`event:lettering`]: 글자를 칸에 맞춰 줄이지 않게 하고, 1280×800 화면에서 본문이 12px보다 작으면 실패하는 검사를 넣었다.
- detail [`event:lettering`]: (none)
- unknown [`unknown:lettering`]: (none)

Other facts housed in this event:

- `source:lettering-commit` source, kind git, label "글자 체계", locator 6e5c5e0ca6d78bab8cfc5c458113e41de75cebf7b0cc9542c61e091fc960d70f, url (none)
  excerpt: reader.js no longer shrinks or grows text to fit
- `source:lettering-limit` source, kind git, label "본문 최소 크기", locator 6e5c5e0ca6d78bab8cfc5c458113e41de75cebf7b0cc9542c61e091fc960d70f:.agents/skills/manga/scripts/lettering.py#L14-L14, url (none)
  excerpt: MIN_BODY_PX = 12

Legs that touch this event (citable here):

- `leg:panel-expansion>followup>lettering` leg: `panel-expansion` followup `lettering`
- `leg:lettering>followup>cover-titles` leg: `lettering` followup `cover-titles`

### 3. `cover-titles`: 표지 제목

- lead: from `lettering` (글자 크기 고정), leg kind followup (`leg:lettering>followup>cover-titles`), 8.76 hours, tag "다음 날" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `lettering` using a narrative transition such as "이어서")
  previous stop summary: 글자를 칸에 맞춰 줄이지 않게 하고, 1280×800 화면에서 본문이 12px보다 작으면 실패하는 검사를 넣었다.
- node `cut:event:cover-titles`, time 2026-12-08T01:50:36+09:00, grade medium, role development (in-leg), budget head 9 / body 24
- planned face head: "표지 제목" [event:cover-titles]
- planned face body: "그림을 넣은 표지에서 사라지던 제목을 표지의 글자 띠에 다시 넣었다." [shown, no fact of its own]

Story fields (cite the id in brackets):

- title [`event:cover-titles`]: 표지 제목
- label [`event:cover-titles`]: 표지 제목
- summary [`event:cover-titles`]: 그림을 넣은 표지에서 사라지던 제목을 표지의 글자 띠에 다시 넣었다.
- detail [`event:cover-titles`]: (none)
- unknown [`unknown:cover-titles`]: (none)

Other facts housed in this event:

- `source:cover-commit` source, kind git, label "표지 제목 수정", locator bc60eeef54700fbe342452e3c1888b7353fc9a27b7db246604277876ea723d35, url (none)
  excerpt: so the page-fit view showed two pictures with no title.

Legs that touch this event (citable here):

- `leg:lettering>followup>cover-titles` leg: `lettering` followup `cover-titles`
- `leg:cover-titles>followup>zoom-reader` leg: `cover-titles` followup `zoom-reader`

### 4. `zoom-reader`: 제자리 확대 리더

- lead: from `cover-titles` (표지 제목), leg kind followup (`leg:cover-titles>followup>zoom-reader`), 21.56 hours, tag "21시간 뒤" (code letters the date tag; do not repeat the time gap in the caption — bridge naturally from `cover-titles` using a narrative transition such as "이어서")
  previous stop summary: 그림을 넣은 표지에서 사라지던 제목을 표지의 글자 띠에 다시 넣었다.
- node `cut:event:zoom-reader`, time 2026-12-08T23:24:07+09:00, grade medium, role ending (last), budget head 9 / body 24
- planned face head: "제자리 확대 리더" [event:zoom-reader]
- planned face body: needsText (summary longer than 40 characters), write it as the face caption `events["zoom-reader"].face.cap`, at most 50 code points
- part `cut:part:zoom-reader:story` (story, grade medium) shows summary
- part `cut:part:zoom-reader:evidence` (evidence, grade large) shows 1 cards

Story fields (cite the id in brackets):

- title [`event:zoom-reader`]: 제자리 확대 리더
- label [`event:zoom-reader`]: 확대 리더
- summary [`event:zoom-reader`]: 칸을 열면 그 칸이 화면을 채우도록 확대되고, 주변 칸은 흐리게 남는다. 다섯 가지 화면 크기에서 실제 클릭으로 검사한다.
- detail [`event:zoom-reader`]: (none)
- unknown [`unknown:zoom-reader`]: (none)

Other facts housed in this event:

- `source:zoom-commit` source, kind git, label "제자리 확대 리더 (#6)", locator 1bb88adb1309eab133b2e530fce7473f02b7ca94ee8a86b4da7d10a728828dba, url (none)
  excerpt: Opening a cut now splits it in place inside its own rectangle

Legs that touch this event (citable here):

- `leg:cover-titles>followup>zoom-reader` leg: `cover-titles` followup `zoom-reader`

## Texts for upper cells (0)

None. Every upper cell on this route already has its text or belongs to another brief.
