<div align="center">

# <img src="assets/logo.svg" width="38" height="38" align="absmiddle" alt="" /> RUA · Robot-Use Agent Benchmarks & Deployment

**机器人智能体评测与部署** · 从 LIBERO-PRO 配对实验到 ARX5 双臂夹爪接入

<a href="experiments/hardware_libero_pro/README.md"><img src="assets/badges/benchmark.svg" height="22" alt="LIBERO-PRO Results" /></a>
<a href="#quick-start"><img src="assets/badges/guide.svg" height="22" alt="Quick Start" /></a>
<a href="#model-checkpoints"><img src="assets/badges/models.svg" height="22" alt="Model Checkpoints" /></a>
<a href="#datasets"><img src="assets/badges/datasets.svg" height="22" alt="Data Manifests" /></a>
<a href="docs/fast_rua_arx5.md"><img src="assets/badges/arx5.svg" height="22" alt="ARX5 Deployment" /></a>

</div>

## News

- **[2026-12-29]** [五模型原子技能对照](experiments/atomic_libero/MODELS.md)记录相同初态下的抓取、放置、打开和关闭成功率，以及客户端单次推理时间。
- **[2026-12-28]** [LIBERO 原子技能](experiments/atomic_libero/README.md)完成四类动作的固定脚本验收，36 个初态通过，36 个静止对照均未触发成功。
- **[2026-12-26]** [Fast-RUA-27B-Real 推理服务](experiments/fast27_real/README.md)通过双卡验收，实测 vLLM、TP=2、DFlash2 和 SAM3。
- **[2026-12-26]** [双臂夹爪仿真](experiments/cube_sim/README.md)完成右爪搬运魔方的 12 局对照，比较直接输出、位置提示与几何约束。
- **[2026-12-25]** [右手钢杯实验](experiments/tabletop_rgb/r1.md)完成 15 个初始位置的 RGB 定位复测和抓取容错测试。
- **[2026-12-24]** [LIBERO-PRO 跨硬件对照](experiments/hardware_libero_pro/README.md)完成 3 套推理方案、2 种硬件、共 1,440 局评测。

## Overview

> [!IMPORTANT]
> **从哪一步开始？**
>
> - **比较成功率和时间**　查看 [LIBERO-PRO 配对结果](experiments/hardware_libero_pro/README.md)，包括全部局、各自成功局和六组共同成功的 103 局。
> - **接入 ARX5**　先读 [Fast-RUA 双臂部署指南](docs/fast_rua_arx5.md)，再做[无运动推理验证](experiments/fast27_real/README.md)。已用仿真图验收，实机抓放待测。
> - **研究灵巧手**　查阅[灵巧手交接](docs/real_robot_handoff.md)、[真机录像几何对齐](experiments/real2sim_rgb/README.md)及[钢杯实验](experiments/tabletop_rgb/README.md)。

在同一批任务和初态上，**Fast-RUA-27B-RL** 在两种硬件上的成功率最高，**AsyncRUA** 的每轮引擎耗时最低。每组使用 80 个任务与扰动组合，每个组合取 3 个初态。各系统保留自己的模型、工具与调度方式。

<p align="center">
  <a href="experiments/hardware_libero_pro/README.md"><img src="assets/libero-pro.svg" width="100%" alt="LIBERO-PRO 每组 240 局。RTX PRO 5000 和 L20Z 上，27B-RL 成功率为 84.17% 和 82.50%，9B-SFT 为 68.33% 和 63.75%，AsyncRUA 为 76.67% 和 78.33%。点击查看每轮推理和整局时间。" /></a>
</p>

图中计时只覆盖模型引擎。整局控制时间包含工具、反馈与动作执行，扣除仿真计算、渲染及录像，异步重叠部分只计一次。详见[计时口径与样本差异](experiments/hardware_libero_pro/README.md)。

## Installation

需要 Git 及 Python 3.11 或更高版本。在新目录执行以下命令，拉取两个固定版本的子模块并运行离线检查。

```bash
git clone https://github.com/LeowayZC/RUA.git
cd RUA
bash scripts/bootstrap.sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements-dev.txt
bash scripts/check.sh
```

离线检查会核对版本和清单，在本机回放模拟响应，不需要 GPU、模型权重或 API 密钥。完整仿真和推理环境按[实验指南](docs/experiments.md)单独安装。已有副本请在干净的 `main` 上运行 `bash scripts/sync.sh`。

## Quick Start

[模型权重](#model-checkpoints) · [数据与清单](#datasets) · [最新进展](docs/progress.md)

### 1. LIBERO-PRO Evaluation

核对[配对清单](experiments/async_libero_pro/manifest.csv)并测试汇总逻辑。下列命令只校验输入与计时规则。

```bash
python3 scripts/check.py
python3 -B -m unittest discover -s experiments/hardware_libero_pro -v
```

准备真实运行时，分别参考 [Fast-RUA 加速配置](experiments/fast9_libero_pro/README.md)和 [AsyncRUA 冻结配置](experiments/async_libero_pro/README.md)。异步方案按决策轮汇总更新与预测两次请求。

### 2. Real-Robot Integration · ARX5

先检查固定版本的双臂接口与工具定义。该检查只使用内存记录器，不会加载设备驱动。

```bash
python3 -I -B scripts/check_fast_arx5.py Fast-RUA
python3 -B -m unittest discover -s experiments/fast27_real -v
```

随后按[推理验收说明](experiments/fast27_real/README.md)使用已授权的存档图片。现场控制端还需要独立的 ARX5 适配器、实测标定和分阶段验收，详见[实施计划](docs/fast_rua_arx5.md)。

### 3. Harness Comparison · LIBERO & RoboDojo

打印两个原生 harness 对应的首轮任务命令。实际接入 Codex CLI 时，按[桥接说明](codex_bridge/README.md)固定后端版本和推理强度。

```bash
python3 scripts/plan.py fast libero --wave 1
python3 scripts/plan.py pyrua libero --wave 1
```

启用视觉与几何测试时，在同一虚拟环境中额外安装可选依赖。

```bash
python3 -m pip install -r requirements-vision.txt
bash scripts/check.sh --vision
```

## Model Checkpoints

| 模型 | 本仓库的用途 | 单引擎推理配置 |
| --- | --- | --- |
| [Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B/tree/37561816e66b5b9153b1b64c10968c18c1e6f4a0) | 训练起点，路径变量 `QWEN_27B_BASE` | — |
| [Fast-RUA-27B-SFT](https://huggingface.co/Haodong082399/Fast-RUA-27B-SFT) | 原子技能模型对照 | 双卡 TP=2，无推测解码 |
| [SPAR-9B-CPT](https://huggingface.co/manyuan97/SPAR-9B-CPT) | 原子技能预训练阶段 | 单卡，同步 Fast JSON |
| [SPAR-9B-CoSFT](https://huggingface.co/manyuan97/SPAR-9B-CoSFT) | 原子技能监督训练阶段 | 单卡，同步 Fast JSON |
| [Fast-RUA-27B-Real](https://huggingface.co/Haodong082399/Fast-RUA-27B-Real) | ARX5 接入前的服务验收 | 双卡 TP=2 · [DFlash2](https://huggingface.co/z-lab/Qwen3.8-27B-DFlash2) |
| [Fast-RUA-27B-RL](https://huggingface.co/Haodong082399/Fast-RUA-27B-RL) | LIBERO-PRO 仿真评测 | 双卡 TP=2 · DFlash2 |
| [Fast-RUA-9B-SFT](https://huggingface.co/Haodong082399/Fast-RUA-9B-SFT) | LIBERO-PRO 评测与双臂对照方案 | 单卡 TP=1 · [DFlash](https://huggingface.co/z-lab/Qwen3.5-9B-DFlash) |
| [SPAR-9B-RL-LIBERO-Fast](https://huggingface.co/manyuan97/SPAR-9B-RL-LIBERO-Fast) | AsyncRUA 仿真评测 | 单卡 TP=1 · 预测复用与校正 |

[Fast-RUA 上游模型集合](https://huggingface.co/collections/Haodong082399/fast-rua-6b13c0b0edd1cd05b2ad2935) · [SAM3](https://huggingface.co/facebook/sam3)。权重按对应发布方的许可和访问要求单独获取。

## Datasets

| 资源 | 范围 | 入口 |
| --- | --- | --- |
| LIBERO-PRO | 80 个组合 × 初态 20、21、22，每组 240 局 | [任务清单](experiments/async_libero_pro/manifest.csv) · [上游任务与初态](https://huggingface.co/datasets/zhouxueyang/LIBERO-Pro) |
| LIBERO 与 RoboDojo | 每个后端共 235 个预设配置，计划数量不代表完成局数 | [抽样方案](eval50/README.md) · [主清单](eval50/manifest.csv) |
| RUA 多模态数据 | 视觉、状态、工具调用、执行反馈和失败恢复 | [数据与标注](docs/data.md) · [公开资源调研](RUA-Sharpa-data.md) |

## Features

- **固定基线**　[Fast-RUA](https://github.com/roboterax/Fast-RUA/tree/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1) 与 [PyRUA-Lean](https://github.com/DAGroup-PKU/PyRUA-Lean/tree/fbabc0e341b0aad39cde12dd5c49e34a112846b3) 使用 Git 子模块。[AsyncRUA](https://github.com/SuhZhang/AsyncRUA) 通过[文件摘要](experiments/async_libero_pro/frozen.sha)核对。
- **分层计时**　分别记录[每轮推理与整局控制时间](experiments/hardware_libero_pro/README.md)，对同步和异步执行使用不同的重叠计算规则。
- **硬件适配**　[双臂观测检查](experiments/bimanual_observation/README.md)、[桌面抓放](experiments/tabletop/README.md)和[工具接口](docs/skills.md)分别验证。

## Repository Structure

```text
RUA/
├── Fast-RUA/          # 固定版本的上游模型服务与工具
├── PyRUA-Lean/        # 固定版本的 Coder 基线
├── assets/            # 首页标识、徽章和评测图
├── codex_bridge/      # Codex CLI 桥接与单局预演
├── eval50/            # LIBERO 和 RoboDojo 任务计划
├── experiments/       # 评测、计时、视觉、抓放与服务检查
├── scripts/           # 初始化、核验与发布
└── docs/              # 进展、数据、实验和硬件交接
```

## TODO

- [x] 对齐三套推理方案的跨硬件 LIBERO-PRO 样本和时间口径。
- [x] 验证 Fast-RUA-27B-Real 双卡服务、投机解码和独立分割。
- [ ] 完成 Fast-RUA 原生 ARX5 只读 Session 和假控制器测试。
- [ ] 用同一批授权的实机观测比较两套 Fast-RUA 权重的工具回复。

## Community

复现实验遇到问题，可通过 [GitHub Issues](https://github.com/LeowayZC/RUA/issues) 提供提交号、环境、任务编号和最小复现步骤。交接请先读[当前进展](docs/progress.md)、[协作约定](AGENTS.md)和[模板](docs/handoff.md)。跨机器同步见[协作说明](docs/sync.md)。

## Acknowledgements & License

本项目独立复现和比较 [Fast-RUA](https://github.com/roboterax/Fast-RUA)、[PyRUA-Lean](https://github.com/DAGroup-PKU/PyRUA-Lean) 与 [AsyncRUA](https://github.com/SuhZhang/AsyncRUA)，感谢各项目和 [LIBERO-PRO](https://github.com/Zxy-MLlab/LIBERO-PRO) 的贡献者。上游代码、模型与数据保留各自许可。请勿提交凭据、内部配置、未公开图像或原始轨迹。

## Citation

引用本仓库的评测时，请注明实际使用的提交号、任务清单与统计范围。使用上游模型或方法时，请一并引用原项目，参见 [Fast-RUA 引用信息](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/CITATION.bib)。

```bibtex
@misc{rua_benchmarks,
  title = {{RUA} Robot-Use Agent Benchmarks and Deployment},
  howpublished = {GitHub repository},
  url = {https://github.com/LeowayZC/RUA}
}
```
