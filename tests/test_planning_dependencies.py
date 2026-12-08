"""Planning (`manga.py prepare` and `finish`) needs only the core requirements, on a first run and on every repeat."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_lettering
import test_pipeline

DRAWING_ONLY = ("PIL", "numpy", "scipy")


class PlanningDependenciesTest(unittest.TestCase):
    def test_repeat_finish_and_prepare_run_without_the_drawing_requirements(self):
        ed = test_lettering.Edition(self)
        ed.script("en")
        # Shadow every package requirements-art.txt adds, so importing one fails as if it were not installed.
        blocked = ed.pipe.root / "core-only"
        for name in DRAWING_ONLY:
            (blocked / name).mkdir(parents=True)
            (blocked / name / "__init__.py").write_text(
                f"raise ModuleNotFoundError({f'No module named {name!r}'!r}, name={name!r})\n", encoding="utf-8")
        env = dict(os.environ, PYTHONPATH=str(blocked))
        scripts = test_pipeline.SKILL / "scripts"
        for command in (("finish", "--out", ed.out),
                        ("prepare", "--draft", ed.pipe.draft_path, "--out", ed.out),
                        ("finish", "--out", ed.out)):
            with self.subTest(command=command[0]):
                result = subprocess.run([sys.executable, str(scripts / "manga.py"), *map(str, command)],
                                        capture_output=True, text=True, env=env)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
