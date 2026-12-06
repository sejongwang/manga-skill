"""Compile sourced editorial notes into a logical development metro."""

import re
from datetime import datetime

from comic_lib import instant

SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]*")
ROUTE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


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


def catalog(draft, git_index):
    rows = identified(draft.get("sources"), "sources")
    seen = {entry["locator"] for entry in git_index["records"]} if git_index is not None else None
    sources = {}
    for key, row in rows.items():
        at = f"sources.{key}"
        src = select(row, ("kind", "label", "locator", "excerpt", "url", "excerptTruncated"))
        for field in ("kind", "label", "locator", "excerpt"):
            word(src.get(field), f"{at}.{field}")
        if seen is not None and src["kind"] == "git":
            sha = src["locator"].partition(":")[0]
            require(sha in seen, f"{at}.locator is outside the Git index: {sha}")
        sources[key] = src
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


def compile_metro(draft, git_index=None):
    record(draft, "The metro draft")
    if git_index is not None:
        record(git_index, "The Git index")
    repository = word(draft.get("repository"), "repository")
    sources = catalog(draft, git_index)
    claims = compile_claims(draft, sources)
    events = compile_events(draft, sources, claims)
    routes = compile_routes(draft, events, sources)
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
    metro = dict(schemaVersion=1, repository=repository, entry=entry, events=events,
                 routes=routes, transfers=transfers, sources=sources)
    if claims:
        metro["claims"] = claims
    if git_index is not None:
        metro["revision"] = select(git_index, ("head", "baseExclusive", "shallow"))
    elif "revision" in draft:
        metro["revision"] = record(draft["revision"], "revision")
    for name in ("window", "coverage"):
        if name in draft:
            metro[name] = record(draft[name], name)
    return metro
