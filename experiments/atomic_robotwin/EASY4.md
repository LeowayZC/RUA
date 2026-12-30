# RoboTwin · 推移、拉移、定向旋转与摇晃

在[无仿真时限复评](UNLIMITED.md)的五个冻结检查点上新增四项原子动作。使用双 RTX PRO 5000，BF16，无推测解码，Fast 27B SFT 用双卡，其余模型用单卡。Fast 40 轮、SPAR 45 轮，保留原生动作步数限制。只在预持用例沿用 Fast 初始驱动目标修复。所有模型按相同的任务文字和重放初态运行，用三路 RGB 与各自原生状态输入。独立判分器在每个 4 ms 物理步读取真值，模型不可见。

## 场景与成功条件

复用原生任务标识选择环境初始化与控制步数。前三项使用自建刚体场景，摇晃使用原任务瓶子。这四项均使用独立的任务文字和判分规则，成绩仅适用于本开发集。

|技能|控制模板|变体|判分|
|---|---|---|---|
|Push 推移|move_playingcard_away|直推 90、125 mm，斜推 50 × 90 mm|空爪开始，手指接触推动，不得对夹|
|Pull 拉移|move_stapler_pad|直拉 100 mm，向左右斜拉 45 × 90 mm|从桌面已夹稳的方块开始，双指对夹产生有效牵引|
|Rotate 定向旋转|rotate_qrcode|俯视顺时针 45°、逆时针 45° 和 90°|预持长方体，累计有符号偏航角误差 ≤10°，中心偏移始终 ≤30 mm|
|Shake 摇晃|shake_bottle|横向、前后、上下|预持瓶子，沿指定轴达成连续四个交替行程，每个至少 60 mm|

- 推拉沿目标方向的净移动 ≥60 mm，其中有效接触或牵引净行程 ≥50 mm。垂直偏差 ≤6 mm，终点有桌面支撑且平面误差 ≤20 mm。对夹要求同一夹爪两指接触法向点积小于 −0.5。画面 Grip 表示双指接触，单看 Grip 无法区分同侧接触与对夹。
- 推拉和旋转要求物体保持直立，竖轴投影 ≥0.95，达标后稳定 0.5 秒，窗口位置距末帧 ≤10 mm。旋转与摇晃禁止触桌或连续超过 5 个物理步失去双指接触。摇晃第 4 程达标即通过。
- 不把抓取过程算进预持技能。本轮未测扫码板识别和勾住拉环。蓝色目标区只有视觉标记，无碰撞。

## 固定脚本验收

每个变体按种子从 100000 起递增，取前三个脚本可解的初态。共取 45 个不同的技能、变体、种子组合，保留 36 个。拉移有 4 个未达标，摇晃有 3 个初始不稳定和 2 个动作规划失败。36 个保留用例在独立重置后再次执行均通过，两次静置各 250 步均未误判。逐例复算后移除必要证据或反转角度均未通过。两套客户端逐例检验三路图像形状、非空状态及用例标识，27 个预持用例额外执行 Fast 等待验证。

|技能|变体 0|变体 1|变体 2|
|---|---|---|---|
|Push|0,1,2|0,1,2|0,1,2|
|Pull|0,1,2|0,1,4|0,3,4|
|Rotate|0,1,2|0,1,2|0,1,2|
|Shake|0,1,3|1,3,4|1,3,4|

表内为相对 100000 的偏移。清单 SHA-256 为 `2194edb6ad4121c65faea58dda3681eeaa9caf286daa2fd75b5d6c5782c6d755`。规划器重跑可能出现差异，正式配对需使用同一份预抓控制记录和清单。初态摘要不能代表全部物理引擎内部状态。

## 复现

按[场景说明](README.md)和[模型说明](MODELS.md)准备环境，设 B 为本目录绝对路径，W 为全新实验目录。仿真相关命令在隔离的 RoboTwin 根目录执行。所有进程均导出 RUA_EASY4，默认仍是原六项任务。

```bash
set -eu
export W B RUA_EASY4=1
export PYTHONPATH="$B:${PYTHONPATH:-}"
mkdir -p "$W/grid" "$W/batch"
unset RT_PRESETS
python "$B/easy_grid.py" grid Push{0,1,2} Pull{0,1,2} Rotate{0,1,2} Shake{0,1,2}
python "$B/easy_verify.py" Push Pull Rotate Shake
python "$B/easy_views.py" $(cat "$W"/grid/*.list) >"$W/views.log"
(cd "$W" && python "$B/easy_manifest.py")
export RUN_ROOT="$W/batch" RT_PRESETS="$W/grid"
export CASE_SHA=$(cat "$W/batch/manifest.sha")
```

按[复评启动方式](UNLIMITED.md)配置客户端。将启动脚本里启用预持修复的任务分支改为 `move_stapler_pad|rotate_qrcode|shake_bottle`，推移从空爪开始。依次在各自的进程和解释器执行以下入口。报告在仿真端完成审计后生成。

```bash
python "$B/unlimited270.py" capture270
python "$B/unlimited270.py" queue270 "$LABEL" "$PORT"
python "$B/unlimited270.py" audit270 "$RUN_ROOT" --full
python "$B/easy_report.py" "$RUN_ROOT"
```

正式计划共 180 局。每类每模型分母为 9。单次耗时按所有有效模型请求加权，包含失败局，排除预热、工具、仿真和录制。轮数按局平均。视频为仿真时间 1×，推理等待单独按请求记录。脚本验收不能用于估计模型成功率。
