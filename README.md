# AlertLab

[简体中文](README.zh-CN.md) · [Skill](SKILL.md) · [Examples](examples/)

AlertLab replays alert rules on historical data. Change the threshold or the number of consecutive readings and see which incidents get a late notification or none at all.

Take the [hourly sample](examples/metric.csv). The metric dips below 80 four times. What happens if the on-call team waits for a second low reading?

![The second rule delays the 08:00 incident by an hour and misses the 15:00 incident.](docs/preview.svg)

| Rule | Pages | False pages | 08:00–10:00 incident | 15:00 incident |
| --- | ---: | ---: | --- | --- |
| Below 80 | 4 | 2 | Paged at 08:00 | Paged at 15:00 |
| Twice in a row | 1 | 0 | Paged at 09:00 | Missed |

Two of the three pages that disappeared were false alarms, at 05:00 and 13:00. The third was a real incident. By the next reading, the metric had recovered.

## Try the threshold

[Download the example](https://github.com/penghuihou8-afk/alertlab/archive/refs/heads/main.zip), unzip it and open `lab.html`. Keep **Below** at 80 and **Cooldown** at 0. Move **Streak** from 1 to 2. The simulator never sends a page.

## Install the skill

```sh
npx skills add penghuihou8-afk/alertlab
```

Attach a CSV in Codex and specify the longest delay your team can tolerate.

> $alertlab Using metric.csv, compare paging on the first and second readings below 80. We need to catch even single-sample incidents within 30 minutes. Does either rule meet that target?

## Replay a CSV

Run from the repository root with Python 3.9+. Use one time series per file, sorted by `timestamp`, with a `value` column. Add a complete `is_anomaly` column of 0s and 1s to measure false pages and missed incidents.

```sh
python3 scripts/analyze.py examples/metric.csv --rules below:80:1,below:80:2 --html replay.html
```

Streaks count readings. For late data, [late.csv](examples/late.csv) includes a correction. Compare the value available at each timestamp with the value available 15 minutes later.

```sh
python3 scripts/analyze.py examples/late.csv --as-of 0 --rules below:80:1
python3 scripts/analyze.py examples/late.csv --as-of 15 --rules below:80:1
```

[Manual install](docs/install.md) · [Method](references/playbook.md) · [Evaluation](docs/evaluation.md) · [Contributing](CONTRIBUTING.md)
