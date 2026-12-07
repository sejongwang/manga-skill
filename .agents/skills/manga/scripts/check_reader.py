"""Check a built reader's lettering in a headless Chromium: what the reader shows, not what the script promises.

At the default page-fit zoom of each viewport (1280 x 800 unless given):
  - the page uses at most two font families,
  - each lettering role has one size in every visible cell,
  - the smallest reading text (titles, heads, captions, dialogue, prose) is at least MIN_BODY_PX screen px.
In that view and with every cut that has children opened:
  - no cell clips or overflows its lettering, and the sheet header fits (the reader never shrinks text to fit),
  - the reader reported no errors.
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
    for candidate in (given, os.environ.get("MANGA_BROWSER"), *browser_candidates()):
        if candidate and Path(candidate).is_file() and Path(candidate).suffix.lower() in ("", ".exe"):
            return candidate
    return None


def measure(reader, browser, viewports, opens=True, screenshots=None):
    """[{viewport, open, state}] from measure_reader.cjs; open is None for the page-fit view."""
    if shutil.which("node") is None:
        raise RuntimeError("Node.js is not on PATH")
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


def evaluate(views, min_px=MIN_BODY_PX):
    """Return (problems, summary) for measured views."""
    problems, summary = [], []
    for view in views:
        state, at = view["state"], where(view)
        visible = [leaf for leaf in state["leaves"] if leaf["visible"]]
        problems += [f"{at}: reader error: {error}" for error in state.get("errors", [])]
        if state["header"]["overflow"]:
            problems.append(f"{at}: the sheet header overflows; shorten the title or subtitle")
        for leaf in visible:
            if leaf["clipped"] or leaf["overflow"]:
                what = ", ".join(leaf["overflow"][:3]) or "its lettering"
                problems.append(f"{at}: {leaf['id']} does not fit {what} at the fixed size; shorten its text")
        if view["open"]:
            continue
        sizes = {}
        for leaf in visible:
            for role, values in leaf["sizes"].items():
                sizes.setdefault(role, []).extend((value, leaf["id"]) for value in values)
        for role, values in state["header"]["sizes"].items():
            sizes.setdefault(role, []).extend((value, "sheet header") for value in values)
        if len(state["fonts"]) > MAX_FONTS:
            problems.append(f"{at}: {len(state['fonts'])} font families ({', '.join(state['fonts'])}), over {MAX_FONTS}")
        for role, values in sorted(sizes.items()):
            if role == "sheet":
                continue
            low, high = min(values), max(values)
            if high[0] > low[0] * (1 + SAME):
                problems.append(f"{at}: role {role} is {low[0]} px in {low[1]} but {high[0]} px in {high[1]}")
        body = [value for role in state["bodyRoles"] + ["sheet"] for value in sizes.get(role, [])]
        smallest = min(body) if body else None
        if smallest and smallest[0] < min_px:
            problems.append(f"{at}: the smallest reading text is {smallest[0]} px in {smallest[1]}, under {min_px} px")
        summary.append({"view": at, "fonts": state["fonts"], "smallestBodyPx": smallest and smallest[0],
                        "roles": {role: sorted({v for v, _ in values}) for role, values in sorted(sizes.items())}})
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
    browser = find_browser(args.browser)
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
            print(f"{row['view']}: fonts {', '.join(row['fonts'])}; smallest reading text {row['smallestBodyPx']} px")
        print("\n".join(f"FAIL {line}" for line in problems) or f"PASS {len(views)} views")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
