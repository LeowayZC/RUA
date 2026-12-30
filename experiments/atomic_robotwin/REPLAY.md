# RoboTwin 六类原子技能的五路回放

基于主仓库 `d8ee5a3888fc5f0342af1e5680e0bd77e7e4ed1d` 的[无仿真时限复评](UNLIMITED.md)。复用原有检查点、基线提交和原始记录，未重新推理或调整判分。每类人工选一个有成功、有失败且五路都完成动作记录的初态，便于看清行为差异。选例不代表整套成绩。

|用例|布局|seed|五路请求数|帧数|时长（秒）|成功模型|
|---|---:|---:|---:|---:|---:|---|
|Pick|0|100000|105|2542|101.68|Fast 27B、Fast 9B、RL-Fast、CoSFT|
|Place|0|100001|147|2598|103.92|Fast 27B、Fast 9B|
|Open|1|100005|187|10763|430.52|CoSFT|
|Press|1|100001|71|2316|92.64|Fast 27B、Fast 9B、RL-Fast、CoSFT|
|Handover|0|100002|187|8584|343.36|RL-Fast|
|Strike|2|100002|138|8591|343.64|RL-Fast、CoSFT|

## 时间与画面

五路均从首个模型请求开始。在对应的物理位置插入实测推理等待，保留连续请求，使用 250 Hz 的物理步数计算动作执行时间。同一时刻完成的请求与动作按记录顺序衔接。片长按最长一路向上取整到帧，再保留一秒末帧。使用 1920 × 1296、25 fps、H.264。选择全景视角，腕部画面保留在原片。

- SPAR 采用 wire 的请求步号，和 calls 的动作起止步逐轮比对。
- Fast 按日志目录的上海本地时间、相对请求时间与录像时钟确定请求所在的静止间隙。每局要求存在统一的时钟偏移能容纳全部请求，逐轮与控制步数有无变化交叉校验。请求时长保留原有 0.01 秒分辨率，画面以 40 ms 为一帧。该转换适用于已选取的完整单次请求记录，不适用于自动重试或缺失时钟的录像。
- 动作指标来自物理轨迹和原判分器。总时长按请求加物理执行计算。不计服务启动、工具额外处理、渲染、编码或队列等待。工具列表按轮展示，无法据此确定工具内部每一项的独立耗时。
- 对比页相对引用同目录视频。点击模型跳至其结束前 6 秒，点击轮次可跳至请求开始。

## 复现

从原评测目录读取完整录像、轨迹、校验记录和控制日志。B 指向本实验脚本目录，SOURCE 为复评目录，WORK 和 OUT 为独立的临时目录与成片目录。环境需要 Pillow、imageio-ffmpeg、FFmpeg 和支持中文的字体。原始日志及含图文件仅在私有工作区保存。

```bash
mkdir -p "$WORK" "$OUT"
python "$B/paired_replay.py" "$SOURCE" "$WORK"
for key in Pick_0_100000 Place_0_100001 Open_1_100005 Press_1_100001 Handover_0_100002 Strike_2_100002; do
  for model in f27 f9 rl cos cpt; do
    src="$SOURCE/$model/$key"
    attempt=$(python -c 'import json,sys;print(json.load(open(sys.argv[1]))["attempt"])' "$src/result.json")
    ffmpeg -nostdin -v error -xerror -i "$src/$attempt/demo.mp4" \
      -vf 'crop=640:480:0:40,scale=608:456:flags=lanczos' -an \
      -c:v libx264 -crf 14 -preset fast -movflags +faststart "$WORK/$key-$model.mp4"
  done
done
CJK_FONT="$FONT" python "$B/render_replay.py" "$WORK" "$OUT"
python "$B/replay_report.py" "$WORK" "$OUT"
```

检查原片、结果和轨迹摘要，核对指令、预抓控制序列、初始物理状态和用例标识，逐步重算判分。复核全部 30 个源片与 6 个成片，浏览器验证每个模型的播放定位、逐轮跳转及默认倍速。
