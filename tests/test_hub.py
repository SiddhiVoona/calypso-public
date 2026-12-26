"""Tests for the hub builder, the handoff rotation and the repo's own rules.

Run from the repo root: python3 -m unittest discover -s tests
Standard library only. Handoff tests use made-up text and never write to ops/.
"""
import copy
import datetime
import importlib.util
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(path):
    spec = importlib.util.spec_from_file_location(pathlib.Path(path).stem, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HubTests(unittest.TestCase):
    def setUp(self):
        self.hub = load("hub/build_hub.py")
        self.data = json.loads((ROOT / "hub/current.json").read_text(encoding="utf-8"))

    def test_example_data_is_valid(self):
        self.assertEqual(self.hub.problems(self.data), [])

    def test_current_md_matches_its_source(self):
        self.assertEqual((ROOT / "CURRENT.md").read_text(encoding="utf-8"), self.hub.render(self.data))

    def test_unknown_priority_is_caught(self):
        bad = copy.deepcopy(self.data)
        bad["open"][0]["sev"] = "someday"
        self.assertIn("unknown priority", self.hub.problems(bad)[0])

    def test_bad_date_is_caught(self):
        bad = copy.deepcopy(self.data)
        bad["open"][0]["due"] = "next Friday"
        self.assertIn("bad due date", self.hub.problems(bad)[0])

    def test_too_many_urgent_items_is_caught(self):
        bad = copy.deepcopy(self.data)
        bad["open"] = [dict(bad["open"][0]) for _ in range(11)]
        self.assertIn("more than 10", self.hub.problems(bad)[0])


class RuleTests(unittest.TestCase):
    def test_keystone_respects_the_cap(self):
        active = (ROOT / "NOW.md").read_text(encoding="utf-8").split("ACTIVE", 1)[1].split("\n## ", 1)[0]
        self.assertLessEqual(len(re.findall(r"^\d+\. ", active, re.M)), 3)

    def test_every_skill_has_a_matching_name_and_description(self):
        skills = list((ROOT / ".claude/skills").glob("*/SKILL.md"))
        self.assertEqual(len(skills), 4)
        for path in skills:
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), path)
            self.assertIn(f"name: {path.parent.name}\n", text)
            self.assertIn("description: ", text)


HANDOFFS = f"""# Handoffs

## Open
- 2026-01-05 07:00 morning -> ROBIN: approve wording (not marked done yet)
- [DONE evening 18:10: booked] 2026-01-04 07:00 morning -> evening: find a time
- 2026-01-04 08:00 morning -> ROBIN: {"x" * 700}
- 2025-12-20 07:00 morning -> ROBIN: choose a color
- 07:30 morning -> ROBIN: undated line under an old one

## Done
- 2026-01-03 18:00 evening -> morning: inventory filed
"""


class RotateTests(unittest.TestCase):
    def setUp(self):
        self.rh = load("ops/rotate_handoffs.py")
        self.today = datetime.date(2026, 1, 6)
        self.new, self.moved, self.stats = self.rh.rotate(HANDOFFS, self.today)

    def test_counts(self):
        self.assertEqual(self.stats, {"done": 1, "open-marked": 1, "open-old": 2, "trimmed-original": 1, "open-kept": 2})

    def test_only_real_markers_count_as_done(self):
        self.assertIn("approve wording", self.new)
        self.assertNotIn("find a time", self.new)

    def test_nothing_is_lost(self):
        archived = self.rh.archive_block(self.moved, self.today)
        for line in HANDOFFS.split("\n"):
            if line.startswith("- "):
                self.assertTrue(line in archived or line in self.new, line[:60])

    def test_second_run_changes_nothing(self):
        again, moved, _ = self.rh.rotate(self.new, self.today)
        self.assertEqual(again, self.new)
        self.assertEqual(self.rh.archive_block(moved, self.today), "")

    def test_missing_headings_stop_the_run(self):
        with self.assertRaises(SystemExit):
            self.rh.rotate("# no sections here\n", self.today)


if __name__ == "__main__":
    unittest.main()
