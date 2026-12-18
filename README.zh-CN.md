# AlertLab

[English](README.md) · [Agent 工作流](SKILL.md) · [分析口径](references/playbook.md) · [模拟样例](examples/)

## 少发三次报警，会漏掉什么？

在历史序列上比较候选策略，重现数据晚到和修订过程，区分触发点、实际通知和被发现的事件。

![连续两次低于 80 才报警，减少两次误报，同时漏掉一场短异常，另一场晚发现一小时。补数样例还能复现同一指标在不同截止时间的变化。](docs/preview.svg)

连续两次低于 80 才报警，减少两次误报，同时漏掉一场短异常，另一场晚发现一小时。补数样例还能复现同一指标在不同截止时间的变化。

## 无需 Python 即可体验

**浏览器使用** · [下载项目](https://github.com/penghuihou8-afk/alertlab/archive/refs/heads/main.zip) 解压后用浏览器打开 `lab.html`。粘贴数值序列，拖动连续次数与静默窗口，逐点检查触发结果。不会发送真实通知。所有示例均为模拟数据。可用 Print report 另存为 PDF。

**用 Agent 调用** · 可选用 [Skills CLI](https://github.com/vercel-labs/skills) 或下方手动方式。

```sh
npx skills add penghuihou8-afk/alertlab
```

在 Codex 中试试下面的提示词。Claude Code 可用 `/alertlab` 加上相同的请求。

> $alertlab 比较这些报警规则。减少了哪些通知，漏掉哪些事件，数据晚到时会怎样？

<details><summary>手动安装、更新与移除</summary>

将包含 SKILL.md 的解压目录整体复制到下列项目路径之一，按下表命名，保留脚本和参考资料。

| Client | Project folder |
| --- | --- |
| Codex | `.agents/skills/alertlab/` |
| Claude Code | `.claude/skills/alertlab/` |

开启新会话，查看技能列表并试用。更新前比对本地修改，卸载时将该目录移出技能路径。其他客户端请按其官方目录结构操作。

</details>

## 选择场景

| 任务 | 交付内容 |
| --- | --- |
| 设计策略 | 按指标口径、数据频率和业务响应成本选规则。 |
| 历史回放 | 对同一序列比较上下限、涨跌幅、滑动均值、Z 分数、MAD 和 IQR。 |
| 数据晚到 | 按每个时间点可用的版本回放并列出漏报区间。 |

## 复现分析

如需精确计算，在项目根目录用 Python 3.9 以上运行。输出路径需为新文件。

```sh
python3 scripts/analyze.py --demo --html report.html --json report.json
python3 scripts/analyze.py examples/metric.csv --rules below:80:1,below:80:2,mad:3:1,iqr:1.5:1 --html replay.html
python3 scripts/analyze.py examples/late.csv --as-of 0 --rules below:80:1
python3 scripts/analyze.py examples/late.csv --as-of 15 --rules below:80:1
python3 -B -m unittest -v
```

浏览器和脚本都在本地处理数据。简单场景可交给 Agent 直接在对话中分析。脚本单文件上限为 32 MB，交互页支持 2 MB 以内的文本，可重置示例。

## 适用范围与隐私

只处理单实体、单指标。异常标签缺失时不计算准确性。连续次数按样本行计。已有报警持续中但未产生新通知时，新事件可能漏报。不会更改线上规则。

请使用脱敏输入。托管 Agent 可能按自身策略处理上下文。分享前检查报告。客户端安装路径提供给使用者自行验证。

[Evaluation cases](docs/evaluation.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md)
