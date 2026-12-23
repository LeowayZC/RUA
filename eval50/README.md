# RUA-Sharpa 首轮 harness 对比方案

这是预先选定的评测清单，没有模型跑分。假设“50% 通用任务”指标准 LIBERO 四套任务和 RoboDojo 五类核心任务各抽一半。若特指 RoboDojo 的 Generalization 类，仅取该层 6 个任务及其随机版本，五轮为 60 条，单独标注范围。

## 本周后端方案

三个实验组统一用 ChatGPT 账号登录的 Codex CLI，默认模型为 `gpt-6.3-astra`，推理强度为 `high`，暂不使用 Qwen 或 OpenAI API Key。已提供[独立桥接程序和验证说明](../codex_bridge/README.md)，通过客户端回放和 CLI 图像检查，具体运行情况需另行记录。官方 [Codex 登录说明](https://learn.chatgpt.com/docs/auth) 和 [非交互执行说明](https://learn.chatgpt.com/docs/non-interactive-mode) 描述了登录与复用本地凭据的方式。除非另有授权，账号仅在本人可信机器上使用。仿真端无需接触登录凭据。

1. 先做离线双轮回放。为两个 harness 各准备一条带图观测和一次模拟工具反馈。由外部适配器将原有上下文按序传给本地 `codex exec`，附加图像并保存文本回复及 JSONL 事件。解析为对应的原生调用格式，交回 harness 处理。图文绑定、参数、工具结果和结束信号都要核对。仅凭 HTTP 端点配置无法复用 ChatGPT 账号。
2. 每个决策轮启动独立的 `--ephemeral` 调用，避免重复保留两份历史。统一模型、推理强度、CLI 版本及格式转换规则。使用空工作目录和只读沙箱，检查事件，出现计划外命令、文件读取或网络工具就标记为协议异常。只读沙箱本身不能阻止读取文件。禁止让 Codex 看到评测器、答案和其他试验记录。由原 harness 在仿真中执行机器人动作。
3. 两个基线各跑一个 LIBERO 和一个 RoboDojo 调试任务，共 4 条。先确认可执行率、实际耗时和账号额度消耗，再决定扩到一轮或多轮。任务清单不变。遇限额暂停并保留进度，标为基础设施中断。不要按 API 单价估算订阅费用，记录 CLI 调用次数、可见 token、耗时和额度变化，无法观测的字段留空。

结果应标注为同一 Codex 客户端下的系统对比。CLI 有自身指令和运行逻辑，单次 CLI 调用可能包含多次模型交互。不能据此报告裸模型表现或声称复现原论文分数。

## 固定评测集

| 分层 | 正式任务（LIBERO 为从 0 开始的编号） | 可选调试任务，不计分 |
|---|---|---|
| libero_spatial | 0、2、4、6、9 | 7 |
| libero_object | 3、4、5、8、9 | 6 |
| libero_goal | 0、1、5、6、8 | 9 |
| libero_10 | 1、2、6、7、9 | 3 |
| Generalization | pour_liquid_into_cup、push_T、sort_nesting_dolls_by_size、stack_blocks、stack_bowls、store_laptop_and_headphones | make_toast |
| Memory | press_by_number、swap_T、swap_blocks | match_and_pick_from_conveyor |
| Precision | build_tower、deposit_coin、fasten_screws、insert_tubes | play_Xylophone |
| Long-Horizon | fill_egg_holder、fill_pen_holder、make_kong、play_tic_tac_toe | play_stacking_toy |
| Open | align_blocks、general_pickup、pour_by_language、solve_equation | pick_from_conveyor_by_image |

每轮 20 个 LIBERO 任务和 21 个 RoboDojo 基础任务。RoboDojo 的 6 个 Generalization 任务配对保留标准和 _random 版本，故每轮有 27 个 RoboDojo 配置。调试只用右列或其他未入选任务，正式集不用于挑选自研方案或修改 prompt。

| 范围 | LIBERO 初态 | RoboDojo 布局集 2 的 layout ID | 每组 | 三组共计 |
|---|---|---|---:|---:|
| 快速覆盖 | 40 | 0 | 47 | 141 |
| 三轮累计 | 40、41、43 | 0–2 | 141 | 423 |
| 五轮累计 | 40、41、43、44、46 | 0–4 | 235 | 705 |

正式集对应 [PyRUA-Coder 评测协议](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/Coder/eval/README.md)的半数任务。清单按 wave 排序，取前 N 轮时，两个方案各自的 LIBERO 列表取前 20N 行，RoboDojo 取前 27N 行。对三组同时追加相同轮次，每个配置和初态只计一次。先固定比较方案与停止规则，不能因一组输赢选择是否追加。单轮适合检查运行和粗筛。

## 清单使用

- manifest.csv 是共同索引。每条试验按 benchmark、config、seed、layout_id 配对。LIBERO 的 seed 指初态编号，RoboDojo 的 seed 指布局集。不要把模型采样种子混到这两个字段中。
- fast/ 下为两个批处理输入。在 [Fast-RUA](https://github.com/roboterax/Fast-RUA) 中，分别复制成 harness/logs/ 下两个不同 RUN_NAME 对应的 .todo 文件，选择 MODE=batch。参见 [LIBERO 脚本](https://github.com/roboterax/Fast-RUA/blob/main/examples/eval/eval_libero.sh) 和 [RoboDojo 脚本](https://github.com/roboterax/Fast-RUA/blob/main/examples/eval/eval_robodojo.sh)。先验证 [layout 选择补丁](https://github.com/roboterax/Fast-RUA/blob/main/harness/scripts/patches/robodojo-layout-ids.patch) 生效，实际加载 ID 必须与清单一致。LIBERO 脚本的默认生成逻辑引用 P.tasks()，所查 [protocol.py](https://github.com/roboterax/Fast-RUA/blob/main/harness/src/rua_harness/benches/libero/protocol.py) 定义的是 test_tasks() 且枚举的是 PRO 变体，因此用预填清单。
- pyrua/ 下为 [Coder 分支](https://github.com/DAGroup-PKU/PyRUA-Lean/tree/Coder)的两份 TSV。在隔离评测副本中让 [eval/run.py](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/Coder/eval/run.py) 读取对应的 eval/protocols/<bench>.tsv，保留原始协议用于核查。不要直接对完整协议使用 --every 2。自研组复用 manifest.csv。
- 清单来自 [LIBERO 原协议](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/Coder/eval/protocols/libero.tsv) 和 [RoboDojo 原协议](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/Coder/eval/protocols/robodojo.tsv)。用 [RoboDojo 官方分类](https://robodojo-benchmark.com/doc/sim-tasks/) 中的五个核心类别，不含 DLC。按上表分层顺序连续抽样，每层原序为 0–9 或官网任务列表顺序。初值 20261222，每次更新 s=(1664525×s+1013904223) mod 2^32，Fisher–Yates 从 i=n−1 至 1，交换位置 i 和 floor((i+1)×s/2^32)，取前半，下一项作调试候选。

## 跑前检查

1. 一台 Linux NVIDIA 机器先跑一个 LIBERO、一个 RoboDojo，再跑同一初态的双基线对照。记录代码提交、资产、模拟器、SAM3 权重、可见的模型标识和 CLI 版本。PyRUA 的 [安装说明](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/Coder/install/README.md) 指定 RoboDojo cb2a37d，Fast 的布局补丁注明 09bd5f5。优先统一模拟器及资产，用加载的布局文件和重置后物体姿态核对初态，记录相机、深度与控制频率。初态真值只用于评测核查。
2. 固定同一 Codex 后端和可控制的参数。保留原生 prompt、工具、历史裁剪、程序执行和错误反馈。仅在外部适配请求与响应格式，保留原始响应和转换记录。检查首张图、Python 调用、工具结果回填、第二轮图像和结束信号。[PyRUA 客户端](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/Coder/src/pyrualean/openai_runtime.py) 在默认路径对工具调用的文本格式有要求。适配器不得补代码、额外规划或兜底执行。先禁用跨试验记忆。
3. 保持基准原生动作步上限和同一独立验收逻辑。记录各自原生回复数、Python 调用上限和超时。原生设置对比测量整套 harness。要分析等预算效果，另报相同 CLI 调用上限内首次达标率，需按调用记录达标时刻，不用回合总数反推。若输入模态或可见信息不同，结论限于整套系统。
4. 优先在调试集测每个 benchmark 和每组的实际耗时、失败率、额度变化、有效并发。剩余时间按各组剩余条数乘实测平均耗时、再除以有效并发估算，另留重试余量。交错运行，避免限流或版本变化集中在一组。
5. 自研 v0 选择一套固定底座，明确记录借用了另一套的哪些能力。首个可检验的改动是用操作后观测验证子目标，失败时重新观测、调整后限次重试。将抓握结果与接触信息设计为可选接口，缺失时标 unknown。避免把夹爪闭合直接标成五指抓稳。

## 汇总

LIBERO 在每套内平均任务成功率，再等权平均四套。RoboDojo 先对各配置内的布局平均，再对同任务的标准和随机版本等权平均，然后按任务求类别均值，最后等权平均五类。分开报告两项基准，标注为子集 SR，另列官方返回的过程分数，不能当作完整榜单分数。

主指标按原生动作预算内是否成功。另记主动停止时成功、首次成功前 CLI 调用数、可见的输入输出 token、额度变化、耗时中位数和 P90、错误类型。报告配对赢/平/输，按类别分层、以基础任务为单位重采样估计差值区间。模型无效调用和策略超限计失败。基础设施故障按预定次数重试，列出缺失清单与覆盖率，并报缺失按失败处理的保守口径。不能只挑双方都完成的成功样本。

多轮恢复能力用独立调试任务设置相同可复现干扰，记录给定干扰后的恢复率和额外调用次数。正式集不注入干扰。五指接触与滑移需在 [Bench2Dex](https://bench2dex.github.io/) 或 Sharpa 真机另验。
