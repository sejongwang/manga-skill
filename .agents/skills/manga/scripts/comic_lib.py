"""Shared helpers for the comic stages: files, ids, plan walking, fact scope, and the lead of an event."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

SKILL = Path(__file__).resolve().parents[1]
STRINGS = SKILL / "assets" / "strings.json"
SCRIPT_SCHEMA = "manga/metro-comic-script/v1"
DRAWN = ("root", "chapter", "route", "event", "link", "scene")
TEXT_SLOTS = ("head", "body")


# ---------------------------------------------------------------- files and ids

def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=reject_constant)


def reject_constant(name):
    raise ValueError(f"{name} is not allowed in JSON")


def dumps(doc):
    return json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"


def write_json(path, doc):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(doc), encoding="utf-8", newline="\n")


def write_json_atomically(path, script):
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as handle:
        pending = Path(handle.name)
        try:
            handle.write(dumps(script))
            handle.close()
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def slug(value):
    return re.sub(r"[^A-Za-z0-9._-]", "_", value)


def load_strings(path, lang):
    """The strings table for one language; KeyError when the table has no such language."""
    table = load_json(path)
    if lang not in table:
        raise KeyError(f"{path} has no language {lang!r} (has {', '.join(sorted(table))})")
    return table[lang]


# ---------------------------------------------------------------- plan walking

def preorder(plan, nid=None):
    """Node ids under nid (default the root), a parent before its children, children in story order."""
    out, stack = [], [nid or plan["root"]]
    while stack:
        current = stack.pop()
        out.append(current)
        stack.extend(reversed(plan["nodes"][current]["children"]))
    return out


def facts_by_node(plan):
    """node id -> facts housed on that node, in positions key order."""
    out = {}
    for fact, spot in plan["positions"].items():
        out.setdefault(spot["node"], []).append(fact)
    return out


def subtree_facts(plan, nid, housed=None):
    housed = housed if housed is not None else facts_by_node(plan)
    return [fact for node in preorder(plan, nid) for fact in housed.get(node, [])]


def housed_within(plan, fact, nid):
    at = plan["positions"][fact]["node"] if fact in plan["positions"] else None
    while at is not None:
        if at == nid:
            return True
        at = plan["nodes"][at]["parent"]
    return False


def event_nodes(plan):
    """event id -> the id of its event node, in plan pre-order."""
    return {plan["nodes"][nid]["event"]: nid for nid in preorder(plan) if plan["nodes"][nid]["kind"] == "event"}


def home_route(plan, e):
    return plan["homes"][e]["route"]


def text_slot(node, name):
    return next((t for t in node["texts"] if t["slot"] == name), None)


def needs_text(plan):
    """[(node id, slot, reason)] for every head or body slot that says needsText on a drawn node, in pre-order.

    A slot whose budget is 0 cannot hold a sentence, so it asks for none."""
    out = []
    for nid in preorder(plan):
        node = plan["nodes"][nid]
        if node["kind"] in DRAWN:
            out += [(nid, t["slot"], t["needsText"]) for t in node["texts"]
                    if t["slot"] in TEXT_SLOTS and "needsText" in t and node["budget"][t["slot"]] > 0]
    return out


def linked_events(plan, nid):
    """Events this subtree reaches only through a link node or a link row."""
    found = {}
    for node_id in preorder(plan, nid):
        node = plan["nodes"][node_id]
        if node["kind"] == "link":
            found[node["event"]] = None
        for element in node["elements"]:
            if element["kind"] == "row" and element.get("goto"):
                found[element["event"]] = None
    return list(found)


def text_owner(plan, nid, homes):
    """The home route whose writer fills this node's texts: the node's own route when it is a home route, else the
    home route of the first event cell under it, else of the first event it links to."""
    node = plan["nodes"][nid]
    if node.get("route") in homes:
        return node["route"]
    for node_id in preorder(plan, nid):
        child = plan["nodes"][node_id]
        if child["kind"] == "event":
            return home_route(plan, child["event"])
        for element in child["elements"]:
            if element["kind"] == "row" and not element.get("goto"):
                return home_route(plan, element["event"])
    for e in linked_events(plan, nid):
        return home_route(plan, e)
    return None


# ---------------------------------------------------------------- metro

def instant(value):
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def route_by_id(metro, rid):
    return next(r for r in metro["routes"] if r["id"] == rid)


def reach_claims(metro, e):
    """Claim ids an event reaches through its own claims, transitively, in first-seen order."""
    claims = metro.get("claims") or {}
    seen, stack = {}, list(reversed(metro["events"][e].get("claims") or []))
    while stack:
        claim = stack.pop()
        if claim in seen or claim not in claims:
            continue
        seen[claim] = None
        stack.extend(reversed(claims[claim].get("claims") or []))
    return list(seen)


def leg_ends(fact):
    """(from, kind, to) of a leg fact id `leg:<from>><kind>><to>`."""
    body = fact.split(":", 1)[1]
    start, _, rest = body.partition(">")
    kind, _, end = rest.rpartition(">")
    return start, kind, end


# ---------------------------------------------------------------- lead

def previous_stop(metro, rid, e):
    """The stop before the first visit of e on route rid, or None when e is the route's first stop."""
    stops = route_by_id(metro, rid)["stops"]
    i = stops.index(e)
    return stops[i - 1] if i else None


def leg_kind(metro, rid, start, end):
    kinds = [leg["kind"] for leg in route_by_id(metro, rid).get("legs") or [] if leg["from"] == start and leg["to"] == end]
    return kinds[0] if kinds else None


def gap_tag(strings, start, end):
    """Display tag for the time between two datetimes (section 8): None under 1 hour or when a time is absent."""
    if start is None or end is None:
        return None
    hours = (end - start).total_seconds() / 3600
    if hours < 1:
        return None
    days = (end.astimezone(timezone.utc).date() - start.astimezone(timezone.utc).date()).days
    gap = strings["gap"]
    if days == 0:
        return gap["sameDay"].replace("{n}", str(int(hours)))
    if days == 1:
        return gap["nextDay"]
    if days <= 13:
        return gap["days"].replace("{n}", str(days))
    return gap["weeks"].replace("{n}", str(days // 7))


def connector(strings, kind):
    table = strings["connector"]
    return table.get(kind.replace("-", "_"), table["default"]) if kind is not None else table["default"]


def lead(plan, metro, strings, e):
    """The step into e from the previous stop on its home route, or None for the route's first stop."""
    rid = home_route(plan, e)
    before = previous_stop(metro, rid, e)
    if before is None:
        return None
    kind = leg_kind(metro, rid, before, e)
    start, end = instant(metro["events"][before].get("time")), instant(metro["events"][e].get("time"))
    hours = round((end - start).total_seconds() / 3600, 2) if start and end else None
    return {"from": before, "legKind": kind, "hours": hours, "tag": gap_tag(strings, start, end),
            "connector": connector(strings, kind)}


def avoid(metro, e):
    unknown = metro["events"][e].get("unknown")
    return [unknown] if isinstance(unknown, str) and unknown.strip() else []


# ---------------------------------------------------------------- scope

def event_scope_problem(plan, metro, e, fact, event_node):
    """Why fact may not be cited inside events.<e>, or None when it may (contract section 3, rule 4)."""
    if fact not in plan["positions"]:
        return "is not a fact of the plan"
    if housed_within(plan, fact, event_node):
        return None
    kind, _, key = fact.partition(":")
    if kind == "leg" and e in (leg_ends(fact)[0], leg_ends(fact)[2]):
        return None
    if kind == "event" and key != e and key in route_by_id(metro, home_route(plan, e))["stops"]:
        return None
    return f"is housed outside {event_node}"


def text_scope_problem(plan, metro, nid, fact, linked):
    """Why fact may not be cited by texts["<nid>#..."], or None (housed in the subtree, or the link exception)."""
    if fact not in plan["positions"]:
        return "is not a fact of the plan"
    if housed_within(plan, fact, nid):
        return None
    kind, _, key = fact.partition(":")
    if kind == "event" and key in linked:
        return None
    claims = metro.get("claims") or {}
    if (kind == "claim" and claims.get(key, {}).get("level") == "narrated"
            and any(key in reach_claims(metro, x) for x in linked)):
        return None
    return f"is housed outside {nid}"
