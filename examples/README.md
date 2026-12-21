# NYC taxi replay · 纽约客流案例

[Open the report file](report.html) · [Scoring](../references/playbook.md) · [Source adapter](../scripts/nyc.py)

The public example uses the [Numenta Anomaly Benchmark](https://github.com/numenta/NAB/tree/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140). Keep the three source files together under one local NAB directory. The adapter reads only these paths, checks the series checksum and extracts the matching labels. It makes no network requests.

| Source | Role |
| --- | --- |
| [data/realKnownCause/nyc_taxi.csv](https://github.com/numenta/NAB/blob/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140/data/realKnownCause/nyc_taxi.csv) | Half-hour counts, July 2014 through January 2015 |
| [labels/combined_windows.json](https://github.com/numenta/NAB/blob/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140/labels/combined_windows.json) | Five inclusive windows |
| [labels/combined_labels.json](https://github.com/numenta/NAB/blob/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140/labels/combined_labels.json) | One reference point per window |

From the skill root, replace `/path/to/NAB` with your local folder at revision `ea702d75cc2258d9d7dd35ca8e5e2539d71f3140`.

```sh
python3 scripts/nyc.py /path/to/NAB --out local/nyc
```

The first 1,344 of 10,320 samples set the fifth percentile at 2,780.35. Eight rule specs crossed with cooldowns of 0 and 12 rows produce 16 policies. The 48-row rolling window starts cold. Weekly comparisons can draw on the training prefix. With no holdout, all 8,976 remaining readings contribute to the exploratory comparison. The example requires at least four of five events within ±60 minutes and no more than 20 pages per 30 days. None passes. These choices illustrate a policy question and are independent of the NAB scoring function.

## 如何复核

以 R01 为例，在事件核对表中，从第一到第五个标注时刻，最近通知分别相差 +31、+13、−10.5、−20、−2.5 小时。把容差调到 180 分钟，最后一个事件才计入按时覆盖。原始窗口只描述评测范围，窗口外通知不能直接当作业务误报。

`metric.csv` 和 `late.csv` 是小型教学样本，分别演示独立验证和历史数据修订。它们没有参与纽约案例。
