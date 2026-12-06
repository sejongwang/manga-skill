---
name: manga
description: Turn a codebase and its available history into a source-backed development metro, manga script, and panel placement plan. Use for repository storytelling and panel planning.
license: MIT
---

# Manga

Produce three files from the available repository evidence: `development-metro.json`, `script.json`, and `placement-plan.json`. The user gets a typed route graph, a scene-by-scene script, and an ordered panel hierarchy with fact positions, emphasis grades, and lettering budgets.

## Run

1. Resolve the repository and scope from the request. With no arguments, use the current project and its committed HEAD. Choose a new output directory outside the analyzed checkout unless the user provides one. Follow [Evidence and metro drafting](references/metro.md) for a local checkout, a hosted repository, or a source snapshot. Use Git history when available. Mark any records the scope leaves out.
2. Draft `metro-draft.json` in English using the contract in that reference. Choose consequential changes and give each route one question. Attach source IDs to every station and leg. Reuse the same station ID on all routes that pass through the same event. When the user provides a compatible logical metro, use it as the draft.
3. Run `prepare` to compile the graph and derive cut placement and route briefs. Read any placement warnings before writing. For a new run, use a fresh output directory so the briefs and fragments refer to the same evidence.
4. Follow [Writing the script](references/script.md) and fill every generated brief in `script.parts/`. Use each brief's skeleton, scope, and budgets. Compose the visual action, captions, and dialogue together. Write the fragments yourself and run `finish`. Fix the reported errors before delivering.
5. Give the user paths to the three files, the evidence scope, and any material placement or script warnings. Keep a record's observation, the storyboard's editorial interpretation, and dramatized dialogue distinguishable.

Use the skill directory substituted by Claude Code and an absolute edition directory:

```sh
python3 "${CLAUDE_SKILL_DIR}/scripts/manga.py" prepare --draft "$edition/metro-draft.json" --out "$edition"
python3 "${CLAUDE_SKILL_DIR}/scripts/manga.py" finish --out "$edition"
```

Pass `--git-index "$edition/git-index.json"` to `prepare` for Git-backed editions. If `jsonschema` is missing, use a virtual environment for this run and install the skill's [requirements](requirements.txt), then use its Python for the commands above. Keep the work local unless the user asks to publish. The workflow ends at JSON planning and writing.
