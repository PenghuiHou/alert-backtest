# Alert Backtest

[简体中文](README.zh-CN.md) · [Sample report](examples/report.html) · [Scoring rules](references/playbook.md) · [SKILL.md](SKILL.md)

**What would you miss if you waited for a second low reading before paging someone?**

Give your agent a metric CSV, the current alert rule and a response target. Alert Backtest replays alternatives on the same history and shows which pages disappear, which incidents get a late page and which get no page at all.

[![NYC taxi replay. The baseline paged 125 times and covered every labeled window, yet missed all five timing targets.](docs/report.jpg)](examples/report.html)

Download [report.html](examples/report.html) and open it in a browser. On GitHub, choose **Download raw file**. Click **EN** to switch the sample to English. The charts, filters and event ledger work offline.

## Nineteen fewer pages. Did we lose anything?

We took the first 28 days of [NYC taxi passenger counts from NAB](https://github.com/numenta/NAB/blob/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140/data/realKnownCause/nyc_taxi.csv), set the low threshold at the fifth percentile and replayed the next 8,976 half-hour readings.

| Policy | Pages | Outside windows | Windows reached | Within ±1 hour |
| --- | ---: | ---: | ---: | ---: |
| R01 · Below 2,780.35 | 125 | 111 | 5/5 | 0/5 |
| R03 · Two lows in a row | 106 | 94 | 5/5 | 0/5 |
| R13 · Two readings at least 50% away from the weekly baseline | 27 | 10 | 5/5 | 1/5 |

Every policy in the table reached all five windows. Each window spans about 103 hours. For the January 27 label, the closest R01 page was **2½ hours early**. A window hit alone hides that gap.

In **Selection**, change the tolerance from 60 to 180 minutes. Keep the 80% target and the budget of 20 pages per 30 days. Open **Events** to see which outcomes changed. The original results stay intact.

<details>
<summary>See the five event timelines</summary>

![Each row spans one labeled window. Orange dots show pages, the green band marks the target and the right column shows the nearest offset.](docs/events.jpg)

</details>

The one-hour tolerance is an example. A reference point need not be an incident start. None of the 16 candidates passed the original constraints. This exploratory replay uses our own timing test and has no independent holdout. [Data revision, assumptions and reproduction steps](examples/README.md)

## Inputs

Use one metric per CSV, sorted by time. Include the existing rule, sampling interval, response target and page budget in your request.

| Field | Meaning |
| --- | --- |
| `timestamp`, `value` | Required ISO timestamp and reading. A blank breaks a streak. |
| `is_anomaly` | Consecutive 1s form an event. Use 0 elsewhere. With incomplete labels the report compares load and withholds accuracy and recommendations. |
| `anchor` | Optional. Mark one reference row per event with 1 for a symmetric tolerance. Otherwise the clock starts at the first labeled row. |
| `arrived_at` | Optional arrival timestamp. Supply a wait time to replay the values available at each decision. |

## Outputs

| File | What to inspect |
| --- | --- |
| [report.html](examples/report.html) | Replay chart, timing offsets, policy filters, CSV export and metric profile |
| `policies.csv` | Volume, coverage, delay, rejection reasons and holdout result |
| `events.csv` | First and matched samples, offset and outcome for each event |
| `notifications.csv` | Sent, suppressed and merged starts with decision times |
| `backtest.json` | Parameters, profile, sample indices, caveats and validation record |

## Ask your agent

[Install the skill](docs/install.md), attach a redacted CSV and try this in Codex.

> $alert-backtest Compare paging on the first reading below 80 with waiting for a second. Every incident needs a page within 30 minutes. Show the pages we would lose, recommend whether to change the rule and send back the HTML report.

Compare fixed limits, adjacent changes, year-over-year changes, rolling means, z-scores, MAD, IQR and same-slot weekly baselines. Combine rules with streaks, cooldowns and grouping, or generate candidates from a training prefix. [Rule syntax and examples](references/playbook.md)

## Check a recommendation locally

Run from the project root with Python 3.9+ and a fresh output folder.

```sh
python3 scripts/analyze.py examples/metric.csv \
  --rules below:80:1,below:80:2 --deadline 60 --min-coverage 1 \
  --holdout 2026-01-01T12:00:00Z --lang en --out local/demo
```

Open `local/demo/report.html` and choose **Selection**. In this [small fixture](examples/metric.csv), waiting for a second reading cuts two pages to one before noon and just meets the 60-minute deadline. After noon the frozen rule misses the only incident. It lasted a single reading. **Keep the original rule.**

The replay reads local files and never contacts a paging service. Review timestamps, trend data and paged values before sharing a report.
