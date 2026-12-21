"""Regression checks for policy selection and the report contract."""

import csv
import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from test_skill import alert, cli, root


class PolicyTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.file = self.temp / "input.csv"

    def series(self, values, labels=None, anchors=None):
        with self.file.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "value", "is_anomaly", "anchor"])
            for i, x in enumerate(values):
                writer.writerow(
                    [
                        f"2026-01-01T{i:02}:00:00Z",
                        x,
                        labels[i] if labels else "",
                        anchors[i] if anchors else "",
                    ]
                )
        return self.file

    def read(self, *args):
        r = cli(alert, *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_nearest_distinct_from_first(self):
        p = self.series([0, 100, 0, 100], "1111", "0010")
        r = self.read(p, "--deadline", 0)["rules"][0]
        self.assertEqual(r["events"][0]["offset_min"], 0)
        self.assertNotEqual(r["events"][0]["first"], r["events"][0]["nearest"])
        self.assertTrue(r["eligible"])

    def test_no_anchor_uses_start(self):
        p = self.series([98, 10, 10], "111")
        self.assertEqual(self.read(p, "--deadline", 59)["selected"], None)
        self.assertEqual(self.read(p, "--deadline", 60)["selected"], "R01")

    def test_negative_offset(self):
        r = self.read(self.series([0, 99, 99], "111", "001"), "--deadline", 119)[
            "rules"
        ][0]
        self.assertEqual(r["events"][0]["offset_min"], -120)
        self.assertEqual(r["met"], 0)

    def test_malformed_anchor(self):
        for marks in ["101", "010", "100"]:
            self.assertEqual(
                cli(
                    alert,
                    self.series([10, 90, 10], "101", marks)
                    if marks != "101"
                    else self.series([10, 90, 10], "111", marks),
                ).returncode,
                2,
            )

    def test_active_before_event(self):
        r = self.read(self.series([0, 0, 0], "011"))["rules"][0]
        self.assertEqual((r["false_pages"], r["notified_incidents"]), (1, 0))

    def test_merge_not_cooldown(self):
        p = self.series([10, 90, 10, 90, 10])
        r = self.read(p, "--merge", 2)["rules"][0]
        self.assertEqual(r["merged"], [2, 4])
        r = self.read(p, "--cooldown", 2)["rules"][0]
        self.assertEqual(r["suppressed"], [2])
        self.assertEqual(r["notifications"], [0, 4])

    def test_no_labels_or_events(self):
        for truth in (None, "000", "10 "):
            r = self.read(self.series([90, 70, 70], truth))
            self.assertIsNone(r["selected"])
            self.assertIsNone(r["rules"][0]["met"])

    def test_budget(self):
        r = self.read(root / "examples/metric.csv", "--max-pages", 1, "--grid", "0,2,4")
        self.assertIsNone(r["selected"])
        self.assertEqual(len(r["rules"]), 6)
        self.assertIn("budget", r["rules"][0]["reasons"])

    def test_automatic_prefix(self):
        r = self.read(
            self.series(list(range(20)) + [-500, 500]),
            "--train-rows",
            20,
            "--rules",
            "auto",
        )
        self.assertEqual(r["observations"], 2)
        self.assertAlmostEqual(float(r["rules"][0]["rule"].split(":")[1]), 0.95)
        self.assertEqual(len(r["rules"]), 12)

    def test_validation_not_optimized(self):
        r = self.read(root / "examples/metric.csv", "--holdout", "2026-01-01T12:00")
        self.assertEqual(r["selected"], "R02")
        self.assertEqual(r["validation"]["result"]["id"], "R02")
        self.assertFalse(r["validation"]["result"]["eligible"])

    def test_no_split_event(self):
        self.assertEqual(
            cli(
                alert, root / "examples/metric.csv", "--holdout", "2026-01-01T09:00"
            ).returncode,
            2,
        )

    def test_arrival_wait(self):
        r = self.read(root / "examples/late.csv", "--as-of", 15, "--deadline", 14)[
            "rules"
        ][0]
        self.assertEqual(r["met"], 0)
        self.assertEqual(r["events"][0]["delay_min"], 15)
        self.assertEqual(cli(alert, root / "examples/late.csv").returncode, 2)

    def test_seasonality(self):
        times = [
            alert.stamp(s)
            for s in [
                "2024-12-11",
                "2024-12-18",
                "2024-12-25",
                "2025-01-01",
                "2026-01-01",
            ]
        ]
        modes = alert.seasons(times, [2, 4, 3, 7, 300], {"weekly", "yoy"})
        self.assertEqual(modes["weekly"], [None, None, None, 3, None])
        self.assertEqual(modes["yoy"][-1], 7)
        self.assertEqual(
            alert.replay(
                "weekly:100:1", times, [2, 4, 3, 7, 300], None, 3, 0, 0, modes
            )["notifications"],
            [3],
        )

    def test_outputs(self):
        dest = self.temp / "run"
        args = ["--demo", "--out", dest, "--title", "</script><img src=x>"]
        self.assertEqual(cli(alert, *args).returncode, 0)
        self.assertEqual(cli(alert, *args).returncode, 2)
        self.assertEqual(len(list(dest.iterdir())), 5)
        self.assertNotIn("</script><img", (dest / "report.html").read_text())
        with (dest / "events.csv").open() as f:
            self.assertEqual(len(list(csv.DictReader(f))), 8)

    def test_public_report(self):
        page = (root / "examples/report.html").read_text()
        data = json.loads(
            re.search('id="data"[^>]*>(.*?)</script>', page, re.DOTALL).group(1)
        )
        self.assertEqual(data["observations"], 8976)
        self.assertEqual(len(data["rules"]), 16)
        self.assertIsNone(data["selected"])
        self.assertEqual(max(r["met"] for r in data["rules"]), 1)
        self.assertEqual(
            [
                (r["page_count"], r["notified_incidents"], r["met"])
                for r in data["rules"][:4:2]
            ],
            [(125, 5, 0), (106, 5, 0)],
        )
        self.assertEqual(
            [e["offset_min"] for e in data["rules"][0]["events"]],
            [1860, 780, -630, -1200, -150],
        )
