# Manga

Manga is a Codex skill that turns a codebase and its available history into an evidence-backed manga. It organizes changes into thematic routes, writes what each panel should show, and assigns each fact a place in the panel hierarchy. Codex's built-in ImageGen draws the pictures, and Manga assembles a zoomable offline reader from the fixed cuts.

## Install

Requires Codex and Python 3.10 or later. History-backed editions use Git. The reader uses Node.js to prepare frames, and illustrated editions use Codex with built-in ImageGen.

```sh
git clone https://github.com/sejongwang/manga-skill.git
cd manga-skill
mkdir -p ~/.agents/skills
ln -s "$PWD/.agents/skills/manga" ~/.agents/skills/manga
```

Open Codex in the codebase you want to analyze. Mention the skill using any of these prompts:

```text
$manga Plan the development story of this repository.
$manga Make a zoomable comic of the export changes from v1.2 to v1.4.
$manga Make a comic with code-set captions, dialogue, and speech leaders.
$manga Turn these incident notes into an illustrated comic with source links.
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
| `reader/index.html` | Offline comic with zoom, in-place panel expansion, and source details |

Open `reader/index.html` in a browser. Click a panel to open its next scenes, use the toolbar or pinch to zoom, and drag to move around. The number in the lower-right corner gives the maximum remaining levels for that panel. A panel at the deepest available level uses that corner for a **Sources** link when records or unresolved details are available. ImageGen can draw lettering into the art, or the reader can typeset titles, dates, captions, and dialogue and draw speech leaders. The edition retains the metro, script, and frames so it can be rebuilt when more art or evidence is available.

## Example and verification

See the [sample metro draft](examples/metro-draft.json), [metro contract](.agents/skills/manga/references/metro.md), and [illustration workflow](.agents/skills/manga/references/illustration.md).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r .agents/skills/manga/requirements-art.txt
.venv/bin/python -m unittest discover -s tests -v
```

Planning alone uses `requirements.txt` in the same folder.

[Manga is MIT-licensed](LICENSE).
