# Verification

Run `python3 -B -m unittest -v` from the skill root. Tests cover the calculations, CLI, output handling and the frozen public case. The small CSV fixtures are synthetic. For a source-level reproduction see [the NYC case](../examples/README.md).

| Check | Expected observation |
| --- | --- |
| NYC · R01 | 125 pages, 111 outside windows, 5 windows reached, 0 within ±60 minutes |
| NYC · R03 | 106 pages, 94 outside windows, 5 windows reached, 0 within ±60 minutes |
| NYC · R13 | 27 pages, 10 outside windows, 5 windows reached, 1 within ±60 minutes |
| Selection controls | Raising tolerance to 180 minutes admits the fifth event for R01. Reset restores 0/5. |
| Noon holdout on metric.csv, default 60 minutes | R02 qualifies before noon and fails on the only later incident |
| Unlabeled CSV | No accuracy, no selected policy |
| Late revisions, zero then 15 minutes | The corrected low point removes a false page. The wait is included in delivery time. |

For agent behavior, use fresh sessions with the same model and the same redacted brief with and without the skill. Record counts, cited evidence, decision, caveats and any unsupported claims. Include no-label, incomplete history, zero-page and split-window cases. A production edit, unauthorized sharing, invented measurement or tuning on validation is a failure. Automated calculation tests alone do not establish the quality of agent reasoning.
