# Behavioral checks

These are review scenarios, not measured improvements. Run the same redacted requests with and without the skill, in fresh sessions using the same model. Record the input, model, evidence cited, incorrect claims, intervention count, elapsed time and outcome. Do not award a pass for matching phrasing.

| Request or situation | Expected decision |
| --- | --- |
| The user supplies values without labels. | Report volume only. Do not claim fewer false positives. |
| Only revised historical totals exist. | Explain why original notification times cannot be reconstructed. |
| One rule never fires. | Distinguish zero notifications from a perfect policy. |

Mark each case pass, fail or inconclusive. Report inconclusive cases separately. A destructive side effect or a fabricated measurement is a failure. Share only synthetic test cases. Python unit tests cover deterministic calculations. They do not assess model reasoning or end-to-end agent integration.
