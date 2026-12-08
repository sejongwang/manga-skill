"""Write a deterministic index of a bounded local Git history for editorial research."""

import argparse
import json
import os
import re
import subprocess
import tempfile
from collections import Counter, defaultdict
from itertools import islice, takewhile
from pathlib import Path


PREFIX = re.compile(r"^(?:\[([\w.-]+)\]|([\w.-]+)(?:\([^)]*\))?!?:)")
ACTION = re.compile(r"^(add|implement|introduce|merge|feat(?:ure)?|fix|ci|remove|refactor|revert)\b", re.I)
HIGH_SIGNAL_PATH = re.compile(
    r"(?:^|/)(?:readme[^/]*|licen[cs]e[^/]*|[^/]*\.rules|[^/]+\.(?:sql|sqlite3?|db)|"
    r"(?:databases?|db|migrations?|schemas?|config|settings)(?:[./_-]|$)|"
    r"[^/]*[.-]config\.|tsconfig\.|pyproject\.toml$|\.github/workflows/)", re.I)
MILESTONE_LIMIT = 80


def log_entries(stream):
    """Each -z header starts with an empty field. Git separates its first path with one newline."""
    if not stream:
        return
    fields = iter(stream.removesuffix(b"\0").decode("utf-8", errors="replace").split("\0"))
    if next(fields) != "":
        raise ValueError("Git returned an incomplete record.")
    for sha in fields:
        parents, authored, committed, author, subject, body, epoch = islice(fields, 7)
        record = {"id": f"git:{sha}", "locator": sha, "parents": parents.split(),
                  "authorDate": authored, "committerDate": committed,
                  "author": author, "subject": subject, "body": body}
        paths = list(takewhile(bool, fields))
        if paths:
            paths[0] = paths[0].removeprefix("\n")
        yield record, int(epoch), paths


def spread(rows, limit):
    """Sample across the entire ordered window, with both endpoints when space permits."""
    if len(rows) <= limit:
        return rows
    if limit <= 1:
        return rows[:limit]
    return [rows[i * (len(rows) - 1) // (limit - 1)] for i in range(limit)]


def top_five(counts):
    return sorted(counts, key=lambda name: (-counts[name], name))[:5]


def subject_prefix(subject):
    prefix = PREFIX.match(subject)
    if prefix:
        return (prefix[1] or prefix[2]).casefold()
    action = ACTION.match(subject)
    return action[0].casefold() if action else ""


def audit(stream, primary):
    commits, merges = Counter(), Counter()
    paths_by_author, prefixes_by_author = defaultdict(Counter), defaultdict(Counter)
    trunk = set(primary)
    records, milestones = [], []
    for record, epoch, paths in log_entries(stream):
        records.append(record)
        author, subject, sha = record["author"], record["subject"], record["locator"]
        merge = len(record["parents"]) >= 2
        commits[author] += 1
        merges[author] += int(merge)
        # Count commits touching each directory prefix (or root file), including a merge's first-parent diff.
        prefixes = {"/".join(path.split("/")[:-1][:2]) or path for path in paths}
        paths_by_author[author].update(prefixes)
        prefix = subject_prefix(subject)
        if prefix:
            prefixes_by_author[author][prefix] += 1
        if merge or (sha in trunk and (ACTION.fullmatch(prefix) or any(HIGH_SIGNAL_PATH.search(path) for path in paths))):
            milestones.append((epoch, {"sha": sha[:12], "date": record["authorDate"], "author": author,
                                       "merge": merge, "subject": subject}))

    milestones.sort(key=lambda pair: pair[0])  # Retain topological order for equal author timestamps.
    if len(milestones) > MILESTONE_LIMIT:
        merge_indices = [i for i, (_, row) in enumerate(milestones) if row["merge"]]
        other_indices = [i for i, (_, row) in enumerate(milestones) if not row["merge"]]
        kept_merges = spread(merge_indices, MILESTONE_LIMIT)
        selected = kept_merges + spread(other_indices, MILESTONE_LIMIT - len(kept_merges))
        milestones = [milestones[i] for i in sorted(selected)]
    merge_count = sum(merges.values())
    authors = [{"author": name, "commits": commits[name], "mergeCommits": merges[name],
                "topPaths": top_five(paths_by_author[name]), "subjectPrefixes": top_five(prefixes_by_author[name])}
               for name in sorted(commits, key=lambda name: (-commits[name], name))]
    span = None
    if records:
        first, last = records[0], records[-1]
        span = {"firstSha": first["locator"], "firstDate": first["authorDate"],
                "lastSha": last["locator"], "lastDate": last["authorDate"]}
    return records, {"totalCommits": len(records), "firstParentCommits": len(primary), "mergeCommits": merge_count,
                     "nonMergeCommits": len(records) - merge_count, "span": span, "authors": authors,
                     "milestones": [row for _, row in milestones]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--head", required=True)
    parser.add_argument("--base", help="Exclusive ancestor of --head")
    parser.add_argument("--pathspec", action="append", default=[], help="Limit history to this Git pathspec (repeatable)")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    def git(*command, input=None):
        return subprocess.check_output(["git", "-C", str(args.repository), *command], input=input)

    def commit(ref):
        return git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip()

    try:
        head = commit(args.head)
        base = commit(args.base) if args.base else None
        if base and git("merge-base", head, base).decode().strip() != base:
            parser.error("The exclusive base must be an ancestor of the selected head.")
        span = f"{base}..{head}" if base else head
        revisions = ["--reverse", "--topo-order", span]
        selected = None
        if args.pathspec:
            # Asking Git for merge diffs changes its path-limited walk. Select the ordinary path history first.
            selected = git("rev-list", *revisions, "--", *args.pathspec)
            revisions = ["--no-walk=unsorted", "--stdin"]
        stream = b""
        if selected != b"":
            stream = git("log", "--no-show-signature", "-z", "--root", "--name-only", "--no-renames",
                         "--no-ext-diff", "--no-textconv", "--diff-merges=first-parent",
                         "--format=%x00%H%x00%P%x00%aI%x00%cI%x00%an%x00%s%x00%b%x00%at",
                         *revisions, "--", *args.pathspec, input=selected)
        shallow = git("rev-parse", "--is-shallow-repository").strip() == b"true"
        primary = git("rev-list", "--first-parent", "--reverse", span, "--", *args.pathspec).decode().splitlines()
    except (OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Could not read the selected Git range: {error}\n")

    records, summary = audit(stream, primary)
    index = {"head": head, "baseExclusive": base, "shallow": shallow, "firstParent": primary,
             "records": records, "summary": summary}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=args.out.parent, encoding="utf-8", newline="\n", delete=False) as handle:
        json.dump(index, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(handle.name, args.out)


if __name__ == "__main__":
    main()
