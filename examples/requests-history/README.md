# psf/requests: two releases, six routes

An edition generated from a four-line request: the repository, the range `v2.25.1..v2.27.0` (`c2b307db` exclusive to `0192aac2`, 74 commits), "draw the development history of this window as a manga", and the language. The agent read only the skill and the repository. Routes, questions, script and drawings are what it produced.

| Chapter | Route | Question |
| --- | --- | --- |
| The HTTP trip | `proxy` | How did a prepared request get the right detour? |
| | `json` | What can a caller catch when JSON goes wrong? |
| | `wire` | What changed when Requests handed bytes to the network? |
| Release bench | `files` | Where did file handling stall or race? |
| | `runtime` | Which Python versions and dependencies did the releases support? |
| | `workbench` | How did the project make recurring work more predictable? |

Twenty events in six routes, grouped into two chapters by `editorial.json`. Every source is a commit or a file at a commit in the range. Pull requests and issues were not read.

[The lost Proxy-Authorization header](../requests) tells one thread of the same range as a single story.

## Rebuild

```sh
skill="$PWD/.agents/skills/manga"
edition="$PWD/examples/requests-history"
git clone https://github.com/psf/requests.git /tmp/requests

python3 "$skill/scripts/index_git.py" /tmp/requests \
  --head 0192aac24123735b3eaf9b08df46429bb770c283 \
  --base c2b307dbefe21177af03f9feb37181a89a799fcc --out "$edition/git-index.json"
python3 "$skill/scripts/manga.py" prepare --draft "$edition/metro-draft.json" \
  --git-index "$edition/git-index.json" --repository /tmp/requests \
  --editorial "$edition/editorial.json" --out "$edition"
python3 "$skill/scripts/manga.py" finish --out "$edition"
python3 "$skill/scripts/build_reader.py" --edition "$edition" --require-art
python3 "$skill/scripts/check_reader.py" --edition "$edition"
```

`prepare` keeps the existing `script.parts/`. The sequence leaves every file of the edition unchanged.

## Artwork

All 17 ImageGen jobs in `illustration/image-jobs.json` are drawn and imported (44 pictures, overlay lettering) with Codex's built-in `image_gen`. The imported crops are in `illustration/art/` and the sheets that needed guide recovery in `illustration/registered/`. The raw returns are not kept here; the build and the gates do not read them. Three faces of the `workbench` route were redrawn on a sheet prepared with `--full-frame-guides`, and their crops are in `illustration/full-frame-retry/art/`. The composed-reader review is in [review/REVIEW.md](review/REVIEW.md).
