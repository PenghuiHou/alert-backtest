# Rule guide

## Choose a rule family

Use method:threshold:streak. Each method emits a point-level condition. A streak is consecutive observed rows. Normalize sampling first. The CLI uses a trailing window of preceding values only.

| Method | Definition | When it breaks |
| --- | --- | --- |
| below / above | Strict absolute lower / upper bound | Unit changes or a moving baseline |
| drop / rise | Percent change versus the prior positive point, inclusive | Small denominators, zero, missing prior |
| mean-drop | Percent below positive trailing mean, inclusive | Seasonal demand cycles |
| z | Absolute deviation at least k population standard deviations | Flat history or heavy tails |
| mad | Absolute distance from median at least k × 1.4826 × MAD | Discrete series can have zero MAD |
| iqr | Outside Q1 − k × IQR or Q3 + k × IQR, inclusive quantile estimator | Too few samples or zero IQR |

Zero dispersion for scale-based methods yields unavailable, not an automatic anomaly. Report how much data remains. The script does not infer seasonality, incident labels or data quality from noise.

## Check the clock

A series can change after evaluation. Keep an event timestamp and a distinct arrival timestamp per revision. A 10:00 value of 40 may be corrected to 85 at 10:15. Replaying final totals alone hides the false notification. At each deadline select the most recent revision available to that point. The example freezes earlier decisions rather than recomputing the entire window on each arrival.

Use --as-of 0 and --as-of 15 on examples/late.csv with below:80:1. At zero minutes there are two pages, one false. Waiting removes the false page but delays the true detection by 900 seconds. Compare this delay with the response budget.

## Score actions

- A trigger is an active point. A page is a fresh notification, even if more rows remain active. One long incident can contain several pages.
- A false page occurs outside a labeled event. If a notification slightly before an event should count, specify the tolerable lead time and adjust labels explicitly.
- Incident recall is the fraction of events receiving a page. Decision delay includes the allowed wait. Undefined rates stay blank. Median delay excludes missed incidents, so always show both.
- Compare on held-out time periods. A page budget alone favors silence. Require an explicit missed-incident limit and delay tolerance first. If no candidate qualifies, state that and propose more data or a different signal.

## Input contract and calculation notes

Use one metric, one entity and one row per timestamp in ascending order. Required CSV columns are timestamp (ISO 8601, naive treated as UTC) and value (blank for missing). Optional is_anomaly is 0 or 1. Convert percent units consistently. Duplicates are rejected. Insert blank rows to represent expected but absent periods before replay.

To simulate late revisions, supply arrived_at timestamps and run twice with different --as-of values in minutes. Multiple versions of one timestamp must have a consistent ground-truth label and distinct arrival times. Replay uses the last revision available at each point's own deadline, then freezes that point. Unavailable values remain blank. Do not approximate arrival times from final totals.

## Semantics

- Each rule is method:threshold:streak. below and above compare strictly. drop uses percentage decrease from a positive previous point, including equality. z uses the absolute deviation from the preceding full window divided by population standard deviation, including equality. Zero variance, missing history or warm-up yield unavailable.
- Missing or unavailable points break streaks. Trigger at the Nth consecutive match and all following matches. One notification per streak at N unless within cooldown rows of the last notification. Suppressed notifications are not queued.
- Point precision and recall use active points, including labeled positives missed during warm-up. An incident is a run of adjacent positive rows. A notification must occur inside it to count. Median delay uses detected incidents only and includes the as-of wait. A pre-existing alert can remain active without a fresh notification. Report this separately.
- Compare on identical rows, labels and windows. Show unavailable counts and distinguish notifications from active points. Without complete labels compare volume only. With undefined denominators leave metrics blank.

Return the trade-off table, one missed or delayed example and a recommendation conditional on the user's tolerance. Hold out a later period before calling a rule better.
