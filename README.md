# Manga

Manga is a Codex skill that turns a codebase and its available history into an evidence-backed manga. It organizes changes into thematic routes, writes what each panel should show, and assigns each fact a place in the panel hierarchy. For illustrated editions, Codex's built-in ImageGen fills reference sheets made from the fixed cuts.

## Install

Requires Codex, Python 3.10 or later, and Git for history-backed editions. Illustration also uses Node.js and a Codex session with built-in ImageGen.

```sh
git clone https://github.com/sejongwang/manga-skill.git
cd manga-skill
mkdir -p ~/.agents/skills
ln -s "$PWD/.agents/skills/manga" ~/.agents/skills/manga
```

Open Codex in the codebase you want to analyze. Mention the skill using any of these prompts:

```text
$manga Plan the development story of this repository.
$manga Trace the export feature since v1.2 and illustrate that route.
$manga Create an illustrated account of /path/to/another/checkout.
```

The same planning skill can be loaded in Claude Code by linking the repository's `.claude/skills/manga` into `~/.claude/skills/manga` and running `/manga`. The built-in illustration workflow runs in Codex.

## Output

| File | Contents |
| --- | --- |
| `development-metro.json` | Ordered routes, shared stations, typed legs, evidence, and known gaps |
| `placement-plan.json` | Cut hierarchy, reading order, emphasis grades, lettering budgets, and fact positions |
| `script.json` | Drawing directions, captions, optional dramatized dialogue, and fact references |
| `illustration/frames.json` | Fixed cut rectangles and reserved picture areas |
| `illustration/art/manifest.json` | Imported panel PNGs, raw ImageGen sheets, and artwork warnings |

The edition retains the editorial draft, route briefs, and writer fragments for revision. The metro is a data graph. Frames, script, and artwork are separate inputs for a comic reader.

## Example and verification

See the [sample metro draft](examples/metro-draft.json), [metro contract](.agents/skills/manga/references/metro.md), and [illustration workflow](.agents/skills/manga/references/illustration.md).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r .agents/skills/manga/requirements-art.txt
.venv/bin/python -m unittest discover -s tests -v
```

Planning alone uses `requirements.txt` in the same folder.

[Manga is MIT-licensed](LICENSE).
