"""Exercise the packaged commands in isolated editions."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".claude" / "skills" / "manga"
EXAMPLE = ROOT / "examples" / "metro-draft.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, doc):
    path.write_text(json.dumps(doc), encoding="utf-8")


def caption(text, *facts):
    return {"text": text, "facts": list(facts)}


def picture(description, text, fact):
    return {
        "face": {"pic": description, "labels": [], "facts": [fact]},
        "beats": [{"kind": "pic", "use": "face", "cap": text, "facts": [fact]}],
    }


class PipelineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "edition"
        self.draft = read(EXAMPLE)
        self.draft_path = self.root / "draft.json"

    def run_tool(self, script, *args, status=0):
        command = [sys.executable, str(SKILL / "scripts" / script), *map(str, args)]
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def prepare(self, *args, status=0):
        write(self.draft_path, self.draft)
        return self.run_tool("manga.py", "prepare", "--draft", self.draft_path,
                             "--out", self.out, *args, status=status)

    def write_parts(self):
        stages = {"props": [{"id": "page", "name": "Page", "look": "One page with a folded corner."}], "cast": []}
        files = {
            "stages": {"export": stages},
            "events": {
                "partial-file": picture("A page trails out of a closed editor window.", "The export stopped midway.",
                                        "event:partial-file"),
                "safe-write": picture("A complete page slips into the export tray.", "The file is replaced at the end.",
                                      "event:safe-write"),
            },
            "texts": {
                "cut:root#head": caption("Saving the export", "event:safe-write"),
                "cut:root#body": caption("One change protected the existing file during export.", "event:safe-write"),
                "cut:event:partial-file#body": caption("Closing could leave a partial file.", "event:partial-file"),
                "cut:event:safe-write#body": caption("Replace after writing.", "event:safe-write"),
            },
        }
        checks = {
            "stages": {"verification": stages},
            "events": {
                "verify-save": picture("An interrupted write leaves the old page in the tray.",
                                       "In the test, the old file survived.", "event:verify-save"),
            },
            "texts": {
                "cut:route:verification#body": caption("What did the interrupt test show?", "event:verify-save"),
            },
        }
        write(self.out / "script.parts" / "export.json", files)
        write(self.out / "script.parts" / "verification.json", checks)

    def test_shared_station_keeps_one_home_and_finishes(self):
        self.prepare()
        metro_path = self.out / "development-metro.json"
        metro = read(metro_path)
        plan_path = self.out / "placement-plan.json"
        plan = read(plan_path)
        self.assertEqual(metro["transfers"]["safe-write"]["routes"], ["export", "verification"])
        self.assertEqual(plan["homes"]["safe-write"]["route"], "export")
        self.assertEqual(plan["positions"]["event:safe-write"]["node"], "cut:event:safe-write")
        self.assertIn("cut:link:verification:safe-write", plan["nodes"])
        self.assertEqual(plan["report"]["unplaced"], [])
        self.run_tool("check_placement.py", "--plan", plan_path, "--metro", metro_path)
        self.write_parts()
        self.run_tool("manga.py", "finish", "--out", self.out)
        script = read(self.out / "script.json")
        self.assertEqual(script["events"]["verify-save"]["avoid"], [metro["events"]["verify-save"]["unknown"]])
        self.assertEqual(script["events"]["safe-write"]["beats"][0]["facts"], ["event:safe-write"])

    def test_bad_citation_cannot_publish_a_script(self):
        self.prepare()
        self.write_parts()
        path = self.out / "script.parts" / "verification.json"
        part = read(path)
        part["events"]["verify-save"]["beats"][0]["facts"] = ["source:invented"]
        write(path, part)
        result = self.run_tool("manga.py", "finish", "--out", self.out, status=1)
        self.assertIn("source:invented is not a fact of the plan", result)
        self.assertFalse((self.out / "script.json").exists())

    def test_leg_needs_record_and_chronology_needs_known_time_order(self):
        leg = self.draft["routes"][0]["legs"][0]
        leg["evidence"] = []
        self.assertIn("evidence must contain at least one item", self.prepare(status=2))
        leg.update(kind="chronology", evidence=["atomic-change"])
        self.draft["events"]["safe-write"]["time"] = self.draft["events"]["partial-file"]["time"]
        self.assertIn("strictly increasing known times", self.prepare(status=2))
        self.assertFalse((self.out / "development-metro.json").exists())

    def test_indexes_real_git_range_and_rejects_an_out_of_range_source(self):
        repository = self.root / "checkout"
        repository.mkdir()

        def git(*args, date="2026-06-01T12:00:00Z"):
            env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
            return subprocess.check_output(["git", "-C", str(repository), *args], env=env, text=True).strip()

        git("init", "-q")
        git("config", "user.name", "Sample Author")
        git("config", "user.email", "sample@example.test")
        git("commit", "--allow-empty", "-qm", "Base")
        base = git("rev-parse", "HEAD")
        (repository / "export.py").write_text("def route():\n    return 'temporary file'\n", encoding="utf-8")
        git("add", "export.py")
        git("commit", "-qm", "Write export to a temporary file", date="2026-06-02T12:00:00Z")
        head = git("rev-parse", "HEAD")
        index = self.root / "git-index.json"
        self.run_tool("index_git.py", repository, "--base", base, "--head", "HEAD", "--out", index)
        self.assertEqual([row["locator"] for row in read(index)["records"]], [head])
        self.draft["sources"]["atomic-change"].update(kind="git", locator=f"{head}:export.py")
        self.prepare("--git-index", index)
        self.assertEqual(read(self.out / "development-metro.json")["revision"]["baseExclusive"], base)
        self.draft["sources"]["atomic-change"]["locator"] = base
        self.assertIn("outside the Git index", self.prepare("--git-index", index, status=2))


if __name__ == "__main__":
    unittest.main()
