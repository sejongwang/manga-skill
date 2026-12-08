"""A route-scoped script check reports each cut's problems under the route that owns that cut, by exact id."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents" / "skills" / "manga" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_script
import test_lettering


def renamed(text):
    """Give the second route an id the first one prefixes, and its own event an id another route's event prefixes."""
    return text.replace("verification", "export.qa").replace("verify-save", "safe-write.qa")


class PrefixSharingIdsTest(unittest.TestCase):
    def setUp(self):
        edition = test_lettering.Edition(self)
        pipe = edition.pipe
        pipe.draft = json.loads(renamed(json.dumps(pipe.draft)))
        pipe.prepare()
        pipe.write_parts()
        for part in list((edition.out / "script.parts").glob("*.json")):
            part.rename(part.with_name(renamed(part.name)))
            part = part.with_name(renamed(part.name))
            part.write_text(renamed(part.read_text(encoding="utf-8")), encoding="utf-8")
        edition.run("manga.py", "finish", "--out", edition.out)
        self.docs = {name: json.loads((edition.out / f"{name}.json").read_text(encoding="utf-8"))
                     for name in ("script", "placement-plan", "development-metro")}
        homes = self.docs["placement-plan"]["homes"]
        self.assertEqual((homes["safe-write"]["route"], homes["safe-write.qa"]["route"]), ("export", "export.qa"))

    def failures(self, route):
        result = check_script.check(self.docs["script"], self.docs["placement-plan"], self.docs["development-metro"],
                                    {"plan": "", "metro": ""}, strict=True, routes={route})
        return [line for row in result["checks"] for line in row["failures"]]

    def assertOwnedBy(self, owner, other, needle):
        self.assertTrue(any(needle in line for line in self.failures(owner)), needle)
        self.assertFalse(any(needle in line for line in self.failures(other)), needle)

    def test_a_cover_cast_error_belongs_to_the_dotted_route(self):
        cover = self.docs["script"]["covers"]["cut:route:export.qa"]
        cover["lines"] = [{"who": "Ghost", "say": "What did we test?", "facts": ["event:safe-write.qa"]}]
        self.assertOwnedBy("export.qa", "export", "'Ghost' is not in stages.export.qa.cast")

    def test_an_event_face_belongs_to_its_exact_event(self):
        del self.docs["script"]["events"]["safe-write.qa"]["face"]
        self.assertOwnedBy("export.qa", "export", "events.safe-write.qa.face: missing")

    def test_a_nested_beat_belongs_to_its_exact_event(self):
        beat = self.docs["script"]["events"]["safe-write.qa"]["beats"][0]
        beat["beats"] = [dict(beat, id="only")]
        beat["lines"] = [{"who": "Ghost", "say": "Which page?", "facts": ["event:safe-write.qa"]}]
        beat.update(kind="talk", dramatized=True)
        self.assertOwnedBy("export.qa", "export", "events.safe-write.qa.beats[0].beats: use two or three")
        self.assertOwnedBy("export.qa", "export", "events.safe-write.qa.beats[0].lines[0].who: 'Ghost'")


if __name__ == "__main__":
    unittest.main()
