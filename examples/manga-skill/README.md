# manga-skill: how this tool was built (Korean edition)

An edition of this repository's own history, from the first commit `b02d1ba` to `1bb88ad` (PR #6), 21 commits from 2026-12-06 23:59 to 2026-12-08 23:24 (+09:00). The reader is in Korean (`--lang ko`); source excerpts stay in English as recorded.

| Route | Question |
| --- | --- |
| `fit` | AI가 그린 그림은 어떻게 만화 칸에 딱 맞게 들어가게 됐을까? |
| `trust` | 만화 속 이야기가 지어낸 것이 아니라는 걸 어떻게 확인할까? |
| `read` | 작은 글자와 제목 없는 표지는 어떻게 사라졌을까? |

Twelve stations, four per route. Every source is a commit or a file line at a commit; all 17 pass the source check in `prepare` with the repository attached. The commits not on a route are listed with a reason in `metro-draft.json` under `coverage.omitted`. Pull request reviews, issues and CI runs were not read.

## Rebuild

Run from the repository root.

```sh
skill="$PWD/.agents/skills/manga"
edition="$PWD/examples/manga-skill"

python3 "$skill/scripts/index_git.py" . --head 1bb88ad --out "$edition/git-index.json"
python3 "$skill/scripts/manga.py" prepare --draft "$edition/metro-draft.json" \
  --git-index "$edition/git-index.json" --repository . --out "$edition" --lang ko
python3 "$skill/scripts/manga.py" finish --out "$edition"
python3 "$skill/scripts/build_reader.py" --edition "$edition" --require-art --rebuild-frames
python3 "$skill/scripts/check_invariants.py" --edition "$edition"
python3 "$skill/scripts/check_reader.py" --edition "$edition" --min-px 16 \
  --viewport 1280x800 --viewport 1440x900 --viewport 1920x1080 \
  --viewport 390x844 --viewport 320x568 --screenshots "$edition/review"
```

## Artwork

Four ImageGen jobs (root and three route sheets, 15 pictures, overlay lettering), each drawn once with Codex's built-in `image_gen` and imported on the first return: every red guide sat within the 1px registration limit. `check_invariants.py` passes and `check_reader.py` passes all 50 views. `ingest` flags the `line-fix` dialogue face for a visual check of its speaker anchors; in the review screenshots each line sits above its speaker (A left, B right).
