"""Offline regression tests. Run python3 -B -m unittest -v from the skill root."""

import importlib.util
import json
import sys
import unittest
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parent


def module(skill):
    spec = importlib.util.spec_from_file_location(
        skill, root / "scripts" / "analyze.py"
    )
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


alert = module("analyzer")


def cli(mod, *args):
    return run(
        [sys.executable, "-B", mod.__file__, *map(str, args)],
        capture_output=True,
        text=True,
    )


class Skills(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def write(self, relative, value):
        path = self.base / relative
        path.parent.mkdir(exist_ok=True)
        path.write_text(
            value if isinstance(value, str) else json.dumps(value), encoding="utf8"
        )
        return path

    def invoke(self, mod, *args):
        res = cli(mod, *args)
        self.assertEqual(res.returncode, 0, res.stderr)
        return json.loads(res.stdout)

    def test_demos(self):
        for mod in [alert]:
            page = self.base / (mod.__name__ + ".html")
            self.invoke(mod, "--demo", "--html", page)
            self.assertIn("SYNTHETIC EXAMPLE", page.read_text())
            self.assertIn("Content-Security-Policy", page.read_text())

    def test_no_overwrite(self):
        f = self.write("file", "safe")
        self.assertEqual(cli(alert, "--demo", "--html", f).returncode, 2)
        self.assertEqual(f.read_text(), "safe")

    def test_replay(self):
        ts, _, _, _ = alert.parse(alert.sample())
        for k, expected in [(1, (2, 1, 0)), (2, (1, 0, 1))]:
            r = alert.replay(
                f"below:80:{k}", ts[:5], [100, 70, 60, 100, 75], [0, 1, 1, 0, 0], 5, 0
            )
            self.assertEqual((r["tp"], r["fp"], r["fn"]), expected)

    def test_missing(self):
        f = self.write(
            "a.csv", "timestamp,value\n2026-01-01,10\n2026-01-02,\n2026-01-03,9"
        )
        r = self.invoke(alert, f)["rules"][1]
        self.assertNotIn("precision", r)
        self.assertEqual(r["triggered"], [])

    def test_arrivals(self):
        f = self.write(
            "a.csv",
            "timestamp,arrived_at,value,is_anomaly\n2026-01-01T10:00,2026-01-01T10:00,40,0\n2026-01-01T10:00,2026-01-01T10:15,85,0",
        )

        def pages(t):
            return self.invoke(alert, f, "--as-of", t)["rules"][0]["false_pages"]

        self.assertEqual([pages(0), pages(15)], [1, 0])

    def test_rolling_no_leak(self):
        r = alert.replay("z:2:1", [], [1, 2, 3, 10], None, 3, 0)
        self.assertEqual(r["triggered"], [3])
        self.assertEqual(r["unavailable"], [0, 1, 2])

    def test_cooldown(self):
        r = alert.replay("below:2:1", [], [1, 3, 1, 3, 1], None, 5, 2)
        self.assertEqual(r["notifications"], [0, 4])

    def test_robust(self):
        for rule in ("iqr:1.5:1", "mad:3:1", "rise:25:1"):
            self.assertEqual(
                alert.replay(rule, [], [9, 10, 11, 10, 50], None, 4, 0)["triggered"],
                [4],
            )
        self.assertEqual(
            alert.replay("mean-drop:20:1", [], [9, 10, 11, 8], None, 3, 0)["triggered"],
            [3],
        )

    def test_indeterminate(self):
        for name in ("iqr", "mad", "z"):
            self.assertEqual(
                alert.replay(name + ":2:1", [], [9, 9, 9, 10], None, 3, 0)[
                    "unavailable"
                ],
                [0, 1, 2, 3],
            )

    def test_delay(self):
        r = self.invoke(alert, root / "examples/late.csv", "--as-of", 15)["rules"][0]
        self.assertEqual(r["median_delay_seconds"], 900)
        self.assertEqual(r["false_pages"], 0)

    def test_incidents(self):
        r = self.invoke(alert, "--demo")["rules"][1]
        self.assertEqual(r["missed_events"], [[15, 15]])
        self.assertEqual(r["event_recall"], 0.5)


if __name__ == "__main__":
    unittest.main()
