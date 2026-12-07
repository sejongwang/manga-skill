# Writing a visual-first script

Open the generated brief for each route. It supplies the cuts, facts, and text budgets. The fragment owns `stages`, `events`, `covers`, and `texts`. The scaffold supplies home routes, evidence boundaries, and chronology.

## Make the stage first

Give the route three to six concrete props. For each prop, write an `id`, a plain `name`, an invariant `look`, and a `states` map. Use nouns that only suggest one picture. Define how the reader can see each relevant state. A round toggle has its handle on the right when on and on the left when off. A barrier arm lifts for passage and runs horizontally when blocked. Keep silhouettes, positions, and object counts consistent across cuts. List anonymous dialogue figures in fixed left-to-right order in `cast`: at most two objects of the form `{"id": "A", "look": "Round bare head."}`, or an empty list when no figure appears.

## Turn each event into a visible change

1. Write one line in `change` naming the object and its before and after states. Ground it in the event's facts. Separate what happened next from what caused it.
2. Write the closed `face` and two or three opening `beats`. Sketch the object states and arrangement first. The face shows the station's decisive change. The sequence opens with what the reader needs to enter that moment, shows an observed action or contrast, and ends at the face's outcome. Reuse stage props across scenes and give each beat its own composition and evidence. Leave `beats` empty when the record supports only one scene.
3. Select a visual format. A structure shows how things connect. A comparison isolates a difference between two cases. A before-and-after resets the viewpoint on the same object. A timeline shows state changes along dated points. A dialogue uses two silhouettes, gesture, and a carried prop. Vary the format as the question changes and bring back the same physical props.
4. If it helps direct the illustration, add a `visual` object with a `kind`, `props` matching the stage IDs, one `accent` target, and a `readWithoutCaption` line naming the visible cue. For example, “Both wires meet at one key safe and the toggle handle is on the right.”
5. Read the captions and dialogue in order. Give the reader the setup, each turn, and what was shipped or left open. Use the picture for the physical cue and the caption for the specific action, situation, or result the cue leaves ambiguous. Write a complete thought after a connector. A caption can hold up to two lines and 48 code points (29 in a Korean edition; see `scripts/lettering.py`). Dialogue has one or two short utterances with `dramatized: true` and a citation for each. When revising an edition, preserve useful lines from the existing storyboard and correct any claim that goes beyond the records.

## Keep the opened cut balanced

Read the preceding face, these scenes in order, and the following face. Check that the new sequence makes sense in place of the closed face. Write a short handoff in the first or last caption when the adjoining panels need it. Set `featuredBeat` to the one-based position of the scene that needs the most space. The cut dictionary chooses its placement and proportion while preserving reading order.

When a chapter or route needs an illustrated overview, add it in `covers`. Give the overview its own dated timeline or representative drawing with `route`, `pic`, and `facts`. Use `texts` for the title and other requested slots. The illustration supplies the body of a covered cut.

Start with zero text-only beats. An exception carries an `unknown` or a `verbatim` reason and a one-line `why` explaining why the content needs its own cell. Cite the recorded unknown or the exact source wording. A scene change or situation description belongs in an illustrated scene's caption, dialogue, or date tag. The panel layout holds story beats. A small source link on the panel opens supporting records and unresolved questions in a dialog.

Use short labels to identify props. `marks` lets code place an exact label at normalized `x` and `y` within the image. Keep captions, dates, dialogue, and evidence in the script, with citations beside each claim or depiction.

## Read it with the captions covered

Before ordering a panel, check whether its object and state carry the idea. Use the caption or dialogue for what the picture leaves ambiguous. The checker validates citations, rejects literal caption repetition, and verifies the source and reason of any text-only exception. When lettering is part of the returned image, inspect it together with the drawing.

Treat every fact ID as a route back to evidence. Check what it supports, including what stays unresolved, before assigning meaning to a change of state.
