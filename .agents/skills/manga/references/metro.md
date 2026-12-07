# Evidence and metro drafting

## Collect

- **Local Git checkout.** Pin the full head commit and an exclusive base when there is a requested range. For an unspecified large history, use a recent, coherent first-parent window and record the boundary and selection. `index_git.py` lists all reachable commits inside the chosen range, including side-branch commits, plus the first-parent order. Inspect relevant patches, paths and tests at the pinned commits before describing effects. Record shallow histories and the difference between available records and the subset read in depth.
- **Hosted repository.** Use the available read-only repository client. Pin the revision, then inspect relevant pull requests, issues, reviews, checks, and releases where accessible. Match a check to the SHA it exercised. Match a tag or published release to its included tree. Record which record types were accessible and where queries were bounded. If useful, fetch the selected repository into an isolated temporary checkout to index its Git history.
- **Source snapshot.** Read the relevant implementation, tests and documents. Cite files and line ranges. Describe the state or execution flow visible in the snapshot. Leave chronology, authorship and outcomes open when the snapshot lacks that evidence.

```sh
python3 "$skill/scripts/index_git.py" "$repository" --head "$head" --base "$base" --out "$edition/git-index.json"
```

Omit `--base` to index all available ancestry of the selected head. Set `skill` to the path that contains `SKILL.md`. A clean edition can contain only a few stops. Favor a coherent change with a traceable outcome over a commit-by-commit inventory.

For a collection of records, use its project or subject as the `repository` label. Cite stable document sections, dated entries, logs, or file-and-line references as sources. Set the window to the supplied records, state known gaps, and use supported relationships or known chronology to connect scenes. A static explanation can follow a process, contrast, or dependency without implying a development timeline.

## Choose history audit vs. product/architecture design mode

- **`mode: "history"` (development audit, default)**:
  - Find a change a reader can inspect across revisions. Compare the earlier state or problem with the selected revision and show how far verification reaches.
  - Give the closed cuts a connected sequence: problem/before-state → decisive change → observed result or verification boundary. Never ship a disconnected list of present-tense rules with zero before-state.
  - Use merged diffs for code changes, test runs at that revision for check claims, and runtime records for live behavior. Record missing or conflicting evidence explicitly as `unknown`.
- **`mode: "design"` (product, system, or TLA+ architecture)**:
  - Do not fabricate commit drama when the user asks how a system is designed. Map components, state transitions, invariants, data boundaries, and tradeoffs at a pinned `HEAD`.
  - Cite `HEAD:<path>#L<first>-L<last>` (verified against `--repository`) and use structural leg kinds (`calls`, `reads`, `writes`, `depends_on`, `guards`, `contrast`, `tradeoff`, `composes`, `triggers`, `implements`, `routes_to`).
- **Two-axis depth contract**: declare `depthProfile` (`shallow` | `asymmetric` | `deep`) and `leafGrain` (the stopping abstraction unit, e.g. `"module & design shift"` for full-repo maps, `"state & invariant"` for TLA+ specs, `"branch condition & DB slot"` for PR bug audits).
- **Strict pin boundary**: when working on a local pinned checkout or SHA, ground every claim strictly inside that local repository. Never fetch external live CI/Actions runs or live remote PR status outside the pin unless explicitly asked; cite workflow files as static config and mark unverified live runs or deployments as `unknown`.
- **Whole-repo inventory & honest `coverage.omitted`**: before finalizing `metro-draft.json`, inventory the repo’s major axes (`README` overview/team/runtime/license, core data/architecture layers, security/credentials/PII rules, tests/CI, and in `history` mode `git rev-list --count` + `git shortlog -sn` contributor summary without guessing whether two author strings are the same person). Either cover each major axis in a cut or list it explicitly in `coverage.omitted` (never hide omitted subsystems behind a vague "minor edits" note).
- **One canonical name & one source ID per span**: keep one consistent title per station across its main cut and any transfer links, and reuse one source ID instead of duplicating overlapping excerpts of the same lines.
- **100% Metro preservation**: every route `question`, typed `leg`, shared transfer station, `claim`, `unknown`, and `coverage` note (`window`, `examined`, `gap`, `omitted`) is carried verbatim into the built reader and verified by `check_invariants.py`.

## Draft contract

Use `examples/metro-draft.json` in the distribution as a worked example. The top-level object has these fields:

| Field | Shape |
| --- | --- |
| `repository` | Readable repository or snapshot name |
| `events` | ID-keyed station objects with `title`, `summary` and `evidence`. Optional fields include `label`, `detail`, ISO 8601 `time` with a UTC offset, `unknown`, `primaryRoute` and `claims`. |
| `routes` | Ordered array of `{id, title, question, stops, legs}`. Each stop appears once per route. The route has one leg per adjacent pair, in order. |
| `sources` | ID-keyed records with `kind`, `label`, `locator`, and a short `excerpt`. Use an optional `url` where the record has a useful permalink. |
| `claims` | Optional ID-keyed records with `level` (`observed` or `narrated`), `text`, `evidence`, and optional supporting `claims`. Attach them to their stations. |
| `entry` | Optional start station ID. Defaults to the first stop of the first route. |
| `window`, `coverage` | Optional objects recording the selected time or revision range, observations examined, known gaps, and why material was omitted. Include them for editions with known scope limits. |
| `revision` | Optional object identifying the observed revision. A supplied Git index provides `head`, `baseExclusive`, and `shallow`. |

Use stable ASCII slug IDs for routes and stations. A leg is `{from, to, kind, evidence}` and may have a `question` for the next stop.

### Source kinds and locators

| Kind | Locator | Checked |
| --- | --- | --- |
| `git` | `<commit>`, `<commit>:<path>` or `<commit>:<path>#L<first>-L<last>`. `<commit>` is the full ID or an abbreviation of at least 7 hex digits; a `git:` prefix is accepted. | With `--git-index`, the commit must be in the index. A path needs `--repository` and must name a file, and a line range must fit it, in that commit. |
| any other kind, such as `issue`, `pr`, `review`, `release`, `test` or `patch` | A short stable reference such as `issues/1` | A locator that looks like a commit ID is checked as above whatever its kind. A `url` must be an `http` or `https` URL with a host. |

With a Git index, an abbreviated ID becomes the full ID when exactly one indexed commit starts with it; otherwise it is refused. A locator with a path needs `prepare --repository <checkout>`, the checkout the index was read from, and is refused without it. In `design` mode (or snapshot verification), `HEAD:<path>#L<first>-L<last>` is also verified against `--repository`. When a locator gives `#L<first>-L<last>`, the compiler verifies `excerpt` strictly inside those cited lines (an excerpt found only on another line is rejected, not verified). The compiler compares a commit source's `excerpt` with the commit message, and with the diff and the named file when the repository is given. Set `excerptTruncated: true` when the excerpt ends early; a trailing `...` or `…` is then ignored. The compiler reports every source problem at once. Checked commit sources are marked `verified`. Links are not compared with their hosts yet, so the reader labels every source link as not checked against the host. Keep source excerpts as recorded, with English editorial prose around them when the source uses another language.

## Edit routes

- Give each route a reader question with an answer that can be traced through the stops. Merge records of the same consequential event into one station. Keep their separate locators in the evidence list.
- Use the same station ID for a shared event. The compiler derives route membership and transfer records. Use `primaryRoute` only when the story has a clear home for a shared event.
- Classify each leg with evidence for the relationship. Use `fixes`, `reverts`, `reapplies`, `tested_by`, `published_in`, or another specific kind only when a record supports it. Use `chronology` for strictly increasing known times with no stronger established link. A snapshot can use a kind outside the table, such as `calls`, with code evidence.
- Spell leg kinds with underscores. A hyphenated spelling such as `git-parent` names the same kind. `prepare` warns about a kind outside the table below and places it as `development` in time order.
- Quote an observation or say who reported it. Reserve ship, release, and outcome language for the corresponding records. Use `unknown` for a specific unresolved fact. Give every event and every edge their own traceable support.
- Put distinct changes on distinct stations. Use a short label and summary, with longer context or evidence at the deeper cut. Keep all selected sources reachable through an event, a leg, or a claim. Preserve important omissions as coverage notes.

### Leg kinds

The role decides the narrative purpose of the cut a leg leads into and its weight. A turn kind adds 2 to the weight of each event it touches, and an ending kind adds 1 to the event it leaves. A time-order link places the two stops in time order. A same-surface link ties them to one surface.

| Kind | Role | Link |
|---|---|---|
| `reverts` | turn | same surface |
| `reapplies` | turn | same surface |
| `fixes` | turn | same surface |
| `proposes_to_fix` | turn | same surface |
| `review_dismissed` | turn | same surface |
| `addressed_by` | turn | same surface |
| `published_in` | ending | time order |
| `tested_change_published` | ending | time order |
| `merge_commit` | ending | same surface |
| `included_in_merged_pr` | ending | same surface |
| `alternative` | aside | same surface |
| `cross_reference` | aside | time order |
| `chronology` | development | time order |
| `followup` | development | time order |
| `same_surface` | development | same surface |
| `ported_to` | development | same surface |
| `audits` | development | same surface |
| `tested_by` | development | same surface |
| `git_parent` | development | time order |
| `pr_commit` | development | same surface |
| `reviewed_revision` | development | same surface |
| `ref_beforeCommit` | development | time order |
| `ref_afterCommit` | development | time order |
| `thread_event` | development | time order |

The placement plan assigns a home to each fact and uses links for other appearances. In `nodes`, `children` gives reading order, `role` gives the narrative purpose, `grade` gives priority, and `budget` gives text limits. `positions` maps each fact ID to the cut and slot that owns it. Evidence cards and unknowns appear under their parent event. A route with a tight depth budget may put several stations in a scene's rows. Check `report.collapsedAtCap` and `report.unplaced` before describing coverage.

An optional placement editorial file can group routes into chapters or tune supported judgments. See [the editorial schema](../assets/metro-placement-editorial.schema.json). Pass it to `prepare --editorial` and retain it with the edition. Specify chapters when they convey an actual story; the planner can group routes without them.
