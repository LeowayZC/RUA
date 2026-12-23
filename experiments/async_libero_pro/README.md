# AsyncRUA 在 LIBERO-PRO 上的配对任务子集

本目录提供独立评测入口。固定 [AsyncRUA](https://github.com/SuhZhang/AsyncRUA) 的策略、预测校正、控制器、预算、仿真器和视频采集。外层只选取初态、记录计时并核对结果。本轮只执行 AsyncRUA，不运行 SyncRUA 或示例。Fast-RUA 和 PyRUA-Lean 子模块没有参与推理。

## 版本和样本

- AsyncRUA 使用 Git SHA-256 `78eee8fa2cf13548dae8ef3e6adc936ae2a029d0e8dca3927c982bd12794c4f7`。SPAR 源码固定为 `16005301b03ff91a1565e8fd01fda32e3dff1c126a66ac4e77406c1cf0719801`。每局开始前检查 `frozen.sha` 的 44 个文件。
- 默认模型 manyuan97/SPAR-9B-RL-LIBERO-Fast 固定为 `687eef37396ac265732b496f26148beadee94365`。PyTorch 2.14.0+cu130、vLLM 0.34.0、Transformers 5.22.2、FlashInfer 0.7.3。单张 RTX PRO 5000 72GB Blackwell，TP=1，BF16，贪心解码。权重与大包在本次部署中分批下载并验证。
- 模拟器 Zxy-MLlab/LIBERO-PRO 固定为 `eafdb809426b13153aa1e4c42d6601844217dfec`，任务与初态数据 zhouxueyang/LIBERO-Pro 固定为 `c86fc3b8293185a6f373677018ff3e37f8391602`。
- [评测清单](manifest.csv)沿用此前的 80 个任务与扰动组合，覆盖全部 160 种组合的一半。每项取初态序号 20、21、22，共 240/8000 局。四组扰动各 60 局。按清单顺序串行执行，不能据此推断全量成绩。不同硬件实测的推理时间会改变异步调度与轨迹。

## 复现

在有足够磁盘空间的独立目录中执行，需预装 Git、uv、micromamba、ffprobe 及官方依赖。将本目录的脚本、清单及校验文件复制到空目录，避免误将生成的模型、原始日志与视频加入版本管理。下列命令以可直连官方源为前提。

```bash
set -eu
umask 077
export WORK_DIR="$PWD/work"
git clone https://github.com/SuhZhang/AsyncRUA.git AsyncRUA
git -C AsyncRUA checkout --detach 78eee8fa2cf13548dae8ef3e6adc936ae2a029d0e8dca3927c982bd12794c4f7
(cd AsyncRUA && bash setup.sh model libero_pro && sha256sum --quiet -c ../frozen.sha)
export MODEL="$WORK_DIR/models/SPAR-9B-RL-LIBERO-Fast"
export CUDA_VISIBLE_DEVICES=0 OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
export HF_HUB_OFFLINE=1 VLLM_NO_USAGE_STATS=1
source "$WORK_DIR/envs/asyncrua/bin/activate"
python -B scenes.py
python -B -u run.py
python -B report.py --check-video --final
```

`python3 scenes.py --manifest-only` 可离线检查清单并生成运行时 JSON。正式运行前 `scenes.py` 保存双视角初态校验值。首轮模型预热后开始计分。重启时自动跳过已有记录的局，发现无记录的残留视频时会停止，先单独留存中断现场再续跑。

## 指标

成功取环境判定。全部有效局进入平均值，包括超出步数预算的局及首次等待。每轮推理等于指令更新与下一次预测的引擎耗时之和，从请求入队计至最后一个 token。两类请求分列记录。每轮等待依据固定版本的 `execute_turn` 调度分支还原，逐局与官方 `idle_ms` 交叉校验。观察器读取调用栈中的局部变量，对上游版本敏感。

官方整局时间等于等待加执行步数乘 50 毫秒。主机实耗为外层计时器测得的单局耗时，包含重置、软件 EGL 渲染和视频录制，排除模型启动与预热。全程保留 512×512、20 fps 外部视角。每条视频解码帧数应为 1 加执行步数和空闲步数。视频按控制步播放，末尾约有一帧差异。

汇总文件为 `summary.csv`，局、轮次和视频明细分别在 `episodes.csv`、`turns.csv` 和 `videos.csv`。原始素材与明细仅供内部核对。

## 本轮结果

| 扰动 | 成功局 / 全部 | 成功率 | 推理 ms/轮 | 等待 s/局 | 逻辑 s/局 | 实耗 s/局 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| lan | 56/60 | 93.33% | 618.34 | 3.65 | 13.76 | 42.68 |
| object | 42/60 | 70.00% | 596.24 | 4.27 | 17.18 | 51.00 |
| swap | 39/60 | 65.00% | 614.38 | 5.28 | 19.22 | 58.12 |
| task | 47/60 | 78.33% | 616.89 | 4.28 | 15.74 | 48.19 |
| 合计 | 184/240 | 76.67% | 611.02 | 4.37 | 16.47 | 50.00 |

初态 20、21、22 分别成功 61、62、61 局。80 个组合中，50 个三次均成功，15 个成功两次，4 个成功一次，11 个三次均失败。56 局均因耗尽步数预算而失败。未出现无效指令终止或基础设施中断。

共 6,341 轮、12,682 次引擎请求。更新平均 262.36 ms，预测平均 348.65 ms。每轮推理中位数 597.13 ms，P95 为 889.95 ms。主机逐局耗时合计 11,998.88 s。240 组初始双视角与预检一致。录像解码 79,317 帧，与 79,077 个控制步加 240 帧初始画面一致。
