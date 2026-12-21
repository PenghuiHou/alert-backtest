#!/usr/bin/env python3
"""Replay metric alerts, compare notification policies and audit event coverage offline."""

import argparse
import csv
import json
import math
import statistics
from bisect import bisect_left
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    p = Path(path)
    check(p.is_file() and p.stat().st_size <= 32_000_000, "Expected a file up to 32 MB")
    return p.read_text(encoding="utf-8-sig")


def number(value):
    check(not isinstance(value, bool), "Expected a number")
    n = float(value)
    check(math.isfinite(n), "Expected a finite number")
    return n


def configure(p):
    p.add_argument(
        "--rules",
        default="below:80:1,below:80:2",
        help="Comma-separated method:threshold:consecutive",
    )
    p.add_argument(
        "--as-of",
        type=float,
        help="Allowed minutes after each timestamp to receive a value",
    )
    p.add_argument("--window", type=int, default=5)
    p.add_argument(
        "--cooldown",
        type=int,
        default=0,
        help="Following rows to silence after a notification",
    )

    p.add_argument(
        "--grid", help="Comma-separated cooldowns, in rows. Cross with all rules."
    )
    p.add_argument(
        "--merge",
        type=int,
        default=0,
        help="Merge candidate starts up to this many rows apart",
    )
    p.add_argument(
        "--train-rows",
        type=int,
        default=0,
        help="Prefix for automatic thresholds, excluded from replay",
    )
    p.add_argument(
        "--deadline",
        type=float,
        default=60,
        help="Minutes from event start or tolerance around an explicit anchor",
    )
    p.add_argument(
        "--min-coverage",
        type=float,
        default=1,
        help="Minimum fraction of events inside time target",
    )
    p.add_argument("--max-pages", type=int, help="Maximum notifications per 30 days")
    p.add_argument("--holdout", help="First timestamp of untouched validation period")
    p.add_argument("--title", default="Metric replay")
    p.add_argument("--lang", choices=["zh", "en"], default="en")
    p.add_argument("--out", help="Create a new folder with HTML, JSON and three CSVs")


def sample():
    values = [
        100,
        103,
        96,
        110,
        102,
        76,
        95,
        98,
        67,
        61,
        71,
        92,
        89,
        79,
        97,
        75,
        98,
        103,
    ]
    return [
        {
            "timestamp": f"2026-01-01T{i:02}:00:00Z",
            "value": str(v),
            "is_anomaly": str(int(i in [8, 9, 10, 15])),
        }
        for i, v in enumerate(values)
    ]


def stamp(s):
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (
        dt.replace(tzinfo=timezone.utc)
        if dt.tzinfo is None
        else dt.astimezone(timezone.utc)
    )


def parse(rows):
    check(
        rows and all("timestamp" in r and "value" in r for r in rows),
        "Need timestamp,value rows",
    )
    check(
        all(
            r.get("timestamp") and r.get("value") is not None and None not in r
            for r in rows
        ),
        "Invalid CSV row",
    )
    ts = [stamp(r["timestamp"]) for r in rows]
    check(
        all(a < b for a, b in zip(ts, ts[1:])),
        "Sort rows by increasing time and remove duplicates",
    )
    values = [number(r["value"]) if r["value"].strip() else None for r in rows]
    labels = [(r.get("is_anomaly") or "").strip() for r in rows]
    check(all(v in ("0", "1", "") for v in labels), "Labels must be 0 or 1")
    warnings = []
    if len(set(b - a for a, b in zip(ts, ts[1:]))) > 1:
        warnings.append(
            "Uneven sampling. Streaks and cooldown count rows, not elapsed time."
        )
    if None in values:
        warnings.append(
            "Blank values break streaks and do not trigger. Labeled missing positives count as missed."
        )
    if "" in labels:
        warnings.append("Incomplete labels. Accuracy metrics withheld.")
    return ts, values, None if "" in labels else list(map(int, labels)), warnings


def replay(spec, ts, values, labels, window, cooldown, merge=0, seasonal=None):
    method, raw, k = spec.split(":")
    limit, k = number(raw), int(k)
    check(
        method
        in [
            "below",
            "above",
            "drop",
            "z",
            "mad",
            "iqr",
            "rise",
            "mean-drop",
            "weekly",
            "yoy",
        ]
        and k > 0,
        "Use below, above, drop, rise, mean-drop, mad, iqr, weekly, yoy or z and positive streak length",
    )
    check(
        method in ("below", "above") or limit > 0,
        "Relative limits must be positive",
    )
    run_length, hits, pages, skipped = 0, [], [], []
    suppressed, merged, last_start = [], [], None
    for i, x in enumerate(values):
        y = None
        if x is not None:
            if method == "below":
                y = x < limit
            elif method == "above":
                y = x > limit
            elif method in ("weekly", "yoy"):
                base = seasonal[method][i]
                if base is not None and base > 0:
                    y = abs(x - base) * 100 / base >= limit
            elif (
                method in ("drop", "rise")
                and i
                and values[i - 1] is not None
                and values[i - 1] > 0
            ):
                change = (x - values[i - 1]) * 100 / values[i - 1]
                y = (change if method == "rise" else -change) >= limit
            elif method in ("mad", "iqr", "mean-drop") and i >= window:
                prev = values[i - window : i]
                if None not in prev:
                    center = statistics.median(prev)
                    if method == "mad":
                        scale = (
                            statistics.median(abs(v - center) for v in prev) * 1.4826
                        )
                        if scale > 0:
                            y = abs(x - center) >= limit * scale
                    elif method == "iqr":
                        low, _, high = statistics.quantiles(
                            prev, n=4, method="inclusive"
                        )
                        if high > low:
                            y = x < low - limit * (high - low) or x > high + limit * (
                                high - low
                            )
                    elif statistics.mean(prev) > 0:
                        mean = statistics.mean(prev)
                        y = (mean - x) * 100 / mean >= limit
            elif method == "z" and i >= window:
                prev = values[i - window : i]
                if None not in prev and len(set(prev)) > 1:
                    y = abs(x - statistics.mean(prev)) >= limit * statistics.pstdev(
                        prev
                    )
        if y is None:
            skipped.append(i)
        run_length = run_length + 1 if y else 0
        if run_length >= k:
            hits.append(i)
            if run_length == k:
                if last_start is not None and i - last_start <= merge:
                    merged.append(i)
                elif pages and i - pages[-1] <= cooldown:
                    suppressed.append(i)
                else:
                    pages.append(i)
                last_start = i
    result = dict(
        rule=spec,
        triggered=hits,
        notifications=pages,
        unavailable=skipped,
        cooldown=cooldown,
        suppressed=suppressed,
        merged=merged,
    )
    if labels is None:
        return result
    fired = set(hits)
    tp = sum(labels[i] for i in hits)
    positives = sum(labels)
    incidents = []
    for i, label in enumerate(labels):
        if label and (not i or not labels[i - 1]):
            incidents.append([i, i])
        if label:
            incidents[-1][1] = i
    notifications = set(pages)
    delays = []
    for start, end in incidents:
        first = next((i for i in range(start, end + 1) if i in notifications), None)
        if first is not None:
            delays.append((ts[first] - ts[start]).total_seconds())
    result.update(
        tp=tp,
        fp=len(fired) - tp,
        fn=positives - tp,
        precision=round(tp / len(hits), 4) if hits else None,
        recall=round(tp / positives, 4) if positives else None,
        event_ranges=incidents,
        missed_events=[
            [i, j]
            for i, j in incidents
            if not any(x in notifications for x in range(i, j + 1))
        ],
        incidents=len(incidents),
        notified_incidents=len(delays),
        false_pages=sum(not labels[i] for i in pages),
        median_delay_seconds=statistics.median(delays) if delays else None,
    )
    return result


def seasons(ts, values, methods):
    history, series = {}, {m: [] for m in methods}
    for t, x in zip(ts, values):
        if "weekly" in series:
            prev = [history.get(t - timedelta(weeks=w)) for w in range(1, 5)]
            seen = [v for v in prev if v is not None]
            series["weekly"].append(statistics.median(seen) if len(seen) >= 3 else None)
        if "yoy" in series:
            try:
                base = history.get(t.replace(year=t.year - 1))
            except ValueError:
                base = None
            series["yoy"].append(base)
        history[t] = x
    return series


def profile(ts, values):
    valid = [x for x in values if x is not None]
    check(valid, "No observations available")
    gaps = [(b - a).total_seconds() for a, b in zip(ts, ts[1:])]
    interval = statistics.median(gaps) if gaps else None
    mid = len(ts) // 2
    halves = [[v for v in seq if v is not None] for seq in (values[:mid], values[mid:])]
    drift = (
        statistics.median(halves[1]) - statistics.median(halves[0])
        if all(halves)
        else None
    )
    slots = defaultdict(list)
    for t, v in zip(ts, values):
        if v is not None:
            slots[t.hour].append(v)
    by_time = dict(zip(ts, values))

    def corr(days):
        pairs = [
            (v, by_time.get(t - timedelta(days=days)))
            for t, v in by_time.items()
            if v is not None
        ]
        pairs = [(a, b) for a, b in pairs if b is not None]
        if len(pairs) < 3:
            return None
        a, b = zip(*pairs)
        ma, mb = statistics.mean(a), statistics.mean(b)
        divisor = statistics.pstdev(a) * statistics.pstdev(b)
        return (
            round(statistics.mean((x - ma) * (y - mb) for x, y in pairs) / divisor, 4)
            if divisor
            else None
        )

    return dict(
        count=len(ts),
        missing=len(ts) - len(valid),
        interval=interval,
        irregular=len(set(gaps)) > 1,
        median=statistics.median(valid),
        stdev=round(statistics.pstdev(valid), 3),
        minimum=min(valid),
        maximum=max(valid),
        drift=drift,
        day=corr(1),
        week=corr(7),
        hourly=[statistics.median(slots[h]) if slots[h] else None for h in range(24)],
    )


def qualify(r, ts, spans, known, a):
    duration = (
        (
            (ts[-1] - ts[0]).total_seconds()
            + statistics.median([(b - a).total_seconds() for a, b in zip(ts, ts[1:])])
        )
        if len(ts) > 1
        else None
    )
    pages = r["notifications"]
    rate = len(pages) * 2592000 / duration if duration else None
    wait = a.as_of or 0
    events = []
    for start, end, anchor in spans:
        subset = pages[bisect_left(pages, start) : bisect_left(pages, end + 1)]

        def dt(i, origin):
            return round((ts[i] - ts[origin]).total_seconds() / 60 + wait, 6)

        first = subset[0] if subset else None
        near = (
            min(subset, key=lambda i: abs(dt(i, anchor)))
            if subset and anchor is not None
            else first
        )
        delta = dt(near, anchor if anchor is not None else start) if subset else None
        events.append(
            dict(
                start=ts[start].isoformat(),
                end=ts[end].isoformat(),
                anchor=ts[anchor].isoformat() if anchor is not None else None,
                first=ts[first].isoformat() if subset else None,
                nearest=ts[near].isoformat() if subset else None,
                pages=len(subset),
                offset_min=delta,
                delay_min=dt(first, start) if subset else None,
                met=delta is not None and abs(delta) <= a.deadline,
            )
        )
    hits = sum(e["met"] for e in events)
    reasons = []
    if not known:
        reasons.append("no_labels")
    elif not events:
        reasons.append("no_events")
    elif hits / len(events) < a.min_coverage:
        reasons.append("coverage")
    if len(r["unavailable"]) == len(ts):
        reasons.append("unavailable")
    if a.max_pages is not None and (rate is None or rate > a.max_pages):
        reasons.append("budget")
    delays = [e["delay_min"] for e in events if e["delay_min"] is not None]
    r.update(
        events=events,
        met=hits if events else None,
        eligible=not reasons,
        reasons=reasons,
        page_count=len(pages),
        per30=rate,
        skipped_count=len(r["unavailable"]),
        suppressed_count=len(r["suppressed"]),
        merged_count=len(r["merged"]),
    )
    if known:
        r.update(
            event_recall=round(len(delays) / len(events), 6) if events else None,
            median_delay_seconds=statistics.median(delays) * 60 if delays else None,
        )
    return r


def decision(results):
    valid = [r for r in results if r["eligible"]]
    if not valid:
        return None
    return min(
        valid,
        key=lambda r: (
            r["page_count"],
            -r["met"],
            r["false_pages"],
            r["median_delay_seconds"],
            r["id"],
        ),
    )["id"]


def inputs(a):
    if a.demo:
        rows = sample()
    else:
        reader = csv.DictReader(StringIO(read(a.input)))
        check(
            reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames),
            "Empty or duplicate CSV header",
        )
        rows = list(reader)
    check(
        all(
            None not in row and row.get("timestamp") and row.get("value") is not None
            for row in rows
        ),
        "Malformed CSV",
    )
    if a.as_of is not None:
        check(math.isfinite(a.as_of) and a.as_of >= 0, "Invalid wait")
        snapshots = defaultdict(list)
        for row in rows:
            check(row.get("arrived_at"), "Need arrived_at for --as-of")
            event, arrived = stamp(row["timestamp"]), stamp(row["arrived_at"])
            check(event <= arrived, "Arrival precedes measurement")
            snapshots[event].append((arrived, row))
        rows = []
        for event, versions in sorted(snapshots.items()):
            check(
                len({t for t, _ in versions}) == len(versions),
                "Duplicate arrival version",
            )
            check(
                len({(r.get("is_anomaly"), r.get("anchor")) for _, r in versions}) == 1,
                "Inconsistent labels",
            )
            available = [
                v for v in versions if (v[0] - event).total_seconds() <= a.as_of * 60
            ]
            rows.append(
                max(available, key=lambda pair: pair[0])[1]
                if available
                else dict(versions[0][1], value="")
            )
    elif rows and "arrived_at" in rows[0]:
        raise ValueError("Choose --as-of minutes to replay arrivals")
    return rows


def automatic(train):
    valid = [x for x in train if x is not None]
    check(len(valid) >= 20, "Automatic thresholds need at least 20 valid training rows")
    q = statistics.quantiles(valid, n=20, method="inclusive")
    return [
        f"{method}:{threshold}:{k}"
        for method, threshold in [
            ("below", q[0]),
            ("above", q[-1]),
            ("z", 3),
            ("mad", 3),
            ("weekly", 30),
            ("weekly", 50),
        ]
        for k in (1, 2)
    ]


def run(a):
    check(
        2 <= a.window <= 1000 and a.cooldown >= 0 and a.merge >= 0,
        "Invalid window, merge or cooldown",
    )
    check(
        math.isfinite(a.deadline) and a.deadline >= 0 and 0 < a.min_coverage <= 1,
        "Check deadline and coverage target",
    )
    check(a.max_pages is None or a.max_pages >= 0, "Negative budget")
    check(0 < len(a.title) <= 120, "Title must be 1–120 characters")
    rows = inputs(a)
    ts, vs, labels, warnings = parse(rows)
    anchors = [r.get("anchor", "") for r in rows]
    check(all(x in ("0", "1", "") for x in anchors), "Use 1 for the optional anchor")
    has_anchors = "1" in anchors
    check(
        not has_anchors
        or (labels and all(labels[i] for i, v in enumerate(anchors) if v == "1")),
        "Anchors must lie inside fully labeled events",
    )
    cut = a.train_rows
    check(0 <= cut < len(ts), "Training prefix leaves no data")
    split = bisect_left(ts, stamp(a.holdout)) if a.holdout else len(ts)
    check(
        cut < split and (not a.holdout or split < len(ts)),
        "Empty selection or validation period",
    )
    if has_anchors:
        runs = 0
        for i, v in enumerate(labels):
            if v and (not i or not labels[i - 1]):
                runs = 0
            if anchors[i] == "1":
                runs += 1
            if v and (i == len(labels) - 1 or not labels[i + 1]):
                check(runs == 1, "Provide one anchor per event or none")
    if labels:
        for index in (cut, split):
            if 0 < index < len(ts):
                check(
                    not (labels[index - 1] and labels[index]),
                    "Split crosses an incident",
                )
    if (
        a.rules == "auto"
        and any(x is not None for x in vs[:cut])
        and len(set(v for v in vs[:cut] if v is not None)) == 1
    ):
        warnings.append("Training range is flat. Review fixed thresholds.")
    specs = automatic(vs[:cut]) if a.rules == "auto" else a.rules.split(",")
    if a.demo and specs == ["below:80:1", "below:80:2"]:
        specs += ["drop:20:1", "z:3:1"]
    cools = [int(x) for x in a.grid.split(",")] if a.grid else [a.cooldown]
    check(not a.grid or a.cooldown == 0, "Choose grid or cooldown")
    check(
        min(cools) >= 0 and len(specs) * len(cools) <= 64,
        "Limit to 64 policies with nonnegative cooldowns",
    )
    check(
        len(set(specs)) == len(specs) and len(set(cools)) == len(cools),
        "Duplicate candidate",
    )
    check(len(ts) * len(specs) * len(cools) <= 4000000, "Use fewer rows or candidates")
    check(
        all(s.isascii() and all(c.isalnum() or c in ":-.+ " for c in s) for s in specs),
        "Invalid rule",
    )
    methods = {s.split(":")[0] for s in specs} & {"weekly", "yoy"}
    season = seasons(ts, vs, methods)

    if not a.holdout:
        warnings.append("Exploration only. No independent validation period.")
    if a.as_of is not None:
        warnings.append(
            "Window attribution follows observation time. Response times include the arrival wait."
        )

    def evaluate(lo, hi, single=None):
        time, values = ts[lo:hi], vs[lo:hi]
        truth = labels[lo:hi] if labels is not None else None
        seasonal = {key: x[lo:hi] for key, x in season.items()}
        results = []
        for j, (s, c) in enumerate((s, c) for s in specs for c in cools):
            key = f"R{j + 1:02d}"
            if single and key != single:
                continue
            r = replay(s, time, values, truth, a.window, c, a.merge, seasonal)
            spans = []
            for start, end in r.get("event_ranges", []):
                found = [i for i in range(start, end + 1) if anchors[lo + i] == "1"]
                check(
                    len(found) == int(has_anchors),
                    "Provide one anchor per event or none",
                )
                spans.append((start, end, found[0] if found else None))
            r["id"] = key
            r["page_values"] = [values[i] for i in r["notifications"]]
            results.append(qualify(r, time, spans, truth is not None, a))
        return results

    results = evaluate(cut, split)
    if a.holdout:
        warnings.append(
            "Validation replays only the selected rule. Streaks, cooldowns and rolling windows restart at the split."
        )
    chosen = decision(results)
    validation = None
    if a.holdout and chosen:
        validation = dict(
            timestamps=[t.isoformat() for t in ts[split:]],
            result=evaluate(split, len(ts), chosen)[0],
        )
    time = ts[cut:split]
    data = vs[cut:split]
    # A compact trend is for display only. Score every observation at original resolution.
    size = max(1, math.ceil(len(data) / 2250))
    trend = []
    for i in range(0, len(data), size):
        block = [x for x in data[i : i + size] if x is not None]
        trend.append([i, round(statistics.mean(block), 3) if block else None])
    return dict(
        title=a.title,
        lang=a.lang,
        source="SYNTHETIC EXAMPLE" if a.demo else "CSV",
        observations=len(time),
        profile=profile(time, data),
        rules=results,
        window=a.window,
        cooldown=a.cooldown,
        train_rows=cut,
        as_of=a.as_of,
        merge=a.merge,
        warnings=warnings,
        anchor=has_anchors,
        timestamps=[t.isoformat() for t in time],
        trend=trend,
        bucket=size,
        deadline=a.deadline,
        min_coverage=a.min_coverage,
        max_pages=a.max_pages,
        selected=chosen,
        holdout=a.holdout,
        validation=validation,
    )


def payload(result):
    slim = dict(result)

    def compact(r):
        omit = {"triggered", "unavailable", "event_ranges", "missed_events"}
        return {k: v for k, v in r.items() if k not in omit}

    slim["rules"] = [compact(r) for r in result["rules"]]
    if result["validation"]:
        slim["validation"] = compact(result["validation"]["result"])
    return (
        json.dumps(slim, allow_nan=False, ensure_ascii=False, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )


def report(result):
    template = Path(__file__).resolve().parents[1] / "assets" / "report.html"
    return template.read_text(encoding="utf-8").replace("__DATA__", payload(result))


def export(result):
    summary, events, ledger = [], [], []
    groups = [("selection", result["timestamps"], result["rules"])]
    if result["validation"]:
        v = result["validation"]
        groups.append(("validation", v["timestamps"], [v["result"]]))
    for phase, times, policies in groups:
        for r in policies:
            entry = dict(
                phase=phase,
                id=r["id"],
                rule=r["rule"],
                cooldown=r["cooldown"],
                merge=result["merge"],
                window=result["window"],
                deadline_min=result["deadline"],
                min_coverage=result["min_coverage"],
                max_pages_30d=result["max_pages"],
                wait_min=result["as_of"] or 0,
            )
            fields = ["page_count", "per30", "false_pages", "incidents", "notified_incidents", "met", "median_delay_seconds", "skipped_count", "suppressed_count", "merged_count", "precision", "recall", "eligible"]
            summary.append(
                dict(
                    entry,
                    **{k: r.get(k) for k in fields},
                    reasons="|".join(r["reasons"]),
                    chosen=r["id"] == result["selected"],
                )
            )
            events.extend(dict(entry, **e) for e in r["events"])
            for state in ("notifications", "suppressed", "merged"):
                for i in r[state]:
                    instant = stamp(times[i]) + timedelta(minutes=result["as_of"] or 0)
                    ledger.append(
                        dict(
                            entry,
                            state=state,
                            sample=times[i],
                            decision_time=instant.isoformat(),
                        )
                    )

    def table(rows, tail):
        fp = StringIO()
        writer = csv.DictWriter(
            fp, fieldnames=list(rows[0]) if rows else [*entry, *tail]
        )
        writer.writeheader()
        writer.writerows(rows)
        return fp.getvalue()

    return {
        "policies.csv": table(summary, []),
        "events.csv": table(
            events,
            ["start", "end", "anchor", "first", "nearest", "pages", "offset_min", "delay_min", "met"],
        ),
        "notifications.csv": table(ledger, ["state", "sample", "decision_time"]),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", nargs="?")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--html")
    p.add_argument("--json")
    configure(p)
    a = p.parse_args()
    try:
        check(bool(a.input) != a.demo, "Supply a CSV or --demo")
        check(not a.out or not (a.html or a.json), "Use --out or individual paths")
        result = run(a)
        data = json.dumps(result, allow_nan=False, ensure_ascii=False, indent=2) + "\n"
        if a.out:
            folder = Path(a.out)
            outputs = {
                "report.html": report(result),
                "backtest.json": data,
                **export(result),
            }
            folder.mkdir(parents=True, exist_ok=False)
            files = [(folder / k, v) for k, v in outputs.items()]
        else:
            files = []
            if a.html:
                files.append((Path(a.html), report(result)))
            if a.json:
                files.append((Path(a.json), data))
        check(
            len({p.resolve() for p, _ in files}) == len(files),
            "Choose distinct outputs",
        )
        check(
            all(p.parent.is_dir() and not p.exists() for p, _ in files),
            "Provide fresh output paths",
        )
        for path, content in files:
            with path.open("x", encoding="utf-8", newline="") as f:
                f.write(content)
        if not (a.out or a.json):
            print(data, end="")
    except (
        KeyError,
        AttributeError,
        TypeError,
        ValueError,
        OSError,
        OverflowError,
        IndexError,
        csv.Error,
    ) as err:
        p.error(str(err))


if __name__ == "__main__":
    main()
