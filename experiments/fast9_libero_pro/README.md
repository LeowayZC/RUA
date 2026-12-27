# Fast-RUA 9B 在 LIBERO-PRO 上的投机解码复测

比较同一个 Fast-RUA-9B-SFT 的普通 vLLM 和 DFlash v1 部署。27B-RL + DFlash2 仅作为另一套系统的参照。沿用[配对清单](../async_libero_pro/manifest.csv)的顺序，80 个任务与扰动组合，每项取初态 20、21、22。保留所有失败和首次编译造成的延迟，环境成功率按有效局计算。完整报告分别统计全部配对与双方都成功的配对。

## 复测条件

- Fast-RUA 固定为 `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1`，PyRUA-Lean 固定为 `fbabc0e341b0aad39cde12dd5c49e34a112846b3`，后者未参与此次推理。每局核对上游提交、工作树和对应 27B 初始关节状态。任务接口、提示词、控制预算与成功判据不变。
- 使用 [Fast-RUA 官方部署指南](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/docs/real_robot_adaptation.md) 的可选 9B 加速配置。论文没有披露完整 9B 服务参数。草稿为 [z-lab/Qwen3.5-9B-DFlash](https://huggingface.co/z-lab/Qwen3.5-9B-DFlash/tree/5fc3b3d474760f18c516db87d84c37edbfd3ede6)，block size 16，每次提议 7 个 token。启动脚本检查配置和权重摘要。
- 两路 9B 分别使用一张 RTX PRO 5000 72 GB、独立 SAM3 和 vLLM 0.31.0，TP=1、BF16、关闭 thinking。沿用原 LIBERO-PRO 采样参数 temperature 1.0 和 top_p 0.95。对每个 key 和从 1 开始的轮次，将 `key:turn` 的 SHA-256 前 8 位十六进制转成采样种子。同一采样种子仍可能产生不同动作。
- 在仓库根目录设置本地 `MODEL_PATH`、`DRAFT_MODEL` 和单卡 `CUDA_VISIBLE_DEVICES`，运行 `bash experiments/fast9_libero_pro/serve.sh`。客户端按清单为每一项调用上游 `examples/eval/eval_libero.sh` 的 single 模式。模型服务、仿真依赖、轨迹采集和计时代理需单独准备。服务启动脚本不执行评测。

使用统一权重目录时，设置绝对路径 `RUA_MODEL_ROOT` 并[核对清单](../../docs/fast_rua_arx5.md#统一权重目录)。启动脚本会优先从该目录读取 `Fast-RUA-9B-SFT` 和 `Qwen3.5-9B-DFlash`，覆盖已有的 `MODEL_PATH` 和 `DRAFT_MODEL`。需要指定独立路径时，先取消设置 `RUA_MODEL_ROOT`。

## 两张卡并行续跑

普通 9B 在第 171 局结束后停止，保留 113 次成功和 58 次失败。加速版切换前完成 84 局，原始记录仍在，剩余 156 局分给两个独立的单卡模型副本。每个副本有自己的 SAM3、推理服务和计时代理。两路都使用 TP=1，每张卡串行执行各自领取的局。仅对比相同任务和初态。并发提高批量评测吞吐量，单局耗时仍按下文计算。

先结束旧队列当前局，核对已完成的 key 与轨迹、计时、结果文件一一对应。两个进程共享相同的清单、结果目录和新建的领取目录。每个进程循环调用 [claim_next](claims.py)，用独占创建文件分配任务。传入清单中的 key 序列、两个目录的 Path 和独立设备编号。领取后再启动上游单局评测，结果通过临时文件原子替换写入。已经领取但缺少结果的任务需要核查现场，不能计为失败或重复下发。结束时检查原有记录与新增 key 的并集恰好等于清单，两者交集为空。核对各局的初态、步数、草稿提议、请求计时和视频帧数。

## 整局时间

从初始观测已交给 agent 的 start 事件到最后一次工具返回或最后一次模型回复。每轮取外层事件时间差，扣除外层工具累计的 physics_s 和 observation_s，再加控制步数除以 20。该口径以控制周期替换模拟器计算时间，排除初始化、画面生成、离线录像与编码。数据来自仿真，不表示真机实测。

- model_s 为外层代理到模型服务并收齐回复的时间。tool_s 为工具耗时扣除仿真物理与画面生成后的部分，包含 Python、SAM3 等。内部 robot 调用已含在外层工具里。
- feedback_overhead_s 为其余时间，包含消息处理、反馈、序列化和计时代理开销。无法从这些日志独立分离纯反馈延迟。action_s 为控制时长。四项之和为 total_s。
- 同步 Fast-RUA 可以直接相加。异步系统需按并发后的实际等待加控制执行计时，不能再叠加完整推理。历史 AsyncRUA 的官方逻辑时钟不含完整外层开销，单独报告。
- 录像使用 20 Hz 双视角状态回放，推理及工具反馈等待按轮集中在该轮动作前，工具在轮内的具体时刻为近似。每局核验初态与解码帧数，最后一帧用于显示终态。

## 离线复核

在私有分析目录中设置 `SCRIPTS` 指向本目录。每个运行根目录提供含 key 列的 manifest.csv、records 下的逐局 JSON、times 下的逐请求 JSONL 和每局 episode 目录下的 events.jsonl、cells.jsonl。key 格式为 `fast-{suite}_t{task}-s{trial}`。汇总仅依赖标准库。

```bash
python3 "$SCRIPTS/rua_clock.py" "$PLAIN9" report9
python3 "$SCRIPTS/rua_clock.py" "$FAST27" report27 --final
python3 "$SCRIPTS/rua_clock.py" "$DRAFT9" report --dflash --final
python3 "$SCRIPTS/paired_report.py" --expected-plain 171
python3 -m unittest discover -s "$SCRIPTS"
```

去掉 `--final` 可复核已有局。输出为 turns.csv、episodes.csv 和配对结果 comparison.json。显式指定普通版的 171 局只放宽这一组的数量校验。加速版与 27B 仍须完整配对 240 局。基础设施异常、步数不连续、计数不对和启用 DFlash 却没有草稿提议均拒绝进入完整汇总。

## 首次联调

初态 20 的 libero_object_object_t9 在两路 9B 都成功，均调用 6 次。普通版累计模型 10.376 秒，整局 18.582 秒，149 步。DFlash 版累计模型 6.144 秒，整局 14.778 秒，157 步，接受 481/1260 个草稿 token。单局不能推断全量提速。27B 历史 240 局按新口径核验通过，共 2,340 轮，成功 202 局，含失败的平均整局时间 25.855 秒。
