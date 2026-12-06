# Writing the script

The placement plan gives each fact a home and each cut a role. The script gives the cut something visible to show. For each brief, write its JSON fragment at the path given in the brief. Use the facts and code-point limits supplied there. Titles and captions should make sense to a reader who has never opened the repository.

## Scene sequence

- Give the route a recurring object that visibly changes. Write the `face.pic` as a drawing instruction with a stable object, an action or state, and the detail to notice. A change in a setting, a missing button, or two different results offer something the reader can compare. Ground the depiction in the recorded result. Use anonymous stick figures when a gesture or conversation helps.
- Write one to three ordered beats for each event with its own cut in the brief. Grouped stations keep their captions and references in the placement plan's scene rows. A picture beat (`pic`) gives a visual result and a short caption. Reuse the face with `"use": "face"` when it already shows that result. Add initial context as the caption or a short tag. The scaffold provides any supported time tag.
- A dialogue beat (`talk`) places two distinguishable figures. Keep lines short, attach fact IDs to each line, and set `"dramatized": true`. Specify unobtrusive leader lines from plain lettering to the speakers in any later art direction. Leave real names and attributed quotations with the evidence.
- Use a text-only beat (`text`) for a turn that needs its own beat or for exact wording a picture cannot convey. The checker warns when text-only beats exceed a quarter of a route's story beats.
- Write the requested `texts` slots and keep the cut's role and grade in view. A large turn should show what changed. Smaller cuts can provide context or a comparison. Use the plan's positions to find supporting evidence and unknowns.

Attach the relevant `facts` beside each line, caption, face and text slot. A valid ID establishes a trace to a record. Read the record to check that it supports the actual wording and the visible action. Keep uncertainty open in both the text and the drawing instruction. Follow through to the last recorded state of the route.

The finished script preserves the scaffold's input hashes, home routes, lead metadata and unknowns. Write only `stages`, `events` (the `face` and `beats` fields), and `texts` in each fragment. The merged file and the placement plan are meant to be read together.
