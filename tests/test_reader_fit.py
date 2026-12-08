"""What the built reader shows fits its cells: text-only drafts read, and code-drawn chrome gives way, not words."""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_lettering
import test_pipeline

sys.path.insert(0, str(test_pipeline.SKILL / "scripts"))
import check_reader  # noqa: E402

BROWSER = check_reader.find_browser()
CHROME = re.compile(r"\b(div\.metro|div\.stop|span\.lab|span\.time|span\.conn)\b")


def report(text):
    return json.loads(text[text.index("{"):])


def reader_data(html):
    match = re.search(r"window\.COMIC_DATA\s*=\s*(\{.*?\});?\s*</script>", html, re.S)
    return match, json.loads(match.group(1))


def nodes(tree):
    yield tree
    for band in tree.get("bands", []):
        for kid in band:
            yield from nodes(kid)


def edition(case, lang, plain):
    """The pipeline test's edition: its own short parts in English, captions at the budget in Korean."""
    ed = test_lettering.Edition(case)
    ed.pipe.prepare("--lang", lang)
    ed.pipe.write_parts()
    if not plain:
        test_lettering.full_parts(ed.out, lang)
    ed.run("manga.py", "finish", "--out", ed.out)
    return ed


@unittest.skipUnless(BROWSER and check_reader.node_ready(), "needs Node.js 22 or later and a Chromium browser")
class TextOnlyReaderTest(unittest.TestCase):
    def check(self, ed):
        """check_reader's report at the default viewport, clicking every cut open."""
        command = [sys.executable, str(test_pipeline.SKILL / "scripts" / "check_reader.py"), "--edition", str(ed.out),
                   "--browser", BROWSER, "--json"]
        return report(subprocess.run(command, capture_output=True, text=True).stdout)

    def test_a_finished_script_reads_without_artwork_and_with_it(self):
        for lang, plain in (("en", True), ("ko", False), ("en", False)):
            with self.subTest(lang=lang, plain=plain):
                ed = edition(self, lang, plain)
                ed.run("build_reader.py", "--edition", ed.out)
                text = self.check(ed)
                self.assertTrue(text["ok"], f"text-only {lang}: {text['problems']}")
                ed.illustrate()
                ed.run("build_reader.py", "--edition", ed.out, "--require-art")
                drawn = self.check(ed)
                self.assertTrue(drawn["ok"], f"illustrated {lang}: {drawn['problems']}")

    def test_a_station_strip_with_no_room_gives_way_and_is_never_reported(self):
        ed = edition(self, "en", True)
        ed.run("build_reader.py", "--edition", ed.out)
        reader = ed.out / "reader" / "index.html"
        html = reader.read_text(encoding="utf-8")
        match, data = reader_data(html)
        route = next(node for node in nodes(data["root"]) if node["id"] == "cut:route:verification")
        route["cell"]["stops"] = [{"time": f"2026-06-0{day}T12:00:00Z", "label": "A station label long enough to wrap"}
                                  for day in range(1, 5)]
        html = html[:match.start(1)] + json.dumps(data, ensure_ascii=False) + html[match.end(1):]
        reader.write_text(html, encoding="utf-8", newline="\n")
        found = self.check(ed)
        chrome = [line for line in found["problems"] if CHROME.search(line)]
        self.assertEqual(chrome, [], "a check failure names code-drawn chrome a writer cannot shorten")
        self.assertTrue(found["ok"], found["problems"])


@unittest.skipUnless(BROWSER and check_reader.node_ready(), "needs Node.js 22 or later and a Chromium browser")
class RootCoverTest(unittest.TestCase):
    def test_a_drawn_root_cover_shows_with_its_title(self):
        pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        pipe.setUp()
        self.addCleanup(pipe.doCleanups)
        ed = pipe.root / "requests"
        shutil.copytree(test_pipeline.ROOT / "examples" / "requests", ed)
        out = pipe.root / "leaf.html"
        pipe.run_tool("build_reader.py", "--edition", ed, "--root", "cut:event:preserved-test", "--out", out)
        html = out.read_text(encoding="utf-8")
        match, data = reader_data(html)
        self.assertTrue(data["root"]["cell"].get("pic"), "the scoped root keeps its drawing")
        view, = check_reader.measure(out, BROWSER, [(1280, 800)], opens=False)
        leaf, = view["state"]["leaves"]
        self.assertEqual(leaf["id"], "cut:event:preserved-test")
        self.assertGreater(leaf["alpha"], .99, "the only cut on the page is drawn")
        self.assertIn("cap", leaf["sizes"])

        # The same drawn cut as the comic's own root cover letters the title above its caption.
        data["root"].update(id="cut:root", kind="root")
        data["root"]["cell"]["head"] = "Keeping the request body"
        out.write_text(html[:match.start(1)] + json.dumps(data, ensure_ascii=False) + html[match.end(1):],
                       encoding="utf-8", newline="\n")
        view, = check_reader.measure(out, BROWSER, [(1280, 800)], opens=False)
        leaf, = view["state"]["leaves"]
        self.assertGreater(leaf["alpha"], .99)
        self.assertIn("head", leaf["sizes"], "a drawn root cover letters its title")
        self.assertEqual(leaf["overflow"], [])

if __name__ == "__main__":
    unittest.main()
