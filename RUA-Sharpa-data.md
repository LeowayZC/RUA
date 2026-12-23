# RUA × Sharpa 数据调研与采集建议

调研日期为 2026-12-22。RUA 按 Robot-Use Agent 理解，即智能体通过工具调用或程序控制机器人。本文按 Sharpa Wave 双手举例，硬件型号、单臂或双臂、相机和控制接口需按实际平台配置。以下是建议方案。公开规模取自项目方发布页和数据卡，未下载全量数据做复现。

## 1. 先确定要训练什么

| 目的 | 启动时需要什么 | 每次试验应该留下什么 | 参考 |
|---|---|---|---|
| 用现成模型跑通任务 | 任务目标、相机与状态观测、机器人说明、可调用的技能、执行反馈和验收条件 | 工具输入输出、场景变化、错误和任务结果 | [uni-robot-agent](https://github.com/Open-RUA/uni-robot-agent) |
| 让智能体通过试验改进程序 | 仿真环境、本体运动学与接触模型、可复位场景、多种初态和评分器 | 程序版本、试验条件、分阶段结果、修改前后的同条件对比 | [PyRUA-Dex](https://dagroup-pku.github.io/PyRUA-Lean/docs/papers/pyrua-dex/)、[GrimoDex](https://oscarhuangwind.github.io/GrimoDex/) |
| 微调负责决策的模型 | 每轮可见的历史、图像、工具定义和经过验证的下一次调用 | 按决策轮生成监督样本，保留所属试验 ID | [Fast-RUA](https://github.com/roboterax/Fast-RUA) |
| 通过强化学习改进决策 | 可批量复位的任务、随机种子、动作接口、奖励、终止和超时条件 | 在线采样轨迹、奖励、步数、耗时、失败原因 | [PEAR](https://github.com/mit-han-lab/pear) |
| 训练抓握、旋拧、对齐等底层技能 | 同一时间轴上的视觉、触觉、关节实测值、目标命令和任务阶段 | 接触前后连续轨迹、滑移或抓空事件、动作是否达到预期 | [SharpaDex](https://huggingface.co/datasets/Sharpa-Robotics/SharpaDex-v1.0)、[T-Rex](https://huggingface.co/datasets/zekaiwang/trex_dataset) |

直接调用已有技能或在仿真中探索程序时，可以从零条遥操作示范开始。若已有可用的控制器，先验证技能接口和成败判据。若底层技能经常失败，优先补对应的手指、接触和运动数据。

## 2. 公开数据选型

### 智能体怎么决策

| 资源 | 公开规模和内容 | 最有用的部分与限制 |
|---|---|---|
| [Fast-RUA Action](https://huggingface.co/datasets/Haodong082399/Fast-RUA-SFT-Action) | 33,932 个训练决策轮、255 个验证轮、38,783 张独立 RGB 图。来自 LIBERO 系列、RoboCasa、RoboDojo、RoboTwin | 每行含 id、images、tools、messages、meta，监督一次 Python 调用。可复用样本格式，需适配自身工具。发布说明限研究和教育用途，另受上游条款约束 |
| [ORA traces](https://huggingface.co/datasets/FastRUA/ora-traces) | 3,557 次仿真试验，139,066 次模型调用。限时内成功 2,757 次，超时后成功 371 次，未完成 429 次 | 保留模型看到的图像、工具定义、请求和响应，适合研究重试与停止。失败样本经抽样，不能用发布集的比例推算原模型成功率 |
| [Agent as Policy 真机](https://huggingface.co/datasets/Agent-as-Policy/agent-as-policy) · [仿真](https://huggingface.co/datasets/Agent-as-Policy/agent-as-policy-sim) · [项目数据目录](https://huggingface.co/Agent-as-Policy) | 117 次 YAM 双臂真机试验，另有 17,399 次仿真试验。项目目录另列 Accelerate 真机轨迹 760 条，其中 740 条进入监督微调表 | 参考如何将相机、工具、实际命令与独立判定关联。仿真按 collect 和 eval 区分。原始 117 条真机数据标注 CC BY 4.0。Accelerate 数字来自目录，未核验其单独数据表 |

Fast-RUA 还公开了[含推理的行动样本](https://huggingface.co/datasets/zhide730/Fast-RUA-SFT-Action-Reasoning)和 [100,722 轮视觉问答](https://huggingface.co/datasets/Haodong082399/Fast-RUA-SFT-VQA)。视觉问答可用于联合训练，不能据此估算机器人交互量。

### 灵巧手怎样执行

| 资源 | 公开规模和内容 | 最有用的部分与限制 |
|---|---|---|
| [SharpaDex v1.0](https://huggingface.co/datasets/Sharpa-Robotics/SharpaDex-v1.0) · [可视化](https://sharpadex.sharpa.com.cn/) | 59 项任务、28,993 条真机遥操作示范、约 300 小时、30 FPS。四路 RGB、65 维关节状态及动作、TCP、关节力矩、60 维指尖力和力矩、触觉视频、分段语言与 45 类技能 | 适合长任务分段与双手执行。没有现成的智能体工具调用标签。按任务与采集批次组织，LeRobot v2.1 和 v3.0 是同批记录的两种导出。CC BY-NC 4.0，商用需另行取得许可 |
| [T-Rex 数据](https://huggingface.co/datasets/zekaiwang/trex_dataset) · [代码与采集流程](https://github.com/CloudEngineHub/T-Rex-Manipulation) | Dexmate Vega-1 + 双 Sharpa Wave。公开版 5,464 条、约 50 小时、22 种基础动作、207 个物体。三路 RGB、58 维关节状态及目标、十指触觉原图与形变图、60 维力和力矩 | 适合研究同一动作换物体后接触如何变化。数据卡标注 MIT。[项目介绍](https://tactile-reactive-dexterous.github.io/)写 100 小时，选型按实际发布的数据卡统计 |
| [Bench2Dex 任务与指标](https://bench2dex.github.io/) · [示范](https://huggingface.co/datasets/Bench2Dex/teleopdata) · [代码](https://github.com/Bench2Dex/Bench2Dex) | 26 项双手仿真任务，支持 12 种灵巧手，约 1,300 条遥操作示范。HDF5 中记录动作、执行后观测、评估器状态等 | 适合评估分阶段完成度、随机初态和扰动。全库数字涵盖多种手型。仿真触觉反映接触几何，不可直接视作真机牛顿单位的力信号 |

[PyRUA-Dex](https://dagroup-pku.github.io/PyRUA-Lean/docs/papers/pyrua-dex/) 公开文档说明了如何从校准图像、关节和触觉生成可执行策略。[GrimoDex](https://oscarhuangwind.github.io/GrimoDex/) 展示了接触、手形和关节跟踪偏差共同判断抓稳的案例。未核实其完整探索日志可公开下载，故只作方法参考。

## 3. 建议最小采集规范

一条完整试验用 episode_id 串联。一次决策可以调用多个工具，一个工具可以持续多个控制周期。各流保留原始时间戳，在导出训练样本时做对齐。

| 记录单位 | 建议字段 | 检查要点 |
|---|---|---|
| 每个硬件配置 | robot_id、手型与左右侧、关节名与顺序、单位及限位、URDF 版本、控制模式、相机内外参、各坐标系、触觉零点、工具版本 | 更新相机或控制器后可追溯旧配置 |
| 每次试验 | episode_id、task_id、自然语言目标、物体与初态、采集批次、随机种子、任务阶段、成功与超时条件 | 开始前固定验收规则，真机可用人工复核 |
| 每次决策 | turn_id、模型收到的图像与状态引用、可用工具及参数定义、调用内容或程序版本 | 仅保留决策当时可见的信息作为输入，防止未来帧或评估真值泄漏 |
| 每次工具执行 | call_id、turn_id、开始和结束时间、参数、返回值、异常、执行前后帧、控制区间 | 分开记录接口调用成功、技能成功与任务成功 |
| 每个采样点 | 时间戳、头部和腕部图像、实测与目标关节角、实测与目标末端位姿、手指触觉、有效标记 | 有条件保留关节力矩、触觉视频和原始高频流。深度或点云按感知工具需要加入 |
| 每个关键事件及结局 | 所属阶段、事件时间、接触指、抓空或滑移等失败类型、修正动作、恢复结果、人工接管、最终结果、判定来源 | 失败原因可标未知。区分自动恢复、人工接管后完成和独立完成 |

**格式建议。** 高频轨迹可按 LeRobot 保存，另用 JSONL 保存决策、工具执行和事件，靠 ID 和时间戳关联。训练决策模型时把一次试验拆成多轮，训练低层策略时截取连续时间窗。未验证的错误动作只作历史上下文，经过验证的修正动作才作为正向监督。由遥操作事后推断的工具调用须标记为推断标签，并在回放或实机验证后筛选。

**接入注意。** 按 [SharpaDex 字段定义](https://huggingface.co/datasets/Sharpa-Robotics/SharpaDex-v1.0)，左右手关节对应 Python 切片 [7:29] 和 [36:58]，角度单位为弧度。躯干的 7 个关节力矩和旧 24 维 TCP 中的力与力矩位置恒为零。指尖力和力矩使用各自的 elastomer 局部坐标系，相机标定另有补充包。[T-Rex](https://huggingface.co/datasets/zekaiwang/trex_dataset) 的关节状态共 58 维，触觉字段名为 observation.tactile_force。合并前逐项核对关节顺序、坐标系、单位与时间对齐。两库均为 30 FPS，不能据此推断底层控制频率。

## 4. 第一批试验

先从 [SharpaDex 任务目录](https://huggingface.co/datasets/Sharpa-Robotics/SharpaDex-v1.0) 选三种接触模式。括号里是公开示范数。下列判据是建议的本地试验设计。

| 任务 | 最值得记录的对照 | 验收时观察什么 |
|---|---|---|
| 移动网球 relocate_tennis_ball（450） | 抓空、已接触但抬升后滑落、抓稳后放下 | 释放后球留在指定区域，手已离开 |
| 拧下瓶盖 unscrew_bottle_cap（445） | 双手对齐、瓶身跟转、指尖打滑、换抓后继续 | 瓶盖与瓶身分离，瓶身保持稳定 |
| 插入模块 insert_socket_module_into_board（957） | 对准、顶住、退出重对齐、插入到位 | 根据独立观察或工装判定到位，记录误判和接管 |

以网球为例，首次抓握工具返回正常，指尖有接触，但抬升时球留在桌面。记录接触到丢失的时间窗、手形、目标与实际角度，以及下一轮重新定位、调整抓点和重抓的结果。这样既能训练“何时重试”，又能诊断抓握控制器为什么失败。

建议第一轮每项任务做 10 种初态、每种重复 3 次，共 90 次尝试，成功与失败都保留。这是检查采集质量和定位瓶颈的试验预算，不代表训练所需样本量。独立留出物体实例或初态做评估，同一试验的所有轮次须放在同一划分内。按任务报告首次尝试成功率、最终自主成功率、失败后自主恢复率、抓稳误判率和耗时，同时报告分母。恢复率按首次失败且允许重试的试验计算，抓稳误判率按系统判为抓稳的次数计算。若无可恢复失败样本，恢复率记为无数据。

优先检查三个问题。若定位频繁出错，核查标定与遮挡。若接触后常掉落，补充接触前后和负载变化数据。若动作本身做得到却反复调用或过早结束，重点补工具反馈与停止判断样本。
