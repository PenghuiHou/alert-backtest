# Replay guide · 回测口径

Work from the skill root. All commands below write new directories. Replace the example thresholds, times and paths with values from the brief. No third-party Python packages are needed.

## Input contract

One series per UTF-8 CSV, header required. The smallest useful labeled example looks like this.

```csv
timestamp,value,is_anomaly
2026-01-01T07:00:00Z,95,0
2026-01-01T08:00:00Z,67,1
2026-01-01T09:00:00Z,61,1
2026-01-01T10:00:00Z,91,0
```

- Normalize timestamps to a single clock. ISO times with offsets are converted to UTC. Naive times retain their clock values and are treated as UTC. For a local time-of-day baseline, account for daylight-saving changes before interpreting the result.
- Supply increasing unique timestamps unless using arrival snapshots. Blank values break a streak. Omitted rows do not insert a break. On an irregular series, reindex to the intended cadence with explicit blanks if gaps must break a streak.
- Missing or incomplete labels disable accuracy and selection. Use 0 and 1 across the entire series. Each contiguous run of 1s is an event. Adjacent incidents require a separating 0. If using an optional `anchor` column, put a single 1 inside each event and 0 or blank elsewhere. All zero anchors use the start clock.
- With revisions add `arrived_at` and use `--as-of M`. For each timestamp use the last version visible M minutes later. A missing point stays blank. Duplicate arrivals, arrivals before measurement or conflicting labels for a timestamp are rejected. Assign a notification to the event by sample time. Add M to the sample time for delivery and deadline checks. A page can belong to an event and still arrive after it ends. Budget the wait at split boundaries.
- Limits are 32 MB input, 64 policies, 4 million input rows × policies and a 2–1000 row rolling window. Large grids and many individual events can produce large offline files. Start small.

## Candidate syntax

Pass comma-separated `method:limit:consecutive` specs to `--rules`. An unavailable point resets the streak. An event is notified only by a fresh page inside the labeled window. Point precision and recall use active rows after the streak requirement and before notification suppression.

| Method | Condition at sample x | Reference |
| --- | --- | --- |
| below, above | x strictly below or above the limit | Fixed value in metric units |
| drop, rise | Directional percent change ≥ limit | Immediate preceding reading |
| mean-drop | Percent below mean ≥ limit | Previous W observations |
| z | Absolute deviation ≥ limit × population SD | Prior W mean and SD |
| mad | Absolute deviation ≥ limit × 1.4826 × median absolute deviation | Prior W median |
| iqr | Outside Q1 − limit × IQR or Q3 + limit × IQR | Prior W inclusive quartiles |
| weekly | Absolute percentage change ≥ limit | Median of at least 3 valid values at exactly 1, 2, 3 and 4 weeks earlier |
| yoy | Absolute percentage change ≥ limit | Same calendar timestamp one year earlier. Feb 29 without a match is unavailable. |

Relative limits must be positive. Percentage comparisons require a positive reference. W is `--window` (default 5). All rolling references exclude the current sample and require a complete window. A flat scale for z, mad or iqr is unavailable. A missing seasonal slot never substitutes an adjacent row.

The profile reports the median shift (second half minus first), population SD, hourly median and Pearson correlations between exact 24-hour or 7-day pairs. Fewer than three pairs or a constant input gives no correlation. Look for seasonality and missing denominators before assigning cause.

## Candidate search and noise controls

1. Place a training prefix with `--train-rows N`. It is excluded from scoring. With `--rules auto`, require at least 20 valid training values. Generate below P5, above P95, z = 3, MAD = 3 and weekly deviations of 30% and 50%, each for one and two consecutive readings. Quantiles use linear interpolation including endpoints. For an actual recommendation, narrow the direction to the intended signal and include the operating baseline.
2. A qualifying streak produces one candidate start when it first reaches the requested length. `--merge K` merges starts within K rows of the previous candidate start, including a start already grouped or suppressed. This allows chains. Next, `--cooldown C` silences starts for the C rows following a sent notification. No catch-up page occurs mid-streak. Both default to 0. `--grid 0,2,6` replaces cooldown with a Cartesian grid. Merge is shared across the run.
3. With no anchor, the first sample-linked page must arrive within `--deadline` minutes after the event starts. With anchors, take the closest delivery to the reference within each window, ties going to the earlier page. Test absolute offset ≤ deadline. A negative offset is early. The median delay uses first delivery since window start, only among notified events, even in anchor mode.
4. Require at least `--min-coverage` of all events on time, a fraction in (0, 1]. Defaults are 1.0 coverage and 60 minutes. Optional `--max-pages` is a rate cap, normalized by the first-to-last duration plus one median interval. One sample gives no rate. Short runs give unstable rates. There is no cap by default.
5. Exclude unscorable or failing policies. Among the remainder minimize pages, maximize timely events, minimize outside pages, minimize median first delay, then take the earliest policy ID. No eligible policy means no winner. This is a finite search over the supplied candidates. A quiet policy can still be unsuitable when the series has outages or a poor label set.
6. `--holdout T` starts an independent replay at the first sample at or after T. Never split an event. Only the selected policy is evaluated on the later period. Reset streak state, cooldown, merge, previous-row and rolling windows. Seasonal references use strictly earlier observations, including earlier periods. A validation period with no labeled events cannot pass. If nothing qualifies, no holdout result is produced. Later UI edits are simulations and never retune validation.

## Commands

Compare settings on the short labeled fixture. The higher streak can miss a one-row incident.

```sh
python3 scripts/analyze.py examples/metric.csv --rules below:80:1,below:80:2,drop:20:1 --grid 0,2 --merge 1 --deadline 30 --lang zh --out local/grid
```

Check late revisions. The corrected 10:00 reading arrives after the immediate decision.

```sh
python3 scripts/analyze.py examples/late.csv --as-of 0 --rules below:80:1 --out local/immediate
python3 scripts/analyze.py examples/late.csv --as-of 15 --rules below:80:1 --out local/wait
```

For a longer half-hour series, use four weeks of training and a later validation period. Substitute a real CSV and split date.

```sh
python3 scripts/analyze.py metric.csv --rules auto --train-rows 1344 --window 48 --grid 0,12 --deadline 60 --min-coverage 0.9 --max-pages 30 --holdout 2026-09-01 --out local/search
```

## Audit trail

`--out` writes all five artifacts to a new folder. For compatibility, `--json x.json` and `--html x.html` select individual files. With neither JSON nor directory requested, JSON goes to stdout. The report contains timestamps, block averages and exact values at page samples. Original rows are not required to open it.

Use the `phase` column to separate selection and validation. For each policy, count ledger rows where `state=notifications`. Reconcile with `page_count`. Compare the sets of decision timestamps for two strategies. A later replacement can remove one timestamp and add another. Check the matching event before calling a disappearance a saving. Missed events have no matched sample. JSON indices refer to the timestamp array for that phase, starting at zero. An unscored quantity is blank or null.

In the HTML report, the timing chart shows the mean of consecutive display buckets at each bucket's first timestamp. Orange points are raw values at notification samples. Dashes indicate a fixed threshold when in range. Use the event and notification ledgers for exact times. CSV exports from the browser reflect the active view. Files on disk remain unchanged.
