# psf/requests: the lost Proxy-Authorization header

An edition built only from Git records of [psf/requests](https://github.com/psf/requests), range `v2.25.1..v2.27.0` (`c2b307db` exclusive to `0192aac2`, 74 commits).

| Route | Question |
| --- | --- |
| `regression` | How did a proxy fix in 2.26.0 start removing the Proxy-Authorization header? |
| `repair` | How was Proxy-Authorization kept on Session.send, tested, and released in 2.27.0? |

Seven stations, two routes sharing the `header-stripped` station. Every source is a commit, a file at a commit, or the release notes in `HISTORY.md`; all 16 pass the source check in `prepare` with the repository attached. Pull requests and issues were not read, so who reported the regression is left open in the comic.

## Rebuild

```sh
skill="$PWD/.agents/skills/manga"
edition="$PWD/examples/requests"
git clone https://github.com/psf/requests.git /tmp/requests

python3 "$skill/scripts/index_git.py" /tmp/requests \
  --head 0192aac24123735b3eaf9b08df46429bb770c283 \
  --base c2b307dbefe21177af03f9feb37181a89a799fcc --out "$edition/git-index.json"
python3 "$skill/scripts/manga.py" prepare --draft "$edition/metro-draft.json" \
  --git-index "$edition/git-index.json" --repository /tmp/requests --out "$edition"
python3 "$skill/scripts/manga.py" finish --out "$edition"
python3 "$skill/scripts/build_reader.py" --edition "$edition"
python3 "$skill/scripts/check_reader.py" --edition "$edition"
```

`prepare` keeps the existing `script.parts/`. To redraw, run `artwork.py prepare --edition "$edition" --out "$edition/illustration"` and follow [Illustrating fixed cuts](../../.agents/skills/manga/references/illustration.md).

## Artwork

All six ImageGen jobs in `illustration/image-jobs.json` are drawn and imported (15 pictures, overlay lettering). They were drawn with Codex's built-in `image_gen` for the cut rectangles the in-place reader lays out; the return each job was imported from is in `illustration/returns/` and the imported crops in `illustration/art/`. The composed-reader review, including how many returns each job took, is in [review/REVIEW.md](review/REVIEW.md).

To redraw a job, edit `illustration/<reference>` with `image_gen` and the prompt in `illustration/<prompt>`, then import it:

```sh
python3 "$skill/scripts/artwork.py" ingest --out "$edition/illustration" --job <job id> --image <returned png>
```

| Job | Pictures |
| --- | --- |
| `cut_root-3f6f1067` | the two route covers |
| `cut_route_regression-6f6761c9` | the four regression faces |
| `cut_event_send-rebuilds-proxies-f33cf724` | its two opened scenes |
| `cut_event_header-stripped-7ad29798` | its two opened scenes |
| `cut_route_repair-3ea97cfa` | the three repair faces |
| `cut_event_resolve-proxies-fix-50f78fcd` | its two opened scenes |
