"""Check a built reader's lettering in a headless Chromium: what the reader shows, not what the script promises.

Each viewport (1280 x 800 unless given) is measured at the default page-fit zoom and with every cut that has
children opened. Over the page-fit cells and the children of each opened cut:
  - the page uses at most two font families,
  - each lettering role has one size, in every cell and every view,
  - the smallest reading text (titles, heads, captions, dialogue, prose) is at least MIN_BODY_PX screen px.
In every view no cell clips or overflows its lettering (the reader never shrinks text to fit), the sheet header
fits at page fit, and the reader reported no errors.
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

from lettering import MIN_BODY_PX, REFERENCE_VIEWPORT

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


def measure(reader, browser, viewports, opens=True, screenshots=None):
    """[{viewport, open, state}] from measure_reader.cjs; open is None for the page-fit view."""
    if not node_ready():
        raise RuntimeError("measuring needs Node.js 22 or later on PATH")
    job = {"browser": browser, "url": Path(reader).resolve().as_uri(), "viewports": [list(v) for v in viewports],
           "opens": opens, "screenshots": str(Path(screenshots).resolve()) if screenshots else ""}
    if screenshots:
        Path(screenshots).mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["node", str(MEASURE)], input=json.dumps(job), capture_output=True, text=True,
                            encoding="utf-8", timeout=600)
    if result.returncode:
        raise RuntimeError(f"measuring the reader failed: {result.stderr.strip()}")
    return json.loads(result.stdout)


def where(view):
    w, h = view["viewport"]
    return f"{w}x{h} " + (f"with {view['open']} open" if view["open"] else "page fit")


def reading_cells(view):
    """The cells a reader reads in a view: all visible cells at page fit, the opened cut's children otherwise."""
    visible = [leaf for leaf in view["state"]["leaves"] if leaf["visible"]]
    return visible if view["open"] is None else [leaf for leaf in visible if leaf.get("parent") == view["open"]]


def evaluate(views, min_px=MIN_BODY_PX):
    """Return (problems, summary) for measured views."""
    problems, summary, sizes, fonts = [], [], {}, {}
    for view in views:
        state, at, size = view["state"], where(view), tuple(view["viewport"])
        problems += [f"{at}: reader error: {error}" for error in state.get("errors", [])]
        if view["open"] is None and state["header"]["overflow"]:
            problems.append(f"{at}: the sheet header overflows; shorten the title")
        for leaf in state["leaves"]:
            if leaf["visible"] and (leaf["clipped"] or leaf["overflow"]):
                what = ", ".join(leaf["overflow"][:3]) or "its lettering"
                problems.append(f"{at}: {leaf['id']} does not fit {what} at the fixed size; shorten its text")
        mine = sizes.setdefault(size, {})
        for leaf in reading_cells(view):
            for role, values in leaf["sizes"].items():
                mine.setdefault(role, []).extend((value, f"{leaf['id']} ({at})") for value in values)
        if view["open"] is None:
            for role, values in state["header"]["sizes"].items():
                mine.setdefault(role, []).extend((value, f"sheet header ({at})") for value in values)
        fonts.setdefault(size, set()).update(state["fonts"])
        roles = {}
        for leaf in reading_cells(view):
            for role, values in leaf["sizes"].items():
                roles.setdefault(role, set()).update(values)
        summary.append({"view": at, "fonts": state["fonts"],
                        "roles": {role: sorted(values) for role, values in sorted(roles.items())}})
    for size, roles in sizes.items():
        at = f"{size[0]}x{size[1]}"
        if len(fonts[size]) > MAX_FONTS:
            problems.append(f"{at}: {len(fonts[size])} font families ({', '.join(sorted(fonts[size]))}), over {MAX_FONTS}")
        for role, values in sorted(roles.items()):
            low, high = min(values), max(values)
            if role != "sheet" and high[0] > low[0] * (1 + SAME):
                problems.append(f"{at}: role {role} is {low[0]} px in {low[1]} but {high[0]} px in {high[1]}")
        body = [value for role in BODY_ROLES for value in roles.get(role, [])]
        smallest = min(body) if body else None
        if smallest and smallest[0] < min_px:
            problems.append(f"{at}: the smallest reading text is {smallest[0]} px in {smallest[1]}, under {min_px} px")
        for row in summary:
            if row["view"].startswith(at + " "):
                row["smallestBodyPx"] = smallest and smallest[0]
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
    parser.add_argument("--fit-only", action="store_true", help="Skip opening every cut that has children")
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
        print("\n".join(f"FAIL {line}" for line in problems) or f"PASS {len(views)} views")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
