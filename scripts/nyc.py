"""Rebuild the NYC case from a local checkout of NAB. No network access."""

import argparse
import csv
import hashlib
import json
import statistics
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory


def prepare(root, output):
    key = "realKnownCause/nyc_taxi.csv"
    data = (root / "data" / key).read_bytes().replace(b"\r\n", b"\n")
    if (
        hashlib.sha256(data).hexdigest()
        != "d8fa6f7f0734bf5c8be12c52a94e20a82664c397d9dec4449156bd453d32856d"
    ):
        raise ValueError(
            "Unexpected series. See examples/README.md for the source revision."
        )

    def get(name):
        return json.loads((root / "labels" / name).read_text(encoding="utf-8"))[key]

    stamp = datetime.fromisoformat
    windows = [(stamp(a), stamp(b)) for a, b in get("combined_windows.json")]
    anchors = set(map(stamp, get("combined_labels.json")))
    if len(windows) != 5 or len(anchors) != 5:
        raise ValueError("Expected five windows and reference points")
    values = []
    with output.open("x", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["timestamp", "value", "is_anomaly", "anchor"])
        for row in csv.DictReader(data.decode().splitlines()):
            t = stamp(row["timestamp"])
            values.append(int(row["value"]))
            wr.writerow(
                [
                    t.isoformat(),
                    row["value"],
                    int(any(a <= t <= b for a, b in windows)),
                    int(t in anchors),
                ]
            )

    return statistics.quantiles(values[:1344], n=20, method="inclusive")[0]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("nab", type=Path)
    p.add_argument("--out", required=True)
    p.add_argument("--lang", choices=["zh", "en"], default="zh")
    p.add_argument("--holdout")
    a = p.parse_args()
    with TemporaryDirectory() as folder:
        series = Path(folder) / "labeled.csv"
        limit = prepare(a.nab, series)
        args = [
            sys.executable,
            "-B",
            str(Path(__file__).with_name("analyze.py")),
            str(series),
            "--title",
            "NYC Taxi",
            "--lang",
            a.lang,
            "--train-rows",
            "1344",
            "--window",
            "48",
            "--rules",
            f"below:{limit}:1,below:{limit}:2,z:3:1,z:3:2,weekly:30:1,weekly:50:1,weekly:50:2,weekly:70:2",
            "--grid",
            "0,12",
            "--deadline",
            "60",
            "--min-coverage",
            "0.8",
            "--max-pages",
            "20",
            "--out",
            a.out,
        ]
        if a.holdout:
            args += ["--holdout", a.holdout]
        subprocess.run(args, check=True)
