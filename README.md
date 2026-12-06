# Manga

`/manga` is a Claude Code skill that turns a codebase and its available history into an evidence-backed manga plan. It organizes changes into thematic routes, writes what each panel should show, and assigns each fact a place in the panel hierarchy.

## Install

Requires Claude Code, Python 3.10 or later, and Git for history-backed editions.

```sh
git clone https://github.com/sejongwang/manga-skill.git
cd manga-skill
mkdir -p ~/.claude/skills
ln -s "$PWD/.claude/skills/manga" ~/.claude/skills/manga
```

Start Claude Code in the repository you want to analyze and type:

```text
/manga
/manga trace the changes to the export feature since v1.2
/manga /path/to/another/checkout
```

Claude writes the metro draft and scene fragments. The bundled Python tools index Git, compile the graph, assign facts to cuts, and check the finished script. The skill can create a virtual environment for its [Python dependency](.claude/skills/manga/requirements.txt) when needed. A source snapshot can also be planned using file and line evidence.

## Output

| File | Contents |
| --- | --- |
| `development-metro.json` | Ordered routes, shared stations, typed legs, evidence, and known gaps |
| `placement-plan.json` | Cut hierarchy and reading order, emphasis grades, lettering budgets, fact positions, and evidence cards |
| `script.json` | Drawing directions, captions, optional dramatized dialogue, and fact references for each scene |

An edition also retains the draft, route briefs, and writer fragments for revision. The skill ends at the planning files. Any map visual, artwork, or reader can consume the files in a later workflow.

## Example and verification

See the [sample metro draft](examples/metro-draft.json), [metro contract](.claude/skills/manga/references/metro.md), and [writing guide](.claude/skills/manga/references/script.md).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r .claude/skills/manga/requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

[Manga is MIT-licensed](LICENSE).
