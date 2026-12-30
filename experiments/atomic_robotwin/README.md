# RoboTwin 双臂原子技能 · 开发集 B

后续扩展见[推移、拉移、定向旋转与摇晃](EASY4.md)，以及[倾倒、扫码、接取、舀取和浸入](TOOLS5.md)。

本轮验证固定动作、可复用初态和模型接口。后续已完成[五模型 270 局评测](MODELS.md)。自定义的判分和布局不能与 RoboTwin 官方整任务成功率直接比较。

## 判分与录像

每类 3 个布局或目标 × 3 个通过固定脚本的种子。250 Hz 逐物理步判定，30 秒内首次满足连续 125 步计成功，超时后的事件无效。控制器可能在当前动作结束时才返回。窗口内目标位置相对末帧偏移不超过 10 mm，开门改用开度差不超过 5 个百分点。录像使用独立全景及双腕 RGB，25 fps，一倍仿真时间，末帧停留 1 秒。下表是每类单独重录的示例，时间包含稳定窗口，不含预抓、渲染、模型推理。规划器重跑可能产生不同的动作时长。

|技能与原任务|初态和布局|判分要点|示例首次通过|
|---|---|---|---:|
|Pick · pick_dual_bottles|左瓶、右瓶、近处左瓶|指定夹爪双指接触目标，离桌且较初始抬高至少 50 mm|5.36 s|
|Place · place_empty_cup|已持杯，杯垫居中、左偏、右偏|受杯垫支撑，脱离手指，开爪 ≥80%，水平偏差 ≤25 mm，高差 <15 mm，倾角 ≤15°|2.89 s|
|Open · open_microwave|三种炉体位置，初始开度 ≤10%|发生夹指接触，开度 ≥70%，机身位移 ≤10 mm|21.23 s|
|Press · click_bell|左、右、远右，在静态铃上加 14 mm 行程的弹簧按钮|接触中下压跨过 80%，脱离并回弹至 ≤10%|4.70 s|
|Handover · handover_block|已持块，左交右、右交左、左侧偏置|先同时夹住，再由接收侧独立持有，高于 0.86 m，全程不落桌|6.07 s|
|Strike · beat_block_hammer|已持锤，左、右和左后目标|保持夹持，接触前锤头向下 ≥0.06 m/s，45 mm 内有效法向冲量 ≥0.0001 N·s，再抬离至 0.81 m 以上|2.86 s|

- 预抓通过真实控制序列执行，保存并在各模型前重放。录制和判分从原子动作开始。三种 Open 都用微波炉，笔记本预试未满足开度标准。Pick 左右目标共用场景但指令和判分对象不同。
- 每个布局从 100000 递增选前三个通过者。除下述情况均为 100000/1/2。Open 0 和 1 为 100000/2/5，Open 2 为 100000/1/3，Strike 2 为 100002/5/6。开发筛选共 65 个候选，7 次开门未按时过判分，4 次击打规划失败。保留的 54 个用例全部通过脚本，不能据此估计随机场景成功率。
- 每例重算轨迹，删除一项必要证据应失败。两次独立重置后各静置 250 步，均无误判。核对初始物体状态、关节状态、关节系统根位姿和指令。54 个用例标识互异。两个适配器逐例在同一场景读取三路 RGB 和双臂状态，54 个标识均与复核清单一致。摘要用于排查起点差异，不覆盖全部物理引擎内部状态。

## 复现

在有 RoboTwin 2、资产、可用 Vulkan 及双臂 cuRobo 的独立环境运行。使用 Python 3.10、SAPIEN 3.0.0b1、mplib 0.2.1、Torch 2.7.1 + cu128，针对运行环境重新编译 cuRobo 扩展，并在副本中修正双臂 YAML 的 URDF 路径。使用 ALOHA-AgileX、demo_clean、default 光栅着色器、头部与左右腕 D435 RGB 320×240，关闭深度和域随机化。录像另需 imageio、FFmpeg、Pillow 和 DejaVu Sans Bold。RoboTwin 副本不含 Git 信息，以下为可比对的文件 SHA-256。

```text
b60f2c8f47a60dc9b4264956d91374820aae912d4fe9445ee2245a037fb5ed48  envs/_base_task.py
f1012345542483f4cfbac64880a266b7ee0d4a64362d5ec6fd6985ed9c34b564  envs/robot/planner.py
3acfcd508078a51e3a48fd7e2f6e61c1b9a6ced0cc44dedd149b55114248e2ab  env_cfg/task_config/demo_clean.yml
```

从仓库根设定绝对路径。ROBOTWIN_ROOT 指向运行副本，RUN 指向新的私有输出目录。多进程应分配互不重叠的布局。首次校验前不设置 RT_PRESETS。重置复核可关闭 IK 规划器初始化，仅执行已存关节序列，策略执行仍需完整控制器。

```bash
export B="$PWD/experiments/atomic_robotwin"
export PYTHONPATH="$B:$ROBOTWIN_ROOT:$PWD/Fast-RUA/harness/src:$PYTHONPATH"
cd "$ROBOTWIN_ROOT"
unset RT_PRESETS
python "$B/grid.py" "$RUN/grid"
python "$B/verify_rt.py" "$RUN/grid"
export RT_PRESETS="$RUN/grid"
python "$B/reference.py" "$RUN/demo"
# 配置好下面两个上游客户端的 Python 依赖和导入路径后执行
python "$B/probe_views.py"
```

保留整个初态目录。重新生成时先检查 .list 和 cases.json。缺少默认示例种子时可直接调用 reference.test 指定合格种子。固定脚本仅用于初态资格检查和演示，模型接口不接收脚本后续轨迹或判分真值。

## 五模型短测

同一 Pick 0、seed 100000、左瓶。两张 RTX PRO 5000 上轮换 vLLM 0.31.0、BF16、单序列、上下文上限 65536、seed 0、未用推测解码。27B 用 TP=2，其余 TP=1。两套接口的动作粒度不同，只验证模型回复能够推进仿真。未测正式模型耗时和任务成功率。

|模型|限制轮数|原生动作调用|物理步|
|---|---:|---:|---:|
|Fast-RUA-27B-SFT|4|20|3117|
|Fast-RUA-9B-SFT|4|29|4374|
|SPAR-9B-RL-LIBERO-Fast|3|3|552|
|SPAR-9B-CoSFT|3|3|556|
|SPAR-9B-CPT|3|3|295|

五路均达到短测轮数上限，均未完成抓起。服务未就绪时的一次连接失败在就绪后重试，不作为动作失败。完整评测前应冻结预算和服务配置，另设未用于开发的留出集。

- Fast-RUA 固定于 `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1`。配置 SAM3 和上游服务，仿真进程使用独立 SOCKET、TRACE、VARIANT 并执行 `python "$B/rt_fast.py"`。客户端在 Fast-RUA 根目录设置 API_BASE、MODEL 后执行 `MODE=single TASK=pick_dual_bottles SEED=100000 TASK_CONFIG=demo_clean MAX_TURNS=4 bash examples/eval/eval_robotwin.sh --sim-socket "$SOCKET"`。每局使用新轨迹路径。
- SPAR 源版本 `2a12a9b7041ec53b7ace11a1a557125be88ee02065801d60ce0c1497245883fd`，eval_robotwin2.py SHA-256 为 `3dd4d264e4a380624e796e795fa6bed146aa72c65c9dfb4928ba13251649f168`。将其和依赖加入 PYTHONPATH。使用原生同步动作客户端、双臂 schema 和 TCP 转换，执行 `python "$B/rt_spar.py" "$MODEL" "$PORT" "$RUN/$MODEL" --skill Pick --variant 0 --seed 100000 --turns 3`。策略使用 RGB 和本体状态，温度 0，最大输出 192 tokens。
