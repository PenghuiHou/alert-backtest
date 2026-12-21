# Installation · 安装

Copy the entire `alert-backtest` folder into your project. If you downloaded a source archive, rename the extracted folder to `alert-backtest`. Keep the scripts, assets and references alongside SKILL.md.

| Client | Project path | Invocation |
| --- | --- | --- |
| Codex | `.agents/skills/alert-backtest/SKILL.md` | `$alert-backtest` |
| Claude Code | `.claude/skills/alert-backtest/SKILL.md` | `/alert-backtest` |

Start a fresh session and attach [metric.csv](../examples/metric.csv). Try the [example request](../README.md#ask-your-agent). To inspect discovery with Skills CLI from the parent directory, run `npx skills add ./alert-backtest --list`. Local replay requires Python 3.9+ with the standard library. Use a modern browser for the interactive report.

## 手动安装

解压后将含有 `SKILL.md` 的目录命名为 `alert-backtest`，将整个文件夹复制到上表对应的项目目录。保留脚本、报告模板和参考资料。打开新会话，附上 [metric.csv](../examples/metric.csv)，使用[中文示例](../README.zh-CN.md)试跑。更新前备份旧目录，避免同时加载两个版本。
