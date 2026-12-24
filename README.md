# RUA · Robot-Use Agent

用同一模型后端比较 Fast-RUA 和 PyRUA-Coder 的原生决策循环，记录从视觉观测、代码生成到仿真执行的全过程。面向 LIBERO、LIBERO-PRO 和 RoboDojo，另整理多轮交互、灵巧手和触觉恢复的研究方案。

**真机接手请从[灵巧手交接入口](docs/real_robot_handoff.md)开始**，包含三组模型的推理配置、仿真结果、现场清单和分阶段验收计划。

先读[最近进展](docs/progress.md)和[协作规则](AGENTS.md)。每次交接记录验证范围、未完成事项和下一步。服务器副本与 GitHub 主分支按提交号对齐，操作见[双 Mac 协作](docs/sync.md)。

## 在另一台 Mac 开始

需要 Git 和 Python 3.11 或更高版本。确认 `python3 --version` 后运行以下命令。终端默认 Python 版本较低时，用本机的新版解释器创建虚拟环境。

```bash
git clone https://github.com/LeowayZC/RUA.git
cd RUA
bash scripts/bootstrap.sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements-dev.txt
bash scripts/check.sh
```

初始化脚本只从两个上游取固定的提交，跳过其他分支的历史和资源。已正确初始化时可重复运行。

检查会核对两个上游版本、235 条任务配置、Python 与 Bash 语法、桥接器回放和四组启动参数。回放只监听临时本机端口，使用模拟响应，不需要 GPU、API Key 或 Codex 登录。首次下载代码和依赖需要网络。

已克隆的工作副本可以在干净的 `main` 上运行 `bash scripts/sync.sh`。日常改动、分支交接和本地配置见[双 Mac 协作](docs/sync.md)。

## 从这里找代码

| 目标 | 入口 |
| --- | --- |
| 理解如何接入 Codex CLI | [桥接说明](codex_bridge/README.md) · [转换器](codex_bridge/bridge.py) · [单局入口](codex_bridge/run_case.py) |
| 检查抽样及评测口径 | [方案](eval50/README.md) · [主清单](eval50/manifest.csv) |
| 准备仿真、分配任务和记录计时 | [实验指南](docs/experiments.md) · [按轮次导出任务](scripts/plan.py) |
| 查找可调用的技能 | [工具、脚本与技能的边界](docs/skills.md) |
| 准备多模态训练数据 | [数据和标注](docs/data.md) · [公开数据调研](RUA-Sharpa-data.md) |
| 提交下一批工作 | [交接模板](docs/handoff.md) |

## 基线与实验边界

| Git 子模块 | 固定提交 | 本地入口 |
| --- | --- | --- |
| [Fast-RUA](https://github.com/roboterax/Fast-RUA/tree/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1) | `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1` | `Fast-RUA/harness/` |
| [PyRUA-Lean · Coder](https://github.com/DAGroup-PKU/PyRUA-Lean/tree/fbabc0e341b0aad39cde12dd5c49e34a112846b3) | `fbabc0e341b0aad39cde12dd5c49e34a112846b3` | `PyRUA-Lean/src/pyrualean/` |

- 主清单每套系统各有 LIBERO 20 个任务 × 5 个初态和 RoboDojo 27 个配置 × 5 个布局。清单只定义计划。LIBERO-PRO 另设清单。
- Codex CLI 的内置指令、图文组织和采样方式会影响结果。对比时固定模型标识、推理强度及桥接版本，分别报告成功率、推理轮次、控制步和墙钟时间。
- 所有示例面向隔离仿真。真实模型调用会使用当前账号额度，并将所选图像与上下文送往模型服务。请只使用已获授权的数据，勿向公网开放桥接服务。
- 上游仓库、仿真器、模型和数据集保留各自的许可条件。本库不分发模型、机器人资产、内部服务器配置、原始轨迹或个人凭证。
