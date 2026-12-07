"""Check a built reader in a headless Chromium: what the reader shows, not what the script promises.

Each viewport (1280 x 800 unless given) is measured at the page fit, and then, at EVERY viewport, every cut that
has children is opened with a real mouse click at the centre of its drawn rectangle, its page is read, its own
cuts are opened the same way, and Escape must bring the reader back to the parent page. Over the page-fit cells
and the cuts of each opened page:
  - the page uses at most two font families,
  - each lettering role has one size, in every cell and every page,
  - on a desktop viewport (wider than NARROW_PX) the smallest reading text (titles, heads, captions, dialogue,
    prose) is at least MIN_BODY_PX screen px,
  - an opened page shows only its own cuts: no ancestor cut and no neighbour stays on screen,
  - the toolbar, breadcrumb, message and mini-map cover no cut and no page header, and nothing reaches past the
    viewport's sides.
At a narrow viewport (NARROW_PX wide or less) every cut of every page is also opened in focused reading, where its
reading text must be at least FOCUS_MIN_PX with nothing clipped. In every view no cell clips or overflows its
lettering (the reader never shrinks text to fit), the sheet header fits, and the reader reported no errors.
Needs Node.js 22 or later and a Chromium build: --browser, MANGA_BROWSER, a Playwright download, Chrome, Chromium or Edge.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from lettering import FOCUS_MIN_PX, MIN_BODY_PX, NARROW_PX, REFERENCE_VIEWPORT

SCRIPTS = Path(__file__).resolve().parent
MEASURE = SCRIPTS / "measure_reader.cjs"
MAX_FONTS = 2
BODY_ROLES = ("sheet", "title", "head", "cap", "say", "body")  # reader.js BODY_ROLES and the header title
SAME = 0.01  # two sizes of one role differ by more than this fraction


def browser_candidates():
    home = Path.home()
    caches = [os.environ.get("PLAYWRIGHT_BROWSERS_PATH"), os.environ.get("LOCALAPPDATA") and
              str(Path(os.environ["LOCALAPPDATA"]) / "ms-playwright"), str(home / ".cache" / "ms-playwright"),
              str(home / "Library" / "Caches" / "ms-playwright")]
    for cache in filter(None, caches):
        for pattern in ("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell*",
                        "chromium-*/chrome-*/chrome.exe", "chromium-*/chrome-linux*/chrome",
                        "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium"):
            yield from sorted(glob.glob(str(Path(cache) / pattern)), reverse=True)
    for name in ("chrome-headless-shell", "chromium", "chromium-browser", "google-chrome", "google-chrome-stable",
                 "chrome", "msedge", "microsoft-edge"):
        found = shutil.which(name)
        if found:
            yield found
    for root in filter(None, (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"))):
        yield str(Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe")
        yield str(Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe")
    yield "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    yield "/Applications/Chromium.app/Contents/MacOS/Chromium"


def find_browser(given=None):
    """The browser to use; one named by --browser or MANGA_BROWSER must exist, the rest are searched."""
    for named in (given, os.environ.get("MANGA_BROWSER")):
        if named:
            if not Path(named).is_file():
                raise RuntimeError(f"no browser at {named}")
            return named
    for candidate in browser_candidates():
        if Path(candidate).is_file() and Path(candidate).suffix.lower() in ("", ".exe"):
            return candidate
    return None


def node_ready():
    """True when Node.js 22 or later, which has the built-in WebSocket measure_reader.cjs uses, is on PATH."""
    node = shutil.which("node")
    if node is None:
        return False
    result = subprocess.run([node, "--version"], capture_output=True, text=True)
    try:
        return int(result.stdout.strip().lstrip("v").split(".")[0]) >= 22
    except ValueError:
        return False


def measure(reader, browser, viewports, opens=True, screenshots=None, settle_ms=None):
    """[{viewport, open, via, state, manga, ...}] from measure_reader.cjs; open is None for the page-fit view.

    via is "fit", "click" (a page opened by a real click), "focus" (a cut in focused reading, open is its page)
    or "coverage" (per viewport: the cuts with children and the ones the clicks opened)."""
    if not node_ready():
        raise RuntimeError("measuring needs Node.js 22 or later on PATH")
    job = {"browser": browser, "url": Path(reader).resolve().as_uri(), "viewports": [list(v) for v in viewports],
           "opens": opens, "screenshots": str(Path(screenshots).resolve()) if screenshots else "", "narrow": NARROW_PX,
           "settleMs": settle_ms}
    if screenshots:
        Path(screenshots).mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["node", str(MEASURE)], input=json.dumps(job), capture_output=True, text=True,
                            encoding="utf-8", timeout=600)
    if result.returncode:
        raise RuntimeError(f"measuring the reader failed: {result.stderr.strip()}")
    return json.loads(result.stdout)


def where(view):
    w, h = view["viewport"]
    if view.get("via") == "focus":
        return f"{w}x{h} focused on {view['focus']}"
    return f"{w}x{h} " + (f"with {view['open']} open" if view["open"] else "page fit")


def reading_cells(view):
    """The cells a reader reads in a view: all visible cells at page fit, the opened cut's children otherwise."""
    visible = [leaf for leaf in view["state"]["leaves"] if leaf["visible"]]
    return visible if view["open"] is None else [leaf for leaf in visible if leaf.get("parent") == view["open"]]


def body_sizes(roles):
    return [value for role in BODY_ROLES for value in roles.get(role, [])]


def page_view_problems(view, at):
    """What a click-opened page or a page fit shows wrong, from the reader's own inspection hooks."""
    problems, state, manga = [], view["state"], view.get("manga") or {}
    via, chrome = view.get("via"), state.get("chrome") or {}
    if via == "click":
        if not view.get("clickOpened"):
            where_to = manga.get("activePageId") or "nothing"
            problems.append(f"{at}: a real click on {view['open']} did not open its page (the reader shows {where_to})")
        if manga.get("parentVisible"):
            problems.append(f"{at}: a cut of an opened page's ancestors stays on screen")
        if manga.get("neighborCount"):
            problems.append(f"{at}: {manga['neighborCount']} cuts from other pages stay on screen")
        if view.get("escapeOk") is False:
            problems.append(f"{at}: Escape did not return to {view.get('parent')} (the reader shows {view.get('escapeTo')})")
        if state["header"]["overflow"]:
            problems.append(f"{at}: the page title of {view['open']} overflows its band")
    if chrome.get("hudOverlaps"):
        problems.append(f"{at}: the toolbar or breadcrumb covers {', '.join(chrome['overlaps'][:4])}")
    if chrome.get("overflowX", 0) > 0.5:
        problems.append(f"{at}: the page reaches {chrome['overflowX']} px past the viewport's side")
    return problems


def focus_view_problems(view, at):
    problems, card = [], view["state"].get("focusCard")
    if not view.get("focusOpened") or not card or card.get("id") != view["focus"]:
        problems.append(f"{at}: focused reading did not open ({view.get('focusVia')})")
        return problems, None
    if card["clipped"]:
        problems.append(f"{at}: focused reading clips {', '.join(card['overflow'][:3])}")
    if card["overflowX"] > 0.5:
        problems.append(f"{at}: focused reading reaches {card['overflowX']} px past the viewport's side")
    if view.get("focusClosed") is False:
        problems.append(f"{at}: Escape did not close focused reading")
    return problems, card


def evaluate(views, min_px=MIN_BODY_PX):
    """Return (problems, summary) for measured views."""
    problems, summary, sizes, focus_sizes, fonts = [], [], {}, {}, {}
    for view in views:
        if view.get("via") == "coverage":
            w, h = view["viewport"]
            missed = [cut for cut in view["openable"] if cut not in view["opened"]]
            if missed:
                problems.append(f"{w}x{h}: {len(missed)} cuts with children were never opened: {', '.join(missed[:4])}")
            continue
        state, at, size = view["state"], where(view), tuple(view["viewport"])
        problems += [f"{at}: reader error: {error}" for error in state.get("errors", [])]
        fonts.setdefault(size, set()).update(state["fonts"])
        if view.get("via") == "focus":
            found, card = focus_view_problems(view, at)
            problems += found
            roles = card["sizes"] if card else {}
            mine = focus_sizes.setdefault(size, {})
            for role, values in roles.items():
                mine.setdefault(role, []).extend((value, f"focused {view['focus']} ({at})") for value in values)
            body = body_sizes(roles)
            summary.append({"view": at, "kind": "focus", "fonts": state["fonts"], "focusedCutId": card and card["id"],
                            "roles": {role: sorted(set(values)) for role, values in sorted(roles.items())},
                            "smallestBodyPx": min(body) if body else None, "clipped": bool(card and card["clipped"])})
            continue
        if view["open"] is None and state["header"]["overflow"]:
            problems.append(f"{at}: the sheet header overflows; shorten the title")
        for leaf in state["leaves"]:
            if leaf["visible"] and (leaf["clipped"] or leaf["overflow"]):
                what = ", ".join(leaf["overflow"][:3]) or "its lettering"
                problems.append(f"{at}: {leaf['id']} does not fit {what} at the fixed size; shorten its text")
        problems += page_view_problems(view, at)
        mine = sizes.setdefault(size, {})
        for leaf in reading_cells(view):
            for role, values in leaf["sizes"].items():
                mine.setdefault(role, []).extend((value, f"{leaf['id']} ({at})") for value in values)
        if view["open"] is None:
            for role, values in state["header"]["sizes"].items():
                mine.setdefault(role, []).extend((value, f"sheet header ({at})") for value in values)
        roles = {}
        for leaf in reading_cells(view):
            for role, values in leaf["sizes"].items():
                roles.setdefault(role, set()).update(values)
        manga, chrome = view.get("manga") or {}, state.get("chrome") or {}
        summary.append({"view": at, "kind": view.get("via") or "page", "fonts": state["fonts"],
                        "roles": {role: sorted(values) for role, values in sorted(roles.items())},
                        "activePageId": manga.get("activePageId"), "parentVisible": manga.get("parentVisible"),
                        "neighborCount": manga.get("neighborCount"), "hudOverlaps": chrome.get("hudOverlaps"),
                        "clipped": sum(1 for leaf in reading_cells(view) if leaf["clipped"] or leaf["overflow"])})
    for size, roles in sizes.items():
        at = f"{size[0]}x{size[1]}"
        if len(fonts[size]) > MAX_FONTS:
            problems.append(f"{at}: {len(fonts[size])} font families ({', '.join(sorted(fonts[size]))}), over {MAX_FONTS}")
        for role, values in sorted(roles.items()):
            low, high = min(values), max(values)
            if role != "sheet" and high[0] > low[0] * (1 + SAME):
                problems.append(f"{at}: role {role} is {low[0]} px in {low[1]} but {high[0]} px in {high[1]}")
        body = body_sizes(roles)
        smallest = min(body) if body else None
        # A narrow viewport shows the whole page smaller; its reading floor is the focused reading below.
        if smallest and smallest[0] < min_px and size[0] > NARROW_PX:
            problems.append(f"{at}: the smallest reading text is {smallest[0]} px in {smallest[1]}, under {min_px} px")
        for row in summary:
            if row["kind"] != "focus" and row["view"].startswith(at + " "):
                row["smallestBodyPx"] = smallest and smallest[0]
    floor = max(min_px, FOCUS_MIN_PX)
    for size, roles in focus_sizes.items():
        at = f"{size[0]}x{size[1]}"
        for role, values in sorted(roles.items()):
            low, high = min(values), max(values)
            if high[0] > low[0] * (1 + SAME):
                problems.append(f"{at}: focused role {role} is {low[0]} px in {low[1]} but {high[0]} px in {high[1]}")
        body = body_sizes(roles)
        if body and min(body)[0] < floor:
            problems.append(f"{at}: the smallest focused reading text is {min(body)[0]} px in {min(body)[1]}, under {floor} px")
    covered = {tuple(view["viewport"]) for view in views if view.get("via") == "coverage"}
    for size in sorted(covered):
        if size[0] <= NARROW_PX and size not in focus_sizes:
            problems.append(f"{size[0]}x{size[1]}: no cut was opened in focused reading")
    return problems, summary


def viewport(text):
    try:
        w, h = (int(part) for part in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError("use WIDTHxHEIGHT, such as 1280x800")
    return w, h


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    where_from = parser.add_mutually_exclusive_group(required=True)
    where_from.add_argument("--edition", type=Path, help="Edition folder; checks reader/index.html")
    where_from.add_argument("--reader", type=Path, help="A built reader HTML file")
    parser.add_argument("--viewport", type=viewport, action="append", help="WIDTHxHEIGHT; repeatable (default 1280x800)")
    parser.add_argument("--browser", help="Chromium-family executable")
    parser.add_argument("--min-px", type=float, default=MIN_BODY_PX, help="Smallest reading text at page fit")
    parser.add_argument("--fit-only", action="store_true", help="Skip clicking open every cut that has children")
    parser.add_argument("--screenshots", type=Path, help="Save a PNG of every measured view here")
    parser.add_argument("--json", action="store_true", help="Print the summary as JSON")
    args = parser.parse_args()
    reader = args.reader or args.edition / "reader" / "index.html"
    if not reader.is_file():
        parser.error(f"no reader at {reader}")
    try:
        browser = find_browser(args.browser)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 2
    if browser is None:
        print("No Chromium browser found; pass --browser or set MANGA_BROWSER.", file=sys.stderr)
        return 2
    try:
        views = measure(reader, browser, args.viewport or [REFERENCE_VIEWPORT], not args.fit_only, args.screenshots)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(exc, file=sys.stderr)
        return 2
    problems, summary = evaluate(views, args.min_px)
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems, "views": summary}, ensure_ascii=False, indent=2))
    else:
        for row in summary:
            print(f"{row['view']}: fonts {', '.join(row['fonts'])}; sizes {row['roles']}")
        print("\n".join(f"FAIL {line}" for line in problems) or f"PASS {len(summary)} views")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
