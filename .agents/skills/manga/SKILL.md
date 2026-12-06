---
name: manga
description: Turn a codebase and its history into an evidence-backed development metro, manga script, and fixed panel plan. Use Codex ImageGen to illustrate the panels when requested.
license: MIT
---

# Manga

Produce a logical development metro, an ordered panel hierarchy, and a manga script. Requests for an illustrated manga also produce panel artwork through Codex's built-in ImageGen. A request for a plan, script, or data ends at the JSON files.

## Build the story

1. Resolve the repository and scope from the request. With no repository argument, use the current project and its committed HEAD. Write to a new edition directory outside the analyzed checkout unless the user supplies a destination. Follow [Evidence and metro drafting](references/metro.md) for a local checkout, hosted repository, or source snapshot.
2. Write an English metro draft with a question for each route and evidence for every station and leg. Reuse a station ID when routes share an event. An existing logical metro can serve as the draft. Run `prepare` and check the placement warnings.
3. Write the route fragments under `script.parts/` using the generated briefs and [Writing the script](references/script.md). Run `finish` to validate and merge them. Check the wording and drawn actions against the cited material.

Set `skill` to the absolute directory containing the loaded `SKILL.md` and `edition` to the output directory.

```sh
python3 "$skill/scripts/manga.py" prepare --draft "$edition/metro-draft.json" --out "$edition"
python3 "$skill/scripts/manga.py" finish --out "$edition"
```

Pass `--git-index "$edition/git-index.json"` to `prepare` for Git-backed editions. Install the [planning requirements](requirements.txt) into a virtual environment when needed.

## Illustrate the panels

Follow [Illustrating fixed cuts](references/illustration.md) when the user asks for pictures. Choose the frames before making an ImageGen call. Order from the fixed reference sheets, then import the returned images. Captions, labels, dialogue and evidence stay in the script for code-set lettering.

Deliver paths to `development-metro.json`, `placement-plan.json`, and `script.json`. For an illustrated edition include `frames.json` and `art/manifest.json`. State the evidence scope and material warnings, including any missing pictures.
