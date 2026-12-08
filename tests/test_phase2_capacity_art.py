"""Regression tests for Phase 2: per-cut caption capacity, overlay art preservation, and route-local linkCaps."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents" / "skills" / "manga"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import art_sheets
import build_reader
import test_lettering
import test_pipeline


class Phase2CapacityAndArtTest(unittest.TestCase):
    def test_geometry_reports_per_cut_est_max_chars(self):
        ed = test_lettering.Edition(self)
        ed.script("ko")
        art = ed.out / "illustration"
        out = ed.run("artwork.py", "geometry", "--edition", ed.out, "--out", art)
        self.assertIn("maxCap~", out)
        rows = json.loads((art / "panel-geometry.json").read_text(encoding="utf-8"))
        self.assertTrue(rows and all("estMaxChars" in r for r in rows))
        # Narrow badge+tag cut has smaller capacity than a wide plain cut.
        narrow = art_sheets.caption_capacity(88, 196, lang="ko", has_badge=True, has_tag=True)
        wide = art_sheets.caption_capacity(276, 190, lang="ko", has_badge=False, has_tag=False)
        self.assertLess(narrow, wide)

    def test_overlay_caption_polish_preserves_artwork_while_pic_edit_invalidates(self):
        ed = test_lettering.Edition(self)
        ed.script("ko")
        ed.illustrate()
        ed.run("build_reader.py", "--edition", ed.out, "--require-art")

        # Polish a caption (overlay prose only) -> finish + build_reader --require-art MUST succeed.
        part_path = ed.out / "script.parts" / "export.json"
        doc = json.loads(part_path.read_text(encoding="utf-8"))
        polished = "임시 파일에 먼저 끝까지 써서 기존 파일을 지켰다."
        doc["events"]["safe-write"]["face"]["cap"] = polished
        part_path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8", newline="\n")
        ed.run("manga.py", "finish", "--out", ed.out)
        ed.run("build_reader.py", "--edition", ed.out, "--require-art")
        html = (ed.out / "reader" / "index.html").read_text(encoding="utf-8")
        self.assertIn(polished, html)

        # Edit a visual picture direction -> build_reader --require-art MUST reject stale art.
        doc["events"]["safe-write"]["face"]["pic"] = "Completely different drawing of an empty desk."
        part_path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8", newline="\n")
        ed.run("manga.py", "finish", "--out", ed.out)
        err = ed.run("build_reader.py", "--edition", ed.out, "--require-art", status=2)
        self.assertIn("different script", err)

    def test_route_local_link_caps_override_only_the_link_cut(self):
        pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        pipe.setUp()
        self.addCleanup(pipe.doCleanups)
        pipe.prepare()
        pipe.write_parts()

        ver_path = pipe.out / "script.parts" / "verification.json"
        ver = json.loads(ver_path.read_text(encoding="utf-8"))
        link_id = "cut:link:verification:safe-write"
        ver["linkCaps"] = {
            link_id: {
                "cap": "Starting from the atomic write, we test an interruption.",
                "facts": ["event:safe-write"],
            }
        }
        ver_path.write_text(json.dumps(ver, ensure_ascii=False), encoding="utf-8", newline="\n")

        exp_path = pipe.out / "script.parts" / "export.json"
        exp = json.loads(exp_path.read_text(encoding="utf-8"))
        exp["events"]["safe-write"]["face"]["cap"] = "After the partial file bug, writes land atomically."
        exp_path.write_text(json.dumps(exp, ensure_ascii=False), encoding="utf-8", newline="\n")

        pipe.run_tool("manga.py", "finish", "--out", pipe.out)
        plan = json.loads((pipe.out / "placement-plan.json").read_text(encoding="utf-8"))
        metro = json.loads((pipe.out / "development-metro.json").read_text(encoding="utf-8"))
        script = json.loads((pipe.out / "script.json").read_text(encoding="utf-8"))
        frames = build_reader.edition_frames(plan, script, "sha", None, metro=metro, rebuild=True)
        data, _ = build_reader.reader_data(plan, metro, script, frames, {"pictures": {}}, None, plan["root"])

        def find(node, nid):
            if node.get("id") == nid:
                return node
            for band in node.get("bands") or []:
                for ch in band:
                    hit = find(ch, nid)
                    if hit is not None:
                        return hit
            return None

        home_node = find(data["root"], "cut:event:safe-write")
        link_node = find(data["root"], link_id)
        self.assertEqual(home_node["cell"]["cap"], "After the partial file bug, writes land atomically.")
        self.assertEqual(link_node["cell"]["cap"], "Starting from the atomic write, we test an interruption.")

    def test_realistic_band_estimator_keeps_normal_link_captions(self):
        # 41-char EN caption on a 158x110 link cut must stay well under 0.58.
        share = art_sheets.estimated_band_share(158, 110, ["rebuild_proxies drops the header on send."])
        self.assertLess(share, 0.50)


if __name__ == "__main__":
    unittest.main()
