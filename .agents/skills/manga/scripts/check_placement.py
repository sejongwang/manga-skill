"""Recompute the completeness checks of a placement plan from its metro, without the planner's code."""
import argparse
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[1] / "assets" / "metro-placement-plan.schema.json"
BUDGETS = {"large": {"head": 20, "body": 64}, "medium": {"head": 15, "body": 40}, "small": {"head": 10, "body": 0}}
LARGE_LEAD, SMALL_GAP = 1.0, 2.0
ROLE = {**dict.fromkeys(["reverts", "reapplies", "fixes", "proposes_to_fix", "review_dismissed", "addressed_by"], "turn"),
        **dict.fromkeys(["published_in", "tested_change_published", "merge_commit", "included_in_merged_pr"], "ending"),
        **dict.fromkeys(["alternative", "cross_reference"], "aside"),
        **dict.fromkeys(["chronology", "followup", "same_surface", "ported_to", "audits", "tested_by", "git_parent",
                         "pr_commit", "reviewed_revision", "ref_beforeCommit", "ref_afterCommit", "thread_event"],
                        "development")}
# Kinds that order stops in time. Every other kind in the table ties stops to one surface; unknown kinds order.
SEQUENCE = {"chronology", "followup", "published_in", "tested_change_published", "git_parent", "cross_reference",
            "ref_beforeCommit", "ref_afterCommit", "thread_event"}
DESIGN_ROLE = {
    **dict.fromkeys(["calls", "reads", "writes", "depends_on", "composes", "triggers", "implements", "routes_to"], "development"),
    "guards": "turn",
    **dict.fromkeys(["contrast", "tradeoff"], "aside"),
}
PRIORITY = ["aside", "turn", "ending", "development"]
PARTS = ["story", "unknown", "evidence"]
SCENE_MAX = 4
KEY_SECTIONS = ("texts/", "overrides/", "homes/", "assets/", "chapters/")
NAMES = ["schema", "tree", "coverage", "trace", "summary", "budget", "homes", "weight", "report",
         "story-order", "roles", "legs", "event-cuts", "groups"]
# report.missing names the absent input table behind a weight term.
TERM_TABLE = {"observed": "claims", "primary": "manuscript.byEvent"}
SHOWN = 20
TOL = 5e-4


def unescape(token):
    return token.replace("~1", "/").replace("~0", "~")


def escape(token):
    return token.replace("~", "~0").replace("/", "~1")


def pointer(doc, path):
    for token in path.split("/")[1:]:
        token = unescape(token)
        doc = doc[int(token)] if isinstance(doc, list) else doc[token]
    return doc


def sha12(text):
    return hashlib.sha1(text.encode()).hexdigest()[:12]


def close(a, b, tol=TOL):
    return a is not None and b is not None and abs(a - b) <= tol


def instant(value):
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).timestamp()


def text_object(item):
    """The text an item shows: a text itself, or the text of a row or fork element."""
    return item if "slot" in item else item.get("text") if isinstance(item.get("text"), dict) else {}


def spelled(kind):
    """Leg kinds are spelled with underscores; a hyphenated spelling names the same kind."""
    return kind.replace("-", "_")


def role_of(kind, mode=None):
    key = spelled(kind)
    if key in ROLE:
        return ROLE[key]
    if mode == "design" and key in DESIGN_ROLE:
        return DESIGN_ROLE[key]
    return "development"


def is_surface(kind, mode=None):
    key = spelled(kind)
    if key in ROLE:
        return key not in SEQUENCE
    return mode == "design" and key in DESIGN_ROLE


def filled(value):
    return isinstance(value, str) and value != ""


def occurrence(prefix, nid):
    """1 for '<prefix>', n for '<prefix>:<n>', None when nid is neither."""
    if nid == prefix:
        return 1
    tail = nid[len(prefix) + 1:] if nid.startswith(prefix + ":") else ""
    return int(tail) if tail.isdigit() else None


class Metro:
    """Everything the contract derives from the metro alone."""

    def __init__(self, metro):
        self.raw = metro
        self.events = metro.get("events") or {}
        self.routes = metro.get("routes") or []
        self.claims = metro.get("claims")
        self.sources = metro.get("sources") or {}
        self.transfers = metro.get("transfers") or {}
        self.on = defaultdict(list)
        for route in self.routes:
            for e in dict.fromkeys(route["stops"]):
                self.on[e].append(route["id"])
        self.legs = {}
        for route in self.routes:
            for leg in route.get("legs", []):
                self.legs.setdefault(f"leg:{leg['from']}>{leg['kind']}>{leg['to']}", leg)
        table = self.claims or {}
        self.reach = {}
        for e, event in self.events.items():
            seen, stack = [], list(event.get("claims") or [])
            while stack:
                c = stack.pop()
                if c in table and c not in seen:
                    seen.append(c)
                    stack.extend(table[c].get("claims") or [])
            self.reach[e] = set(seen)
        self.reached = set().union(*self.reach.values())
        # An event in no route has no cut, so it owns no claim.
        self.owner = {}
        for e in self.events:
            for c in sorted(self.reach[e]) if self.on[e] else ():
                self.owner.setdefault(c, e)
        self.universe = {
            "event": list(self.events), "leg": list(self.legs), "transfer": list(self.transfers),
            "claim": list(table), "unknown": [e for e, v in self.events.items() if v.get("unknown")],
            "source": list(self.sources)}
        self.facts = {f"{kind}:{i}" if kind != "leg" else i for kind, ids in self.universe.items() for i in ids}
        self.citers = defaultdict(list)
        for e, event in self.events.items():
            for s in event.get("evidence") or []:
                self.citers[s].append(e)
        self.leg_cited = {s for leg in self.legs.values() for s in leg.get("evidence") or []}
        self.transfer_cited = {s for t in self.transfers.values() for s in t.get("evidence") or []}
        self.stops = {r["id"]: [e for e in r["stops"] if e in self.events] for r in self.routes}
        self.route_order = [r["id"] for r in self.routes]
        self.route_legs, self.leg_routes = {}, defaultdict(list)
        for route in self.routes:
            triples = list(dict.fromkeys((l["from"], l["kind"], l["to"]) for l in route.get("legs", [])))
            self.route_legs[route["id"]] = triples
            for a, kind, b in triples:
                self.leg_routes[f"leg:{a}>{kind}>{b}"].append(route["id"])
        last = {stops[-1] for stops in self.stops.values() if stops}
        # A branching event: shared by two or more routes and the last stop of none.
        self.binding = {e for e in self.events if len(self.on[e]) > 1 and e not in last}
        self.homes_of_sources = {}

    def source_home(self, s):
        if s not in self.homes_of_sources:
            def key(e):
                ev, moment = self.events[e]["evidence"], instant(self.events[e].get("time"))
                return ev.index(s), len(ev), moment is None, moment or 0.0, e
            citers = [e for e in self.citers[s] if self.on[e]] if s in self.sources else []
            self.homes_of_sources[s] = min(citers, key=key) if citers else None
        return self.homes_of_sources[s]

    def own_sources(self, e):
        return [s for s in dict.fromkeys(self.events[e].get("evidence") or []) if self.source_home(s) == e]

    def caption_claims(self, e):
        """Claims of e that land on their own caption: no equal field string, and not an observed one-source claim."""
        event = self.events[e]
        fields = {event.get(f) for f in ("title", "summary", "detail", "unknown") if filled(event.get(f))}
        out = []
        for c, owner in self.owner.items():
            claim = self.claims[c]
            evidence = claim.get("evidence") or []
            if owner != e or claim.get("text") in fields:
                continue
            if claim.get("level") == "observed" and len(evidence) == 1 and self.source_home(evidence[0]):
                continue
            out.append(c)
        return out

    def branches(self, e):
        """Amendment A1: story text, an unknown, owned sources. One or none means nothing to open."""
        event = self.events[e]
        story = filled(event.get("summary")) or filled(event.get("detail")) or bool(self.caption_claims(e))
        return story + filled(event.get("unknown")) + bool(self.own_sources(e))

    def in_leg(self, route, e):
        """(role, kinds) the legs of this route arriving at e give it, by priority; (None, []) without one."""
        mode = self.raw.get("mode")
        kinds = [kind for _, kind, to in self.route_legs.get(route, []) if to == e]
        for role in PRIORITY:
            hit = sorted({kind for kind in kinds if role_of(kind, mode) == role})
            if hit:
                return role, hit
        return None, []

    def weight(self, e):
        comps, missing = {}, []
        if self.claims is None:
            missing.append("observed")
        else:
            comps["observed"] = math.log2(1 + sum(self.claims[c].get("level") == "observed" for c in self.reach[e]))
        by_event = (self.raw.get("manuscript") or {}).get("byEvent")
        if by_event is None:
            missing.append("primary")
        else:
            comps["primary"] = math.log2(1 + sum(f.get("role") == "primary" for f in by_event.get(e, [])))
        mode = self.raw.get("mode")
        touching = [l for l in self.legs.values() if e in (l["from"], l["to"])]
        comps["turn"] = 2 if any(role_of(l["kind"], mode) == "turn" for l in touching) else 0
        comps["published"] = 1 if any(l["from"] == e and role_of(l["kind"], mode) == "ending"
                                      for l in touching) else 0
        comps["local"] = math.log2((1 + len(touching)) / len(self.on[e]))
        return comps, missing

    def home_route(self, e, claimed):
        """Return (route, basis, key or None). An editorial choice cannot be verified without the editorial file."""
        candidates = self.on[e]
        if len(candidates) == 1:
            return candidates[0], "only-route", None
        if claimed.get("basis") == "editorial" and claimed.get("route") in candidates:
            return claimed["route"], "editorial", None
        primary = self.events[e].get("primaryRoute")
        if primary in candidates:
            return primary, "primaryRoute", None
        keys = {}
        for order, route in enumerate(self.routes):
            if route["id"] not in candidates:
                continue
            legs = route.get("legs", [])
            touch = [l for l in legs if e in (l["from"], l["to"])]
            kinds = Counter(l["kind"] for l in legs)
            den = len(touch) * len(legs)
            fit = Fraction(sum(kinds[l["kind"]] for l in touch), den) if den else Fraction(0)
            inn = sum(l["to"] == e for l in touch)
            keys[route["id"]] = ((-inn, -fit, -len(touch), -len(route["stops"]), order),
                                 {"in": inn, "fit": fit, "deg": len(touch), "stops": len(route["stops"]), "order": order})
        best = min(keys, key=lambda r: keys[r][0])
        return best, "computed", keys[best][1]


class Plan:
    """Indexes over the plan's nodes that several checks share."""

    def __init__(self, plan):
        self.raw = plan
        self.nodes = plan.get("nodes") or {}
        self.positions = plan.get("positions") or {}
        self.unplaced = (plan.get("report") or {}).get("unplaced") or []
        self.sub = {}
        self.linked = {}
        for nid in self.order():
            node = self.nodes[nid]
            here = {node["event"]} if node.get("kind") == "link" and node.get("event") else set()
            here |= {el.get("event") for el in node.get("elements", []) if el.get("kind") == "row" and el.get("goto")}
            sub, linked = {nid}, set(here)
            for c in node.get("children", []):
                if c in self.sub:
                    sub |= self.sub[c]
                    linked |= self.linked[c]
            self.sub[nid], self.linked[nid] = sub, linked

    def order(self):
        """Node ids children-first, cycle-safe."""
        out, seen = [], set()
        for start in self.nodes:
            stack = [(start, False)]
            while stack:
                nid, done = stack.pop()
                if done:
                    out.append(nid)
                    continue
                if nid in seen or nid not in self.nodes:
                    continue
                seen.add(nid)
                stack.append((nid, True))
                stack.extend((c, False) for c in self.nodes[nid].get("children", []))
        return out

    def texts(self, node):
        for t, _ in self.shown(node):
            yield t

    def shown(self, node):
        """(text, element or None) for every text of a node, including the text of a row or fork element."""
        for t in node.get("texts", []):
            yield t, None
        for el in node.get("elements", []):
            if "text" in el:
                yield el["text"], el

    def related(self, a, b):
        """a and b are the same node, or one is an ancestor of the other."""
        return a is not None and b is not None and (a in self.sub.get(b, ()) or b in self.sub.get(a, ()))

    def items(self, node):
        return ([t["slot"] for t in node.get("texts", [])] + [e["id"] for e in node.get("elements", [])]
                + [c["id"] for c in node.get("cards", [])])

    def item(self, nid, slot):
        node = self.nodes.get(nid)
        if node is None:
            return None
        found = [t for t in node.get("texts", []) if t.get("slot") == slot]
        found += [e for e in node.get("elements", []) if e.get("id") == slot]
        found += [c for c in node.get("cards", []) if c.get("id") == slot]
        return found[0] if len(found) == 1 else None

    def route_of(self, nid, metro):
        node = self.nodes[nid]
        if node.get("route"):
            return node["route"]
        for route in metro.routes:
            r = route["id"]
            if node["kind"] == "link" and (nid == f"cut:link:{r}:{node.get('event')}"
                                           or nid.startswith(f"cut:link:{r}:{node.get('event')}:")):
                return r
            if node["kind"] == "scene" and nid[len("cut:scene:"):-13] == r:
                return r
        parent = node.get("parent")
        while parent in self.nodes:
            if self.nodes[parent]["kind"] == "route":
                return self.nodes[parent].get("route") or parent[len("cut:route:"):]
            parent = self.nodes[parent].get("parent")
        return None

    def walk(self, nid):
        """nid and its descendants in story order."""
        out, seen, stack = [], set(), [nid]
        while stack:
            n = stack.pop()
            if n in seen or n not in self.nodes:
                continue
            seen.add(n)
            out.append(n)
            stack.extend(reversed(self.nodes[n].get("children", [])))
        return out

    def cells(self, nid, metro):
        """(route, event, occurrence on that route, is a row) for each stop a unit node holds."""
        node = self.nodes[nid]
        kind, e, r = node.get("kind"), node.get("event"), self.route_of(nid, metro)
        if kind == "event":
            return [(r, e, 1, False)]
        if kind == "link":
            return [(r, e, occurrence(f"cut:link:{r}:{e}", nid), False)]
        if kind == "scene":
            return [(r, el.get("event"), occurrence(f"row:{el.get('event')}", el.get("id")), True)
                    for el in node.get("elements", []) if el.get("kind") == "row"]
        return []

    def cell_map(self, metro):
        """(route, event, occurrence) -> (unit node, is a row)."""
        out = {}
        for nid in self.nodes:
            for r, e, n, row in self.cells(nid, metro):
                out.setdefault((r, e, n), (nid, row))
        return out

    def stops_under(self, nid, metro):
        """(route, event) of every stop held in the subtree, in story order."""
        return [(r, e) for n in self.walk(nid) for r, e, _, _ in self.cells(n, metro)]

    def home_places(self):
        places = defaultdict(list)
        for nid, node in self.nodes.items():
            if node.get("kind") == "event":
                places[node.get("event") or nid[len("cut:event:"):]].append(nid)
            for el in node.get("elements", []):
                if el.get("kind") == "row" and not el.get("goto"):
                    places[el.get("event")].append(nid)
        return places


def check_schema(plan, metro, p):
    from jsonschema import Draft7Validator
    validator = Draft7Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
    return [f"{'/'.join(map(str, e.absolute_path))}: {e.message[:160]}"
            for e in sorted(validator.iter_errors(plan), key=lambda e: list(map(str, e.absolute_path)))]


def check_tree(plan, metro, p):
    bad = []
    root = plan.get("root")
    if root != "cut:root" or p.nodes.get(root, {}).get("kind") != "root":
        bad.append(f"root is {root!r}")
    seen, queue = {}, [(root, None, 0)]
    while queue:
        nid, parent, depth = queue.pop(0)
        if nid in seen:
            bad.append(f"{nid}: reached twice")
            continue
        node = p.nodes.get(nid)
        if node is None:
            bad.append(f"{nid}: child of {parent} does not exist")
            continue
        seen[nid] = depth
        if node.get("id") != nid:
            bad.append(f"{nid}: id field is {node.get('id')!r}")
        if node.get("parent") != parent or node.get("depth") != depth:
            bad.append(f"{nid}: parent/depth {node.get('parent')}/{node.get('depth')}, tree says {parent}/{depth}")
        kids = node.get("children", [])
        # The root stays even when only one child is left under it.
        if not (len(kids) == 0 or 2 <= len(kids) <= 4 or (nid == root and len(kids) == 1)):
            bad.append(f"{nid}: {len(kids)} children")
        if node.get("open") != bool(kids):
            bad.append(f"{nid}: open={node.get('open')} with {len(kids)} children")
        queue.extend((c, nid, depth + 1) for c in kids)
    bad += [f"{nid}: not reachable from the root" for nid in p.nodes if nid not in seen]
    homes = p.home_places()
    for nid, node in p.nodes.items():
        kind, e = node.get("kind"), node.get("event")
        if kind in ("link", "part", "scene") and node.get("children"):
            bad.append(f"{nid}: {kind} has children")
        expected = {"root": "cut:root", "route": f"cut:route:{node.get('route')}", "event": f"cut:event:{e}",
                    "part": f"cut:part:{e}:{node.get('part')}"}.get(kind)
        if kind == "route" and not node.get("route"):
            expected = nid if nid.startswith("cut:route:") else "cut:route:<route>"
        if kind == "event" and not e:
            expected = nid if nid.startswith("cut:event:") else "cut:event:<event>"
        if expected and nid != expected:
            bad.append(f"{nid}: {kind} id should be {expected}")
        if kind == "chapter" and not nid.startswith("cut:chapter:"):
            bad.append(f"{nid}: chapter id")
        if kind == "part" and p.nodes.get(node.get("parent"), {}).get("id") != f"cut:event:{e}":
            bad.append(f"{nid}: part not under cut:event:{e}")
        if kind == "event" and any(p.nodes.get(c, {}).get("kind") != "part" for c in node.get("children", [])):
            bad.append(f"{nid}: event child that is not a part")
        if kind == "group":
            anc = node.get("parent")
            while anc in p.nodes and p.nodes[anc]["kind"] not in ("chapter", "route", "root"):
                anc = p.nodes[anc].get("parent")
            want = f"cut:group:{sha12(str(anc) + chr(10) + chr(10).join(node.get('members', [])))}"
            if nid != want:
                bad.append(f"{nid}: group id should be {want}")
        if kind == "scene":
            rows = [el.get("id", "")[len("row:"):] for el in node.get("elements", []) if el.get("kind") == "row"]
            if not nid.startswith("cut:scene:") or not nid.endswith(":" + sha12("\n".join(rows))):
                bad.append(f"{nid}: scene id does not end with sha1 of its rows")
            if not 2 <= len(rows) <= plan["settings"]["sceneMax"]:
                bad.append(f"{nid}: scene has {len(rows)} rows")
        if kind == "link":
            if not (e and (nid.startswith("cut:link:") and (nid.endswith(":" + e) or f":{e}:" in nid))):
                bad.append(f"{nid}: link id does not name its event")
            if node.get("goto") not in homes.get(e, []) or len(homes.get(e, [])) != 1:
                bad.append(f"{nid}: goto {node.get('goto')} is not the home of {e} ({homes.get(e)})")
        for el in node.get("elements", []):
            for target in el.get("goto", []):
                if target not in p.nodes:
                    bad.append(f"{nid}#{el.get('id')}: goto {target} does not exist")
            if el.get("kind") == "row" and el.get("goto") and el["goto"] != homes.get(el.get("event")):
                bad.append(f"{nid}#{el.get('id')}: goto {el['goto']} is not the home of {el.get('event')}")
    return bad


def check_coverage(plan, metro, p):
    bad = []
    unplaced = [u["fact"] for u in p.unplaced]
    bad += [f"{f}: unplaced twice" for f, n in Counter(unplaced).items() if n > 1]
    bad += [f"{f}: both placed and unplaced" for f in sorted(set(unplaced) & set(p.positions))]
    covered = set(unplaced) | set(p.positions)
    bad += [f"{f}: neither placed nor unplaced" for f in sorted(metro.facts - covered)]
    bad += [f"{f}: not a fact of the metro" for f in sorted(covered - metro.facts)]
    reasons = {u["fact"]: u["reason"] for u in p.unplaced}
    for f, r in reasons.items():
        if not r.strip():
            bad.append(f"{f}: unplaced without a reason")
    homeless = {e for e in metro.events if not metro.on[e]}
    must = {f"event:{e}": "in no route" for e in homeless}
    must |= {f"source:{s}": "cited by nothing" for s in metro.sources
             if not metro.citers[s] and s not in metro.leg_cited and s not in metro.transfer_cited}
    must |= {f"claim:{c}": "reached by no event" for c in metro.universe["claim"] if c not in metro.reached}
    either = {f"unknown:{e}" for e in homeless} | {f"transfer:{t}" for t in metro.transfers if t not in metro.events or t in homeless}
    either |= {f"source:{s}" for s in metro.sources if metro.citers[s] and all(e in homeless for e in metro.citers[s])}
    either |= {f"claim:{c}" for c in metro.reached - set(metro.owner)}
    for f, reason in must.items():
        if reasons.get(f) != reason:
            bad.append(f"{f}: should be unplaced with reason {reason!r}, got {reasons.get(f)!r}")
    for f in reasons:
        if f not in must and f not in either:
            bad.append(f"{f}: unplaced although the contract gives it a place ({reasons[f]!r})")
    for f, pos in sorted(p.positions.items()):
        item = p.item(pos.get("node"), pos.get("slot"))
        if item is None:
            bad.append(f"{f}: position {pos.get('node')}#{pos.get('slot')} names no single item")
        elif f not in item.get("facts", []):
            bad.append(f"{f}: not listed in the facts of {pos['node']}#{pos['slot']}")
    return bad


def check_trace(plan, metro, p):
    bad = []
    for nid, node in p.nodes.items():
        for t in p.texts(node):
            src = t.get("source") or {}
            if "text" not in t:
                continue
            if src.get("kind") == "field":
                try:
                    value = pointer(metro.raw, src["path"])
                except (KeyError, IndexError, ValueError, TypeError):
                    bad.append(f"{nid}#{t.get('slot')}: {src['path']} does not resolve")
                    continue
                if value != t["text"]:
                    bad.append(f"{nid}#{t.get('slot')}: text differs from {src['path']}")
            elif src.get("kind") == "narrated":
                claims = src.get("claims") or []
                if src.get("key") != f"texts/{nid}#{t.get('slot')}":
                    bad.append(f"{nid}#{t.get('slot')}: narrated key {src.get('key')!r}, expected 'texts/{nid}#{t.get('slot')}'")
                if not claims:
                    bad.append(f"{nid}#{t.get('slot')}: narrated text cites nothing")
                bad += [f"{nid}#{t.get('slot')}: narrated text cites unknown fact {c}" for c in claims if c not in metro.facts]
            else:
                bad.append(f"{nid}#{t.get('slot')}: text without a field or narrated source")
    # Capture paths come only from the editorial file, so the plan cannot be traced without it.
    blind = plan.get("input", {}).get("editorial") is not None and p.editorial is None
    if blind:
        bad.append("the plan was made with an editorial file; pass it (--editorial) to trace card assets")
    rejected = {r.get("key") for r in plan["report"].get("editorialRejected", [])}
    assets = (p.editorial or {}).get("assets") or {}
    for nid, node in p.nodes.items():
        for card in node.get("cards", []):
            s = metro.sources.get(card.get("source"))
            if s is None:
                bad.append(f"{nid}#{card.get('id')}: card source {card.get('source')} is not in the metro")
                continue
            want = f"/sources/{escape(card['source'])}/excerpt" if isinstance(s.get("excerpt"), str) else None
            if card.get("excerpt") != want:
                bad.append(f"{nid}#{card.get('id')}: excerpt pointer {card.get('excerpt')!r}, expected {want!r}")
            for field in ("url", "locator"):
                if card.get(field) != s.get(field):
                    bad.append(f"{nid}#{card.get('id')}: {field} differs from the source")
            given = [] if f"assets/{card['source']}" in rejected else assets.get(card["source"], [])
            if not blind and card.get("assets") != given:
                bad.append(f"{nid}#{card.get('id')}: assets {card.get('assets')}, the editorial file gives {given}")
    return bad


def owns_pointer(metro, p, nid, node, el, path):
    """A field text shows its own thing: a row its event, a fork its transfer's reason, a link its event, a route node
    its route; any other text an event or claim housed in the node, above it or below it."""
    table, key, *rest = [unescape(token) for token in path.split("/")[1:]] + [None, None]
    if el is not None:
        if el.get("kind") == "row":
            return table == "events" and key == el.get("event")
        return el.get("kind") == "fork" and table == "transfers" and el.get("id") == f"fork:{key}"
    if table == "events" and node.get("kind") == "link":
        return key == node.get("event")
    if table in ("events", "claims"):
        return p.related(nid, p.positions.get(f"{table[:-1]}:{key}", {}).get("node"))
    if table == "routes":
        ids = [r["id"] for r in metro.routes]
        return node.get("kind") == "route" and str(key).isdigit() and int(key) < len(ids) and ids[int(key)] == node.get("route")
    return False


def check_summary(plan, metro, p):
    bad = []
    level = {c: v.get("level") for c, v in (metro.claims or {}).items()}
    for nid, node in p.nodes.items():
        sub, linked = p.sub.get(nid, {nid}), p.linked.get(nid, set())
        for t, el in p.shown(node):
            path = (t.get("source") or {}).get("path") if (t.get("source") or {}).get("kind") == "field" else None
            if path and "text" in t and not owns_pointer(metro, p, nid, node, el, path):
                bad.append(f"{nid}#{(el or {}).get('id') or t.get('slot')}: shows {path}, which is not its own nor housed in its subtree")
        for t in p.texts(node):
            src = t.get("source") or {}
            cited = list(t.get("facts", [])) + (list(src.get("claims", [])) if src.get("kind") == "narrated" else [])
            for f in cited:
                home = p.positions.get(f, {}).get("node")
                if home in sub:
                    continue
                if f.startswith("event:") and f[len("event:"):] in linked:
                    continue
                if f.startswith("claim:") and level.get(f[6:]) == "narrated" and any(f[6:] in metro.reach.get(e, ()) for e in linked):
                    continue
                bad.append(f"{nid}#{t.get('slot')}: cites {f} housed at {home}, outside the subtree")
    return bad


def check_budget(plan, metro, p):
    bad = []
    settings = plan.get("settings", {})
    if settings.get("budgets") != BUDGETS:
        bad.append(f"settings.budgets {settings.get('budgets')} differ from the contract {BUDGETS}")
    over = {(o["node"], o["slot"]) for o in plan["report"]["overBudget"]}
    seen = set()
    for nid, node in p.nodes.items():
        budget = node.get("budget", {})
        if budget != BUDGETS.get(node.get("grade")):
            bad.append(f"{nid}: budget {budget} does not match grade {node.get('grade')}")
        for t in node.get("texts", []):
            if "text" not in t:
                continue
            n = len(t["text"])
            if t["slot"] == "head" and n > budget.get("head", 0):
                bad.append(f"{nid}#head: {n} chars over head budget {budget.get('head')}")
            if t["slot"] != "head" and t.get("medium") == "caption" and n > budget.get("body", 0):
                seen.add((nid, t["slot"]))
                if node.get("children"):
                    bad.append(f"{nid}#{t['slot']}: {n} chars over body budget on a node that opens")
                if (nid, t["slot"]) not in over:
                    bad.append(f"{nid}#{t['slot']}: over body budget but not in report.overBudget")
    bad += [f"{n}#{s}: in report.overBudget but not over budget" for n, s in sorted(over - seen)]
    return bad + head_rules(plan, metro, p)


def fitting(value, limit, path):
    """The field path a computed slot shows: the value when it fits, else None (needsText), or 'missing'."""
    return "missing" if not filled(value) else path if len(value) <= limit else None


def event_head(metro, e, limit):
    event = metro.events.get(e, {})
    for field in ("title", "label"):
        if filled(event.get(field)) and len(event[field]) <= limit:
            return f"/events/{escape(e)}/{field}"
    return None


def head_rules(plan, metro, p):
    """Computed heads and bodies: an event or link head is its title, else its label, within the head budget; a
    route shows its title and question; a group of one shared event shows that event's head; every other upper
    slot waits for an editorial text. A narrated text replaces any of them."""
    bad, routes = [], {r["id"]: i for i, r in enumerate(metro.routes)}
    for nid, node in p.nodes.items():
        kind, budget = node.get("kind"), node.get("budget", {})
        if kind == "part":
            continue
        texts = {t.get("slot"): t for t in node.get("texts", []) if t.get("slot") in ("head", "body")}
        want = {}
        if kind in ("event", "link"):
            e = node.get("event")
            want["head"] = event_head(metro, e, budget.get("head", 0))
            if kind == "event" and budget.get("body", 0) > 0:
                # A summary over the budget stays out of a leaf's body: the leaf shows it as a caption instead.
                rule = fitting(metro.events.get(e, {}).get("summary"), budget["body"], f"/events/{escape(e)}/summary")
                if rule is not None or node.get("children"):
                    want["body"] = rule
        elif kind == "route":
            if node.get("route") not in routes:
                continue
            route, i = metro.routes[routes[node["route"]]], routes[node["route"]]
            want["head"] = fitting(route.get("title"), budget.get("head", 0), f"/routes/{i}/title")
            want["body"] = fitting(route.get("question"), budget.get("body", 0), f"/routes/{i}/question")
        else:
            grouping = node.get("grouping") or {}
            keys = [k for k in grouping.get("keys", []) if k in metro.events]
            one = kind == "group" and grouping.get("basis") == "shared-event" and len(keys) == 1
            want["head"] = event_head(metro, keys[0], budget.get("head", 0)) if one else None
            if budget.get("body", 0) > 0:
                want["body"] = None
        for slot in sorted(set(want) | set(texts)):
            t = texts.get(slot)
            if t is None or slot not in want:
                bad.append(f"{nid}#{slot}: {'missing' if t is None else 'a slot this kind of cut does not have'}")
            elif (t.get("source") or {}).get("kind") != "narrated":
                got = "missing" if "missing" in t else (t.get("source") or {}).get("path") if "text" in t else None
                if got != want[slot]:
                    bad.append(f"{nid}#{slot}: shows {got or 'needsText'}, the rule gives {want[slot] or 'needsText'}")
    return bad


def check_homes(plan, metro, p):
    bad = []
    homes = plan.get("homes", {})
    expected = {e for e in metro.events if metro.on[e]}
    bad += [f"{e}: home missing" for e in sorted(expected - set(homes))]
    bad += [f"{e}: home for an event that is in no route" for e in sorted(set(homes) - expected)]
    editorial = plan.get("input", {}).get("editorial") is not None
    for e in sorted(expected & set(homes)):
        h = homes[e]
        route, basis, key = metro.home_route(e, h)
        if basis == "editorial" and not editorial:
            bad.append(f"{e}: editorial home without an editorial input")
        if (h.get("route"), h.get("basis")) != (route, basis):
            bad.append(f"{e}: home {h.get('route')}/{h.get('basis')}, expected {route}/{basis}")
        elif key:
            got = h.get("key") or {}
            num, den = got.get("fitNum"), got.get("fitDen")
            fit = Fraction(num, den) if isinstance(num, int) and isinstance(den, int) and den else (Fraction(0) if num == 0 else None)
            same = all(got.get(k) == key[k] for k in ("in", "deg", "stops")) and fit == key["fit"]
            if not same or got.get("order") not in (key["order"], key["order"] + 1):
                bad.append(f"{e}: home key {got}, expected in={key['in']} fit={key['fit']} deg={key['deg']} "
                           f"stops={key['stops']} order={key['order']}")
    places = p.home_places()
    for e in sorted(expected):
        if len(places.get(e, [])) != 1:
            bad.append(f"{e}: {len(places.get(e, []))} home places {places.get(e, [])[:3]}")
            continue
        place = places[e][0]
        slot = "head" if p.nodes[place].get("kind") == "event" else f"row:{e}"
        if p.positions.get(f"event:{e}") != {"node": place, "slot": slot}:
            bad.append(f"event:{e}: position {p.positions.get(f'event:{e}')} is not its home place {place}#{slot}")
        r = p.route_of(place, metro)
        if r is not None and e in homes and r != homes[e].get("route"):
            bad.append(f"{e}: home place {place} sits on route {r}, home says {homes[e].get('route')}")
    want, got = Counter(), Counter()
    for route in metro.routes:
        for e, n in Counter(route["stops"]).items():
            want[route["id"], e] = n - (route["id"] == homes.get(e, {}).get("route"))
    for nid, node in p.nodes.items():
        if node.get("kind") == "link":
            got[p.route_of(nid, metro), node.get("event")] += 1
        for el in node.get("elements", []):
            if el.get("kind") == "row" and el.get("goto"):
                got[p.route_of(nid, metro), el.get("event")] += 1
    for k in sorted(set(want) | set(got), key=str):
        if want[k] != got[k]:
            bad.append(f"links on {k[0]} to {k[1]}: {got[k]}, expected {want[k]}")
    if plan["report"]["counts"].get("links") != sum(want.values()):
        bad.append(f"report.counts.links {plan['report']['counts'].get('links')}, expected {sum(want.values())}")
    level = {c: v.get("level") for c, v in (metro.claims or {}).items()}
    for f, pos in sorted(p.positions.items()):
        kind, _, i = f.partition(":")
        node, slot = p.nodes.get(pos.get("node"), {}), pos.get("slot")
        item = p.item(pos.get("node"), slot) or {}
        home = p.positions.get(f"event:{i}", {}).get("node")
        if kind == "leg" and (slot != f or item.get("kind") != "leg"):
            bad.append(f"{f}: leg not on an element with its own id")
        elif kind == "transfer" and (slot != f"fork:{i}" or item.get("kind") != "fork" or pos["node"] != home):
            bad.append(f"{f}: transfer not on fork:{i} at the event's home {home}")
        elif kind == "unknown" and not (pos["node"] == home or (node.get("kind") == "part" and node.get("event") == i)):
            bad.append(f"{f}: unknown not at its event's home or part")
        elif kind == "source":
            owner = metro.source_home(i)
            if owner:
                owner_home = p.positions.get(f"event:{owner}", {}).get("node")
                at_owner = node.get("event") == owner or pos["node"] == owner_home
                if item.get("source") != i or not at_owner:
                    bad.append(f"{f}: card not at its home event {owner}")
            elif i in metro.leg_cited:
                if not (item.get("kind") == "leg" and i in (metro.legs.get(slot) or {}).get("evidence", [])):
                    bad.append(f"{f}: not on a leg element that cites it")
            elif not (item.get("kind") == "fork" and i in metro.transfers.get(slot[len("fork:"):], {}).get("evidence", [])):
                bad.append(f"{f}: not on a fork element that cites it")
        elif kind == "claim" and i in metro.owner:
            owner, claim = metro.owner[i], metro.claims[i]
            owner_home = p.positions.get(f"event:{owner}", {}).get("node")
            fields = [t.get("text") for n in p.sub.get(owner_home, ()) for t in p.texts(p.nodes[n])
                      if (t.get("source") or {}).get("path", "").startswith(f"/events/{owner}/")]
            evidence, shown = claim.get("evidence") or [], text_object(item)
            path = (shown.get("source") or {}).get("path", "")
            # The contract tries the three spots in this order.
            if claim.get("text") in fields:
                spot, ok = "the equal field", shown.get("text") == claim["text"] and path.startswith(f"/events/{owner}/")
            elif level[i] == "observed" and len(evidence) == 1 and metro.source_home(evidence[0]):
                spot, ok = "the card", item.get("source") == evidence[0] and "excerpt" in item
            else:
                spot = "its own caption"
                ok = slot == f and (path == f"/claims/{i}/text" or shown.get("missing") == "text")
            if not ok:
                bad.append(f"{f}: at {pos['node']}#{slot}, the contract puts it at {spot}")
            if spot != "the card" and (owner_home is None
                                       or pos["node"] not in p.sub.get(owner_home, set()) | {owner_home}):
                bad.append(f"{f}: placed at {pos['node']}, outside the home of its event {owner}")
    return bad


def sibling_grades(values):
    """Expected (rank, tie, grades) for one sibling list; a grade is a set when it sits exactly on a threshold."""
    order = sorted(range(len(values)), key=lambda i: (-values[i], i))
    rank = {i: r + 1 for r, i in enumerate(order)}
    tie = [sum(abs(v - w) < 1e-9 for w in values) > 1 for v in values]
    top = values[order[0]]

    # Values carry four decimals, so a difference rounded to four decimals sits on a threshold exactly.
    def cmp(diff, threshold, above, below):
        return {above} if round(diff, 4) >= threshold else {below}
    grades = {}
    for i in range(len(values)):
        if i == order[0]:
            lead = top - values[order[1]] if len(values) > 1 else math.inf
            grades[i] = cmp(lead, LARGE_LEAD, "large", "medium")
        else:
            grades[i] = cmp(top - values[i], SMALL_GAP, "small", "medium")
    return rank, tie, grades


def check_weight(plan, metro, p):
    bad = []
    if plan.get("settings", {}).get("grade") != {"largeLead": LARGE_LEAD, "smallGap": SMALL_GAP}:
        bad.append(f"settings.grade {plan.get('settings', {}).get('grade')} differs from the contract")
    event_weight = {e: metro.weight(e) for e in metro.events if metro.on[e]}
    for nid, node in p.nodes.items():
        w = node.get("weight", {})
        target = w.get("computed") if w.get("override") else w.get("value")
        kind = node.get("kind")
        if w.get("override") and "computed" not in w:
            bad.append(f"{nid}: override without the computed value")
        if w.get("override") and w["override"].get("key") != f"overrides/{nid}":
            bad.append(f"{nid}: weight override key {w['override'].get('key')!r}, expected 'overrides/{nid}'")
        if kind == "event":
            comps, missing = event_weight.get(node.get("event"), ({}, []))
            got = w.get("components", {})
            if set(got) != set(comps) or not all(close(got[k], comps[k], 1.5e-4) for k in comps):
                bad.append(f"{nid}: components {got}, expected {{{', '.join(f'{k}: {v:.4f}' for k, v in comps.items())}}}")
            if not close(target, sum(got.values())) or not close(target, sum(comps.values())):
                bad.append(f"{nid}: value {target} is not the sum of its components")
            if sorted(w.get("missing", [])) != sorted(missing):
                bad.append(f"{nid}: missing {w.get('missing')}, expected {missing}")
            if w.get("aggregate") is not None:
                bad.append(f"{nid}: event weight with aggregate {w.get('aggregate')}")
        elif kind == "part":
            n = sum(pos.get("node") == nid for pos in p.positions.values())
            if set(w.get("components", {})) != {"facts"} or not close(w["components"]["facts"], math.log2(1 + n), 1.5e-4) \
                    or not close(target, math.log2(1 + n)):
                bad.append(f"{nid}: part weight {w.get('components')}, expected facts={math.log2(1 + n):.4f} ({n} facts)")
        elif kind == "link":
            if w.get("components") != {"link": 0} or target != 0:
                bad.append(f"{nid}: link weight {w.get('components')} value {target}")
        else:
            if kind == "scene":
                rows = [el.get("event") for el in node.get("elements", []) if el.get("kind") == "row" and not el.get("goto")]
                want = {e: sum(event_weight[e][0].values()) for e in rows if e in event_weight}
                absent = sorted({term for e in rows if e in event_weight for term in event_weight[e][1]})
            else:
                want = {c: p.nodes[c]["weight"]["value"] for c in node.get("children", [])
                        if c in p.nodes and p.nodes[c].get("kind") != "link"}
                absent = []
            if sorted(w.get("missing", [])) != absent:
                bad.append(f"{nid}: missing {w.get('missing')}, its rows lack {absent}")
            got = w.get("components", {})
            if set(got) != set(want) or not all(close(got[k], want[k]) for k in want):
                bad.append(f"{nid}: components {sorted(got)[:4]} do not match the {'rows' if kind == 'scene' else 'children'}")
            mean = sum(want.values()) / len(want) if want else 0
            if not close(target, mean):
                bad.append(f"{nid}: value {target}, mean of components is {mean:.4f}")
            if w.get("aggregate") != "mean":
                bad.append(f"{nid}: aggregate {w.get('aggregate')}")
    ties = set()
    root = p.nodes.get(plan.get("root"), {})
    if root:
        w = root.get("weight", {})
        if (w.get("rank"), w.get("tie"), root.get("grade")) != (1, False, "large"):
            bad.append(f"{plan['root']}: rank/tie/grade {w.get('rank')}/{w.get('tie')}/{root.get('grade')}, expected 1/False/large")
    for nid, node in p.nodes.items():
        kids = [c for c in node.get("children", []) if c in p.nodes]
        if not kids:
            continue
        values = [p.nodes[c]["weight"]["value"] for c in kids]
        rank, tie, grades = sibling_grades(values)
        if tie[sorted(range(len(kids)), key=lambda i: (-values[i], i))[0]]:
            ties.add(nid)
        for i, c in enumerate(kids):
            w = p.nodes[c]["weight"]
            if (w.get("rank"), w.get("tie")) != (rank[i], tie[i]):
                bad.append(f"{c}: rank/tie {w.get('rank')}/{w.get('tie')}, expected {rank[i]}/{tie[i]}")
            expected_grades = {"small"} if p.nodes[c].get("kind") == "link" else grades[i]
            if p.nodes[c].get("grade") not in expected_grades:
                bad.append(f"{c}: grade {p.nodes[c].get('grade')}, expected {'/'.join(sorted(expected_grades))}")
    reported = set(plan["report"].get("ties", []))
    bad += [f"{n}: top weight tied but not in report.ties" for n in sorted(ties - reported)]
    bad += [f"{n}: in report.ties but its top weight is not tied" for n in sorted(reported - ties)]
    return bad


def recount(plan, metro, p):
    nodes = p.nodes
    leaves = [n for n in nodes.values() if not n.get("children")]
    places = p.home_places()
    missing = Counter(t["missing"] for n in nodes.values() for t in p.texts(n) if "missing" in t)
    missing["asset"] = sum(1 for n in nodes.values() for c in n.get("cards", []) if not c.get("assets"))
    # An absent weight term counts once per placed event: an event cut, or a home row of a scene.
    for n in nodes.values():
        if n.get("kind") == "event":
            missing.update(TERM_TABLE.get(term, term) for term in n.get("weight", {}).get("missing", []))
        elif n.get("kind") == "scene":
            missing.update(TERM_TABLE.get(term, term) for el in n.get("elements", [])
                           if el.get("kind") == "row" and not el.get("goto") and el.get("event") in metro.events
                           for term in metro.weight(el["event"])[1])
    return {
        "nodes": len(nodes),
        "byKind": dict(sorted(Counter(n["kind"] for n in nodes.values()).items())),
        "maxDepth": max((n["depth"] for n in nodes.values()), default=0),
        "nodesByDepth": {str(k): v for k, v in sorted(Counter(n["depth"] for n in nodes.values()).items())},
        "leavesByDepth": {str(k): v for k, v in sorted(Counter(n["depth"] for n in leaves).items())},
        "eventPlacesByDepth": {str(k): v for k, v in sorted(Counter(nodes[ps[0]]["depth"] for ps in places.values() if len(ps) == 1).items())},
        "needsText": sorted((n["id"], t["slot"]) for n in nodes.values() for t in p.texts(n) if "needsText" in t),
        "missing": {k: v for k, v in sorted(missing.items()) if v},
        "overDepth": sorted(n["id"] for n in leaves if n["depth"] > plan["settings"]["maxDepth"]),
        "cards": sum(len(n.get("cards", [])) for n in nodes.values()),
    }


def check_report(plan, metro, p):
    bad = []
    report, counted = plan["report"], recount(plan, metro, p)
    depth, counts = report["depth"], report["counts"]

    def same(name, got, want):
        if got != want:
            bad.append(f"{name}: report {json.dumps(got, ensure_ascii=False)[:200]}, recount {json.dumps(want, ensure_ascii=False)[:200]}")
    nonzero = lambda d: {k: v for k, v in d.items() if v}
    same("counts.nodes", counts["nodes"], counted["nodes"])
    same("counts.byKind", nonzero(counts["byKind"]), counted["byKind"])
    same("counts.cards", counts["cards"], counted["cards"])
    same("counts.facts", nonzero(counts["facts"]), nonzero({kind: len(ids) for kind, ids in metro.universe.items()}))
    same("depth.max", depth["max"], counted["maxDepth"])
    same("depth.nodesByDepth", nonzero(depth["nodesByDepth"]), counted["nodesByDepth"])
    same("depth.leavesByDepth", nonzero(depth["leavesByDepth"]), counted["leavesByDepth"])
    # eventsByDepth counts each event once, at the depth of the cut that holds its head or row.
    same("depth.eventsByDepth", nonzero(depth["eventsByDepth"]), counted["eventPlacesByDepth"])
    same("depth.overDepth", sorted(depth["overDepth"]), counted["overDepth"])
    same("needsText", sorted((s["node"], s["slot"]) for s in report["needsText"]), counted["needsText"])
    same("missing", nonzero(report["missing"]), counted["missing"])
    bad += [f"editorialRejected key {r['key']!r} does not name its section ({', '.join(KEY_SECTIONS)})"
            for r in report["editorialRejected"] if not r["key"].startswith(KEY_SECTIONS)]
    if plan.get("input", {}).get("editorial") is not None and p.editorial is None:
        return bad + ["the plan was made with an editorial file; pass it (--editorial) to account for its entries"]
    return bad + editorial_fates(plan, p)


def editorial_fates(plan, p):
    """Every entry of the editorial file is applied as written or listed as rejected, never both."""
    ed, applied, bad = p.editorial or {}, set(), []
    rejected = Counter(r.get("key") for r in plan["report"].get("editorialRejected", []))
    for nid, node in p.nodes.items():
        for t in p.texts(node):
            src = t.get("source") or {}
            if src.get("kind") == "narrated":
                key = src.get("key", "")
                entry = ed.get("texts", {}).get(key[len("texts/"):]) if key.startswith("texts/") else None
                applied.add(key)
                if entry is None or (t.get("text"), src.get("claims")) != (entry["text"], entry["claims"]):
                    bad.append(f"{key}: the narrated text is not the editorial entry")
        entry = ed.get("overrides", {}).get(nid, {})
        for field in ("weight", "role"):
            override = (node.get(field) or {}).get("override")
            if override:
                applied.add(f"{override.get('key')}#{field}")
                value = node[field].get("value")
                if field not in entry or value != (round(entry[field], 4) if field == "weight" else entry[field]):
                    bad.append(f"overrides/{nid}: the {field} is not the editorial entry")
        applied |= {f"assets/{card.get('source')}" for card in node.get("cards", []) if card.get("assets")}
    # A home on the event's only route needs no choosing, so the entry holds without basis editorial.
    applied |= {f"homes/{e}" for e, h in plan.get("homes", {}).items() if h.get("basis") in ("editorial", "only-route")
                and h.get("route") == ed.get("homes", {}).get(e, {}).get("route")}
    bad += [f"{key}: rejected {n} times" for key, n in rejected.items() if n > 1]
    bad += [f"{r['key']}: rejected as no such node, but the plan has it" for r in plan["report"].get("editorialRejected", [])
            if r.get("reason") == "no such node" and r.get("key", "").startswith(("texts/", "overrides/"))
            and r["key"].split("/", 1)[1].rpartition("#")[0 if r["key"].startswith("texts/") else 2] in p.nodes]
    for section in ("texts", "homes", "assets", "overrides"):
        for name, entry in ed.get(section, {}).items():
            key = f"{section}/{name}"
            parts = [f"{key}#{field}" for field in ("weight", "role") if field in entry] if section == "overrides" else [key]
            done = [part in applied for part in parts]
            if key in rejected and any(done):
                bad.append(f"{key}: both applied and rejected")
            elif key not in rejected and not all(done):
                bad.append(f"{key}: neither applied nor rejected")
    return bad


def check_story_order(plan, metro, p):
    """10. Children in story order: chapters as edited, routes by chapter then input, stops by route, groups by first member."""
    if plan.get("input", {}).get("editorial") is not None and p.editorial is None:
        return ["the plan was made with an editorial file; pass it (--editorial) to check chapter and route order"]
    chapters = (p.editorial or {}).get("chapters")
    if chapters:
        rank = {r: (ci, ri) for ci, chapter in enumerate(chapters) for ri, r in enumerate(chapter["routes"])}
    else:
        rank = {r: (0, i) for i, r in enumerate(metro.route_order)}
    position = {}
    for r, stops in metro.stops.items():
        seen = Counter()
        for i, e in enumerate(stops):
            seen[e] += 1
            position[r, e, seen[e]] = i
    bad, first, held = [], {}, {}
    for nid in p.order():
        node = p.nodes[nid]
        own = []
        for r, e, n, _ in p.cells(nid, metro):
            if (r, e, n) in position and r in rank:
                own.append((rank[r], position[r, e, n], r, e))
            else:
                bad.append(f"{nid}: holds {e} (occurrence {n}) which is not a stop of route {r} in the story order")
        if node.get("kind") == "scene" and [k[1] for k in own] != list(range(own[0][1], own[0][1] + len(own)) if own else []):
            bad.append(f"{nid}: rows are not consecutive stops in route order")
        held[nid] = own + [cell for c in node.get("children", []) for cell in held.get(c, [])]
        first[nid] = min(held[nid])[:2] if held[nid] else None
        if node.get("kind") == "group":
            cells = sorted(held[nid])
            want = [e for *_, e in cells] if in_route(p, nid) else list(dict.fromkeys(r for _, _, r, _ in cells))
            if node.get("members") != want:
                bad.append(f"{nid}: members are not its {'stops' if in_route(p, nid) else 'routes'} in story order")
    for nid, node in p.nodes.items():
        kids = node.get("children", [])
        if node.get("kind") == "event":
            order = [PARTS.index(p.nodes.get(c, {}).get("part")) if p.nodes.get(c, {}).get("part") in PARTS else -1
                     for c in kids]
            if -1 in order or order != sorted(set(order)):
                bad.append(f"{nid}: parts {kids} are not in story, unknown, evidence order")
            continue
        keys = [first.get(c) for c in kids]
        if any(a is None or b is None or a >= b for a, b in zip(keys, keys[1:])):
            bad.append(f"{nid}: children {kids[:4]} are not in story order")
    return bad


def contract_role(metro, p, parent, i):
    """(value, basis, legKinds) the contract gives child i of parent, before any editorial override."""
    kids = parent["children"]
    child, last = p.nodes[kids[i]], i == len(kids) - 1
    if parent.get("kind") == "event":
        return ("intro", "first", []) if i == 0 else ("ending", "last", []) if last else ("development", "default", [])
    if i == 0:
        return "intro", "first", []
    if child.get("kind") in ("event", "link"):
        role, kinds = metro.in_leg(p.route_of(child["id"], metro), child.get("event"))
        value, basis = (role, "in-leg") if role else ("development", "default")
        return ("ending", "last", []) if last and value == "development" else (value, basis, kinds)
    stops = p.stops_under(child["id"], metro)
    routes, events = list(dict.fromkeys(r for r, _ in stops)), {e for _, e in stops}
    legs = list(dict.fromkeys(t for r in routes for t in metro.route_legs.get(r, []) if t[0] in events and t[2] in events))
    mode = metro.raw.get("mode")
    asides = [t for t in legs if role_of(t[1], mode) == "aside"]
    turns = sorted({k for r, e in set(stops) for role, kinds in [metro.in_leg(r, e)] if role == "turn" for k in kinds})
    if 2 * len(asides) > len(legs):
        value, basis, kinds = "aside", "has-aside-leg", sorted({t[1] for t in asides})
    elif turns:
        value, basis, kinds = "turn", "contains-turn", turns
    else:
        value, basis, kinds = "development", "default", []
    return ("ending", "last", []) if last and value != "aside" else (value, basis, kinds)


def check_roles(plan, metro, p):
    """11. Every role follows the contract table, or the editorial override that replaced it."""
    bad = []
    table = {kind: {"role": role, "link": "sequence" if kind in SEQUENCE else "surface"} for kind, role in ROLE.items()}
    if plan.get("settings", {}).get("legKinds") != table:
        bad.append("settings.legKinds differs from the contract's leg kind table")
    expected = {plan["root"]: ("intro", "only", [])}
    for node in p.nodes.values():
        if all(c in p.nodes for c in node.get("children", [])):
            for i, c in enumerate(node.get("children", [])):
                expected[c] = contract_role(metro, p, node, i)
    entries = (p.editorial or {}).get("overrides", {})
    rejected = {r.get("key") for r in plan["report"].get("editorialRejected", [])}
    for nid, node in p.nodes.items():
        role, want = node.get("role", {}), expected.get(nid)
        override = role.get("override")
        if override:
            if role.get("basis") != "editorial" or override.get("key") != f"overrides/{nid}":
                bad.append(f"{nid}: override role needs basis editorial and key overrides/{nid}, got {role.get('basis')}/{override.get('key')}")
            if plan.get("input", {}).get("editorial") is None:
                bad.append(f"{nid}: role override without an editorial input")
            entry = entries.get(nid, {})
            if p.editorial is not None and (entry.get("role") != role.get("value") or entry.get("claims") != override.get("claims")):
                bad.append(f"{nid}: role {role.get('value')} is not the editorial override {entry.get('role')}")
        elif want is not None and (role.get("value"), role.get("basis"), role.get("legKinds")) != want:
            bad.append(f"{nid}: role {role.get('value')}/{role.get('basis')}/{role.get('legKinds')}, contract gives {want[0]}/{want[1]}/{want[2]}")
        if not override and "role" in entries.get(nid, {}) and f"overrides/{nid}" not in rejected:
            bad.append(f"{nid}: editorial role override neither applied nor rejected")
    # A role a person gave is not a default one.
    given = {nid: (node["role"]["value"], "editorial") for nid, node in p.nodes.items()
             if (node.get("role") or {}).get("override")}
    needs = sorted(nid for nid, node in p.nodes.items() if node.get("kind") != "event" and len(node.get("children", [])) >= 3
                   and all(given.get(c, expected.get(c, ())[:2]) == ("development", "default") for c in node["children"][1:-1]))
    if sorted(plan["report"].get("needsRole", [])) != needs:
        bad.append(f"report.needsRole {plan['report'].get('needsRole')}, contract gives {needs}")
    return bad


def check_legs(plan, metro, p):
    """12. Leg arrows sit where the contract puts them, forks jump to every link, refs jump to the card."""
    bad, homes, cells = [], plan.get("homes", {}), p.cell_map(metro)
    for leg_id, routes in metro.leg_routes.items():
        pos, leg = p.positions.get(leg_id), metro.legs[leg_id]
        a, b = leg["from"], leg["to"]
        route = next((homes[e]["route"] for e in (b, a) if homes.get(e, {}).get("route") in routes), routes[0])
        ends = cells.get((route, a, 1)), cells.get((route, b, 1))
        if pos is None or None in ends:
            continue  # the contract places a leg only by its two drawn ends
        (na, a_row), (nb, b_row) = ends
        if a_row and b_row and na == nb:
            want = na
        elif not a_row and not b_row and p.nodes[na].get("parent") == p.nodes[nb].get("parent"):
            want = p.nodes[na].get("parent")
        else:
            want = nb
        if pos.get("node") != want:
            bad.append(f"{leg_id}: drawn at {pos.get('node')}, the contract puts it at {want} (route {route})")
    links = defaultdict(set)
    for nid, node in p.nodes.items():
        if node.get("kind") == "link":
            links[node.get("event")].add(nid)
        for el in node.get("elements", []):
            if el.get("kind") == "row" and el.get("goto"):
                links[el.get("event")].add(nid)
    for t in metro.transfers:
        pos = p.positions.get(f"transfer:{t}")
        if pos:
            goto = (p.item(pos.get("node"), f"fork:{t}") or {}).get("goto", [])
            if len(goto) != len(set(goto)) or set(goto) != links.get(t, set()):
                bad.append(f"fork:{t}: goto {sorted(goto)[:4]}, the links of {t} are {sorted(links.get(t, set()))[:4]}")
    places = p.home_places()
    card_at = {c.get("source"): nid for nid, node in p.nodes.items() for c in node.get("cards", [])}
    want = set()
    for e, event in metro.events.items():
        if len(places.get(e, [])) == 1:
            home = places[e][0]
            for s in dict.fromkeys(event.get("evidence") or []):
                if metro.source_home(s) not in (None, e) and s in card_at and card_at[s] not in p.sub.get(home, {home}):
                    want.add((s, home))
    found = set()
    for nid, node in p.nodes.items():
        home = node.get("parent") if node.get("kind") == "part" else nid
        for el in node.get("elements", []):
            if el.get("kind") != "ref":
                continue
            s = el.get("id", "")[len("ref:"):]
            found.add((s, home))
            if el.get("goto") != [card_at.get(s)]:
                bad.append(f"{nid}#{el.get('id')}: goto {el.get('goto')}, the card of {s} is at {card_at.get(s)}")
            if (s, home) not in want:
                bad.append(f"{nid}#{el.get('id')}: no event housed here cites {s} from another event's card")
    bad += [f"{home}: cites {s} whose card is at {card_at[s]}, but has no ref:{s}" for s, home in sorted(want - found)]
    return bad


def check_event_cuts(plan, metro, p):
    """13. Which events open (A1), their parts, card order, deferred facts and the events folded at the depth cap."""
    bad, max_depth, places = [], plan["settings"]["maxDepth"], p.home_places()
    collapsed = set()
    for e, event in metro.events.items():
        if not metro.on[e] or len(places.get(e, [])) != 1:
            continue
        nid = places[e][0]
        node, own_cut = p.nodes[nid], metro.branches(e) >= 2
        if node.get("kind") != "event":
            if own_cut:
                bad.append(f"{e}: has {metro.branches(e)} kinds of content, so its own cut, but is a row of {nid}")
            continue
        want = []
        if own_cut:
            budget, title, summary = node.get("budget", {}), event.get("title"), event.get("summary")
            story = ((filled(title) and len(title) > budget.get("head", 0))
                     or (filled(summary) and (budget.get("body", 0) == 0 or len(summary) > budget["body"]))
                     or filled(event.get("detail")) or bool(metro.caption_claims(e)))
            parts = [x for x, has in zip(PARTS, (story, filled(event.get("unknown")), bool(metro.own_sources(e)))) if has]
            if len(parts) >= 2 and node.get("depth", 0) >= max_depth:
                collapsed.add(nid)
            elif len(parts) >= 2:
                want = [f"cut:part:{e}:{x}" for x in parts]
        if node.get("children") != want:
            bad.append(f"{nid}: children {node.get('children')}, the contract gives {want}"
                       + ("" if own_cut else " (nothing to open)"))
    reported = plan["report"].get("collapsedAtCap", [])
    if len(reported) != len(set(reported)) or set(reported) != collapsed:
        bad.append(f"report.collapsedAtCap {sorted(reported)[:4]}, folded events are {sorted(collapsed)[:4]}")
    held = defaultdict(list)
    for f, pos in p.positions.items():
        held[pos.get("node")].append((f, pos.get("slot")))
    for nid, node in p.nodes.items():
        kind, e = node.get("kind"), node.get("event")
        if kind == "scene":
            want = [s for el in node.get("elements", []) if el.get("kind") == "row" and not el.get("goto")
                    and el.get("event") in metro.events for s in metro.own_sources(el["event"])]
        elif (kind == "part" and node.get("part") == "evidence") or (kind == "event" and not node.get("children")):
            want = metro.own_sources(e) if e in metro.events else []
        else:
            want = []
        cards = node.get("cards", [])
        if [c.get("source") for c in cards] != want or any(c.get("id") != f"card:{c.get('source')}" for c in cards):
            bad.append(f"{nid}: cards {[c.get('source') for c in cards][:4]}, its own sources in evidence order are {want[:4]}")
        if node.get("evidenceCard") != (kind == "scene" or bool(want)):
            bad.append(f"{nid}: evidenceCard {node.get('evidenceCard')} with {len(want)} cards")
        below = set()
        if kind == "event":
            for d in p.sub.get(nid, set()) - {nid}:
                below |= {(f, d, {"title": "over-head", "summary": "over-body"}.get(slot, "below")) for f, slot in held[d]}
        got = [(x.get("fact"), x.get("to"), x.get("reason")) for x in node.get("deferred", [])]
        if len(got) != len(set(got)) or set(got) != below:
            bad.append(f"{nid}: deferred {len(got)} entries, {len(below)} own facts sit below it "
                       f"(e.g. {sorted(set(got) ^ below)[:2]})")
    return bad + event_strings(metro, p, places)


def event_strings(metro, p, places):
    """A leaf has nowhere to defer to, so every string of a placed event shows in its home or below it, and an
    absent summary is marked there once."""
    bad, shown = [], defaultdict(set)
    for nid, node in p.nodes.items():
        for t in p.texts(node):
            if "text" in t:
                shown["text", t["text"]].add(nid)
                if (t.get("source") or {}).get("kind") == "field":
                    shown["path", t["source"]["path"]].add(nid)
    for e, event in metro.events.items():
        if not metro.on[e] or len(places.get(e, [])) != 1:
            continue
        home = places[e][0]
        for field in ("title", "summary", "detail", "unknown"):
            value = event.get(field)
            if filled(value) and not (shown["path", f"/events/{escape(e)}/{field}"] | shown["text", value]) & p.sub[home]:
                bad.append(f"{e}: its {field} shows nowhere in {home} or below it")
        if not filled(event.get("summary")):
            slots = {"body", "summary"} if p.nodes[home].get("kind") == "event" else {f"summary:{e}"}
            marks = [t for t in p.nodes[home].get("texts", []) if t.get("missing") == "summary" and t.get("slot") in slots]
            if len(marks) != 1:
                bad.append(f"{e}: has no summary, and {home} marks that {len(marks)} times")
    return bad


def in_route(p, nid):
    parent = p.nodes.get(nid, {}).get("parent")
    while parent in p.nodes:
        if p.nodes[parent].get("kind") == "route":
            return True
        parent = p.nodes[parent].get("parent")
    return False


def check_groups(plan, metro, p):
    """14. Members match the subtree, breaks name every split meaning link and match report.brokenGroups."""
    bad, broken = [], []
    if plan.get("settings", {}).get("sceneMax") != SCENE_MAX:
        bad.append(f"settings.sceneMax {plan.get('settings', {}).get('sceneMax')}, the contract says {SCENE_MAX}")
    for nid, node in p.nodes.items():
        if node.get("kind") not in ("group", "scene"):
            continue
        breaks = (node.get("grouping") or {}).get("breaks")
        if not isinstance(breaks, list):
            bad.append(f"{nid}: grouping.breaks is missing")
            continue
        if breaks:
            broken.append(nid)
        if node.get("kind") == "scene":
            rows = [el.get("event") for el in node.get("elements", []) if el.get("kind") == "row"]
            if node.get("members") != rows:
                bad.append(f"{nid}: members {node.get('members')} are not its rows {rows}")
            if len(rows) > SCENE_MAX:
                bad.append(f"{nid}: {len(rows)} rows, more than sceneMax {SCENE_MAX}")
            continue
        # The order of members is a story-order question (judgment 10); here only what they are.
        stops = p.stops_under(nid, metro)
        want = Counter(e for _, e in stops) if in_route(p, nid) else Counter({r for r, _ in stops})
        got = Counter(node.get("members", []))
        if got != want:
            bad.append(f"{nid}: members differ from its subtree's {'stops' if in_route(p, nid) else 'routes'}: "
                       f"extra {sorted((got - want).elements())[:3]}, absent {sorted((want - got).elements())[:3]}")
    reported = plan["report"].get("brokenGroups", [])
    if len(reported) != len(set(reported)) or set(reported) != set(broken):
        bad.append(f"report.brokenGroups {sorted(reported)[:4]} ({len(reported)}), cuts with breaks {sorted(broken)[:4]} ({len(broken)})")
    return bad + split_links(plan, metro, p)


def split_links(plan, metro, p):
    """Breaks recomputed from the contract's meaning links: a branching event two routes share, a surface leg.

    A scene must name exactly the surface legs its cut split inside one run of row stops. A group must name at
    least the links its parent's split separated across its edge, and nothing that is not a meaning link there."""
    bad, cells, homes = [], p.cell_map(metro), plan.get("homes", {})
    own_cut = {(homes[e]["route"], e) for e in metro.events if e in homes and metro.branches(e) >= 2}
    want = defaultdict(set)
    for r, stops in metro.stops.items():
        runs, seen = [{}], Counter()
        for e in stops:
            seen[e] += 1
            if seen[e] == 1 and (r, e) in own_cut:
                runs.append({})
            else:
                runs[-1].setdefault(e, seen[e])
        mode = metro.raw.get("mode")
        for run in runs:
            for a, kind, b in metro.route_legs[r]:
                if is_surface(kind, mode) and a in run and b in run:
                    ends = cells.get((r, a, run[a])), cells.get((r, b, run[b]))
                    if None not in ends and ends[0][0] != ends[1][0]:
                        for unit, row in ends:
                            if row:
                                want[unit].add(f"leg:{a}>{kind}>{b}")
    for nid, node in p.nodes.items():
        breaks = (node.get("grouping") or {}).get("breaks")
        if not isinstance(breaks, list):
            continue
        if node.get("kind") == "scene":
            if set(breaks) != want[nid]:
                bad.append(f"{nid}: breaks {sorted(breaks)[:3]}, the scene cut split {sorted(want[nid])[:3]}")
            continue
        if node.get("kind") != "group" or node.get("parent") not in p.nodes:
            continue
        mine, outside = p.sub[nid], p.sub[node["parent"]] - p.sub[nid]
        needed = set()
        mode = metro.raw.get("mode")
        if in_route(p, nid):
            r = p.route_of(nid, metro)
            for a, kind, b in metro.route_legs.get(r, []):
                ua, ub = cells.get((r, a, 1)), cells.get((r, b, 1))
                if is_surface(kind, mode) and ua and ub and ((ua[0] in mine and ub[0] in outside) or (ub[0] in mine and ua[0] in outside)):
                    needed.add(f"leg:{a}>{kind}>{b}")
        else:
            inside = {r for r, _ in p.stops_under(nid, metro)}
            beside = {r for r, _ in p.stops_under(node["parent"], metro)} - inside
            needed = {e for e in metro.binding if set(metro.on[e]) & inside and set(metro.on[e]) & beside}
        if needed - set(breaks):
            bad.append(f"{nid}: its split separated {sorted(needed - set(breaks))[:3]} but breaks omit them")
        around = {e for _, e in p.stops_under(node["parent"], metro)}
        for key in set(breaks) - needed:
            leg = metro.legs.get(key)
            sound = (key in metro.binding and key in around) or (
                leg is not None and is_surface(leg["kind"], mode) and {leg["from"], leg["to"]} & around)
            if not sound:
                bad.append(f"{nid}: break {key} is not a branching event or surface leg among the parent's stops")
    return bad


CHECKS = [check_schema, check_tree, check_coverage, check_trace, check_summary, check_budget, check_homes, check_weight,
          check_report, check_story_order, check_roles, check_legs, check_event_cuts, check_groups]


def calibration(plan, metro, p, chosen):
    picked = set()
    for item in chosen:
        if isinstance(item, str):
            picked.add(item)
        else:
            picked |= set(item.get("artwork", []))
    picked |= {e for e, v in metro.events.items() if (v.get("comic") or {}).get("asset")}
    places = p.home_places()
    top = half = large = n_cells = 0
    chance_top = chance_half = 0.0
    rows, absent = [], []
    for e in sorted(picked):
        place = places.get(e, [])
        node = p.nodes.get(place[0]) if len(place) == 1 else None
        if node is None:
            absent.append(e)
            continue
        if node["kind"] == "scene":
            rows.append(e)
            continue
        sibs = [c for c in p.nodes[node["parent"]]["children"] if p.nodes[c]["kind"] != "link"] if node.get("parent") else [node["id"]]
        values = [p.nodes[c]["weight"]["value"] for c in sibs]
        order = sorted(range(len(sibs)), key=lambda i: (-values[i], i))
        rank = order.index(sibs.index(node["id"])) + 1
        n = len(sibs)
        n_cells += 1
        top += rank == 1
        half += rank <= math.ceil(n / 2)
        large += node["grade"] == "large"
        chance_top += 1 / n
        chance_half += math.ceil(n / 2) / n
    ratio = lambda x: round(x / n_cells, 4) if n_cells else None
    return {"chosen": len(picked), "cells": n_cells, "sceneRows": rows, "notPlaced": absent,
            "top": ratio(top), "topChance": ratio(chance_top), "upperHalf": ratio(half),
            "upperHalfChance": ratio(chance_half), "large": ratio(large)}


def stats(plan, metro, p):
    counted = recount(plan, metro, p)
    report = plan.get("report", {})
    placed = Counter(f.split(":", 1)[0] for f in p.positions)
    unplaced = Counter(u["fact"].split(":", 1)[0] for u in p.unplaced)
    places = p.home_places()
    routes = {}
    for route in metro.routes:
        cells = {places[e][0] for e in route["stops"] if len(places.get(e, [])) == 1}
        cells |= {nid for nid, n in p.nodes.items() if n.get("kind") == "link" and p.route_of(nid, metro) == route["id"]}
        deepest = max((p.nodes[d]["depth"] for c in cells for d in p.sub.get(c, {c})), default=None)
        node = p.nodes.get(f"cut:route:{route['id']}")
        routes[route["id"]] = {"stops": len(route["stops"]), "routeNode": node["depth"] if node else None,
                               "shallowestStop": min((p.nodes[c]["depth"] for c in cells), default=None),
                               "deepestLeaf": deepest, "reported": report.get("depth", {}).get("routes", {}).get(route["id"])}
    longest = max(routes, key=lambda r: routes[r]["stops"]) if routes else None
    return {
        "nodes": counted["nodes"], "byKind": counted["byKind"], "nodesByDepth": counted["nodesByDepth"],
        "leavesByDepth": counted["leavesByDepth"],
        "facts": {k: {"total": len(v), "placed": placed[k], "unplaced": unplaced[k]} for k, v in metro.universe.items()},
        "unplaced": len(p.unplaced), "unplacedReasons": dict(Counter(u["reason"] for u in p.unplaced)),
        "needsText": len(counted["needsText"]), "missing": report.get("missing"),
        "overDepth": counted["overDepth"], "collapsedAtCap": report.get("collapsedAtCap"),
        "overBudget": len(report.get("overBudget", [])), "links": report.get("counts", {}).get("links"),
        "editorialRejected": report.get("editorialRejected"), "ties": len(report.get("ties", [])),
        "longestRoute": {longest: routes[longest]} if longest else None, "routes": routes,
    }


def check(plan, metro, chosen=None, editorial=None):
    """Run every check; return {ok, checks: [{number, name, ok, count, failures}], stats}.

    A plan made with an editorial file needs that file for the story order (chapters) and role overrides."""
    m = Metro(metro)
    p = Plan(plan)
    p.editorial = editorial
    results = []
    for number, (name, fn) in enumerate(zip(NAMES, CHECKS), 1):
        try:
            bad = fn(plan, m, p)
        except Exception as exc:  # a malformed plan must report, not crash the other checks
            bad = [f"check crashed: {type(exc).__name__}: {exc}"]
        results.append({"number": number, "name": name, "ok": not bad, "count": len(bad), "failures": bad[:SHOWN]})
    out = {"ok": all(r["ok"] for r in results), "checks": results}
    try:
        out["stats"] = stats(plan, m, p)
        if chosen is not None:
            out["calibration"] = calibration(plan, m, p, chosen)
    except Exception as exc:
        out["stats"] = {"error": f"{type(exc).__name__}: {exc}"}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--metro", required=True, type=Path)
    parser.add_argument("--chosen", type=Path, help="Event ids, or objects with an artwork array, picked by a person")
    parser.add_argument("--editorial", type=Path, help="The editorial file the plan was made with, if any")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    metro_bytes = args.metro.read_bytes()
    chosen = json.loads(args.chosen.read_text(encoding="utf-8")) if args.chosen else None
    editorial = None
    if args.editorial:
        editorial_bytes = args.editorial.read_bytes()
        named = (plan.get("input", {}).get("editorial") or {}).get("sha256")
        if named != hashlib.sha256(editorial_bytes).hexdigest():
            parser.error(f"{args.editorial} is not the editorial file the plan names (sha256 {named})")
        editorial = json.loads(editorial_bytes)
    result = check(plan, json.loads(metro_bytes), chosen, editorial)
    result["stats"]["metroSha256Matches"] = (plan.get("input", {}).get("metro", {}).get("sha256")
                                             == hashlib.sha256(metro_bytes).hexdigest())
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for r in result["checks"]:
            print(f"{'PASS' if r['ok'] else 'FAIL'} {r['number']} {r['name']}" + (f" ({r['count']})" if r["count"] else ""))
            for line in r["failures"]:
                print(f"    {line}")
        print(json.dumps({k: v for k, v in result["stats"].items() if k != "routes"}, ensure_ascii=False, indent=1))
        if "calibration" in result:
            print(json.dumps(result["calibration"], ensure_ascii=False, indent=1))
    sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
