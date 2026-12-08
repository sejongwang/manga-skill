"""Exercise the audit digest, the compiler's window count and the evidence visible in published cuts."""

import html
import json
import os
import re
import subprocess
import sys
import unittest

import test_pipeline

SKILL = test_pipeline.SKILL
sys.path.insert(0, str(SKILL / "scripts"))

import check_reader
from build_reader import get_details
from check_invariants import comic_data, metro_lossless
from comic_lib import gap_tag, instant
from compile_metro import compile_metro
from frame_tree import event_cell


class GitWindowTest(unittest.TestCase):
    def setUp(self):
        self.pipe = test_pipeline.PipelineTest()
        self.pipe.setUp()
        self.addCleanup(self.pipe.doCleanups)
        self.repo = self.pipe.root / "working"
        self.repo.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Rowan Lee")
        self.git("config", "user.email", "rowan@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.root_sha = self.commit("docs: describe project", "README.md")
        self.git("switch", "-c", "topic")
        self.topic = self.commit("feat(core): queue a request", "src/core/queue.py", "rowan lee")
        self.git("switch", "main")
        self.trunk = self.commit("Wire checks", ".github/workflows/check.yml")
        self.git("merge", "--no-ff", "-m", "Merge queue", "topic")
        self.merge = self.git("rev-parse", "HEAD")
        self.git("commit", "--allow-empty", "-m", "chore: record boundary", "-m", "First line.\n\nSecond line.")
        self.head = self.git("rev-parse", "HEAD")
        self.index_file = self.pipe.root / "git-index.json"

    def git(self, *args, **kwargs):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True,
                                       stderr=subprocess.PIPE, **kwargs).strip()

    def commit(self, subject, path, author="Rowan Lee"):
        file = self.repo / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(subject, encoding="utf-8")
        self.git("add", path)
        self.git("commit", "-m", subject, env=dict(os.environ, GIT_AUTHOR_NAME=author))
        return self.git("rev-parse", "HEAD")

    def index(self, *args, repo=None):
        self.pipe.run_tool("index_git.py", repo or self.repo, "--head", "HEAD", "--out", self.index_file, *args)
        return test_pipeline.read(self.index_file)

    def test_digest_and_legacy_records_in_worktree_and_blobless_bare_mirror(self):
        index = self.index()
        legacy = self.git("log", "--no-show-signature", "--reverse", "--topo-order", "-z",
                          "--format=%H%x00%P%x00%aI%x00%cI%x00%an%x00%s%x00%b", "HEAD", "--")
        fields = legacy.removesuffix("\0").split("\0")
        expected = []
        for i in range(0, len(fields), 7):
            sha, parents, authored, committed, author, subject, body = fields[i:i + 7]
            expected.append(dict(id="git:" + sha, locator=sha, parents=parents.split(), authorDate=authored,
                                 committerDate=committed, author=author, subject=subject, body=body))
        self.assertEqual(index["records"], expected)
        self.assertEqual(index["firstParent"], [self.root_sha, self.trunk, self.merge, self.head])
        summary = index["summary"]
        self.assertEqual([summary[k] for k in ("totalCommits", "firstParentCommits", "mergeCommits", "nonMergeCommits")],
                         [5, 4, 1, 4])
        self.assertEqual(summary["span"], dict(firstSha=self.root_sha, firstDate=expected[0]["authorDate"],
                                               lastSha=self.head, lastDate=expected[-1]["authorDate"]))
        self.assertEqual(summary["authors"], [
            dict(author="Rowan Lee", commits=4, mergeCommits=1, topPaths=[".github/workflows", "README.md", "src/core"],
                 subjectPrefixes=["chore", "docs", "merge"]),
            dict(author="rowan lee", commits=1, mergeCommits=0, topPaths=["src/core"], subjectPrefixes=["feat"]),
        ])
        self.assertEqual([r["sha"] for r in summary["milestones"]], [s[:12] for s in (self.root_sha, self.trunk, self.merge)])
        self.assertEqual(summary["milestones"][-1], dict(sha=self.merge[:12], author="Rowan Lee", subject="Merge queue",
                                                         merge=True, date=expected[-2]["authorDate"]))

        self.git("config", "uploadpack.allowFilter", "true")
        mirror = self.pipe.root / "mirror.git"
        self.git("clone", "--bare", "--filter=blob:none", self.repo.as_uri(), str(mirror))
        def missing_objects():
            return self.git("-C", str(mirror), "rev-list", "--objects", "--all", "--missing=print").splitlines()
        before = missing_objects()
        self.assertTrue(any(line.startswith("?") for line in before))
        self.assertEqual(self.index(repo=mirror), index)
        self.assertEqual(missing_objects(), before)

    def test_repeatable_path_slice_and_empty_window(self):
        unusual = "name with spaces" if os.name == "nt" else "\nname\nwith a tab\t"
        sha = self.commit("fix: support unusual names", unusual)
        selected = (unusual, ".github/workflows")
        index = self.index("--base", self.root_sha, "--pathspec", selected[0], "--pathspec", selected[1])
        self.assertEqual(index["firstParent"], self.git("rev-list", "--reverse", "--first-parent",
                                                        self.root_sha + "..HEAD", "--", *selected).splitlines())
        self.assertEqual([r["locator"] for r in index["records"]], [self.trunk, sha])
        self.assertEqual(index["summary"]["authors"][0]["topPaths"], sorted([unusual, ".github/workflows"]))
        empty = self.index("--base", sha)["summary"]
        self.assertEqual(empty, dict(totalCommits=0, firstParentCommits=0, mergeCommits=0, nonMergeCommits=0,
                                     span=None, authors=[], milestones=[]))

    def test_commit_count_through_prepare_and_published_reader_in_both_modes(self):
        self.index("--base", self.trunk)
        window_count = 3
        self.pipe.draft["sources"]["atomic-change"].update(kind="issue", locator="issues/2")
        for mode in ("history", "design"):
            self.pipe.draft["mode"] = mode
            for flags, count in [
                (["--repository", self.repo], 5), (["--git-index", self.index_file], window_count),
                (["--repository", self.repo, "--git-index", self.index_file], window_count),
            ]:
                with self.subTest(mode=mode, flags=flags):
                    self.pipe.prepare(*flags)
                    metro = test_pipeline.read(self.pipe.out / "development-metro.json")
                    self.assertEqual(metro["coverage"]["commitCount"], count)
                    self.pipe.write_parts()
                    self.pipe.run_tool("manga.py", "finish", "--out", self.pipe.out)
                    self.pipe.run_tool("build_reader.py", "--edition", self.pipe.out)
                    data = comic_data(self.pipe.out)
                    metro_lossless(metro, data)
                    self.assertEqual(data["metro"]["coverage"]["commitCount"], count)
        self.pipe.draft["coverage"]["commitCount"] = 2
        self.assertEqual(compile_metro(self.pipe.draft, repository=self.repo)["coverage"]["commitCount"], 2)
        del self.pipe.draft["coverage"]["commitCount"]
        self.assertNotIn("commitCount", compile_metro(self.pipe.draft, repository=self.repo / "absent")["coverage"])
        self.assertNotIn("commitCount", compile_metro(self.pipe.draft, git_index={})["coverage"])
        self.pipe.draft.pop("coverage")
        self.assertNotIn("coverage", compile_metro(self.pipe.draft, repository=self.repo))


class ReaderEvidenceTest(unittest.TestCase):
    def test_note_only_claim_only_and_duplicate_summary(self):
        claim = dict(id="checked", text="The check ran.", level="observed")
        self.assertIsNone(get_details({"caption": "Once"}, {"summary": "Once", "detail": "  "}, {}))
        details = get_details({}, {"summary": "Once", "detail": "Once"}, {})
        self.assertEqual(details["detail"], "Once")
        self.assertNotIn("summary", details)
        self.assertEqual(get_details({}, {"summary": "An observation"}, {})["summary"], "An observation")
        mixed = {"claims": ["checked", dict(claim, id="inline"), "missing"]}
        self.assertEqual(get_details({}, mixed, {"claims": {"checked": claim}})["claims"],
                         [claim, dict(claim, id="inline")])
        sources = {key: dict(locator="notes", excerpt=text) for key, text in (("first", "One"), ("second", "Two"))}
        details = get_details({}, {"evidence": ["first"], "claims": [dict(claim, evidence=["second"])]},
                              {"sources": sources})
        self.assertEqual([card["excerpt"] for card in details["cards"]], ["One", "Two"])

    def test_gap_uses_destination_calendar_and_exact_elapsed_hours(self):
        strings = test_pipeline.read(SKILL / "assets" / "strings.json")["ko"]
        start = instant("2026-11-03T00:03:00+09:00")
        self.assertEqual(gap_tag(strings, start, instant("2026-11-03T15:43:00+09:00")), "15시간 뒤")
        self.assertEqual(gap_tag(strings, start, instant("2026-11-04T00:03:00+09:00")), "다음 날")
        self.assertEqual(gap_tag(strings, start, instant("2026-11-02T16:03:00-01:00")), "2시간 뒤")

    def test_face_keeps_lead_and_beats_keep_only_their_own_tags(self):
        node = dict(id="station", event="step", grade="medium", cards=[], texts=[], children=[])
        beats = [dict(kind="text", text="Earlier state"), dict(kind="text", text="Change", tag="Noon")]
        event = dict(face={"pic": "Clock"}, route="route", lead={"tag": "Next day"}, beats=beats)
        script = dict(texts={}, stages={"route": {"cast": []}}, events={"step": event})
        face = event_cell(node, {}, script, {})
        self.assertEqual(face["tag"], "Next day")
        self.assertEqual([b["tag"] for b in face["bands"][0]], [None, "Noon"])
        beats[0]["tag"] = "Earlier"
        self.assertEqual(event_cell(node, {}, script, {})["bands"][0][0]["tag"], "Earlier")

    @unittest.skipUnless(check_reader.find_browser(), "needs a Chromium browser")
    def test_open_cut_dialog_and_author_date_in_both_reader_languages(self):
        pipe = test_pipeline.PipelineTest()
        pipe.setUp()
        self.addCleanup(pipe.doCleanups)
        event = pipe.draft["events"]["safe-write"]
        event.update(time="2026-11-03T02:00:30+09:00", detail="The old file survives interruption.", claims=["checked"])
        pipe.draft["claims"] = {"checked": dict(level="observed", text="The check kept the old file.",
                                                evidence=["interrupt-test"])}
        pipe.draft["routes"][1]["title"] = "Tests"
        probe = """
<script>
ComicReader.focusCut('cut:route:export');
const dates = [...document.querySelectorAll('.fstops .time')].map(x => x.textContent);
ComicReader.focusCut('cut:event:safe-write/beat0');
const tag = document.querySelector('#focus-body .tag')?.textContent;
document.querySelector('#focus-body .fsrc').click();
const dialog = document.querySelector('#source-dialog[open]');
const result = {dates, tag, notes: dialog.querySelector('.source-note').innerText,
  claims: dialog.querySelector('.source-claims li').innerText, cards: dialog.querySelector('.source-list').innerText};
const output = document.createElement('pre');
output.id = 'probe-result';
output.textContent = JSON.stringify(result);
document.body.append(output);
</script>"""
        for lang, date, level in (("en", "Nov 3", "Observed"), ("ko", "11월 3일", "기록에서 확인")):
            with self.subTest(lang=lang):
                pipe.prepare("--lang", lang)
                pipe.write_parts()
                file = pipe.out / "script.parts/export.json"
                fragment = test_pipeline.read(file)
                fragment["events"]["safe-write"]["beats"][0]["facts"] = ["source:atomic-change"]
                if lang == "ko":
                    fragment["texts"]["cut:root#head"]["text"] = "내보내기"
                    fragment["texts"]["cut:root#body"]["text"] = "기존 파일을 지키는 과정."
                test_pipeline.write(file, fragment)
                pipe.run_tool("manga.py", "finish", "--out", pipe.out)
                pipe.run_tool("build_reader.py", "--edition", pipe.out)
                cached = pipe.out / "illustration/frames.json"
                frames = test_pipeline.read(cached)
                frames["panels"]["cut:event:safe-write/beat0"]["tag"] = "Legacy event gap"
                test_pipeline.write(cached, frames)
                pipe.run_tool("build_reader.py", "--edition", pipe.out)
                reader = pipe.out / "reader/index.html"
                reader.write_text(reader.read_text(encoding="utf-8").replace("</body>", probe + "</body>"), encoding="utf-8")
                run = subprocess.run([check_reader.find_browser(), "--headless", "--disable-gpu", "--no-sandbox",
                                      "--user-data-dir=" + str(pipe.root / "browser"), "--dump-dom", reader.as_uri()],
                                     capture_output=True, text=True, timeout=30, check=True)
                match = re.search(r'<pre id="probe-result">(.*?)</pre>', run.stdout, re.S)
                self.assertIsNotNone(match, run.stderr)
                result = json.loads(html.unescape(match[1]))
                self.assertNotIn("tag", result)
                self.assertIn(date, result["dates"])
                self.assertIn(event["summary"], result["notes"])
                self.assertIn(event["detail"], result["notes"])
                self.assertIn(level, result["claims"])
                self.assertIn("The check kept the old file.", result["claims"])
                self.assertIn("Aborted export test", result["cards"])
