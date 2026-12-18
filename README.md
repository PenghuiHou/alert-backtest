# AlertLab

[简体中文](README.zh-CN.md) · [Agent instructions](SKILL.md) · [Field guide](references/playbook.md) · [Examples](examples/)

## What would a quieter alert miss?

Replay competing rules before changing production. Compare notifications, missed incidents and detection delay, even when a metric arrives late.

![Requiring two consecutive readings below 80 removes two false pages. It also misses a short incident and delays the other by an hour. A second fixture replays late measurements at two deadlines.](docs/preview.svg)

Requiring two consecutive readings below 80 removes two false pages. It also misses a short incident and delays the other by an hour. A second fixture replays late measurements at two deadlines.

## Try it without Python

**In your browser** · [Download ZIP](https://github.com/penghuihou8-afk/alertlab/archive/refs/heads/main.zip) and open `lab.html`. Paste a numeric series and change the low threshold, streak length and cooldown. Inspect every decision without sending notifications. All examples are synthetic. Use Print report to save a PDF.

**With an agent** · Install the skill with the optional [Skills CLI](https://github.com/vercel-labs/skills) or use the manual path below.

```sh
npx skills add penghuihou8-afk/alertlab
```

Try this prompt in Codex. In Claude Code, use `/alertlab` with the same request.

> $alertlab Compare these alert rules. Explain false notifications, missed incidents and how much later an on-call engineer would hear about them.

<details><summary>Manual installation, updates and removal</summary>

Copy the extracted folder containing SKILL.md to one of these project paths. Rename the folder exactly as shown. Keep scripts and references together.

| Client | Project folder |
| --- | --- |
| Codex | `.agents/skills/alertlab/` |
| Claude Code | `.claude/skills/alertlab/` |

Start a fresh session. Check the skill appears and try the sample question. For updates compare your edits before replacing this one folder. To uninstall move that folder out of the discovery path. Other clients may require different paths.

</details>

## Choose a workflow

| Task | What you get |
| --- | --- |
| Design a policy | Start from units, business constraints, cadence and incident cost. |
| Backtest | Compare below, above, drop, rise, mean-drop, z, mad and iqr on one series. |
| Late data | Apply an arrival deadline to revisions and inspect missed event windows. |

## Reproduce the analysis

For exact calculations use Python 3.9+ from the project root. Choose fresh output paths.

```sh
python3 scripts/analyze.py --demo --html report.html --json report.json
python3 scripts/analyze.py examples/metric.csv --rules below:80:1,below:80:2,mad:3:1,iqr:1.5:1 --html replay.html
python3 scripts/analyze.py examples/late.csv --as-of 0 --rules below:80:1
python3 scripts/analyze.py examples/late.csv --as-of 15 --rules below:80:1
python3 -B -m unittest -v
```

The browser and the script work locally. The agent can explain a small case directly in chat. The local CLI accepts files up to 32 MB each. The browser accepts text up to 2 MB and includes a resettable sample.

## Limitations and privacy

Rows must represent one entity and metric. Without complete 0/1 incident labels, accuracy is withheld. Streaks count samples. An active alert without a fresh notification may miss a new incident. This simulator never changes production rules.

Use redacted inputs. Your agent may transmit context under its own data policy. Review local outputs before sharing. Client installation paths are documented for manual verification.

[Evaluation cases](docs/evaluation.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md)
