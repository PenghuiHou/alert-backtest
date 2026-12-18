# AlertLab

[English](README.md) · [技能说明](SKILL.md) · [示例文件](examples/)

AlertLab 用历史数据试跑告警规则。改动阈值或连续次数，就能看到哪些通知会消失、哪些异常会晚报或漏报。

[示例数据](examples/metric.csv)每小时采样一次。把“低于 80 就通知”改成“连续两次低于 80 才通知”后，通知从 4 次降到了 1 次。

![08 点的异常推迟到 09 点才通知，15 点的异常没有触发第二条规则。](docs/preview.zh-CN.svg)

| 规则 | 通知 | 误报 | 08:00 至 10:00 的异常 | 15:00 的异常 |
| --- | ---: | ---: | --- | --- |
| 低于 80 | 4 次 | 2 次 | 08:00 通知 | 15:00 通知 |
| 连续两次低于 80 | 1 次 | 0 次 | 09:00 通知 | 漏报 |

少掉的三次通知里，05:00 和 13:00 是误报。15:00 那次确实出了问题，但到下一次采样时指标已经恢复了。

## 调整规则

[下载示例](https://github.com/penghuihou8-afk/alertlab/archive/refs/heads/main.zip)，解压后打开 `lab.html`。保留 **Below = 80** 和 **Cooldown = 0**，把 **Streak** 从 1 拖到 2。页面只模拟通知，不会连接告警系统。

## 安装 AlertLab

```sh
npx skills add penghuihou8-afk/alertlab
```

在 Codex 里附上 CSV，说明值班团队最多能等多久。

> $alertlab 用 metric.csv 比较低于 80 就通知和连续两次低于 80 才通知。每次异常都要在 30 分钟内通知，哪条规则符合要求？

## 回放 CSV

在仓库根目录用 Python 3.9+ 运行。每个文件放一条指标序列，按时间升序排列。`timestamp` 和 `value` 必填，补上完整的 `is_anomaly` 标注（0 或 1）才能统计误报和漏报。

```sh
python3 scripts/analyze.py examples/metric.csv --rules below:80:1,below:80:2 --html replay.html
```

连续次数按采样点计算。要测试延迟到达的数据，用 [late.csv](examples/late.csv) 分别回放当时和 15 分钟后可见的数值。

```sh
python3 scripts/analyze.py examples/late.csv --as-of 0 --rules below:80:1
python3 scripts/analyze.py examples/late.csv --as-of 15 --rules below:80:1
```

[手动安装](docs/install.md#手动安装) · [分析方法](references/playbook.md) · [测试用例](docs/evaluation.md) · [贡献指南](CONTRIBUTING.md)
