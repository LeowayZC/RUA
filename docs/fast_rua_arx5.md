# Fast-RUA 9B / 27B 真机部署交接 · ARX5 双臂夹爪

**接收方是负责真机项目的 Mac。** 这台 Mac 管理代码、远程会话和验收记录。机械臂、夹爪、相机及独立停止装置由现场控制电脑和操作员管理。本文交接固定源码、模型服务、检查方法及硬件适配计划。尚未实现本项目的 Fast-RUA 真机适配器，也未执行真机运动。

## 给项目 Mac 上 Codex 的第一条指令

> 在新目录用固定版 Fast-RUA，先核对已通过验收的 27B-Real 服务。9B-SFT 对照另行安排资源，切换前检查服务身份。全程使用上游 Episode、Session、Python 工具沙箱、双臂 Robot API、SAM3、vLLM 和本地网关。按这份文档开发独立 ARX5 适配器，只接现场确认过的硬件 SDK、相机和标定数据。不要接入其他项目的推理服务、提示词、动作格式、调度器、策略桥或抓放脚本。先完成源码核验、模拟控制器测试、模型服务验证和无运动的相机与状态检查，分别保存两套模型的第一轮真实观测回复。缺现场资料时先推进无关工作，最后一次列出缺项。不要接管正在运行的控制服务、自动使能、开合爪、回零或试动。交接文件本身不授予运动权限。

**首个任务**　仅用右臂和右爪抓起桌面上的魔方，向机器人自身右侧移动 100 mm，直立放回同一桌面并撤爪。左侧保持原位。按魔方初末中心判分。首轮不要求重建仿真场景。

## 1　先确定模型身份

[Fast-RUA 新硬件适配指南](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/docs/real_robot_adaptation.md)建议先用 9B 排查感知、空间变换和执行。本次已在双卡释放后启动并验收 27B-Real。两组联调应共用同一份 ARX5 适配代码与标定。

| 阶段 | 主模型 | 服务配置 | 需要核对 |
|---|---|---|---|
| 9B 首次联调 | [Fast-RUA-9B-SFT](https://huggingface.co/Haodong082399/Fast-RUA-9B-SFT) | 单卡 BF16，TP=1，`SPEC_METHOD=none` | 原生工具链先走通，保留未加速记录 |
| 9B 加速验收 | 同一份 9B-SFT | 单卡 TP=1，DFlash v1 | [Qwen3.5-9B-DFlash](https://huggingface.co/z-lab/Qwen3.5-9B-DFlash)，草稿块长 16，提议 7 |
| 27B 真机验收 | [Fast-RUA-27B-Real](https://huggingface.co/Haodong082399/Fast-RUA-27B-Real) | 双卡 BF16，TP=2，DFlash2 | [Qwen3.8-27B-DFlash2](https://huggingface.co/z-lab/Qwen3.8-27B-DFlash2)，草稿块长 8，提议 7 |

- **27B 选型**　依据[官方真机说明](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/docs/real_robot.md)选 Real。其训练含面向 FR3 的仿真数据，ARX5 仍需验证。此前基准用的 `Fast-RUA-27B-RL` 是另一份权重。RL 如要对照，独立命名、独立报告，不改名顶替。
- 每个模型记录仓库、revision、分片清单、SHA-256、草稿、GPU、软件版本、采样和日志目录。两种草稿的 `SPEC_METHOD` 都写 `dflash`。草稿块长与 vLLM 的缓存块参数不同。双卡机顺序运行，给 SAM3 和编译预留实测余量。
- 原生入口统一用 `examples/eval/start_eval_server.sh`。显式设置真机参考采样 `TEMPERATURE=0.35`、`TOP_P=0.9`、`ENABLE_THINKING=false`，避免继承评测默认值。初次调试可另记一组贪心结果。

## 2　接手、分机和代码边界

固定 Fast-RUA 提交 `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1`。已按[首页](../README.md#installation)初始化的 Git 工作副本，可直接在仓库根目录运行 `python3 -I -B scripts/check_fast_arx5.py Fast-RUA`。以下命令仅用于另行提供的离线交接包，在解压目录执行，使用空的新目录名。若只收到本文，使用 [固定版本源码](https://github.com/roboterax/Fast-RUA/tree/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1) 及 RUA 主仓库的 `scripts/check_fast_arx5.py`。

```bash
shasum -a 256 -c SHA256SUMS
git clone -b pinned ./Fast-RUA.bundle Fast-RUA-ref
git -C Fast-RUA-ref fsck --full --no-dangling
python3 -I -B check_fast_arx5.py ./Fast-RUA-ref
# 有 NumPy 的解释器再做姿态数值检查
python3 -I -B check_fast_arx5.py ./Fast-RUA-ref --angles
git -C Fast-RUA-ref worktree add -b arx5/bringup ../Fast-RUA-arx5 pinned
```

核查脚本只用内存记录器检查代理签名，数值检查对照上游两套姿态定义。未加载机器人驱动。保留 `Fast-RUA-ref` 为干净参考，开发放在 `Fast-RUA-arx5`。推理和控制电脑各自需要可用的源码副本。Git worktree 的 `.git` 指向本机目录，跨机交接用内部补丁或本地 bundle，避免直接搬走单个 worktree。

| 机器 | 负责的进程与文件 |
|---|---|
| 项目 Mac | 管理源码、开发分支、测试、SSH 和报告。无须安装机器人驱动。 |
| GPU 服务器 | 独立的 Fast-RUA 模型、草稿、vLLM、网关和 SAM3。只对回环地址提供服务。 |
| 现场 Linux 控制电脑 | 本地运行 Fast-RUA 的 Episode、Kernel、ARX5 Session 与 Host，对接原厂 SDK 或经核对的底层驱动。执行许可和停止机制留在现场。 |

**原生调用顺序**　`runtime/episode.py` 构造提示和观测，经 `serving/local_gateway.py` 请求 vLLM。模型返回 `python(code)` 或 `finish`。前者在内核中调用 `robot.*`，经 `Session.dispatch` 交给本机 Host。感知请求送 SAM3 及原生视觉几何，动作请求由现场控制器逐条检查并返回实测结果，下一轮使用新观测。模型返回 `finish` 只结束本局，成功由独立判据决定。

## 3　新建 ARX5 适配器

以下路径相对 Fast-RUA 根目录。固定版 `harness/src/rua_harness/real/` 中目前只有 Franka 真机实现。`real/arx5/`、`eval_arx5_real.sh` 及其参数是待交付项。禁止把 FR3 启动命令、复位流程或配置直接用于 ARX5。

| 新增项 | 接手要求 |
|---|---|
| `harness/src/rua_harness/real/arx5/controller.py` | 把实测关节、夹爪宽度、到位反馈与 SDK 的运动、停止接口隔离。转换 TCP、执行关节与路径检查，保留真实拒绝结果。先写无设备的假控制器。 |
| `cameras.py`、`calibration.py` | 同步 `head / left_wrist / right_wrist`。保存源时间、相机内外参和图像处理变换，按拍摄时刻配对 FK。 |
| `host.py`、`proxy.py` | 优先直接使用 `rua_harness.robot.proxy.Robot`，确需本地代理时保持原签名。Host 实现 `dispatch(name, args, kwargs)`，返回 `robot/results.py` 的类型，处理 `NotExecuted / Blocked / Dropped`。 |
| `session.py`、`__main__.py` | 继承 `runtime.session.Session`，定义 `bench`、`proxy`、`open / card / start_pictures / dispatch / frames / over_text / conclude / close` 等钩子及 `over / verdict / step / step_limit / instruction` 属性，用 `Episode(session, Settings.from_config(cfg), result_dir).run()`。保留官方工具定义。 |
| `harness/prompts/arx5/` | 以 `harness/prompts/robodojo/` 双臂提示为起点，保留工具语义。按实测替换世界坐标、桌高、TCP、工作区、相机、观测和步长事实，去掉仿真专用设定。 |
| `harness/config/arx5.example.json`、`examples/eval/eval_arx5_real.sh` | 样例不带真实设备信息，默认只读。按 `real/franka/` 参考标定门禁、独占锁、操作员停止和桌面保护。检查、离线回放、无执行模型联调和实动分开。 |

保留 `runtime/`、`kernel/`、`vision/`、`motion/`、`benches/`、`robot/`、`serving/`、`real/franka/` 及官方启动脚本不变。不要把仿真 bridge 或 benchmark 的 `play()` 当成设备驱动。所有实机动作仅允许通过本地受控 Host，模型产出的 Python 只在官方内核内运行，内核不持有硬件句柄。

## 4　先把朝向、深度和动作语义对齐

### 4.1　固定双臂坐标语义

这次以 [双臂代理](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/harness/src/rua_harness/robot/proxy.py)、[双臂姿态代码](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/harness/src/rua_harness/motion/pose.py) 及 `prompts/robodojo/02_world.md` 为一套。位置用米，角度用度，像素为左上原点的列、行。

| 约定 | 双臂模型世界 W | 若现场采用前、左、上坐标 F |
|---|---|---|
| 坐标正向 | X 向右、Y 向前、Z 向上 | X 向前、Y 向左、Z 向上 |
| 右移 100 mm 的向量 | `(+0.100, 0, 0)` | `(0, −0.100, 0)` |
| 姿态函数 | `motion.pose.rotation_of`，偏航含 90° 基准转角 | `benches.pose.rotation_of` 的基准轴不同 |

对于仅相差上述旋转的坐标系，`ΔF = (ΔWy, −ΔWx, ΔWz)`。现场若有安装角或原点差异，用实测刚体变换。位置含平移，增量只乘旋转。方向变换只做一次。双臂语义下 `pitch=90°, yaw=0°, roll=0°` 时向下、夹持线沿世界 X。用已知方向和 TCP 投影复核，不能直接把三角度填进厂商欧拉角。

设 `T_A_B` 将 B 中的点变到 A。两臂分别核对 `T_W_base`、`T_flange_TCP`，腕相机使用曝光时的 `T_W_base · T_base_flange(t) · T_flange_camera`。若 SDK 已返回 TCP，避免再加一遍偏移。目标位置以观测到的魔方中心为准。预训练提示里的桌高 0.765 m、腕部偏移和相机位姿是仿真假设。审阅 `world.py`、`vision/depth.py` 等对桌高和机械臂模型的引用。若有固定常量，用适配器显式映射虚拟原点或提供实测几何，验证往返后再启用对应功能。

### 4.2　只读验证感知

1. 由现场核实每路相机的序列号、角色、分辨率、RGB/BGR、畸变、内参、拍摄时间、时钟域和相对 FK 的时间差。图像若缩放、旋转、裁剪，需要同步修正内参与像素映射。不能把其他设备的相机使用方式套到 ARX5。
2. 先用保存的真实帧测试 `state / image / look / find`。SAM3 负责分割，三维位置还依赖几何。若有深度，核对与 RGB 的对齐、深度单位、空洞和多视角一致性。若只有 RGB，先验证官方多视角匹配或已知平面反投影，分别记录估计来源和置信条件。单张掩码不提供公制深度，桌面交点也不等于魔方中心。
3. 在桌面和魔方顶面分别选实测点，做 `to_pixel` 投影叠加、`to_world` 反投影与 `measure` 复核。用记录的多个腕姿态复测。官方指南以投影约 5–10 px 和厘米级反投影作为初检参考。放行依据是抓取余量、姿态误差及现场复核。无可信三维来源则只报告二维结果，拒绝下探。

### 4.3　逐调用保护

- 每次 `goto`、`gripper`、`home` 都由 Host 和驱动侧检查手臂标识及权限。首轮拒绝 `left`、`both`、默认 `home()`、自动复位和未验证的 `contact=True`。左侧状态仍要读取和监控。若驱动只能写双臂指令，先证明左侧通道可隔离。
- `gripper(arm, opening)` 中 1 表示打开，0 表示闭合。宽度与夹持状态由实际读数返回。`goto(..., grip=...)` 在运动开始时改变开度，放置应先确认到位和支撑，再单独松爪。
- `dry_run=True` 只约束这一次 `goto`。一个 Python 单元可连续调用多次，也可捕获异常。只读模式从进程和驱动层隔离写通道。超时、陈旧帧、滑脱、控制权丢失或停止信号触发后锁住后续写入，清空待执行动作。重连后重新观测，由现场复位许可。

## 5　用原生 Mode B 分机部署模型

**本轮交接状态**　27B-Real 已完成[双卡推理验收](../experiments/fast27_real/README.md)。原生客户端收到工具调用，随后 3 次请求均通过格式验证。DFlash2 提议 301 个 token，接受 135 个。已用仿真头部画面单独检查 SAM3 分割。全程未执行返回代码。两套服务使用独立端口。接手时以部署记录的实际端口为准，不要直接复用模板端口。网关会覆盖请求中的模型名，切换前检查网关返回的模型名、上游地址和 vLLM 的模型列表。

**复测方法**　在固定版 RUA 主仓库中运行。两种探针只解析输出，不进入工具执行或控制会话。官方网关存储请求和回复，请使用已授权的测试图。多视图可重复传入 `--image`。在独立终端设置实际端口和图片变量，先验证身份再发请求。

```bash
# 客户端，SSH 转发成功后，使用含 httpx 的解释器
python3 -B experiments/fast27_real/client.py --gateway-port "$GW_PORT" \
  --sam3-port "$SAM3_PORT" --image "$TEST_PNG"

# GPU 机，独占验收窗口，采集服务级统计增量
python3 -B experiments/fast27_real/probe.py --gateway-port "$GW_PORT" \
  --vllm-port "$VLLM_PORT" --sam3-port "$SAM3_PORT" --image "$TEST_PNG" --repeats 3
```

探针从固定版提取工具定义，使用单独的只读提示，观察模型是否返回格式有效的 `python` 调用。客户端 `request_ms` 含隧道往返。服务器端 `mean_http_ms` 是网关请求往返均值，`mean_engine_ms` 来自 vLLM 的请求耗时计数差。投机接受率按累计接受数除以累计提议数计算。重复输入可能命中缓存。单独报告预热、失败和并发干扰，不能用这些数值推断机器人任务成功率、加速倍数或整局耗时。

### 统一权重目录

在 Linux 端把已挂载的模型根目录设为 `RUA_MODEL_ROOT`，把独立保存的清单摘要设为 `RUA_MANIFEST_SHA256`。在 RUA 仓库根目录运行以下校验。清单每行包含 SHA-256、两个空格和相对路径。先与可信副本比对清单，再读取所有文件。首次迁移、权重版本变更或怀疑存储损坏时执行全量校验。

```bash
set -eu
source scripts/model_paths.sh
(
  cd "$RUA_MODEL_ROOT"
  printf '%s  SHA256SUMS\n' "${RUA_MANIFEST_SHA256:?}" | sha256sum -c -
  sha256sum -c SHA256SUMS
)
```

[路径脚本](../scripts/model_paths.sh)导出主模型、草稿、分割模型和 SPAR 路径。9B-SFT 配 9B DFlash，27B-Real 和 27B-RL 配 27B DFlash2。真机使用 `MODELS_27_REAL`，仿真使用 `MODELS_27_RL`。SAM3 代码随环境部署，权重由 `SAM3_CHECKPOINT_PATH` 指向。若需在内存盘预加载，将运行时变量指向校验后的临时副本。不要向模型目录写入日志、编译缓存或服务状态。继续在同一终端进入独立 Fast-RUA 根目录。

### 启动前检查

GPU 端使用独立可写的 Fast-RUA 副本和独立运行目录。检查本机软件版本、编译链、GPU 空闲量、双卡互联、磁盘、端口与运行中服务的归属。`harness/requirements.txt` 对应策略环境，vLLM 与 SAM3 使用各自验证过的解释器。`harness/scripts/sam3_service.sh` 会读取环境文件，先排除旧配置覆盖。

已有服务请跳至本节的**验收**和**控制端**步骤。以下片段供空闲主机独立启动推理和感知服务。**在 Linux GPU 主机使用 Bash 5 执行**，工作目录为独立 Fast-RUA 根目录。先在私有环境中填写 `PYTHON_BIN` 和 `SAM3_PYTHON`。若未使用上面的路径脚本，还需填写 `SAM3_CHECKPOINT_PATH`、`MODELS_9B`、`DRAFT_9B`、`MODELS_27_REAL` 和 `DRAFT_27`。`GPU_A` 和 `GPU_B` 由现场选择空闲卡号，`LOG_DIR` 为本轮新目录。每次只选一个 `PROFILE`。Mac 自带的旧版 Bash 在 `SPEC_METHOD=none` 下可能因空数组报 `EXTRA_ARGS[@]: unbound variable`，服务命令留在 Linux 主机运行。

```bash
set -eu
umask 077
: "${GPU_A:?}" "${PROFILE:?}" "${LOG_DIR:?}"
: "${PYTHON_BIN:?}" "${SAM3_PYTHON:?}" "${SAM3_CHECKPOINT_PATH:?}"
test -x "$PYTHON_BIN" && test -x "$SAM3_PYTHON" || exit 2
test -s "$SAM3_CHECKPOINT_PATH"
export PYTHON_BIN SAM3_PYTHON SAM3_CHECKPOINT_PATH LOG_DIR
export HOST=127.0.0.1 GW_HOST=127.0.0.1
export VLLM_PORT="${VLLM_PORT:-18080}" GW_PORT="${GW_PORT:-48710}" SAM3_PORT="${SAM3_PORT:-18300}"
export START_SAM3=1 SAM3_GPU="$GPU_A" ENABLE_THINKING=false
export TEMPERATURE=0.35 TOP_P=0.9 MAX_NUM_SEQS=2 MAX_MODEL_LEN=65536
export NUM_SPECULATIVE_TOKENS=7
case "$PROFILE" in
  9b-check|9b-dflash)
    export MODEL_PATH="${MODELS_9B:?}" SERVED_NAME=fast-rua-9b-sft
    export VLLM_GPUS="$GPU_A" TP_SIZE=1 SPEC_METHOD=none DRAFT_MODEL=""
    if [ "$PROFILE" = 9b-dflash ]; then
      export SPEC_METHOD=dflash DRAFT_MODEL="${DRAFT_9B:?}"
    fi ;;
  27b-real)
    : "${GPU_B:?}"
    test "$GPU_A" != "$GPU_B"
    export MODEL_PATH="${MODELS_27_REAL:?}" SERVED_NAME=fast-rua-27b-real
    export VLLM_GPUS="$GPU_A,$GPU_B" TP_SIZE=2
    export SPEC_METHOD=dflash DRAFT_MODEL="${DRAFT_27:?}" GPU_MEM_UTIL=0.80 ;;
  *) exit 2 ;;
esac
test -s "$MODEL_PATH/config.json"
if [ "$SPEC_METHOD" = dflash ]; then test -s "$DRAFT_MODEL/config.json"; fi
bash examples/eval/start_eval_server.sh
```

**验收**　在 GPU 主机第二个终端填入本次服务的三个端口，依次检查 `http://127.0.0.1:$VLLM_PORT/v1/models`、`http://127.0.0.1:$GW_PORT/`、`http://127.0.0.1:$SAM3_PORT/health`。网关 GET 只表明进程响应。用存档图片通过原生 Gateway 与工具定义做一次多模态请求，在隔离内核和假 Host 中检查工具名、参数和返回，另做一次 SAM3 实际分割。加速组对照请求前后 vLLM 统计，核实草稿提议有增长，记录接受量及接受率。只看到模型名或端口通不能算加速成功。

**控制端**　在实际运行 Session 的 Linux 主机建立隧道。项目 Mac 上建立的回环端口只对该 Mac 生效。以下模板要求该 Linux 主机能通过自己的授权 SSH 身份访问 GPU 主机。

```bash
REMOTE_HOST="${GPU_SSH:?}" REMOTE_PORT="${GPU_SSH_PORT:-22}" \
GW_PORT="${GW_PORT:?}" SAM3_PORT="${SAM3_PORT:?}" bash examples/eval/connect_remote_server.sh
```

在同一控制机的另一个隔离终端填入转发端口，设 `RUA_HARNESS_API_BASE=http://127.0.0.1:$GW_PORT/v1`、`RUA_HARNESS_SAM3_URL=http://127.0.0.1:$SAM3_PORT` 和匹配本轮 `SERVED_NAME` 的 `RUA_HARNESS_MODEL`。`Settings` 选择 `api=openai`、`responses=false`、`stream=false`，本地兼容服务只用占位 key。清空 `api_key_file` 并检查同名环境变量，避免误读个人凭据。检查 `PYTHONPATH` 指向新副本的 `harness/src`。禁止指向旧策略服务。

**换模型**　结束当前会话，确认没有待执行动作，保存记录，核对服务 PID 和端口。上游启动器退出时不要假设独立的 SAM3 一定随之退出。只处理自己启动的进程。如需复用同一健康 SAM3，重新核对设备、权重和端口后设 `START_SAM3=0`。重启模型和网关，更换日志目录并重建会话。遇到显存不足先调整容量或分机，保留实际参数，禁止抢占其他服务。

## 6　逐级验收与回退

| 阶段 | 验收证据 | 未通过怎么做 |
|---|---|---|
| A 离线 | 固定 SHA，检查器通过。用假控制器覆盖左侧写入、默认 home、混合调用、过期帧、异常、超时及退出。确认检查和回放模式硬件写入次数为 0。 | 修改适配器，重跑用例。 |
| B 现场只读 | 现场确认 SDK 初始化无使能、复位或写入。记录状态、三视图、TCP 投影、实测误差、坐标方向和时序。 | 读取已有日志或采集服务，补标定，不发送命令。 |
| C 两模型无执行联调 | 使用同一真实观测各跑一次，记录模型 ID、工具调用、拟议轨迹、限位检查和拒绝原因。对照两模型的首轮和后续工具反馈。 | 按可用资源分别记录，不能用单模型结果代替配对。无可靠三维结果或写入隔离失败时停在此阶段。 |
| D 现场许可后的分段试验 | 按现场规程逐段验证右臂自由空间方向、空爪、无接触接近，再进行有人监护的抓取、离桌、横移、放稳和撤回。两模型分别通过无执行联调后才进入各自实动。 | 任一异常按已验证的停止流程处理，不自动回零、松爪、重试或切模型。 |

现场负责人在试动前确认设备身份、工作区、限速限力、两臂与桌面碰撞检查、夹持中断处置和独立急停。软件中断或 SSH 断开不能替代独立停止手段。现场制度与设备手册决定实际放行条件，参考 [OSHA 机器人系统风险与防护说明](https://www.osha.gov/otm/section-4-safety-hazards/chapter-4)。

建议首轮按同一批实测起点配对，分别检查抓稳、离桌、搬运、支撑、释放和撤离。成功要求物体确实离桌、向右平移、在目标附近直立放稳、手爪撤离且左侧未动。报告魔方中心真实位移、垂直于目标方向的偏差、最终平面误差和测量不确定度。可先用平面误差 ≤10 mm、松手后稳定 1 s 作为建议评分口径，由现场在首局前确认。目标容差不充当运动安全限值。

每局记录观测采集、模型请求与返回、各工具起止、控制下发与到位、反馈、物体稳定和撤爪时刻。端到端用同一时钟从首个任务观测到放稳且撤爪完成，两者取较晚者。包含模型、网络、感知、工具调用、执行和反馈。不加录像编码、回放或渲染时间。嵌套执行不重复相加。分列冷启动、热态、成功局、失败局、人工中止与基础设施错误。

### 项目 Mac 回传模板

```text
代码版本 / 适配补丁 / 主模型 revision / 草稿 revision / 标定版本
服务配置与草稿统计 / 首次有效工具调用 / SAM3 实测
相机与时间差 / 公共坐标和右移方向 / TCP 与已知点误差
两模型当前阶段 / 只读写入计数 / 左侧变化 / 停止验证
起点编号 / 结果 / 抬升 / 右移 / 落点误差 / 稳定时间
轮数 / 每轮模型时间 / 感知与工具时间 / 机械臂等待 / 端到端
异常和回退 / 录像、时间线与日志位置 / 待确认事项
```

**本次交接已验证的范围**　固定版源码可从离线包还原，官方服务脚本已过 Bash 语法检查，内存代理与两套坐标的数值对照已通过。27B-Real 已通过服务验收，方法见第 5 节。仍需完成现场控制机联调，并核对真实画面、停止能力与实际动作。
