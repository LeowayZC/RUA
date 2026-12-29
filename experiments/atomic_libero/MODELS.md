# LIBERO 的五模型闭环对照

本轮在同一批开发初态上比较完整执行系统。任务、前置条件、判据和脚本见 [README](README.md)，检查点版本见 [进展记录](../../docs/progress.md)。沿用该批初态意味着结果用于开发回归，不能据此估计未见场景上的成功率。

## 2026-12-29 首轮记录

五次运行的 36 个初态、指令、任务资产和预抓校验全部一致。共 180 个有效局、6,294 次计时请求、41,459 个计分控制步，180 段录像均通过逐步判分观测重放、视频帧数和摘要核验。清单 SHA-256 为 `3eb1634ec2a07b1d585dbd97788559cfc64795102b7dcc921fd1285f45abb930`。

每个技能列给出 9 个起点中的成功数和单次请求均值（毫秒）。合计列使用 36 局，延迟按请求数加权。

| 模型 | Pick | Place | Open | Close | 总成功率 | 请求数 | 均值 ms | P50 / P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast-RUA-27B-SFT | 0/9 · 2,257 | 4/9 · 2,674 | 3/9 · 2,674 | 4/9 · 2,768 | 11/36 (30.56%) | 410 | 2,646 | 2,553 / 4,151 |
| Fast-RUA-9B-SFT | 8/9 · 1,179 | 1/9 · 1,998 | 1/9 · 1,561 | 0/9 · 1,591 | 10/36 (27.78%) | 745 | 1,716 | 1,731 / 2,667 |
| SPAR-9B-RL-LIBERO-Fast | 2/9 · 967 | 7/9 · 945 | 5/9 · 962 | 9/9 · 972 | 23/36 (63.89%) | 1,432 | 961 | 913 / 1,404 |
| SPAR-9B-CoSFT | 1/9 · 934 | 6/9 · 951 | 6/9 · 989 | 8/9 · 980 | 21/36 (58.33%) | 1,810 | 958 | 902 / 1,402 |
| SPAR-9B-CPT | 0/9 · 922 | 0/9 · 981 | 0/9 · 988 | 0/9 · 934 | 0/36 (0.00%) | 1,897 | 964 | 918 / 1,425 |

### 如何解读结果

- SPAR 的 RL-Fast 与 CoSFT 共同成功 18 局，只有前者成功 5 局，只有后者成功 3 局，共同失败 10 局。每项只有 9 局，差一局就差 11.11 个百分点。CPT 的 1,897 次回复均能解析，36 局全都用完控制步数。
- Pick 要求稳定保持。Fast 27B 的 6 局已夹持并抬起物体，但在稳定前主动结束。最稳 10 步窗口内，物体相对窗口末帧的最大位移为 14.1–14.9 mm，超过 10 mm。RL-Fast 也有 7 局满足过抬升条件，均未保持到达标。
- 两版 Fast 在全部 18 个 Place 起点的第一步都发出了张爪指令。9B 的 8 个失败局中均未检测到篮底接触。该结论仅适用于从已预抓的物理状态启动、对话历史为空的单项测试。
- Fast 9B 有 24 局用满控制步数、2 局达到轮次上限。27B 有 14 局用满控制步数、11 局主动结束且未通过判据。RL-Fast 和 CoSFT 分别有 13 和 15 局用满控制步数。服务中断另行记录。

### 服务容量与重跑

Fast 9B 在 Open 下层抽屉的初态 22 遇到一次上下文容量错误，服务返回 HTTP 400。该次中断的 43 个已返回请求与异常重试留在独立记录中，不计入主表。服务重启后重新预热，从相同初态完整重跑，17 次请求后用满 300 步。9B 前 23 个有效局的服务上限是 65,536 tokens，后 13 个有效局和全部 Fast 27B 使用 262,144，SPAR 均为 65,536。下方命令对两版 Fast 直接使用足够的容量，避免复现中断。没有改动提示、动作预算或成功判据。

## 接口和预算

- 统一通过 `paired.Scene` 初始化，加载原场景，静置 10 步。Place 先重放同一个确定性预抓控制过程，重新建立观测历史。每局先校验场景资产和初始物理状态。结束后交叉核验指令、预抓轨迹摘要、初始观测指标及首次达标步。全部用原子判分器，原 BDDL 的复合成功信号不参与计分。每局最多 300 步，20 Hz。
- Fast-RUA-9B-SFT 和 Fast-RUA-27B-SFT 使用主仓库固定的 Fast-RUA 子模块，原生 LIBERO 任务卡、Python 工具、SAM3、深度、标定、路径规划与控制。官方脚本默认的 60 轮上限和 1,800 秒预算保留。模拟器侧接入独立任务，映射 robosuite 1.4 的 Panda 关节、指尖和 OSC_POSE 控制器字段，保留原生动作生成与执行逻辑。启动适配器时只在独立仿真进程内安装映射。任务名使用 `libero_atomic_t<i>`，避免加载不对应的复合任务技能。
- [SPAR](https://github.com/manyuan97/spar) 的 9B CPT、CoSFT 和 RL-LIBERO-Fast 统一用原生同步 Fast JSON。使用 `OpenAIVLLMActionClient`、原生解析器和 `LiberoMotionController`，每次最多 160 个新 token，预填 JSON 前缀，历史图像压缩周期 8、近期窗口 6，关闭 UUID 缓存。图像由 MuJoCo Renderer 输出，经水平翻转后对应官方原始 OpenGL 双轴翻转结果。取一个起点逐像素验证了两路 RGB。协议非法计失败，服务故障单独排查。
- 两套系统均用同一台 Panda 的 agentview 和 wrist 两路 512×512 相机。控制器、工具、反馈及图像处理不同。模型不接收物体真值、预抓历史或判分器状态。跨框架排名有上述混杂因素。CPT 与 CoSFT 的结果仅描述其在这个接口下的直接执行能力。

SPAR 源版本为 `2a12a9b7041ec53b7ace11a1a557125be88ee02065801d60ce0c1497245883fd`，实验使用的三份上游文件 SHA-256 如下。

```text
b611796a3a478e9ec6e880cbddaaaa50b382b6bb6c0b283ccd1b41e4626556f2  examples/eval/eval_libero.py
64c733a7bd6b068b5b1e8698422ae4edbd496583c7bc3682b6b191fc63b0d371  spar/inference/edge_engine.py
cf4de310524ebe49c6c0fb7b9ea9fe53afa9a130558b42ae69758503d47e93b2  spar/inference/suffix_spec.py
```

## 部署与运行

双 RTX PRO 5000 72 GB。一个 9B 引擎占一张卡，27B 使用双卡张量并行。各引擎独立运行，单引擎并发 1。vLLM 0.31.0、BF16、贪心、无思考、无推测解码。三次开发预热使用初态 0–2，不进入汇总。

以 [脚本验收](README.md) 输出的 `scripted/summary.json` 为清单。创建独立的实验目录，使用绝对路径指定 `ATOMIC`（本目录）、`FAST`（Fast-RUA 子模块）、`SPAR`（对应的上游检出），并分别指定模型服务、模拟器和 Fast-RUA 客户端的 Python 可执行文件 `SERVE_PY`、`SIM_PY`、`CLIENT_PY`。模拟器环境见 README。客户端按上游安装并使用隔离环境运行生成的 Python 工具代码，不向其提供凭据。输出包含原始回复和视频，留在私有目录。

```bash
umask 077
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
cp "$SCRIPTED/summary.json" manifest.json
export PYTHONPATH="$FAST/harness/src:$SPAR:$SPAR/examples/eval:${PYTHONPATH:-}"
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
```

每次启动一份服务。设置 `NAME` 为完整的检查点目录名，`CARDS` 取一张卡的编号或 `0,1`，`PORT` 取本机空闲端口。主模型路径由环境提供。

```bash
case "$NAME" in SPAR-*) limit=65536 ;; Fast-*) limit=262144 ;; esac
PYTHON_BIN="$SERVE_PY" MODEL_PATH="$RUA_MODEL_ROOT/$NAME" SERVED_NAME="$NAME" \
  CUDA_VISIBLE_DEVICES="$CARDS" HOST=127.0.0.1 PORT="$PORT" SPEC_METHOD=none \
  MAX_MODEL_LEN="$limit" MAX_NUM_SEQS=1 GPU_MEM_UTIL=0.73 \
  bash "$FAST/serving/serve_vllm.sh" --seed 0 --disable-uvicorn-access-log
```

服务就绪后从同一个实验目录运行对应入口。SPAR 的 `RUN` 依次取 `rl`、`cpt`、`cos`，分别对应 RL-LIBERO-Fast、CPT 和 CoSFT。每个模型独立指定 `MUJOCO_EGL_DEVICE_ID`。

```bash
"$SIM_PY" -u "$ATOMIC/spar_atomic.py" "$NAME" "$PORT" "$RUN"
```

Fast-RUA 需已启动的 SAM3 服务，设置 `SAM3_URL`。在本机私有目录设置 `SOCKET` 为 Unix socket 路径。两种 Fast 模型共用同一份仿真守护进程，按顺序运行，禁止同时写入同一实验目录的 `active.json`。两个入口都需要导出 `FAST`、`SOCKET`、`SAM3_URL`。

```bash
"$SIM_PY" -u "$ATOMIC/fast_scene.py" smoke
"$SIM_PY" -u "$ATOMIC/fast_scene.py" "$SOCKET" &
# 等待守护进程 ready。先检查测试回包能否触发分割、观察和等待。
"$CLIENT_PY" "$ATOMIC/fast_atomic.py" fixture 0 fixture --fixture
# RUN 为 ft9 或 ft27
"$CLIENT_PY" "$ATOMIC/fast_atomic.py" "$NAME" "$PORT" "$RUN"
```

`fast_atomic.py` 通过本机计时代理调用官方 `examples/eval/eval_libero.sh`，传入模型名、服务地址、温度 0 和禁用思考。只接受成功完成的逐局结果。对技术中断，保留异常目录并单独归档该局，恢复服务后从该初态重试。不要覆盖已完成结果。

## 录像与聚合

```bash
"$SIM_PY" "$ATOMIC/movie.py" rl cpt cos ft9 ft27
"$SIM_PY" "$ATOMIC/audit_models.py" --verify-digest --out dashboard.json --html index.html
```

录像亦可按 `--worker 0 --workers 4 --watch` 分片并行，另起工作进程 1、2、3。录像按每局记录的 OSC 命令重新运行，对所有控制步逐项比对判分观测，核验帧数和末帧可解码性。时间轴含 20 Hz 仿真动作、按实测请求时长插入的静止帧及 1 秒结束卡，不代表整局真实墙钟。录像不重复 Place 的预抓。正式运行采用 CPU Mesa 进行录像，策略输入使用 GPU EGL。

成功率的分母包含全部已完成的正式局，包括超出轮次、超出步数和模型放弃。请求延迟从已备好 HTTP 请求体至收到完整响应体，包含传输、排队、预填充及生成，排除 SAM3、Python 工具、动作、渲染和编码。均值是该组所有成功返回的请求的算术平均，包含失败局。P50、P95 使用线性插值。开发预热和技术中断尝试不进入正式局的统计。

### 五路原速对比

从首轮选取四个便于观察行为差别的开发初态。各视频保留五个系统直到结束，示例不改变总表分母。时间为请求累计加仿真控制时间，失败表示终止时刻。每格单位为秒。

| 任务和初态编号 | Fast 27B | Fast 9B | RL-Fast | CoSFT | CPT |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pick 牛奶 22 | 失败 16.00 | 成功 22.24 | 成功 23.49 | 失败 53.63 | 失败 46.59 |
| Place 橙汁 21 | 成功 29.45 | 失败 46.93 | 成功 18.39 | 成功 22.64 | 失败 91.98 |
| Open 上层抽屉 20 | 成功 29.00 | 成功 18.82 | 成功 14.89 | 成功 14.72 | 失败 77.60 |
| Close 微波炉门 21 | 成功 33.29 | 失败 85.42 | 成功 41.52 | 成功 46.34 | 失败 47.10 |

在包含五个模型结果子目录的目录上执行。使用 Python 3.12、Pillow 13、imageio-ffmpeg 0.6、支持 H.264 的 FFmpeg 和可显示中文的字体。将 CJK_FONT 设为本机字体文件，集合字体可另设 CJK_BOLD_INDEX。输出留在实验目录，不提交生成物。

```bash
python compare.py "$RUN" "$OUT"
python compare_report.py "$RUN/certified.json" "$OUT" "$OUT/comparison.html"
```

合成时重新校验初态、场景资产、指令、预抓摘要、视频摘要及原始判分。使用原片主视角，逐帧保持 20 Hz，不拉伸时长。时间轴严格沿用 movie.py 的累计等待取整规则，模型请求与执行交替，末尾保留一秒结果。单次请求标签显示实测毫秒，执行时间按已完成控制步数计。额外工具、渲染与编码时间缺少统一记录，不在时间轴内。单文件报告包含四个合屏和本轮汇总，适用于本轮固定清单和指标。验证四段共 6,253 帧，并在浏览器检查原速、切换、跳转和窄屏布局。
