"""Compute a placement plan: which fact of a development metro sits in which cut, at what weight and length."""
import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction
from itertools import accumulate
from pathlib import Path
from types import SimpleNamespace

SCHEMA = "manga/metro-placement-plan/v1"
EDITORIAL_SCHEMA = "manga/metro-placement-editorial/v1"
MIN_CHILDREN, MAX_CHILDREN, SCENE_MAX = 2, 4, 4
BUDGETS = {"large": {"head": 20, "body": 64}, "medium": {"head": 15, "body": 40}, "small": {"head": 10, "body": 0}}
LARGE_LEAD, SMALL_GAP = 1.0, 2.0
# An override past this size would overflow the means above it and leave no JSON number to write.
MAX_OVERRIDE = 1e6
ROLE_KINDS = {
    "turn": ("reverts", "reapplies", "fixes", "proposes_to_fix", "review_dismissed", "addressed_by"),
    "ending": ("published_in", "tested_change_published", "merge_commit", "included_in_merged_pr"),
    "aside": ("alternative", "cross_reference"),
    "development": ("chronology", "followup", "same_surface", "ported_to", "audits", "tested_by", "git_parent",
                    "pr_commit", "reviewed_revision", "ref_beforeCommit", "ref_afterCommit", "thread_event"),
}
SEQUENCE_KINDS = ("chronology", "followup", "published_in", "tested_change_published", "git_parent",
                  "cross_reference", "ref_beforeCommit", "ref_afterCommit", "thread_event")
LEG_KINDS = {kind: {"role": role, "link": "sequence" if kind in SEQUENCE_KINDS else "surface"}
             for role, kinds in ROLE_KINDS.items() for kind in kinds}
DESIGN_LEG_KINDS = {
    "calls": {"role": "development", "link": "surface"},
    "reads": {"role": "development", "link": "surface"},
    "writes": {"role": "development", "link": "surface"},
    "depends_on": {"role": "development", "link": "surface"},
    "composes": {"role": "development", "link": "surface"},
    "triggers": {"role": "development", "link": "surface"},
    "implements": {"role": "development", "link": "surface"},
    "routes_to": {"role": "development", "link": "surface"},
    "guards": {"role": "turn", "link": "surface"},
    "contrast": {"role": "aside", "link": "surface"},
    "tradeoff": {"role": "aside", "link": "surface"},
}
UNMAPPED = {"role": "development", "link": "sequence"}
ROLE_ORDER = ("aside", "turn", "ending", "development")
ROLE_VALUES = ("intro", "development", "turn", "ending", "aside")
CRITERIA = ("shared-event", "same-surface")
EVENT_FIELDS = ("title", "summary", "detail", "unknown")
FORMULA = ("sum of the terms the input can supply: observed = log2(1 + observed claims the event reaches); "
           "primary = log2(1 + manuscript.byEvent fragments with role primary); turn = 2 when a touching leg has a "
           "turn kind; published = 1 when an outgoing leg has an ending kind; "
           "local = log2((1 + touching legs) / routes through the event)")


def canonical_kind(kind):
    """Leg kinds are spelled with underscores; a hyphenated spelling names the same kind."""
    return kind.replace("-", "_")


def leg_kind(kind, mode=None):
    key = canonical_kind(kind)
    if key in LEG_KINDS:
        return LEG_KINDS[key]
    if mode == "design" and key in DESIGN_LEG_KINDS:
        return DESIGN_LEG_KINDS[key]
    return UNMAPPED


def pointer(*parts):
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in parts)


def short_hash(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def text_of(value):
    return value if isinstance(value, str) and value else None


def instant(value):
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).timestamp()


def levels(n):
    """Fewest levels of at most four-way splits that hang n cells below one node."""
    depth = 0
    while MAX_CHILDREN ** depth < n:
        depth += 1
    return depth


def components(items, pairs):
    """Union the pairs; every item maps to the earliest item of its component."""
    rank = {}
    for i, item in enumerate(items):
        rank.setdefault(item, i)
    parent = {item: item for item in rank}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in pairs:
        if a in parent and b in parent:
            ra, rb = find(a), find(b)
            if ra != rb:
                lo, hi = sorted((ra, rb), key=rank.get)
                parent[hi] = lo
    return {item: find(item) for item in rank}


# ---------------------------------------------------------------- editorial input

def editorial_errors(doc):
    """The editorial schema, checked by hand so the planner needs only the standard library."""
    if not isinstance(doc, dict):
        return ["editorial: must be an object"]
    errors = [f"{key}: not allowed" for key in doc
              if key not in ("schema", "chapters", "texts", "overrides", "homes", "assets")]

    def distinct_strings(value):
        return isinstance(value, list) and bool(value) and all(isinstance(v, str) for v in value) \
            and len(set(value)) == len(value)

    def section(name):
        value = doc.get(name, {})
        if not isinstance(value, dict):
            errors.append(f"{name}: must be an object")
            return {}
        return value

    if doc.get("schema") != EDITORIAL_SCHEMA:
        errors.append(f"schema: must be {EDITORIAL_SCHEMA}")
    if "chapters" in doc:
        chapters = doc["chapters"]
        if not isinstance(chapters, list) or len(chapters) < 2:
            errors.append("chapters: must list at least two chapters")
            chapters = []
        for i, chapter in enumerate(chapters):
            if not isinstance(chapter, dict) or set(chapter) != {"id", "routes"}:
                errors.append(f"chapters/{i}: needs exactly id and routes")
            elif not isinstance(chapter["id"], str) or not re.fullmatch(r"[A-Za-z0-9._-]+", chapter["id"]):
                errors.append(f"chapters/{i}/id: must match [A-Za-z0-9._-]+")
            elif not distinct_strings(chapter["routes"]):
                errors.append(f"chapters/{i}/routes: must be a non-empty list of distinct strings")
    for key, entry in section("texts").items():
        if not isinstance(entry, dict) or set(entry) != {"text", "claims"} or not text_of(entry["text"]) \
                or not distinct_strings(entry["claims"]):
            errors.append(f"texts/{key}: needs a non-empty text and a non-empty list of distinct claims")
    for key, entry in section("overrides").items():
        if not isinstance(entry, dict) or "claims" not in entry or len(entry) < 2 \
                or not set(entry) <= {"weight", "role", "claims"} or not distinct_strings(entry["claims"]):
            errors.append(f"overrides/{key}: needs claims and a weight or a role")
        elif "weight" in entry and (isinstance(entry["weight"], bool) or not isinstance(entry["weight"], (int, float))):
            errors.append(f"overrides/{key}/weight: must be a number")
        elif "role" in entry and entry["role"] not in ROLE_VALUES:
            errors.append(f"overrides/{key}/role: must be one of {', '.join(ROLE_VALUES)}")
    for key, entry in section("homes").items():
        if not isinstance(entry, dict) or set(entry) != {"route", "claims"} or not isinstance(entry["route"], str) \
                or not distinct_strings(entry["claims"]):
            errors.append(f"homes/{key}: needs a route and a non-empty list of distinct claims")
    for key, paths in section("assets").items():
        if not distinct_strings(paths):
            errors.append(f"assets/{key}: must be a non-empty list of distinct strings")
    return errors


def chapter_errors(chapters, route_ids):
    listed = [rid for chapter in chapters for rid in chapter["routes"]]
    errors = []
    if sorted(listed) != sorted(route_ids):
        errors.append("chapters: must hold every route exactly once")
    if len({chapter["id"] for chapter in chapters}) != len(chapters):
        errors.append("chapters: ids must be distinct")
    return errors


# ---------------------------------------------------------------- index

def reach_claims(start, claims):
    seen, stack = {}, list(reversed(start))
    while stack:
        claim = stack.pop()
        if claim in seen or claim not in claims:
            continue
        seen[claim] = None
        stack.extend(reversed(claims[claim].get("claims") or []))
    return list(seen)


def index_metro(metro):
    events = metro.get("events") or {}
    routes = metro.get("routes") or []
    route_ids = [route["id"] for route in routes]
    stops = {route["id"]: [e for e in route.get("stops") or [] if e in events] for route in routes}
    on = {e: [] for e in events}
    for rid in route_ids:
        for e in stops[rid]:
            if rid not in on[e]:
                on[e].append(rid)
    legs, route_legs = {}, {rid: [] for rid in route_ids}
    for route in routes:
        for leg in route.get("legs") or []:
            triple = (leg["from"], leg["kind"], leg["to"])
            record = legs.setdefault(triple, {"id": "leg:{}>{}>{}".format(*triple), "routes": [], "evidence": []})
            if route["id"] not in record["routes"]:
                record["routes"].append(route["id"])
                route_legs[route["id"]].append(triple)
            for source in leg.get("evidence") or []:
                if source not in record["evidence"]:
                    record["evidence"].append(source)
    touching = {e: [] for e in events}
    for triple in legs:
        for e in dict.fromkeys((triple[0], triple[2])):
            if e in touching:
                touching[e].append(triple)
    claims = metro["claims"] if isinstance(metro.get("claims"), dict) else None
    last_stops = {stops[rid][-1] for rid in route_ids if stops[rid]}
    return SimpleNamespace(
        metro=metro, events=events, routes={route["id"]: route for route in routes}, route_ids=route_ids,
        route_index={rid: i for i, rid in enumerate(route_ids)}, stops=stops, on=on, legs=legs,
        route_legs=route_legs, touching=touching, claims=claims,
        reach={e: reach_claims(events[e].get("claims") or [], claims or {}) for e in events},
        transfers=metro.get("transfers") or {}, sources=metro.get("sources") or {},
        time={e: instant(events[e].get("time")) for e in events},
        binding={e: None for e in events if len(on[e]) > 1 and e not in last_stops})


def fact_table(ix):
    facts = {"event:" + e: "event" for e in ix.events}
    facts.update({record["id"]: "leg" for record in ix.legs.values()})
    facts.update({"transfer:" + e: "transfer" for e in ix.transfers})
    facts.update({"claim:" + c: "claim" for c in ix.claims or {}})
    facts.update({"unknown:" + e: "unknown" for e, event in ix.events.items() if text_of(event.get("unknown"))})
    facts.update({"source:" + s: "source" for s in ix.sources})
    return facts


# ---------------------------------------------------------------- homes

def home_key(ix, e, rid):
    legs = ix.route_legs[rid]
    near = [t for t in legs if e in (t[0], t[2])]
    kinds = Counter(t[1] for t in legs)
    fit = Fraction(sum(kinds[t[1]] for t in near), len(near) * len(legs)) if near else Fraction(0)
    return {"in": sum(t[2] == e for t in near), "fitNum": fit.numerator, "fitDen": fit.denominator,
            "deg": len(near), "stops": len(ix.stops[rid]), "order": ix.route_index[rid]}


def key_order(key):
    return (-key["in"], -Fraction(key["fitNum"], key["fitDen"]), -key["deg"], -key["stops"], key["order"])


def accept_homes(ix, entries, facts):
    accepted, rejected = {}, []
    for e, entry in entries.items():
        reason = ("no such event" if e not in ix.events
                  else "the route does not pass the event" if entry["route"] not in ix.on[e]
                  else "cites a fact the metro does not have" if any(c not in facts for c in entry["claims"])
                  else None)
        if reason:
            rejected.append({"key": "homes/" + e, "reason": reason})
        else:
            accepted[e] = entry
    return accepted, rejected


def route_homes(ix, chosen):
    homes = {}
    for e, event in ix.events.items():
        routes = ix.on[e]
        if not routes:
            continue
        if len(routes) == 1:
            homes[e] = {"route": routes[0], "basis": "only-route"}
        elif e in chosen:
            homes[e] = {"route": chosen[e]["route"], "basis": "editorial", "claims": list(chosen[e]["claims"])}
        elif event.get("primaryRoute") in routes:
            homes[e] = {"route": event["primaryRoute"], "basis": "primaryRoute"}
        else:
            keys = {rid: home_key(ix, e, rid) for rid in routes}
            best = min(routes, key=lambda rid: key_order(keys[rid]))
            homes[e] = {"route": best, "basis": "computed", "key": keys[best]}
    return homes


def source_homes(ix, homes):
    citing = defaultdict(list)
    for e, event in ix.events.items():
        if e in homes:
            for source in dict.fromkeys(event.get("evidence") or []):
                citing[source].append(e)

    def order(e, source):
        evidence, moment = ix.events[e]["evidence"], ix.time[e]
        return (evidence.index(source), len(evidence), moment is None, moment or 0.0, e)

    return {s: min(citing[s], key=lambda e: order(e, s)) for s in ix.sources if s in citing}


def claim_owners(ix, homes):
    owners = {}
    for e in ix.events:
        if e in homes:
            for claim in ix.reach[e]:
                owners.setdefault(claim, e)
    return owners


def claim_spot(ix, claim_id, e, source_home):
    """Where an event's claim is shown: in an equal field string, on its one source's card, or as its own caption."""
    claim = ix.claims[claim_id]
    text = text_of(claim.get("text"))
    for field in EVENT_FIELDS:
        if text and ix.events[e].get(field) == text:
            return ("field", field)
    evidence = claim.get("evidence") or []
    if claim.get("level") == "observed" and len(evidence) == 1 and evidence[0] in source_home:
        return ("card", evidence[0])
    return ("caption", None)


def content_branches(ix, e, captions, own_sources):
    """How many kinds of content the event has: story text, an unknown, sources it owns. Budgets play no part."""
    event = ix.events[e]
    story = bool(text_of(event.get("summary")) or text_of(event.get("detail")) or captions)
    return story + bool(text_of(event.get("unknown"))) + bool(own_sources)


# ---------------------------------------------------------------- units

def row_id(cell):
    return "row:" + cell["event"] + (f":{cell['occ']}" if cell["occ"] > 1 else "")


def single_unit(rid, cell, opened):
    e = cell["event"]
    if cell["home"]:
        return {"id": "cut:event:" + e, "kind": "event", "route": rid, "cells": [cell], "need": int(opened)}
    suffix = f":{cell['occ']}" if cell["occ"] > 1 else ""
    return {"id": f"cut:link:{rid}:{e}{suffix}", "kind": "link", "route": rid, "cells": [cell], "need": 0}


def scene_chunks(run, surface):
    """Consecutive rows, keeping a run joined by surface legs together, at most SCENE_MAX per scene."""
    segments = []
    for cell in run:
        if segments and surface[segments[-1][-1]["event"]] == surface[cell["event"]]:
            segments[-1].append(cell)
        else:
            segments.append([cell])
    chunks, current = [], []
    for segment in segments:
        for start in range(0, len(segment), SCENE_MAX):
            piece = segment[start:start + SCENE_MAX]
            if current and len(current) + len(piece) > SCENE_MAX:
                chunks.append(current)
                current = []
            current = current + piece
    return chunks + ([current] if current else [])


def scene_groupings(ix, rid, chunks):
    """Per chunk of one run: the surface legs holding its rows together, and those the cut between chunks split."""
    where = {}
    for i, chunk in enumerate(chunks):
        for cell in chunk:
            where.setdefault(cell["event"], i)
    held, split = defaultdict(list), defaultdict(set)
    mode = ix.metro.get("mode")
    for triple in ix.route_legs[rid]:
        a, kind, b = triple
        if leg_kind(kind, mode)["link"] != "surface" or a not in where or b not in where:
            continue
        if where[a] == where[b]:
            held[where[a]].append(triple)
            continue
        for i in (where[a], where[b]):
            if len(chunks[i]) > 1:
                split[i].add(ix.legs[triple]["id"])
    out = []
    for i, chunk in enumerate(chunks):
        joined = components([cell["event"] for cell in chunk], [(t[0], t[2]) for t in held[i]])
        together = bool(held[i]) and len(set(joined.values())) == 1
        out.append({"basis": "same-surface" if together else "balance",
                    "keys": sorted(ix.legs[t]["id"] for t in held[i]) if together else [], "breaks": sorted(split[i])})
    return out


def route_units(ix, rid, homes, opens):
    seen, cells = Counter(), []
    for e in ix.stops[rid]:
        seen[e] += 1
        cells.append({"event": e, "occ": seen[e], "home": seen[e] == 1 and homes[e]["route"] == rid})
    mode = ix.metro.get("mode")
    surface = components(ix.stops[rid], [(a, b) for a, kind, b in ix.route_legs[rid]
                                         if leg_kind(kind, mode)["link"] == "surface"])
    units, run = [], []
    for cell in cells + [None]:
        if cell is not None and not (cell["home"] and cell["event"] in opens):
            run.append(cell)
            continue
        chunks = scene_chunks(run, surface)
        for chunk, grouping in zip(chunks, scene_groupings(ix, rid, chunks)):
            if len(chunk) == 1:
                units.append(single_unit(rid, chunk[0], False))
            else:
                # Row ids, not bare events: a route that passes the same stops twice gets two scenes.
                scene = "cut:scene:{}:{}".format(rid, short_hash("\n".join(row_id(c)[len("row:"):] for c in chunk)))
                units.append({"id": scene, "kind": "scene", "route": rid, "cells": chunk, "need": 0,
                              "grouping": grouping})
        run = []
        if cell is not None:
            units.append(single_unit(rid, cell, True))
    return units


# ---------------------------------------------------------------- grouping

def span_of(items):
    starts = [item.span[0] for item in items if item.span[0] is not None]
    ends = [item.span[1] for item in items if item.span[1] is not None]
    return (min(starts) if starts else None, max(ends) if ends else None)


def event_span(ix, events):
    moments = [ix.time[e] for e in events if ix.time[e] is not None]
    return (min(moments), max(moments)) if moments else (None, None)


def placed(items, mode):
    """Levels below the parent that a block of items needs: itself, or one group node over them."""
    return levels(len(items)) + max(getattr(item, mode) for item in items)


def fits(blocks, depth, max_depth, mode):
    return all(depth + 1 + placed(block.items, mode) <= max_depth for block in blocks)


def block(items, basis=None, keys=()):
    return SimpleNamespace(items=list(items), basis=basis, keys=list(keys))


def join(blocks, cuts, basis):
    """Merge runs of blocks; a merged block keeps the keys that held its parts together."""
    bounds = [0, *cuts, len(blocks)]
    out = []
    for lo, hi in zip(bounds, bounds[1:]):
        chunk = blocks[lo:hi]
        out.append(chunk[0] if len(chunk) == 1 else block([i for b in chunk for i in b.items], basis,
                                                          dict.fromkeys(k for b in chunk for k in b.keys)))
    return out


def cascade(items, links):
    """Join items by shared events, then by same-surface legs; skip a criterion that joins nothing or everything."""
    ids = [item.id for item in items]
    inside = set(ids)
    accepted, used, count = [], [], len(ids)
    for criterion in CRITERIA:
        pairs = [(a, b) for a, b, _, c in links if c == criterion and a in inside and b in inside]
        trial = components(ids, accepted + pairs)
        joined = len(set(trial.values()))
        if 1 < joined < count:
            accepted, count = accepted + pairs, joined
            used.append(criterion)
    root = components(ids, accepted)
    groups = {}
    for item in items:
        groups.setdefault(root[item.id], []).append(item)
    blocks = []
    for members in groups.values():
        held = {item.id for item in members}
        hits = [(keys, c) for a, b, keys, c in links if c in used and a in held and b in held]
        if len(members) == 1:
            blocks.append(block(members))
            continue
        basis = "shared-event" if any(c == "shared-event" for _, c in hits) else "same-surface"
        blocks.append(block(members, basis, sorted(dict.fromkeys(k for keys, _ in hits for k in keys))))
    return blocks


def time_pack(blocks, k):
    if len(blocks) <= k:
        return blocks
    spans = [span_of(b.items) for b in blocks]
    gaps = [((spans[i][0] - spans[i - 1][1]) if spans[i][0] is not None and spans[i - 1][1] is not None else 0.0, i)
            for i in range(1, len(blocks))]
    cuts = sorted(i for _, i in sorted(gaps, key=lambda gap: (-gap[0], gap[1]))[:k - 1])
    return join(blocks, cuts, "time")


def balance_pack(blocks, k):
    if len(blocks) <= k:
        return blocks
    sizes = [len(b.items) for b in blocks]

    def cuts_for(cap):
        cuts, load = [], 0
        for i, size in enumerate(sizes):
            if load and load + size > cap:
                cuts.append(i)
                load = 0
            load += size
        return cuts

    lo, hi = max(sizes), sum(sizes)
    while lo < hi:
        mid = (lo + hi) // 2
        if len(cuts_for(mid)) < k:
            hi = mid
        else:
            lo = mid + 1
    return join(blocks, cuts_for(lo), "balance")


def overflow_pack(blocks, k, room):
    """Blocks for more items than `room` levels can hold: the first blocks fill to the cap, the rest go one level
    deeper in as few full blocks as that takes, so the fewest leaves pass the cap. None when no overflow."""
    inside, n = (MAX_CHILDREN ** (room - 1) if room > 0 else 0), len(blocks)
    if not inside or n <= k * inside:
        return None
    deeper = MAX_CHILDREN ** levels(-(-n // k))
    full = next(j for j in range(1, k + 1) if (k - j) * inside + j * deeper >= n)
    sizes = [inside] * (k - full)
    while sum(sizes) < n:
        sizes.append(min(deeper, n - sum(sizes)))
    return join(blocks, list(accumulate(sizes))[:-1], "balance")


def pick_solo(items, depth, max_depth):
    """Items too tall to sit inside a group stay single cells under the parent."""
    tall = [i for i, item in enumerate(items) if depth + 2 + item.loose > max_depth]
    if len(tall) == len(items):
        return []
    if len(tall) >= MAX_CHILDREN:
        tall = sorted(sorted(tall, key=lambda i: (-items[i].loose, i))[:MAX_CHILDREN - 1])
    return tall


def unfolding_solo(items, depth, max_depth, links):
    """Items too tall to sit inside a group without folding a part, with every item a meaning link ties them to."""
    tall = [item.id for item in items if depth + 2 + item.strict > max_depth]
    root = components([item.id for item in items], [(a, b) for a, b, _, _ in links])
    held = {root[i] for i in tall}
    solo = [i for i, item in enumerate(items) if root[item.id] in held]
    return solo if len(solo) < MAX_CHILDREN else []


def partition(items, depth, max_depth, links, solo_ok):
    """Split more than MAX_CHILDREN items into blocks, by priority: depth, meaning, unfolded parts, balance."""
    if len(items) <= MAX_CHILDREN:
        return [block([item]) for item in items]
    if solo_ok:
        # Tall items standing alone keep their events' parts open, as long as no meaning link is split for it.
        solo = unfolding_solo(items, depth, max_depth, links)
        if solo:
            blocks = split(items, solo, depth, max_depth, links)
            if fits(blocks, depth, max_depth, "strict") and not split_keys(blocks, links):
                return blocks
    return split(items, pick_solo(items, depth, max_depth) if solo_ok else [], depth, max_depth, links)


def split(items, solo, depth, max_depth, links):
    """Blocks for the items: the solo ones alone, the rest by meaning, then time, then balance, the first that fits."""
    alone = [block([items[i]]) for i in solo]
    rest = [item for i, item in enumerate(items) if i not in solo]
    slots = MAX_CHILDREN - len(solo)
    position = {item.id: i for i, item in enumerate(items)}

    def ordered(blocks):
        # A block joined from several components must still list its items in story order.
        for b in blocks:
            b.items.sort(key=lambda item: position[item.id])
        return sorted(alone + blocks, key=lambda b: position[b.items[0].id])

    if len(rest) <= slots:
        return ordered([block([item]) for item in rest])
    comps = cascade(rest, links)
    singles = [block([item]) for item in rest]
    base = comps if len(comps) > 1 else singles
    candidates = ([comps] if 1 < len(comps) <= slots else []) + [time_pack(base, slots)]
    if len(base) > slots:
        candidates.append(balance_pack(base, slots))
    broken = balance_pack(singles, slots)
    for tries in (candidates, [broken]):
        for mode in ("strict", "loose"):
            for candidate in tries:
                if fits(alone + candidate, depth, max_depth, mode):
                    return ordered(candidate)
    room = max_depth - depth - max(item.loose for item in rest)
    return ordered(overflow_pack(singles, slots, room) or broken)


def unit_links(ix, rid, units):
    """Stops joined because they lead to the same other route, or by a surface leg of this route."""
    unit_of, first_to, links = {}, {}, []
    for unit in units:
        for cell in unit["cells"]:
            e = cell["event"]
            unit_of.setdefault(e, unit["id"])
            if e not in ix.binding:
                continue
            for other in ix.on[e]:
                if other == rid:
                    continue
                if other not in first_to:
                    first_to[other] = (unit["id"], e)
                elif first_to[other][0] != unit["id"]:
                    links.append((first_to[other][0], unit["id"], (first_to[other][1], e), "shared-event"))
    mode = ix.metro.get("mode")
    for a, kind, b in ix.route_legs[rid]:
        if leg_kind(kind, mode)["link"] == "surface" and a in unit_of and b in unit_of and unit_of[a] != unit_of[b]:
            links.append((unit_of[a], unit_of[b], (ix.legs[(a, kind, b)]["id"],), "same-surface"))
    return links


def route_links(ix, homes):
    """Routes joined by a branching event they share, or by a surface leg that reaches into another route."""
    links = []
    mode = ix.metro.get("mode")
    for e in ix.binding:
        routes = ix.on[e]
        links += [(routes[0], rid, (e,), "shared-event") for rid in routes[1:]]
    for triple, record in ix.legs.items():
        if leg_kind(triple[1], mode)["link"] != "surface":
            continue
        routes = list(dict.fromkeys(record["routes"] + [homes[e]["route"] for e in (triple[0], triple[2]) if e in homes]))
        links += [(routes[0], rid, (record["id"],), "same-surface") for rid in routes[1:]]
    return links


# ---------------------------------------------------------------- tree

def add_node(nodes, nid, kind, parent, depth, **extra):
    if nid in nodes:
        raise ValueError(f"two cuts would share the id {nid}")
    nodes[nid] = {"id": nid, "kind": kind, "parent": parent, "depth": depth, "children": [], **extra}
    if parent is not None:
        nodes[parent]["children"].append(nid)


def split_keys(blocks, links):
    """Block index -> keys of meaning links this split separated, for blocks that become group nodes."""
    where = {item.id: i for i, b in enumerate(blocks) for item in b.items}
    keys = defaultdict(dict)
    for a, b, held, _ in links:
        if a in where and b in where and where[a] != where[b]:
            for i in (where[a], where[b]):
                if len(blocks[i].items) > 1:
                    keys[i].update(dict.fromkeys(held))
    return {i: sorted(found) for i, found in keys.items()}


def arrange(items, parent, depth, anchor, ctx):
    blocks = partition(items, depth, ctx.max_depth, ctx.links, ctx.solo)
    breaks = split_keys(blocks, ctx.links)
    for i, chosen in enumerate(blocks):
        if len(chosen.items) == 1:
            chosen.items[0].build(parent, depth + 1)
            continue
        members = [m for item in chosen.items for m in item.members]
        gid = "cut:group:" + short_hash(anchor + "\n" + "\n".join(members))
        grouping = {"basis": chosen.basis, "keys": chosen.keys, "breaks": breaks.get(i, [])}
        if ctx.computed:
            grouping["computedWithoutEditorial"] = True
        extra = {"route": ctx.route} if ctx.route else {}
        add_node(ctx.nodes, gid, "group", parent, depth + 1, members=members, grouping=grouping,
                 _events=[e for item in chosen.items for e in item.events], **extra)
        arrange(chosen.items, gid, depth + 1, anchor, ctx)


def unit_item(ix, unit, nodes):
    events = [cell["event"] for cell in unit["cells"]]

    def build(parent, depth):
        extra = ({"members": events, "grouping": unit["grouping"]} if unit["kind"] == "scene"
                 else {"event": events[0]})
        add_node(nodes, unit["id"], unit["kind"], parent, depth, route=unit["route"], _unit=unit,
                 _events=events, **extra)

    return SimpleNamespace(id=unit["id"], members=events, events=events, strict=unit["need"], loose=0,
                           span=event_span(ix, events), build=build)


def route_item(ix, rid, units, nodes, max_depth):
    inner = [unit_item(ix, unit, nodes) for unit in units]
    links = unit_links(ix, rid, units)

    def build(parent, depth):
        if len(inner) == 1:
            inner[0].build(parent, depth)
            return
        nid = "cut:route:" + rid
        add_node(nodes, nid, "route", parent, depth, route=rid, _events=ix.stops[rid])
        ctx = SimpleNamespace(nodes=nodes, max_depth=max_depth, links=links, solo=False, route=rid, computed=False)
        arrange(inner, nid, depth, nid, ctx)

    return SimpleNamespace(id=rid, members=[rid], events=ix.stops[rid], strict=placed(inner, "strict"),
                           loose=placed(inner, "loose"), span=event_span(ix, ix.stops[rid]), build=build)


def chapter_item(chapter, routes, nodes, max_depth, links):
    inner = [routes[rid] for rid in chapter["routes"] if rid in routes]
    nid = "cut:chapter:" + chapter["id"]

    def build(parent, depth):
        if len(inner) == 1:
            inner[0].build(parent, depth)
            return
        add_node(nodes, nid, "chapter", parent, depth, grouping={"basis": "editorial"},
                 _events=[e for item in inner for e in item.events])
        ctx = SimpleNamespace(nodes=nodes, max_depth=max_depth, links=links, solo=True, route=None, computed=False)
        arrange(inner, nid, depth, nid, ctx)

    return SimpleNamespace(id=nid, members=[m for item in inner for m in item.members],
                           events=[e for item in inner for e in item.events], strict=placed(inner, "strict"),
                           loose=placed(inner, "loose"), span=span_of(inner), build=build)


def build_tree(ix, homes, units, chapters, max_depth):
    """Root, chapters, groups, routes and cells; parts come later because they depend on budgets."""
    nodes = {}
    add_node(nodes, "cut:root", "root", None, 0, _events=[e for rid in ix.route_ids for e in ix.stops[rid]])
    links = route_links(ix, homes)
    routes = {rid: route_item(ix, rid, units[rid], nodes, max_depth) for rid in ix.route_ids if units[rid]}
    if chapters:
        items = [chapter_item(chapter, routes, nodes, max_depth, links) for chapter in chapters]
        items = [item for item in items if item.members]
        held = {rid: item.id for item in items for rid in item.members}
        lifted = [(held[a], held[b], keys, c) for a, b, keys, c in links
                  if a in held and b in held and held[a] != held[b]]
        ctx = SimpleNamespace(nodes=nodes, max_depth=max_depth, links=lifted, solo=False, route=None, computed=False)
    else:
        items = list(routes.values())
        ctx = SimpleNamespace(nodes=nodes, max_depth=max_depth, links=links, solo=True, route=None, computed=True)
    arrange(items, "cut:root", 0, "cut:root", ctx)
    return nodes


# ---------------------------------------------------------------- weight and grade

def weight_record(value, components, missing, aggregate):
    return {"value": round(value, 4), "components": components, "missing": missing, "aggregate": aggregate}


def event_weight(ix, e):
    terms, missing = {}, []
    if ix.claims is None:
        missing.append("observed")
    else:
        terms["observed"] = math.log2(1 + sum(1 for c in ix.reach[e] if ix.claims[c].get("level") == "observed"))
    manuscript = ix.metro.get("manuscript")
    by_event = manuscript.get("byEvent") if isinstance(manuscript, dict) else None
    if not isinstance(by_event, dict):
        missing.append("primary")
    else:
        terms["primary"] = math.log2(1 + sum(1 for f in by_event.get(e) or [] if f.get("role") == "primary"))
    mode = ix.metro.get("mode")
    near = ix.touching[e]
    terms["turn"] = 2.0 if any(leg_kind(kind, mode)["role"] == "turn" for _, kind, _ in near) else 0.0
    terms["published"] = 1.0 if any(a == e and leg_kind(kind, mode)["role"] == "ending" for a, kind, _ in near) else 0.0
    terms["local"] = math.log2((1 + len(near)) / len(ix.on[e]))
    terms = {name: round(value, 4) for name, value in terms.items()}
    return weight_record(sum(terms.values()), terms, missing, None)


def mean_record(values):
    return weight_record(sum(values.values()) / len(values) if values else 0.0, values, [], "mean")


def with_override(record, nid, entry):
    record = dict(record, override=None)
    if entry and "weight" in entry:
        record.update(computed=record["value"], value=round(float(entry["weight"]), 4),
                      override={"key": "overrides/" + nid, "claims": list(entry["claims"])})
    return record


def tree_weights(nodes, event_weights, overrides, part_facts):
    """Weights bottom-up; an aggregate is the mean of its non-link children's values."""
    weights = {}

    def visit(nid):
        node = nodes[nid]
        for child in node["children"]:
            visit(child)
        kind = node["kind"]
        if kind == "event":
            record = event_weights[node["event"]]
        elif kind == "link":
            record = weight_record(0.0, {"link": 0.0}, [], None)
        elif kind == "part":
            facts = round(math.log2(1 + part_facts.get(nid, 0)), 4)
            record = weight_record(facts, {"facts": facts}, [], None)
        elif kind == "scene":
            rows = [c["event"] for c in node["_unit"]["cells"] if c["home"]]
            record = mean_record({e: event_weights[e]["value"] for e in rows})
            record["missing"] = sorted({term for e in rows for term in event_weights[e]["missing"]})
        else:
            record = mean_record({c: weights[c]["value"] for c in node["children"] if nodes[c]["kind"] != "link"})
        weights[nid] = with_override(record, nid, overrides.get(nid))

    visit("cut:root")
    return weights


def sibling_grades(children, weights):
    values = [weights[c]["value"] for c in children]
    order = sorted(range(len(children)), key=lambda i: (-values[i], i))
    top = values[order[0]]
    lead = round(top - values[order[1]], 4) if len(order) > 1 else LARGE_LEAD
    grades = {}
    for rank, i in enumerate(order, 1):
        if rank == 1:
            grade = "large" if lead >= LARGE_LEAD else "medium"
        else:
            grade = "medium" if round(top - values[i], 4) < SMALL_GAP else "small"
        grades[children[i]] = {"rank": rank, "tie": values.count(values[i]) > 1, "grade": grade}
    return grades


def tree_grades(nodes, weights):
    grades, ties = {"cut:root": {"rank": 1, "tie": False, "grade": "large"}}, []
    for nid, node in nodes.items():
        if node["children"]:
            siblings = sibling_grades(node["children"], weights)
            for child in node["children"]:
                if nodes[child]["kind"] == "link":
                    siblings[child]["grade"] = "small"
            grades.update(siblings)
            if any(g["rank"] == 1 and g["tie"] for g in siblings.values()):
                ties.append(nid)
    return grades, sorted(ties)


# ---------------------------------------------------------------- texts

def field_text(slot, medium, facts, value, path):
    return {"slot": slot, "medium": medium, "facts": list(facts), "text": value,
            "source": {"kind": "field", "path": path}}


def open_text(slot, medium, why):
    return {"slot": slot, "medium": medium, "facts": [], "needsText": why}


def absent_text(slot, medium, field):
    return {"slot": slot, "medium": medium, "facts": [], "missing": field}


def bounded_text(slot, medium, value, limit, path, field):
    value = text_of(value)
    if value is None:
        return absent_text(slot, medium, field)
    if len(value) > limit:
        return open_text(slot, medium, f"{field} longer than {limit} characters")
    return field_text(slot, medium, [], value, path)


def event_head(ix, e, limit, facts):
    """The title, else the label, when it fits the head budget; with the field it used."""
    for field in ("title", "label"):
        value = text_of(ix.events[e].get(field))
        if value and len(value) <= limit:
            return field, field_text("head", "image", facts, value, pointer("events", e, field))
    return None, {"slot": "head", "medium": "image", "facts": list(facts),
                  "needsText": f"no title or label within {limit} characters"}


def claim_caption(ix, claim_id):
    slot, text = "claim:" + claim_id, text_of(ix.claims[claim_id].get("text"))
    if text is None:
        return {"slot": slot, "medium": "caption", "facts": [slot], "missing": "text"}
    return field_text(slot, "caption", [slot], text, pointer("claims", claim_id, "text"))


def event_captions(ix, e, captions, skip_title, skip_summary, suffix=""):
    """(field, text) for every string of the event that its face does not show."""
    event, out = ix.events[e], []
    for field in ("title", "summary", "detail"):
        value = text_of(event.get(field))
        if value and not (field == "title" and skip_title) and not (field == "summary" and skip_summary):
            out.append((field, field_text(field + suffix, "caption", [], value, pointer("events", e, field))))
    out += [("claim:" + c, claim_caption(ix, c)) for c in captions]
    unknown = text_of(event.get("unknown"))
    if unknown:
        out.append(("unknown", field_text("unknown" + suffix, "caption", ["unknown:" + e], unknown,
                                          pointer("events", e, "unknown"))))
    return out


def event_face(ix, e, budget, leaf):
    """(field, text) the closed event cell shows: head, and body when the budget has one."""
    shown, head = event_head(ix, e, budget["head"], ["event:" + e])
    face = [(shown, head)]
    summary = text_of(ix.events[e].get("summary"))
    if budget["body"] > 0:
        if summary is None:
            face.append((None, absent_text("body", "caption", "summary")))
        elif len(summary) <= budget["body"]:
            face.append(("summary", field_text("body", "caption", [], summary, pointer("events", e, "summary"))))
        elif not leaf:
            face.append((None, open_text("body", "caption", f"summary longer than {budget['body']} characters")))
    elif summary is None:
        # No body to mark, but the absent field is still counted once for every event.
        face.append((None, absent_text("summary", "caption", "summary")))
    return face


def upper_texts(ix, node, budget):
    kind = node["kind"]
    if kind == "route":
        rid = node["route"]
        route, i = ix.routes[rid], ix.route_index[rid]
        head = bounded_text("head", "image", route.get("title"), budget["head"], pointer("routes", i, "title"), "title")
        # The question is input text, so a small route marks it as needsText rather than dropping it unseen.
        return [head, bounded_text("body", "caption", route.get("question"), budget["body"],
                                   pointer("routes", i, "question"), "question")]
    else:
        keys = [key for key in node.get("grouping", {}).get("keys", []) if key in ix.events]
        if kind == "group" and node["grouping"]["basis"] == "shared-event" and len(keys) == 1:
            head = event_head(ix, keys[0], budget["head"], ["event:" + keys[0]])[1]
        else:
            head = open_text("head", "image", f"{kind} title")
        body = open_text("body", "caption", f"{kind} sentence")
    return [head] + ([body] if budget["body"] > 0 else [])


# ---------------------------------------------------------------- filling cuts

class Sheet:
    """Texts, elements and cards written onto cuts, and the one place each fact landed."""

    def __init__(self):
        self.content = defaultdict(lambda: {"texts": [], "elements": [], "cards": [], "deferred": []})
        self.positions, self.spots, self.cards, self.unplaced = {}, {}, {}, []
        self.holders, self.legs, self.forks = {}, {}, {}

    def text(self, nid, text, owner=None, field=None):
        self.content[nid]["texts"].append(text)
        if owner and field:
            self.spots[(owner, field)] = (nid, text["slot"], text, None)

    def element(self, nid, element):
        self.content[nid]["elements"].append(element)

    def place(self, fact, nid, slot):
        self.positions[fact] = {"node": nid, "slot": slot}

    def deal(self, ix, base, e, holder):
        self.holders[e] = holder
        for source in base.own_sources[e]:
            record = ix.sources[source]
            card = {"id": "card:" + source, "source": source, "facts": ["source:" + source],
                    "excerpt": pointer("sources", source, "excerpt") if isinstance(record.get("excerpt"), str) else None,
                    "url": record.get("url") if isinstance(record.get("url"), str) else None,
                    "locator": record.get("locator") if isinstance(record.get("locator"), str) else None,
                    "assets": list(base.assets.get(source, []))}
            self.content[holder]["cards"].append(card)
            self.cards[source] = (holder, card)
            self.place("source:" + source, holder, card["id"])


def add_part(nodes, event_node, part):
    node = nodes[event_node]
    pid = f"cut:part:{node['event']}:{part}"
    add_node(nodes, pid, "part", event_node, node["depth"] + 1, route=node["route"], event=node["event"], part=part)
    return pid


def fill_event(ix, base, sheet, nodes, nid, budget, own_cut, capped):
    """Write an event cut. Its parts exist only for an own-cut event whose graded face leaves two or more of them.

    Returns 'open', 'collapsed' (two or more parts, but the cut sits at the depth cap) or 'leaf'."""
    e = nodes[nid]["event"]
    shown = [field for field, _ in event_face(ix, e, budget, True)]
    rest = event_captions(ix, e, base.captions[e], "title" in shown, "summary" in shown)
    parts = (any(field != "unknown" for field, _ in rest) + any(field == "unknown" for field, _ in rest)
             + bool(base.own_sources[e]))
    state = "leaf" if not own_cut or parts < 2 else "collapsed" if capped else "open"
    opened = state == "open"
    for field, text in event_face(ix, e, budget, not opened):
        sheet.text(nid, text, e, field)
    sheet.place("event:" + e, nid, "head")
    holder = nid
    if opened:
        for part, texts in (("story", [r for r in rest if r[0] != "unknown"]),
                            ("unknown", [r for r in rest if r[0] == "unknown"])):
            if texts:
                pid = add_part(nodes, nid, part)
                for field, text in texts:
                    sheet.text(pid, text, e, field)
        if base.own_sources[e]:
            holder = add_part(nodes, nid, "evidence")
    else:
        for field, text in rest:
            sheet.text(nid, text, e, field)
    sheet.deal(ix, base, e, holder)
    return state


def fill_scene(ix, base, sheet, nid, cells, budget, home):
    sheet.text(nid, open_text("head", "image", "scene title"))
    if budget["body"] > 0:
        sheet.text(nid, open_text("body", "caption", "scene sentence"))
    for cell in cells:
        e, event = cell["event"], ix.events[cell["event"]]
        field = "title" if text_of(event.get("title")) else "label" if text_of(event.get("label")) else None
        facts = ["event:" + e] if cell["home"] else []
        text = (field_text(field, "caption", facts, event[field], pointer("events", e, field)) if field
                else absent_text("title", "caption", "title"))
        element = {"id": row_id(cell), "kind": "row", "event": e, "facts": list(facts), "text": text}
        if not cell["home"]:
            element["goto"] = [home[e][0]]
        sheet.element(nid, element)
        if not cell["home"]:
            continue
        if field:
            sheet.spots[(e, field)] = (nid, element["id"], text, element)
        sheet.place("event:" + e, nid, element["id"])
        if text_of(event.get("summary")) is None:
            sheet.text(nid, absent_text("summary:" + e, "caption", "summary"))
        for caption_field, caption in event_captions(ix, e, base.captions[e], True, False, ":" + e):
            sheet.text(nid, caption, e, caption_field)
        sheet.deal(ix, base, e, nid)


def route_cells(base):
    """(route, event) -> (cell node, row id or None) of the event's first stop on that route."""
    cells = {}
    for rid, units in base.units.items():
        for unit in units:
            for cell in unit["cells"]:
                cells.setdefault((rid, cell["event"]), (unit["id"], row_id(cell) if unit["kind"] == "scene" else None))
    return cells


def link_cells(base):
    """Event -> every cell that jumps to its home: link nodes and scenes holding a link row."""
    out = defaultdict(list)
    for rid, units in base.units.items():
        for unit in units:
            for cell in unit["cells"]:
                if not cell["home"] and unit["id"] not in out[cell["event"]]:
                    out[cell["event"]].append(unit["id"])
    return out


def place_forks(ix, sheet, home, links):
    for e, transfer in ix.transfers.items():
        fact = "transfer:" + e
        if e not in home:
            sheet.unplaced.append({"fact": fact, "reason": "no such event" if e not in ix.events else "in no route"})
            continue
        nid = home[e][0]
        element = {"id": "fork:" + e, "kind": "fork", "facts": [fact], "goto": list(links.get(e, []))}
        reason = text_of(transfer.get("reason")) if isinstance(transfer, dict) else None
        if reason:
            element["text"] = field_text("reason", "caption", [], reason, pointer("transfers", e, "reason"))
        sheet.element(nid, element)
        sheet.place(fact, nid, element["id"])
        sheet.forks[e] = (nid, element)


def leg_route(homes, triple, routes):
    for e in (triple[2], triple[0]):
        if e in homes and homes[e]["route"] in routes:
            return homes[e]["route"]
    return routes[0]


def leg_node(nodes, cells, home, rid, triple):
    """Siblings share the arrow in their parent, rows of one scene in that scene, else the arriving cell holds it."""
    a, b = cells.get((rid, triple[0])), cells.get((rid, triple[2]))
    if a and b:
        if a[1] and b[1] and a[0] == b[0]:
            return a[0]
        up_a = a[0] if a[1] else nodes[a[0]]["parent"]
        up_b = b[0] if b[1] else nodes[b[0]]["parent"]
        if up_a == up_b:
            return up_a
    for cell in (b, a):
        if cell:
            return cell[0]
    for e in (triple[2], triple[0]):
        if e in home:
            return home[e][0]
    return None


def place_legs(ix, base, sheet, nodes, cells, home):
    for triple, record in ix.legs.items():
        nid = leg_node(nodes, cells, home, leg_route(base.homes, triple, record["routes"]), triple)
        if nid is None:
            sheet.unplaced.append({"fact": record["id"], "reason": "no endpoint drawn"})
            continue
        element = {"id": record["id"], "kind": "leg", "facts": [record["id"]], "legKind": triple[1]}
        sheet.element(nid, element)
        sheet.place(record["id"], nid, record["id"])
        sheet.legs[triple] = (nid, element)


def place_loose_sources(ix, sheet):
    """Sources no placed event cites ride on the first leg, else the first fork, that cites them."""
    spots = {}
    for triple, record in ix.legs.items():
        for source in record["evidence"] if triple in sheet.legs else []:
            spots.setdefault(source, sheet.legs[triple])
    for e, transfer in ix.transfers.items():
        for source in (transfer.get("evidence") or []) if e in sheet.forks else []:
            spots.setdefault(source, sheet.forks[e])
    cited = {source for event in ix.events.values() for source in event.get("evidence") or []}
    for source in ix.sources:
        fact = "source:" + source
        if fact in sheet.positions:
            continue
        if source in spots:
            nid, element = spots[source]
            element["facts"].append(fact)
            sheet.place(fact, nid, element["id"])
        else:
            reason = "cited only by events in no route" if source in cited else "cited by nothing"
            sheet.unplaced.append({"fact": fact, "reason": reason})


def place_claims(ix, base, sheet):
    for claim in ix.claims or {}:
        fact, e = "claim:" + claim, base.owners.get(claim)
        if e is None:
            reached = any(claim in ix.reach[x] for x in ix.events)
            sheet.unplaced.append({"fact": fact, "reason": "reached only by events in no route" if reached
                                   else "reached by no event"})
            continue
        kind, where = base.spots[claim]
        if kind == "card":
            nid, card = sheet.cards[where]
            card["facts"].append(fact)
            sheet.place(fact, nid, card["id"])
            continue
        nid, slot, text, element = sheet.spots[(e, where if kind == "field" else fact)]
        if kind == "field":
            text["facts"].append(fact)
            if element is not None:
                element["facts"].append(fact)
        sheet.place(fact, nid, slot)


def place_refs(ix, base, sheet):
    for e, holder in sheet.holders.items():
        present = {element["id"] for element in sheet.content[holder]["elements"]}
        for source in dict.fromkeys(ix.events[e].get("evidence") or []):
            target, ref = sheet.positions.get("source:" + source), "ref:" + source
            if base.source_home.get(source) == e or target is None or target["node"] == holder or ref in present:
                continue
            sheet.element(holder, {"id": ref, "kind": "ref", "facts": [], "goto": [target["node"]]})
            present.add(ref)


def write_deferred(nodes, sheet, opened):
    for nid in opened:
        entries = []
        for pid in nodes[nid]["children"]:
            held = sheet.content[pid]
            items = ([(t["slot"], t["facts"]) for t in held["texts"]] + [(x["id"], x["facts"]) for x in held["elements"]]
                     + [(card["id"], card["facts"]) for card in held["cards"]])
            for slot, facts in items:
                for fact in facts:
                    if sheet.positions.get(fact) == {"node": pid, "slot": slot}:
                        reason = {"title": "over-head", "summary": "over-body"}.get(slot, "below")
                        entries.append({"fact": fact, "to": pid, "reason": reason})
        sheet.content[nid]["deferred"] = entries


def fill_tree(ix, base, nodes, grades, max_depth):
    """Write every cut's strings, rows, cards and drawn elements, and make the parts of opened events."""
    sheet = Sheet()
    cells = route_cells(base)
    home = {e: cells[(placed_home["route"], e)] for e, placed_home in base.homes.items()}
    opened, collapsed = [], []
    for nid in list(nodes):
        node, budget = nodes[nid], BUDGETS[grades[nid]["grade"]]
        if node["kind"] == "event":
            state = fill_event(ix, base, sheet, nodes, nid, budget, bool(node["_unit"]["need"]),
                               node["depth"] >= max_depth)
            {"open": opened, "collapsed": collapsed}.get(state, []).append(nid)
        elif node["kind"] == "scene":
            fill_scene(ix, base, sheet, nid, node["_unit"]["cells"], budget, home)
        elif node["kind"] == "link":
            sheet.text(nid, event_head(ix, node["event"], budget["head"], [])[1])
            node["goto"] = home[node["event"]][0]
        else:
            for text in upper_texts(ix, node, budget):
                sheet.text(nid, text)
    place_forks(ix, sheet, home, link_cells(base))
    place_legs(ix, base, sheet, nodes, cells, home)
    place_loose_sources(ix, sheet)
    place_claims(ix, base, sheet)
    place_refs(ix, base, sheet)
    for e, event in ix.events.items():
        if e not in base.homes:
            sheet.unplaced.append({"fact": "event:" + e, "reason": "in no route"})
            if text_of(event.get("unknown")):
                sheet.unplaced.append({"fact": "unknown:" + e, "reason": "in no route"})
    for e in base.homes:
        if (e, "unknown") in sheet.spots:
            nid, slot, _, _ = sheet.spots[(e, "unknown")]
            sheet.place("unknown:" + e, nid, slot)
    write_deferred(nodes, sheet, opened)
    sheet.collapsed = sorted(collapsed)
    return sheet


# ---------------------------------------------------------------- story roles

def role_record(value, basis, kinds, override=None):
    return {"value": value, "basis": basis, "legKinds": kinds, "override": override}


def in_leg_role(ix, rid, e):
    mode = ix.metro.get("mode")
    kinds = [kind for _, kind, to in ix.route_legs[rid] if to == e]
    for role in ROLE_ORDER:
        hit = sorted(dict.fromkeys(kind for kind in kinds if leg_kind(kind, mode)["role"] == role))
        if hit:
            return role, "in-leg", hit
    return "development", "default", []


def inner_role(ix, routes, events):
    mode = ix.metro.get("mode")
    legs = list(dict.fromkeys(t for rid in routes for t in ix.route_legs[rid] if t[0] in events and t[2] in events))
    asides = [t for t in legs if leg_kind(t[1], mode)["role"] == "aside"]
    if 2 * len(asides) > len(legs):
        return "aside", "has-aside-leg", sorted(dict.fromkeys(t[1] for t in asides))
    # A stop with the turn role: the legs of its route arriving there make it a turn, by the in-leg priority.
    stops = [(rid, e) for rid in routes for e in dict.fromkeys(ix.stops[rid]) if e in events]
    turns = sorted({kind for rid, e in stops for role, _, kinds in [in_leg_role(ix, rid, e)] if role == "turn"
                    for kind in kinds})
    if turns:
        return "turn", "contains-turn", turns
    return "development", "default", []


def node_scopes(nodes):
    """Node -> (routes it covers, stop events it holds)."""
    scopes = {}

    def visit(nid):
        node, routes = nodes[nid], {}
        for child in node["children"]:
            routes.update(visit(child))
        if node.get("route"):
            routes = {node["route"]: None}
        scopes[nid] = (list(routes), dict.fromkeys(node.get("_events", [])))
        return routes

    visit("cut:root")
    return scopes


def child_role(ix, nodes, scopes, parent, i):
    children = parent["children"]
    last, child = i == len(children) - 1, nodes[children[i]]
    if parent["kind"] == "event":
        return ("intro", "first", []) if i == 0 else ("ending", "last", []) if last else ("development", "default", [])
    if i == 0:
        return "intro", "first", []
    cell = child["kind"] in ("event", "link")
    value, basis, kinds = in_leg_role(ix, child["route"], child["event"]) if cell else inner_role(ix, *scopes[child["id"]])
    if last and (value == "development" if cell else value != "aside"):
        return "ending", "last", []
    return value, basis, kinds


def tree_roles(ix, nodes, overrides):
    scopes = node_scopes(nodes)
    roles = {"cut:root": role_record("intro", "only", [])}
    for nid, node in nodes.items():
        for i, child in enumerate(node["children"]):
            roles[child] = role_record(*child_role(ix, nodes, scopes, node, i))
    for nid, entry in overrides.items():
        if "role" in entry and nid in nodes:
            roles[nid] = role_record(entry["role"], "editorial", roles[nid]["legKinds"],
                                     {"key": "overrides/" + nid, "claims": list(entry["claims"])})
    # A person's role counts: a parent whose middle children were given one no longer needs a role.
    needs = [nid for nid, node in nodes.items() if node["kind"] != "event" and len(node["children"]) >= 3
             and all((roles[c]["value"], roles[c]["basis"]) == ("development", "default") for c in node["children"][1:-1])]
    return roles, sorted(needs)


# ---------------------------------------------------------------- composing

def placement_base(ix, editorial, facts):
    """Everything that does not depend on the tree: homes, claim spots, which events open, and route cells."""
    chosen, rejected = accept_homes(ix, editorial.get("homes", {}), facts)
    homes = route_homes(ix, chosen)
    source_home = source_homes(ix, homes)
    owners = claim_owners(ix, homes)
    spots = {claim: claim_spot(ix, claim, e, source_home) for claim, e in owners.items()}
    captions = {e: [] for e in homes}
    for claim, e in owners.items():
        if spots[claim][0] == "caption":
            captions[e].append(claim)
    own_sources = {e: [s for s in dict.fromkeys(ix.events[e].get("evidence") or []) if source_home.get(s) == e]
                   for e in homes}
    opens = {e: None for e in homes if content_branches(ix, e, captions[e], own_sources[e]) >= 2}
    assets = {}
    for source, paths in editorial.get("assets", {}).items():
        reason = ("no such source" if source not in ix.sources
                  else "the source has no evidence card" if source not in source_home else None)
        if reason:
            rejected.append({"key": "assets/" + source, "reason": reason})
        else:
            assets[source] = paths
    return SimpleNamespace(
        homes=homes, source_home=source_home, owners=owners, spots=spots, captions=captions, own_sources=own_sources,
        units={rid: route_units(ix, rid, homes, opens) for rid in ix.route_ids}, assets=assets,
        chapters=editorial.get("chapters"), event_weights={e: event_weight(ix, e) for e in homes},
        rejected=rejected)


def compose(ix, base, overrides, max_depth):
    nodes = build_tree(ix, base.homes, base.units, base.chapters, max_depth)
    weights = tree_weights(nodes, base.event_weights, overrides, {})
    grades, _ = tree_grades(nodes, weights)
    sheet = fill_tree(ix, base, nodes, grades, max_depth)
    weights = tree_weights(nodes, base.event_weights, overrides,
                           Counter(spot["node"] for spot in sheet.positions.values()))
    grades, ties = tree_grades(nodes, weights)
    roles, needs_role = tree_roles(ix, nodes, overrides)
    return SimpleNamespace(nodes=nodes, weights=weights, grades=grades, ties=ties, roles=roles,
                           needs_role=needs_role, sheet=sheet)


def housed_within(nodes, positions, fact, nid):
    at = positions[fact]["node"] if fact in positions else None
    while at is not None:
        if at == nid:
            return True
        at = nodes[at]["parent"]
    return False


def linked_events(nodes, content, nid):
    """Events reached from this subtree only through a link node or a link row."""
    found, stack = {}, [nid]
    while stack:
        node = nodes[stack.pop()]
        stack.extend(node["children"])
        if node["kind"] == "link":
            found[node["event"]] = None
        for element in content[node["id"]]["elements"]:
            if element["kind"] == "row" and element.get("goto"):
                found[element["event"]] = None
    return found


def citation_problem(ix, composed, nid, claims, facts):
    if any(fact not in facts for fact in claims):
        return "cites a fact the metro does not have"
    nodes, sheet = composed.nodes, composed.sheet
    linked = linked_events(nodes, sheet.content, nid)

    def by_link(fact):
        kind, _, key = fact.partition(":")
        if kind == "event":
            return key in linked
        return kind == "claim" and ix.claims[key].get("level") == "narrated" and any(key in ix.reach[e] for e in linked)

    if all(housed_within(nodes, sheet.positions, fact, nid) or by_link(fact) for fact in claims):
        return None
    return "cites a fact housed outside the node"


def settle_overrides(ix, base, entries, facts, max_depth):
    """Compose with the overrides that hold up in the tree they themselves produce.

    A weight moves grades, and grades decide which parts an event has, so each override is checked again on the
    tree the accepted ones made. Only parts come and go, and a part's weight moves no event's grade, so the
    accepted set stops changing by the third tree."""
    accepted = {}
    for _ in range(4):
        composed = compose(ix, base, accepted, max_depth)
        passing, rejected = accept_overrides(ix, composed, entries, facts)
        if passing.keys() == accepted.keys():
            return composed, rejected
        accepted = passing
    raise RuntimeError("editorial overrides did not settle")


def accept_overrides(ix, composed, entries, facts):
    accepted, rejected = {}, []
    for nid, entry in entries.items():
        reason = ("no such node" if nid not in composed.nodes
                  else f"weight beyond ±{MAX_OVERRIDE:g}" if "weight" in entry and not abs(entry["weight"]) <= MAX_OVERRIDE
                  else citation_problem(ix, composed, nid, entry["claims"], facts))
        if reason:
            rejected.append({"key": "overrides/" + nid, "reason": reason})
        else:
            accepted[nid] = entry
    return accepted, rejected


def apply_texts(ix, composed, out_nodes, entries, facts):
    """Editorial strings replace a head or body; the facts the slot stood for stay listed."""
    rejected = []
    for key, entry in entries.items():
        nid, _, slot = key.rpartition("#")
        node = out_nodes.get(nid)
        target = next((t for t in node["texts"] if t["slot"] == slot), None) if node and slot in ("head", "body") else None
        reason = ("no such node" if node is None
                  else "no such slot" if target is None
                  else f"longer than the {slot} budget" if len(entry["text"]) > node["budget"][slot]
                  else citation_problem(ix, composed, nid, entry["claims"], facts))
        if reason:
            rejected.append({"key": "texts/" + key, "reason": reason})
            continue
        for name in ("text", "source", "needsText", "missing"):
            target.pop(name, None)
        target.update(text=entry["text"], source={"kind": "narrated", "claims": list(entry["claims"]),
                                                  "key": "texts/" + key})
    return rejected


# ---------------------------------------------------------------- output

def node_span(ix, events):
    timed = sorted((ix.time[e], i, e) for i, e in enumerate(events) if ix.time[e] is not None)
    if not timed:
        return {"start": None, "end": None}
    return {"start": ix.events[timed[0][2]]["time"], "end": ix.events[timed[-1][2]]["time"]}


def output_nodes(ix, composed):
    out = {}
    for nid, node in composed.nodes.items():
        content, grade = composed.sheet.content[nid], composed.grades[nid]
        record = {key: value for key, value in node.items() if not key.startswith("_")}
        if node["kind"] in ("group", "scene", "route", "chapter"):
            record["span"] = node_span(ix, node["_events"])
        record.update(
            open=bool(node["children"]), weight=dict(composed.weights[nid], rank=grade["rank"], tie=grade["tie"]),
            role=composed.roles[nid], grade=grade["grade"], budget=dict(BUDGETS[grade["grade"]]),
            texts=content["texts"], elements=content["elements"], deferred=content["deferred"],
            evidenceCard=node["kind"] == "scene" or bool(content["cards"]), cards=content["cards"])
        out[nid] = record
    return out


def depth_report(ix, base, nodes, positions, max_depth):
    leaves = [node for node in nodes.values() if not node["children"]]
    routes = {}
    for rid in ix.route_ids:
        top = "cut:route:" + rid if "cut:route:" + rid in nodes else base.units[rid][0]["id"] if base.units[rid] else None
        if top is None:
            continue
        deepest, group_levels, stack = 0, 0, [(top, 0)]
        while stack:
            nid, groups = stack.pop()
            deepest = max(deepest, nodes[nid]["depth"]) if not nodes[nid]["children"] else deepest
            group_levels = max(group_levels, groups)
            stack += [(child, groups + (nodes[child]["kind"] == "group")) for child in nodes[nid]["children"]]
        routes[rid] = {"stops": len(ix.stops[rid]), "depth": nodes[top]["depth"], "deepestLeaf": deepest,
                       "groupLevels": group_levels}

    def by_depth(depths):
        return {str(depth): count for depth, count in sorted(Counter(depths).items())}

    return {"max": max(node["depth"] for node in nodes.values()),
            "nodesByDepth": by_depth(node["depth"] for node in nodes.values()),
            "leavesByDepth": by_depth(node["depth"] for node in leaves),
            "eventsByDepth": by_depth(nodes[positions["event:" + e]["node"]]["depth"]
                                      for e in ix.events if "event:" + e in positions),
            "overDepth": sorted(node["id"] for node in leaves if node["depth"] > max_depth),
            "routes": routes}


def make_report(ix, base, composed, nodes, facts, max_depth, rejected):
    positions = composed.sheet.positions
    missing = Counter()
    for node in nodes.values():
        texts = node["texts"] + [element["text"] for element in node["elements"] if "text" in element]
        missing.update(text["missing"] for text in texts if "missing" in text)
        missing["asset"] += sum(1 for card in node["cards"] if not card["assets"])
    # An absent weight term is one absent table entry per placed event, whether it is a cut or a scene row.
    for record in base.event_weights.values():
        missing.update({"observed": "claims", "primary": "manuscript.byEvent"}[term] for term in record["missing"])
    ordered = [nodes[nid] for nid in sorted(nodes)]
    over_budget = [{"node": node["id"], "slot": text["slot"]} for node in ordered if not node["children"]
                   for text in node["texts"]
                   if text["medium"] == "caption" and "text" in text and len(text["text"]) > node["budget"]["body"]]
    known_kinds = set(LEG_KINDS) | (set(DESIGN_LEG_KINDS) if ix.metro.get("mode") == "design" else set())
    kinds_seen = Counter(triple[1] for triple in ix.legs if canonical_kind(triple[1]) not in known_kinds)
    return {
        "counts": {"nodes": len(nodes), "byKind": dict(sorted(Counter(n["kind"] for n in nodes.values()).items())),
                   "facts": {kind: sum(1 for k in facts.values() if k == kind)
                             for kind in ("event", "leg", "transfer", "claim", "unknown", "source")},
                   "links": sum(1 for n in nodes.values() if n["kind"] == "link")
                   + sum(1 for n in nodes.values() for el in n["elements"] if el["kind"] == "row" and el.get("goto")),
                   "cards": sum(len(n["cards"]) for n in nodes.values())},
        "depth": depth_report(ix, base, nodes, positions, max_depth),
        "unplaced": composed.sheet.unplaced,
        "needsText": [{"node": node["id"], "slot": text["slot"]} for node in ordered for text in node["texts"]
                      if "needsText" in text],
        "missing": {key: count for key, count in sorted(missing.items()) if count},
        "needsJudgment": [] if base.chapters else [{"node": "cut:root",
                                                    "what": "first split computed without editorial chapters"}],
        "needsRole": composed.needs_role,
        "unmappedKinds": dict(sorted(kinds_seen.items())),
        "ties": composed.ties,
        "overBudget": over_budget,
        "collapsedAtCap": composed.sheet.collapsed,
        "brokenGroups": [node["id"] for node in ordered if node.get("grouping", {}).get("breaks")],
        "editorialRejected": sorted(rejected, key=lambda r: r["key"]),
    }


def plan_placement(metro, editorial, max_depth, metro_sha, editorial_sha):
    ix = index_metro(metro)
    facts = fact_table(ix)
    editorial = editorial or {}
    base = placement_base(ix, editorial, facts)
    composed, rejected = settle_overrides(ix, base, editorial.get("overrides", {}), facts, max_depth)
    nodes = output_nodes(ix, composed)
    rejected = base.rejected + rejected + apply_texts(ix, composed, nodes, editorial.get("texts", {}), facts)
    repository = metro.get("repository")
    return {
        "schema": SCHEMA,
        "input": {"metro": {"sha256": metro_sha, "repository": repository if isinstance(repository, str) else None},
                  "editorial": {"sha256": editorial_sha} if editorial_sha else None},
        "settings": {"maxDepth": max_depth, "minChildren": MIN_CHILDREN, "maxChildren": MAX_CHILDREN,
                     "sceneMax": SCENE_MAX, "budgets": BUDGETS, "legKinds": LEG_KINDS,
                     "weight": {"formula": FORMULA, "aggregate": "mean"},
                     "grade": {"largeLead": LARGE_LEAD, "smallGap": SMALL_GAP}},
        "root": "cut:root",
        "nodes": nodes,
        "positions": composed.sheet.positions,
        "homes": base.homes,
        "report": make_report(ix, base, composed, nodes, facts, max_depth, rejected),
    }


def not_json(token):
    raise ValueError(f"{token} is not a JSON number")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metro", required=True, type=Path)
    parser.add_argument("--editorial", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--max-depth", type=int, default=5)
    args = parser.parse_args()
    if args.max_depth < 1:
        parser.error("--max-depth must be at least 1")
    metro_bytes = args.metro.read_bytes()
    metro = json.loads(metro_bytes)
    editorial, editorial_sha = None, None
    if args.editorial:
        editorial_bytes = args.editorial.read_bytes()
        editorial_sha = hashlib.sha256(editorial_bytes).hexdigest()
        try:
            editorial = json.loads(editorial_bytes, parse_constant=not_json)
            errors = editorial_errors(editorial)
        except ValueError as err:
            errors = [f"editorial: not JSON: {err}"]
        if not errors and "chapters" in editorial:
            errors = chapter_errors(editorial["chapters"], [route["id"] for route in metro.get("routes") or []])
        if errors:
            print("\n".join(errors), file=sys.stderr)
            sys.exit(2)
    plan = plan_placement(metro, editorial, args.max_depth, hashlib.sha256(metro_bytes).hexdigest(), editorial_sha)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
                        encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
