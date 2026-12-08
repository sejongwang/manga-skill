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
from lettering import COVER_CAP_MIN, COVER_ROOM, limits, scaled  # noqa: E402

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


SENTENCES = {
    "en": ["The exporter wrote a whole new page before it touched the old one, so an interruption left the "
           "earlier file safe in the tray for the next run",
           "Closing the editor halfway through an export used to leave a torn page where the good file had been"],
    "ko": ["내보내기는 예전 파일을 건드리기 전에 새 페이지를 끝까지 썼고 중간에 끊겨도 이전 파일은 그대로 남았다 다음 실행도 같은 파일을 읽었다",
           "편집기를 내보내기 도중에 닫으면 멀쩡하던 파일 자리에 찢어진 페이지가 남곤 했지만 이제는 그대로 남는다"],
}


def sentence(lang, n, which=0):
    """Natural words of at most n code points that do not end in a space."""
    return SENTENCES[lang][which % 2][:n].rstrip()


def capacities(ed):
    """estMaxChars per cut, as `artwork.py geometry` reports it for the finished script."""
    out = ed.pipe.root / "geometry"
    shutil.rmtree(out, ignore_errors=True)
    ed.run("artwork.py", "geometry", "--edition", ed.out, "--out", out)
    return {row["node"]: row["estMaxChars"] for row in json.loads((out / "panel-geometry.json").read_text())}


def write_to_capacity(ed, lang, rooms):
    """Give every cover, face and scene caption natural words as long as its cut's reported capacity."""
    budget = limits(lang)["caption"]
    for part in (ed.out / "script.parts").glob("*.json"):
        doc = json.loads(part.read_text(encoding="utf-8"))
        for node, cover in doc.get("covers", {}).items():
            if rooms.get(node, 0) >= scaled(COVER_CAP_MIN, lang):
                cover["cap"] = sentence(lang, min(rooms[node], budget), 1)
        for event_id, event in doc.get("events", {}).items():
            face = f"cut:event:{event_id}"
            if face in rooms:
                event["face"]["cap"] = sentence(lang, min(rooms[face], budget))
            for index, beat in enumerate(event.get("beats", [])):
                room = rooms.get(f"{face}/beat{index}", 0)
                if room and beat.get("kind") in ("pic", "talk"):
                    beat["cap"] = sentence(lang, min(room, budget), index + 1)
        part.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8", newline="\n")


def edition(case, lang, plain):
    """The pipeline test's edition: its own short parts in English, captions at the budget in Korean."""
    ed = test_lettering.Edition(case)
    ed.pipe.prepare("--lang", lang)
    ed.pipe.write_parts()
    if not plain:
        test_lettering.full_parts(ed.out, lang)
    elif lang == "ko":
        for part in (ed.out / "script.parts").glob("*.json"):
            doc = json.loads(part.read_text(encoding="utf-8"))
            for key, entry in doc.get("texts", {}).items():
                entry["text"] = "내보내기 저장" if key.endswith("#head") else "변경 하나가 내보내는 동안 기존 파일을 지켰다."
            part.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8", newline="\n")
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


    def test_the_worked_example_reads_without_its_artwork(self):
        """A small cut whose picture is missing shows its station summary only when the summary fits."""
        pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        pipe.setUp()
        self.addCleanup(pipe.doCleanups)
        ed = pipe.root / "requests"
        shutil.copytree(test_pipeline.ROOT / "examples" / "requests", ed,
                        ignore=shutil.ignore_patterns("illustration", "reader", "review", "media"))
        pipe.run_tool("build_reader.py", "--edition", ed)
        found = self.check(type("Edition", (), {"out": ed}))
        self.assertTrue(found["ok"], found["problems"])


def crowded_draft(routes=4):
    """A first page of `routes` two-stop routes and no chapters."""
    draft = {"repository": "demo/app", "mode": "history", "sources": {}, "events": {}, "routes": []}
    for i in range(routes):
        before, after = f"ev{i}a", f"ev{i}b"
        for event, word in ((before, "Before"), (after, "After")):
            draft["sources"][f"src-{event}"] = {"kind": "note", "label": f"Note {event}", "locator": f"doc/{event}",
                                                "excerpt": f"{word} state {i}"}
            draft["events"][event] = {"title": f"{word} {i}", "summary": f"{word} {i}.", "evidence": [f"src-{event}"],
                                      "time": f"2026-01-0{i + 1}T0{int(word == 'After')}:00:00Z"}
        draft["routes"].append({"id": f"route{i}", "title": f"Retry Flow {i}", "question": f"Why did flow {i} retry?",
                                "stops": [before, after],
                                "legs": [{"from": before, "to": after, "kind": "fixes", "evidence": [f"src-{after}"]}]})
    return draft


def crowded_parts(out, cap):
    for i in range(4):
        route, before, after = f"route{i}", f"ev{i}a", f"ev{i}b"
        face = lambda event, pic: {"pic": pic, "labels": [], "facts": [f"event:{event}"]}  # noqa: E731
        part = {"stages": {route: {"props": [{"id": "box", "name": "Box", "look": "Plain square box.",
                                              "states": {"old": "Closed.", "new": "Open."}}], "cast": []}},
                "covers": {f"cut:route:{route}": {"route": route, "pic": "A box switching from closed to open.",
                                                  "cap": cap, "facts": [f"event:{before}"]}},
                "events": {before: {"change": "Box was closed.", "face": face(before, "Closed box on white."), "beats": []},
                           after: {"change": "Box opened.", "face": face(after, "Open box on white."), "beats": []}},
                "texts": {}}
        if i == 0:
            part["texts"] = {"cut:root#head": {"text": "Demo App", "facts": [f"event:{before}"]},
                             "cut:root#body": {"text": "Four retry flows evolved together.", "facts": [f"event:{before}"]}}
        test_pipeline.write(out / "script.parts" / f"{route}.json", part)


class CoverRoomTest(unittest.TestCase):
    def test_a_cover_too_small_for_a_sentence_beside_its_title_is_reported_before_and_after_writing(self):
        pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        pipe.setUp()
        self.addCleanup(pipe.doCleanups)
        pipe.draft = crowded_draft()
        warned = pipe.prepare()
        self.assertIn("its page is too crowded for this cover", warned)
        crowded_parts(pipe.out, SENTENCES["en"][1][:COVER_ROOM].rstrip())
        result = pipe.run_tool("manga.py", "finish", "--out", pipe.out, status=1)
        self.assertIn("FAIL cover-room", result)
        self.assertFalse((pipe.out / "script.json").exists())


@unittest.skipUnless(BROWSER and check_reader.node_ready(), "needs Node.js 22 or later and a Chromium browser")
class CapacityTest(unittest.TestCase):
    def check(self, ed):
        command = [sys.executable, str(test_pipeline.SKILL / "scripts" / "check_reader.py"), "--edition", str(ed.out),
                   "--browser", BROWSER, "--json"]
        return report(subprocess.run(command, capture_output=True, text=True).stdout)

    def test_a_caption_as_long_as_the_reported_capacity_fits_with_and_without_artwork(self):
        for lang in ("en", "ko"):
            with self.subTest(lang=lang):
                ed = edition(self, lang, True)
                rooms = capacities(ed)
                write_to_capacity(ed, lang, rooms)
                ed.run("manga.py", "finish", "--out", ed.out)
                self.assertEqual(capacities(ed), rooms, "captions do not move the cuts")
                ed.run("build_reader.py", "--edition", ed.out)
                text = self.check(ed)
                self.assertTrue(text["ok"], f"text-only {lang} {rooms}: {text['problems']}")
                ed.illustrate()
                ed.run("build_reader.py", "--edition", ed.out, "--require-art")
                drawn = self.check(ed)
                self.assertTrue(drawn["ok"], f"illustrated {lang} {rooms}: {drawn['problems']}")

    def test_a_route_question_too_long_for_its_cover_gives_way_instead_of_clipping(self):
        ed = test_lettering.Edition(self)
        route = next(route for route in ed.pipe.draft["routes"] if route["id"] == "verification")
        route["question"] = ("What did the interrupted export test show about the old file, the new file, "
                             "and the moment the editor closed?")
        ed.pipe.prepare()
        ed.pipe.write_parts()
        ed.run("manga.py", "finish", "--out", ed.out)
        for illustrated in (False, True):
            if illustrated:
                ed.illustrate()
            ed.run("build_reader.py", "--edition", ed.out, *(["--require-art"] if illustrated else []))
            found = self.check(ed)
            self.assertTrue(found["ok"], f"illustrated={illustrated}: {found['problems']}")

    def test_an_authored_cover_caption_shows_even_when_it_repeats_the_question(self):
        """Only a caption the build put in for a missing one gives way; the writer's own is always lettered."""
        ed = test_lettering.Edition(self)
        node, words = "cut:route:verification", "Who owns Windows memory mappings now?"
        ed.pipe.prepare()
        ed.pipe.write_parts()
        path = ed.out / "script.parts" / "verification.json"
        doc = test_pipeline.read(path)
        doc["covers"][node].update(cap=words, question=words)
        test_pipeline.write(path, doc)
        ed.run("manga.py", "finish", "--out", ed.out)
        ed.illustrate()
        ed.run("build_reader.py", "--edition", ed.out, "--require-art")
        view, = check_reader.measure(ed.out / "reader" / "index.html", BROWSER, [(1280, 800)], opens=False)
        leaf = next(leaf for leaf in view["state"]["leaves"] if leaf["id"] == node)
        self.assertIn("cap", leaf["sizes"], "the authored caption is lettered")
        self.assertFalse(leaf["clipped"])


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
