# Evidence and metro drafting

## Collect

- **Local Git checkout.** Pin the full head commit and an exclusive base when there is a requested range. For an unspecified large history, use a recent, coherent first-parent window and record the boundary and selection. `index_git.py` lists all reachable commits inside the chosen range, including side-branch commits, plus the first-parent order. Inspect relevant patches, paths and tests at the pinned commits before describing effects. Record shallow histories and the difference between available records and the subset read in depth.
- **Hosted repository.** Use the available read-only repository client. Pin the revision, then inspect relevant pull requests, issues, reviews, checks, and releases where accessible. Match a check to the SHA it exercised. Match a tag or published release to its included tree. Record which record types were accessible and where queries were bounded. If useful, fetch the selected repository into an isolated temporary checkout to index its Git history.
- **Source snapshot.** Read the relevant implementation, tests and documents. Cite files and line ranges. Describe the state or execution flow visible in the snapshot. Leave chronology, authorship and outcomes open when the snapshot lacks that evidence.

```sh
python3 "$skill/scripts/index_git.py" "$repository" --head "$head" --base "$base" --out "$edition/git-index.json"
```

Omit `--base` to index all available ancestry of the selected head. Repeat `--pathspec` to restrict a window to selected paths. Record those paths in `window` so readers can interpret the counts. Git applies path-based history simplification to both the full and first-parent walks. Set `skill` to the path that contains `SKILL.md`.

Use the index’s `summary` to orient the audit. Its span gives the first and last records in reverse topological order with their author dates. Each author label has exact commit and merge counts. The five leading path prefixes count commits touching each directory (up to two levels) or root file. Merge paths describe the change against the first parent. Subject prefixes and the bounded milestone list help locate revisions to inspect. The list uses author-time order, gives merges priority and samples across the window when more than 80 entries qualify. Check the underlying revisions before attributing implementation work or explaining why a change happened.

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
- **One canonical name & one source ID per span**: keep one consistent title per station across its main cut and any transfer links, and reuse one source ID instead of duplicating overlapping excerpts of the same lines.
- **Avoid commit-bucket stations**: one station represents one cohesive change, milestone, or mechanism—never pack 5–12 unrelated commits by different authors behind a single caption just to keep every SHA on the page. Account for skipped or peripheral commits honestly in `coverage.omitted` (or attach related supporting commits in evidence cards) and check every commit or PR number against `git show --stat` before naming it.
- **One label per component in artwork**: give each store, service or component one short label and draw it with that label at every level. Never rename the same box between a parent cut and its children.
- **100% Metro preservation**: every route `question`, typed `leg`, shared transfer station, `claim`, `unknown`, and `coverage` note (`window`, `examined`, `gap`, `omitted`) is carried verbatim into the built reader and verified by `check_invariants.py`.

### Whole-repository audit (investigation & evidence checklist)

Use the questions below to make sure your research does not miss major facts—**do not turn this checklist into disconnected story cuts.** Keep the comic’s story cuts focused on coherent reader questions and concrete product/system arcs; place supporting author tallies, exhaustive config/limit tables, security boundary details, and CI/deployment records in `detail`, `claims`, and `sources` (the evidence dialog) or in `coverage.omitted` when peripheral. Use one canonical spelling for each route and subsystem and exact verified Git author labels in source-card titles and attributions. Record specific unresolved facts in `unknown`.

For a **history audit**, check these questions against the selected window and its pinned head.

1. How does the README at the head describe the product, team, intended use and runtime stack?
2. Where does the window begin and end? Give its revision and date boundaries, total commits, first-parent count and merge count. Account for every exact author label with its count and a sourced description of the subsystems touched and the role of merges. Inspect patches for the work attributed to each label.
3. Which revisions changed architecture, storage or backend ownership? Trace the earlier arrangement, intermediate steps and dates through integration into the main line.
4. How did the core mechanisms evolve? Trace provider and fallback order, changes in defaults, numeric limits and major jumps in content or feature coverage. Put each number beside the operation and revision it governs.
5. Which routes enforce access control, credential handling and rules for personal data? Compare comments and documentation with the actual handlers and checks at the head. Cite both sides of any stale instruction and identify the behavior the code supports.
6. When did CI first appear, which checks run, and what triggers deployment? Cite workflow revisions and triggers. State separately which local checks, hosted runs and production outcomes the records verify.

For a **design audit**, answer these questions at the pinned snapshot wherever the relevant mechanism exists.

1. Who uses the product and for what purpose? Inventory the core runtime stack, dependencies, build or zero-build setup, supported platform/language versions, and CI test matrix.
2. Which modules and files own each architectural layer? When the repository documents an architecture or module table, verify its full extent against the actual implementation.
3. Which public interfaces, APIs, or commands read state, mutate state, or launch asynchronous work? Trace representative flows through entrypoints, status/error contracts, and queuing or orchestration.
4. What core domain states, transitions, and compatibility or legacy paths exist? Note key interpretation boundaries, sample/fixture scope, and repository-level constraints (such as missing docs, disclaimers, or licensing notes) that govern what readers can safely conclude.
5. Record concrete numeric bounds, caps, defaults, and fallback or ranking orders in core processing, retrieval, or rendering/layout logic.
6. Trace authentication, credential lookup/storage, and data-exposure boundaries (what stays local vs what leaves the process or crosses a network boundary). Compare comments and docs against actual handlers and flag any stale or contradictory instructions. Name secondary endpoints and peripheral subsystems outside the cuts and cards in `coverage.omitted`.

## Draft contract

Use `examples/metro-draft.json` in the distribution as a worked example. The top-level object has these fields:

| Field | Shape |
| --- | --- |
| `repository` | Readable repository or snapshot name |
| `events` | ID-keyed station objects with `title`, `summary` and `evidence`. Optional fields include `label`, `detail`, ISO 8601 `time` with a UTC offset, `unknown`, `primaryRoute` and `claims`. |
| `routes` | Ordered array of `{id, title, question, stops, legs}`. Each stop appears once per route. The route has one leg per adjacent pair, in order. |
| `sources` | ID-keyed records with `kind`, `label`, `locator`, and a short `excerpt`. Use an optional `url` where the record has a useful permalink. |
| `claims` | Optional ID-keyed records with `level` (`observed` or `narrated`), `text`, `evidence`, and optional supporting `claims`. Attach them to their stations. |
| `mode`, `depthProfile`, `leafGrain` | Optional. `mode` is `history` (default) or `design`; `depthProfile` is `shallow`, `asymmetric` or `deep`; `leafGrain` names the finest detail a leaf cut shows. |
| `questions` | Optional array of `{cut, question}`, with optional `facts`, giving a cut such as `cut:event:<id>` the question it opens on. |
| `entry` | Optional start station ID. Defaults to the first stop of the first route. |
| `window`, `coverage` | Optional objects recording the selected time or revision range, observations examined, known gaps, and why material was omitted. Include them for editions with known scope limits. Given a coverage object, preparation fills a missing `commitCount` from the selected Git index or, with only a repository, the history reachable from its current HEAD. |
| `revision` | Optional object identifying the observed revision. A supplied Git index provides `head`, `baseExclusive`, and `shallow`. |

Use stable ASCII slug IDs for routes and stations. A leg is `{from, to, kind, evidence}` and may have a `question` for the next stop.

### Source kinds and locators

| Kind | Locator | Checked |
| --- | --- | --- |
| `git` | `<commit>`, `<commit>:<path>` or `<commit>:<path>#L<first>-L<last>`. `<commit>` is the full ID or an abbreviation of at least 7 hex digits; a `git:` prefix is accepted. In `design` mode with `--repository`, `<commit>` may be `HEAD`, pinned to the checkout's current commit. | With `--git-index`, the commit must be in the index. A path needs `--repository` and must name a file, and a line range must fit it, in that commit. The `excerpt` of a line-range source must appear in those lines. |
| any other kind, such as `issue`, `pr`, `review`, `release`, `test` or `patch` | A short stable reference such as `issues/1` | A locator that looks like a commit ID is checked as above whatever its kind. A `url` must be an `http` or `https` URL with a host. |

With a Git index, an abbreviated ID becomes the full ID when exactly one indexed commit starts with it; otherwise it is refused. A locator with a path needs `prepare --repository <checkout>`, the checkout the index was read from, and is refused without it. In `design` mode (or snapshot verification), `HEAD:<path>#L<first>-L<last>` is also verified against `--repository`. When a locator gives `#L<first>-L<last>`, the compiler verifies `excerpt` strictly inside those cited lines (an excerpt found only on another line is rejected, not verified). The compiler compares a commit source's `excerpt` with the commit message, and with the diff and the named file when the repository is given. Set `excerptTruncated: true` when the excerpt ends early; a trailing `...` or `…` is then ignored. The compiler reports every source problem at once. Checked commit sources are marked `verified`. Links are not compared with their hosts yet, so the reader labels every source link as not checked against the host. Keep source excerpts as recorded, with English editorial prose around them when the source uses another language.

## Edit routes

- **Group routes by causal or subsystem story arc, never by calendar bucket.** Give each route a reader question with an answer that builds step-by-step across its stops (problem → change → consequence, or one cohesive mechanism). Never sweep unrelated commits into a date-bucket grab-bag route (such as `"Late October"`, `"Week 2"`, or `"Misc beta fixes"`) chained only by bare `chronology` legs; move each change onto the thematic/subsystem route it belongs to, connect stops with real relationships (`fixes`, `followup`, `same_surface`, `reverts`, `tested_by`, `merge_commit`, `included_in_merged_pr`, or structural design edges), or document minor peripheral commits in `coverage.omitted` with a clear reason. Merge records of the same consequential event into one station and keep their separate locators in the evidence list.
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
