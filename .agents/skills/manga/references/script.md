# Writing a visual-first script

Open the generated brief for each route. It supplies the cuts, facts, and text budgets. The fragment owns `stages`, `events`, `covers`, and `texts`. The scaffold supplies home routes, evidence boundaries, and chronology.

## Make the stage first

Give the route three to six concrete props. For each prop, write an `id`, a plain `name`, an invariant `look`, and a `states` map. Use nouns that only suggest one picture. A `look` names a silhouette in plain shapes (a box, a disc, an arch, a lever), never a material, period or ornament: "a box with one handle", not "an oak drawer with brass pulls". An ornate look pulls the drawing out of the comic's single flat line style. Define how the reader can see each relevant state. A round toggle has its handle on the right when on and on the left when off. A barrier arm lifts for passage and runs horizontally when blocked. Keep silhouettes, positions, and object counts consistent across cuts, and use one accent color exclusively for the single protagonist object or mechanism (never scatter accent orange on random decorations). Ban decorative stick-figure bystanders who merely point or stroke their chin beside diagrams. Give the route one or two anonymous figures when a person uses the thing or when a question and answer explains it (a user and an operator, a newcomer and a maintainer); otherwise leave `cast` empty. List the figures in fixed left-to-right order in `cast`: at most two objects of the form `{"id": "A", "look": "Round bare head."}`, or an empty list when no figure appears.

## Size, emphasis, and recursive depth (0–5)

- **Size reflects importance for understanding, and blocking follows actual art geometry.**
  1. Give each cut an explicit `grade` (`small`, `medium`, `large`), optional `preferShape` (`wide`, `tall`, `square`, `any`), and give each page or opened split an `emphasisType` from the cut layout dictionary:
     - `gi` (opening emphasis), `seung` (early-middle), `jeon` (late-middle turn), `gyeol` (climax at end), `ends` (before-and-after bookends), `up` (building), `down` (aftermath), `alt` (back-and-forth contrast), `multi` (two peaks), `flat` (equal steps only when truly equal).
     - Never default a before/after or causal story to a flat equal 2×2 grid.
  2. Run `artwork.py geometry` before generating sheets to inspect each cut’s pure art rectangle (`aw`, `ah`, `art_ar`, `bucket`: `tall < 0.7` / `square` / `wide > 1.4`).
  3. Tailor every `pic` direction to its actual bucket so ink fills the long axis cleanly (no dead white bands):
     - `tall` (`art_ar < 0.7`): stack vertical progression, call hierarchy, or top-to-bottom before/after along the vertical axis.
     - `wide` (`art_ar > 1.4`): lay out side-by-side comparison, timeline, or left-to-right pipeline flow across the horizontal axis.
     - `square`: center one balanced focal mechanism with clean breathing room.
- **Recursive `beats` up to depth 5.** Any beat may contain nested `beats` (with optional stable `id`, `question`, `grade`, `emphasisType`) when opening it answers a genuinely new question (condition, exception, mechanism, proof boundary). Stop a branch once its `leafGrain` is reached; do not pad shallow stories to 5 levels, and never exceed depth 5.
- **Dedicated in-place child replacement.** Opening a cut removes its parent face and splits its exact rectangle in-place into dedicated child cuts laid out at that cut’s proportions while surrounding cuts stay dimmed on the page as context. Assign every opened level its own question. Use a `questions` entry with the cut ID for a route or event, and `question` on a nested beat. For example, “How is a model chosen?” can open “Which model runs when the first one times out?” Read adjacent levels in sequence and rewrite any question that repeats its parent’s title or question.
- **Trace one concrete example.** When explaining a rule, counter, or discrepancy (e.g. why a count is 0), trace one named concrete artifact end-to-end so the reader can verify the outcome visually.

## Turn each event into a visible change

1. Write one line in `change` naming the object and its before and after states. Ground it in the event's facts. Separate what happened next from what caused it.
2. Write the closed `face` and two or three opening `beats`. Sketch the object states and arrangement first. The face shows the station's decisive change. The sequence opens with what the reader needs to enter that moment, shows an observed action or contrast, and ends at the face's outcome. Reuse stage props across scenes and give each beat its own composition and evidence. Leave `beats` empty when the record supports only one scene.
3. Select a visual format. A structure shows how things connect. A comparison isolates a difference between two cases. A before-and-after resets the viewpoint on the same object. A timeline shows state changes along dated points. A dialogue uses two silhouettes, gesture, and a carried prop. Vary the format as the question changes and bring back the same physical props.
4. If it helps direct the illustration, add a `visual` object with a `kind`, `props` matching the stage IDs, one `accent` target, and a `readWithoutCaption` line naming the visible cue. For example, “Both wires meet at one key safe and the toggle handle is on the right.”
5. Write captions and dialogue so a reader who has never opened the repository understands every panel without checking the diff. Read them in order to verify that the setup, each turn, and what shipped or stayed open flow as natural, self-contained sentences. Use the picture for the visible state and the caption to explain the concrete cause, action, or user-visible effect—never compressed commit-title telegrams or unexplained raw values (do not write `"동기화 충돌 시 rev 0"` or `"sets flag 0"`; explain what was broken or why resetting it fixes the behavior). Write a complete thought after a connector. A caption can hold up to three lines and 84 code points (50 in a Korean edition; see `scripts/lettering.py`). Dialogue has one or two natural utterances of up to 50 code points each (30 in Korean) with `dramatized: true` and a citation for each. When revising an edition, preserve useful lines from the existing storyboard and correct any claim that goes beyond the records.
6. Use dramatized dialogue as an explanation device, not a transcript. Write a `talk` cut when a newcomer's question and a short answer would introduce an unfamiliar term, explain why a bug happened, show a user interaction, or weigh a tradeoff faster than narration: A asks "Why did my edit vanish?" and B answers "Sync kept the server copy and dropped yours." Mark it `dramatized: true`, cite the facts each line rests on, keep the figures anonymous, and never put an invented claim in a named real person's mouth. `finish` warns when no cut in the comic uses dialogue.
7. Introduce before you change. The first cut on a route where a domain term appears (a module, a protocol, a setting) says in plain words what it does for the user, the next says what went wrong for them, and only then comes what changed. A route never opens on the change itself.

## Make every page read as one continuous story (the Shuffle Test)

Every page—both a route’s stops and an event’s opened beats—must read top-to-bottom as **one continuous narrative**, never as isolated changelog bullets placed in separate boxes:

- **Bridge panel to panel, grounded in real evidence.** Each caption after the first should visibly pick up from the previous cut’s state, problem, or shared subsystem thread—without ever inventing causal links unsupported by the records. Do not rely on the code-set date tag (`다음 날`) to create narrative flow on its own.
- **Run the Shuffle Test.** Read all sibling captions on the page in order as one paragraph. If you could shuffle the cuts into a different order and every caption would still read identically, the page has no organic flow—rewrite the route grouping or captions so each panel naturally builds on the last.
  - *Disconnected (fails)*: `"설정 화면에 다크 모드가 생겼다."` → `"이제 메모를 태그로 찾는다."` → `"동기화가 서버 사본을 먼저 확인한다."`
  - *Connected (passes)*: `"두 기기에서 같은 메모를 고치면 한쪽 수정이 사라졌다."` → `"동기화가 늦게 온 사본으로 먼저 온 수정을 덮어썼기 때문이다."` → `"그래서 덮어쓰기 전에 두 사본을 비교해 충돌을 표시하게 했다."` → `"이제 사라질 뻔한 수정을 사용자가 직접 골라 남긴다."`
- **Carry a visual thread across adjacent cuts.** Reuse a recurring protagonist figure (when a user or operator acts in the story) or recurring stage props across neighboring cuts on a route so the eye tracks one evolving world rather than unrelated standalone icons. Use `kind: "talk"` dialogue beats (part labels are allowed on dialogue cuts) whenever a short exchange introduces a term, explains a cause, shows a user interaction, or weighs a tradeoff better than passive narration (step 6 above).

## Keep the opened cut balanced

Read the preceding face, these scenes in order, and the following face. Check that the new sequence makes sense in place of the closed face. Write a short handoff in the first or last caption when the adjoining panels need it. Set `featuredBeat` to the one-based position of the scene that needs the most space. The cut dictionary chooses its placement and proportion while preserving reading order.

Mark the focal cut of every page and every split yourself — especially on every 2-beat event and multi-cut page so the most important beat for understanding gets the largest cut. On a cover (route, chapter or group) or an event, `grade` (`large`, `medium` or `small`) overrides the plan's grade and `emphasisType` requests a dictionary emphasis for the cuts it opens into. On an event, `featuredBeat` makes that scene `large` and its siblings `medium`, and a beat's own `grade` overrides both. A larger grade always gets a visibly larger cut. When siblings are left at one grade, the build promotes the heaviest one (the most nested scenes, then the most cited facts and lines, else the first scene) so no page splits into equal halves by accident. Keep equal cuts only on purpose, by setting `emphasisType: "flat"` (or its alias `"equal"`) on the parent. Navigation links stay `small`.

Give every first-page route, chapter, or group cover a readable heading and caption in the edition’s Korean or English. Set the heading through the cut’s `#head` slot and the caption through the cover’s `cap`. Name the subject in the heading and frame the reader’s question or concrete scenario in the caption. A cover `cap` is a sentence of at least 20 code points (12 in Korean) that never repeats the heading; omit it and the cover shows the route question. Give the overview its own drawing and cited `facts`. A useful group drawing shows what its members share. Keep navigation links `small` and identify their destination in the heading.

Keep story cuts focused on the concrete mechanism or user experience; place exhaustive author tallies, config lists, numeric limits, and supporting commits in the evidence dialog (`detail` / `sources`) unless a specific bound is the point of the scene itself. If authorship or deployment status is unknown, record it in `unknown`.

Start with zero text-only beats. An exception carries an `unknown` or a `verbatim` reason and a one-line `why` explaining why the content needs its own cell. Cite the recorded unknown or the exact source wording. A scene change or situation description belongs in an illustrated scene's caption, dialogue, or date tag. The panel layout holds story beats. A small source link on the panel opens supporting records and unresolved questions in a dialog.

Use short labels to identify props. `marks` lets code place an exact label at normalized `x` and `y` within the image. Keep captions, dates, dialogue, and evidence in the script, with citations beside each claim or depiction.

## Read it with the captions covered

Before ordering a panel, check whether its object and state carry the idea. Use the caption or dialogue for what the picture leaves ambiguous. The checker validates citations, rejects literal caption repetition, and verifies the source and reason of any text-only exception. When lettering is part of the returned image, inspect it together with the drawing.

Treat every fact ID as a route back to evidence. Check what it supports, including what stays unresolved, before assigning meaning to a change of state.
