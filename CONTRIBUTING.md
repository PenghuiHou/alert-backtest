# Contributing

For a proposed change to Alert Backtest, open an issue with one synthetic input, your expected output and what happened. Include the client and runtime versions. Avoid production logs.

For calculation changes, add a regression in test_skill.py, run the tests from the README and check the matching example. For skill changes, include the expected decision for a case in docs/evaluation.md. For browser changes, test Reset, invalid input and Print in a current browser without network access.
