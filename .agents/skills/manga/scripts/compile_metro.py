"""Compile sourced editorial notes into a logical development metro."""

import re
import subprocess
from datetime import datetime
from urllib.parse import urlsplit

from comic_lib import instant

SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]*")
ROUTE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# Snapshot sources may also point to HEAD, which is pinned to a commit during compilation.
COMMIT_LOCATOR = re.compile(r"(?:git:)?(HEAD|[0-9A-Fa-f]{7,64})(?::(.+))?")
LINE_RANGE = re.compile(r"(.+)#L(\d+)(?:-L(\d+))?")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def record(value, at):
    require(isinstance(value, dict), f"{at} must be an object")
    return value


def word(value, at):
    require(isinstance(value, str) and value.strip(), f"{at} must be nonempty text")
    return value


def items(value, at, *, nonempty=False):
    require(isinstance(value, list), f"{at} must be an array")
    require(not nonempty or value, f"{at} must contain at least one item")
    return value


def identified(value, at, pattern=SAFE_ID):
    rows = record(value, at)
    for key, row in rows.items():
        require(pattern.fullmatch(key), f"{at} has an invalid ID: {key!r}")
        require(record(row, f"{at}.{key}").get("id", key) == key, f"{at}.{key} has a conflicting ID")
    return rows


def refs(value, available, at, *, nonempty=False):
    result = items(value, at, nonempty=nonempty)
    for key in result:
        require(isinstance(key, str) and key in available, f"{at} refers to unknown ID {key!r}")
    require(len(set(result)) == len(result), f"{at} contains duplicate IDs")
    return result


def select(row, fields):
    return {key: row[key] for key in fields if key in row}


def timestamp(value, at):
    if value is None:
        return
    word(value, at)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"{at} must be an ISO 8601 timestamp with an offset") from error
    require(parsed.tzinfo is not None, f"{at} must include a UTC offset")


def flat(text):
    return " ".join(text.split())


class GitSources:
    """Checks commit locators against a Git index and, when given, the repository the index was read from."""

    def __init__(self, git_index, repository):
        self.indexed = git_index is not None
        self.records = {entry["locator"].lower(): entry for entry in (git_index or {}).get("records", [])}
        self.repository = repository
        self.snapshot_head = None
        self.problem = None
        if repository is not None and git_index and git_index.get("head"):
            try:
                self.git("cat-file", "-e", f"{git_index['head']}^{{commit}}")
            except OSError as error:
                self.problem = f"--repository: Git could not run: {error}"
            except subprocess.CalledProcessError as error:
                said = error.stderr.decode("utf-8", "replace").strip().splitlines()
                self.problem = (f"--repository {repository} does not contain the Git index head {git_index['head']}"
                                + (f" (git: {said[0]})" if said else ""))

    def git(self, *command):
        return subprocess.run(["git", "-C", str(self.repository), *command], capture_output=True, check=True).stdout

    def resolve(self, prefix):
        """(full commit ID, None) or (None, why not) for a full or abbreviated ID."""
        if prefix == "HEAD" or not self.indexed:
            try:
                if prefix == "HEAD" and self.snapshot_head:
                    sha = self.snapshot_head
                else:
                    sha = self.git("rev-parse", "--verify", f"{prefix}^{{commit}}").decode().strip()
                    if prefix == "HEAD":
                        self.snapshot_head = sha
            except (OSError, subprocess.CalledProcessError):
                return None, f"cannot resolve commit {prefix} in --repository"
            if not self.indexed:
                return sha, None
            prefix = sha
        prefix = prefix.lower()
        if prefix in self.records:
            return prefix, None
        matches = [sha for sha in self.records if sha.startswith(prefix)]
        if len(matches) == 1 and len(prefix) < len(matches[0]):
            return matches[0], None
        if matches:
            return None, f"{prefix} matches {len(matches)} commits in the Git index; give more digits"
        return None, f"is outside the Git index: {prefix}"

    def path_problem(self, sha, target, excerpt):
        """None when the commit has the file and the line range, else why not."""
        lines = LINE_RANGE.fullmatch(target)
        path = lines[1] if lines else target
        if self.repository is None:
            return f"names the path {path}, but no repository is available to check it; pass prepare --repository"
        if self.problem:
            return f"names the path {path}, which cannot be checked without a valid --repository"
        try:
            kind = self.git("cat-file", "-t", f"{sha}:{path}").decode().strip()
        except (OSError, subprocess.CalledProcessError):
            return f"names {path}, which commit {sha[:12]} does not contain"
        if kind != "blob":
            return f"names {path}, which is a {kind}, not a file, in commit {sha[:12]}"
        if lines:
            first, last = int(lines[2]), int(lines[3] or lines[2])
            try:
                content = self.git("cat-file", "-p", f"{sha}:{path}").split(b"\n")
            except (OSError, subprocess.CalledProcessError):
                return f"names {path}, which could not be read at commit {sha[:12]}"
            if content[-1] == b"":
                content.pop()
            count = len(content)
            if not 1 <= first <= last <= count:
                return f"names lines {first}-{last} of {path}, which has {count} lines at commit {sha[:12]}"
            cited = b"\n".join(content[first - 1:last]).decode("utf-8", "replace")
            if not excerpt or excerpt not in flat(cited):
                return f"excerpt does not appear in the cited lines {first}-{last} of {path} at commit {sha[:12]}"
        return None

    def excerpt_found(self, sha, target, wanted):
        """Whether the excerpt appears in the commit message, its diff or the named file. Diff and file need the
        repository."""
        entry = self.records.get(sha, {})
        texts = [entry.get("subject", "") + "\n" + entry.get("body", "")]
        if self.repository is not None and not self.problem:
            try:
                texts.append(self.git("show", "--format=%B", "--no-color", "--no-ext-diff", "--no-textconv", sha).decode("utf-8", "replace"))
                if target:
                    path = (LINE_RANGE.fullmatch(target) or [None, target])[1]
                    texts.append(self.git("cat-file", "-p", f"{sha}:{path}").decode("utf-8", "replace"))
            except (OSError, subprocess.CalledProcessError):
                pass
        return bool(wanted) and any(wanted in flat(text) for text in texts)


def check_url(src, at, problems):
    url = src.get("url")
    if url is None:
        return
    try:
        parsed = urlsplit(url) if isinstance(url, str) else None
        good = parsed is not None and parsed.scheme in ("http", "https") and bool(parsed.hostname)
    except ValueError:
        good = False
    if not good:
        problems.append(f"{at}.url must be an http or https URL with a host")


def catalog(draft, git_index, repository=None, problems=None, warnings=None):
    """Collect source errors, including mismatched line citations, and warnings for unranged excerpts.

    With a Git index, every locator that looks like a commit ID is checked whatever its kind. An abbreviated ID
    becomes the full ID when exactly one indexed commit has it; a `:path` must exist in that commit and a
    `:path#Lm-Ln` line range must contain the excerpt. A snapshot can instead resolve against the repository."""
    problems = [] if problems is None else problems
    warnings = [] if warnings is None else warnings
    rows = identified(draft.get("sources"), "sources")
    git = GitSources(git_index, repository) if git_index is not None or repository is not None else None
    if git is not None and git.problem:
        problems.append(git.problem)
    sources = {}
    for key, row in rows.items():
        at = f"sources.{key}"
        src = select(row, ("kind", "label", "locator", "excerpt", "url", "excerptTruncated"))
        sources[key] = src
        try:
            for field in ("kind", "label", "locator", "excerpt"):
                word(src.get(field), f"{at}.{field}")
        except ValueError as error:
            problems.append(str(error))
            continue
        check_url(src, at, problems)
        commit = COMMIT_LOCATOR.fullmatch(src["locator"].strip())
        ranged = commit and commit[2] and LINE_RANGE.fullmatch(commit[2])
        if git is None:
            if ranged:
                problems.append(f"{at}.locator needs --repository to verify the cited lines")
            continue
        if commit is None:
            if src["kind"] == "git":
                problems.append(f"{at}.locator must be a commit ID, optionally followed by :path")
            continue
        if commit[1] == "HEAD" and (draft.get("mode") != "design" or repository is None):
            problems.append(f"{at}.locator HEAD requires design mode and --repository")
            continue
        sha, why = git.resolve(commit[1])
        if sha is None:
            problems.append(f"{at}.locator {why}")
            continue
        target = commit[2]
        excerpt = flat(src["excerpt"])
        if src.get("excerptTruncated") is True:
            excerpt = flat(excerpt.rstrip(".…"))
        why = git.path_problem(sha, target, excerpt) if target else None
        if why:
            if ranged:
                src["verified"] = False
            problems.append(f"{at}.locator {why}")
            continue
        src["locator"] = f"{sha}:{target}" if target else sha
        src["verified"] = True
        if not ranged and not git.excerpt_found(sha, target, excerpt):
            where = "message, diff or file" if repository is not None and not git.problem else "message (pass a valid prepare --repository to check the diff)"
            warnings.append(f"{at}.excerpt does not appear in commit {sha[:12]}'s {where}")
    return sources


def compile_claims(draft, sources):
    rows = identified(draft.get("claims", {}), "claims")
    claims = {}
    for key, row in rows.items():
        at = f"claims.{key}"
        require(row.get("level") in ("observed", "narrated"), f"{at}.level must be observed or narrated")
        word(row.get("text"), f"{at}.text")
        refs(row.get("evidence"), sources, f"{at}.evidence", nonempty=True)
        refs(row.get("claims", []), rows, f"{at}.claims")
        claims[key] = select(row, ("level", "text", "evidence", "claims"))
    return claims


def compile_events(draft, sources, claims):
    rows = identified(draft.get("events"), "events", ROUTE_ID)
    require(rows, "events must contain at least one station")
    events = {}
    for key, row in rows.items():
        at = f"events.{key}"
        for field in ("title", "summary"):
            word(row.get(field), f"{at}.{field}")
        for field in ("label", "detail", "unknown", "primaryRoute"):
            if row.get(field) is not None:
                word(row[field], f"{at}.{field}")
        timestamp(row.get("time"), f"{at}.time")
        refs(row.get("evidence"), sources, f"{at}.evidence", nonempty=True)
        refs(row.get("claims", []), claims, f"{at}.claims")
        fields = ("title", "label", "summary", "detail", "time", "unknown", "evidence", "claims", "primaryRoute")
        events[key] = dict(select(row, fields), id=key, routes=[])
    return events


def compile_routes(draft, events, sources):
    route_ids, routes = set(), []
    for ordinal, row in enumerate(items(draft.get("routes"), "routes", nonempty=True)):
        row = record(row, f"routes[{ordinal}]")
        key = word(row.get("id"), f"routes[{ordinal}].id")
        require(ROUTE_ID.fullmatch(key) and key not in route_ids, f"Invalid or duplicate route ID: {key!r}")
        route_ids.add(key)
        at = f"routes.{key}"
        for field in ("title", "question"):
            word(row.get(field), f"{at}.{field}")
        stops = refs(row.get("stops"), events, f"{at}.stops", nonempty=True)
        raw_legs = items(row.get("legs", []), f"{at}.legs")
        require(len(raw_legs) == len(stops) - 1, f"{at} needs one leg per pair of neighboring stops")
        legs = []
        for start, end, leg in zip(stops, stops[1:], raw_legs):
            edge = f"{at}: {start} to {end}"
            leg = record(leg, edge)
            require((leg.get("from"), leg.get("to")) == (start, end), f"{edge} must follow stop order")
            kind = word(leg.get("kind"), f"{edge}.kind")
            require(ROUTE_ID.fullmatch(kind), f"{edge}.kind has an invalid value")
            refs(leg.get("evidence"), sources, f"{edge}.evidence", nonempty=True)
            if kind == "chronology":
                earlier, later = (instant(events[stop].get("time")) for stop in (start, end))
                require(earlier is not None and later is not None and earlier < later,
                        f"{edge} needs strictly increasing known times for chronology")
            if "question" in leg:
                word(leg["question"], f"{edge}.question")
            legs.append(select(leg, ("from", "to", "kind", "evidence", "question")))
        for stop in stops:
            events[stop]["routes"].append(key)
        routes.append(dict(select(row, ("id", "title", "question")), stops=stops, legs=legs))
    return routes


def compile_metro(draft, git_index=None, repository=None, warnings=None):
    """Compile the draft. Every source problem is reported in one ValueError, together with the first problem
    found in the rest of the draft. Unranged excerpt mismatches go to warnings."""
    record(draft, "The metro draft")
    if git_index is not None:
        record(git_index, "The Git index")
    problems = []
    sources = catalog(draft, git_index, repository, problems, warnings)
    try:
        name = word(draft.get("repository"), "repository")
        mode = draft.get("mode", "history")
        require(mode in ("history", "design"), "mode must be history or design")
        if "depthProfile" in draft:
            require(draft["depthProfile"] in ("shallow", "asymmetric", "deep"),
                    "depthProfile must be shallow, asymmetric or deep")
        if "leafGrain" in draft:
            word(draft["leafGrain"], "leafGrain")
        if "questions" in draft:
            for idx, mapping in enumerate(items(draft["questions"], "questions")):
                at = f"questions[{idx}]"
                record(mapping, at)
                word(mapping.get("question"), f"{at}.question")
                word(mapping.get("cut"), f"{at}.cut")
                for fact in items(mapping.get("facts", []), f"{at}.facts"):
                    word(fact, f"{at}.facts")
        claims = compile_claims(draft, sources)
        events = compile_events(draft, sources, claims)
        routes = compile_routes(draft, events, sources)
    except ValueError as error:
        problems.append(str(error))
    if problems:
        raise ValueError("\n".join(problems))
    transfers = {}
    for key, event in events.items():
        memberships = event["routes"]
        require(memberships, f"Station {key} is absent from every route")
        if event.get("primaryRoute") is not None:
            require(event["primaryRoute"] in memberships, f"Station {key} has an unrelated primary route")
        if len(memberships) > 1:
            transfers[key] = {"routes": memberships, "evidence": event["evidence"]}
    entry = draft.get("entry", routes[0]["stops"][0])
    require(isinstance(entry, str) and entry in events, "entry must name a station")
    metro = dict(schemaVersion=1, mode=mode, repository=name, entry=entry, events=events,
                 routes=routes, transfers=transfers, sources=sources)
    metro.update(select(draft, ("depthProfile", "leafGrain", "questions", "unknowns")))
    if claims:
        metro["claims"] = claims
    if git_index is not None:
        metro["revision"] = select(git_index, ("head", "baseExclusive", "shallow"))
    elif "revision" in draft:
        metro["revision"] = record(draft["revision"], "revision")
    if "window" in draft:
        metro["window"] = record(draft["window"], "window")
    if "coverage" in draft:
        metro["coverage"] = grounded_coverage(record(draft["coverage"], "coverage"), git_index, repository)
    return metro


def grounded_coverage(coverage, git_index, repository):
    """The draft's coverage, with a missing or non-positive commit count and the author tally read from Git."""
    coverage = dict(coverage)
    count = coverage.get("commitCount")
    if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
        counted = None
        if git_index is not None and "records" in git_index:
            counted = len(git_index["records"])
        elif git_index is None and repository is not None:
            try:
                counted = int(GitSources(None, repository).git("rev-list", "--count", "HEAD"))
            except (OSError, subprocess.CalledProcessError, ValueError):
                pass
        if counted is not None:
            coverage["commitCount"] = counted
    authors = ((git_index or {}).get("summary") or {}).get("authors") or []
    if authors and "authors" not in coverage:
        coverage["authors"] = [f"{row['author']}: {row['commits']} ({row['mergeCommits']} "
                               f"merge{'' if row['mergeCommits'] == 1 else 's'})" for row in authors]
    return coverage
