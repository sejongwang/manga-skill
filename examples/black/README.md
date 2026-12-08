# psf/black: the release that left beta

An edition of [psf/black](https://github.com/psf/black) (MIT), range `21.12b0..22.1.0` (`f1d4e742` exclusive to `d038a24c`, 81 commits). An agent that read only the skill and the repository produced the routes, questions, script and drawings from this request:

> Local repository: a clone of psf/black (branch `main`, full history).
> Window: `f1d4e742c91dd5179d742b0db9293c4472b765f8..d038a24ca200da9dacc1dcb05090c9e5b45b7869` (`21.12b0..22.1.0`, the release that took Black out of beta) — cover these commits and nothing outside them.
> Draw the development history of this window as a manga, with a first page that shows the release's three or four main threads side by side.
> Language: English.

| Route | Question |
| --- | --- |
| `syntax` | How did Black learn to read Python 3.10 patterns? |
| `style` | Where could Black change its formatting safely? |
| `checks` | How did the team look for formatting surprises? |

Nine events in three routes that meet at the 22.1.0 release. 35 commits are cited as evidence and the other 46 are listed with the reason they were left out. Every source is a commit or a file at a commit in the range. Pull requests and issues were not read.

## Rebuild

```sh
skill="$PWD/.agents/skills/manga"
edition="$PWD/examples/black"
git clone https://github.com/psf/black.git /tmp/black

python3 "$skill/scripts/index_git.py" /tmp/black \
  --head d038a24ca200da9dacc1dcb05090c9e5b45b7869 \
  --base f1d4e742c91dd5179d742b0db9293c4472b765f8 --out "$edition/git-index.json"
python3 "$skill/scripts/manga.py" prepare --draft "$edition/metro-draft.json" \
  --git-index "$edition/git-index.json" --repository /tmp/black --out "$edition"
python3 "$skill/scripts/manga.py" finish --out "$edition"
python3 "$skill/scripts/build_reader.py" --edition "$edition" --require-art
python3 "$skill/scripts/check_reader.py" --edition "$edition"
```

`prepare` keeps the existing `script.parts/`. The sequence leaves every file of the edition unchanged.

## Artwork

All 15 ImageGen jobs in `illustration/image-jobs.json` are drawn and imported (34 pictures, overlay lettering) with Codex's built-in `image_gen`. The imported crops are in `illustration/art/`, and the one sheet that needed guide recovery is in `illustration/registered/`. The raw returns are not kept here; the build and the gates do not read them. The composed-reader review is in [review/REVIEW.md](review/REVIEW.md).
