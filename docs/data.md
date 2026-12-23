# 数据与标注

按使用目的组织数据。相同轨迹的多种格式、切片和缓存沿用同一来源标识。在训练集、验证集与测试集之间隔离同源片段。公开资源的原始许可和上游数据约束需要逐项核对。

| 方向 | 建议输入 | 监督目标与示例 |
| --- | --- | --- |
| 视觉语言 | 图片、描述、指代和场景关系 | 物体识别、可见性和物体属性 |
| 空间理解 | RGB、深度、内外参与坐标系 | 对齐、相对位置、可达性 |
| 代码与工具 | 接口签名、观测、历史执行结果 | 选择工具、生成合规参数、处理异常 |
| 多轮交互 | 逐轮图像、工具调用和环境反馈 | 判断进展、重规划、停止 |
| 动作与触觉 | 关节、末端、手指触觉和动作目标 | 抓稳、旋拧、接触与调力 |
| 失败与恢复 | 首次尝试、失败证据、重试区间、环境判定 | 触发恢复、避免误报、判断恢复效果 |

## 公开入口

| 来源 | 用途 |
| --- | --- |
| [RUABench 数据集](https://huggingface.co/datasets/RLinf/RUABench) · [Policy](https://github.com/RLinf/RUABench-Policy) · [仿真](https://github.com/RLinf/RUABench) | 动态任务与实时性。压缩 HDF5 + MP4、无损 HDF5 + MP4 和 LeRobot v2.1 是同批示范。先按机器人和任务选取子集。 |
| [Fast-RUA Action](https://huggingface.co/datasets/Haodong082399/Fast-RUA-SFT-Action) · [VQA](https://huggingface.co/datasets/Haodong082399/Fast-RUA-SFT-VQA) | 看图生成代码和具身问答 |
| [ORA traces](https://huggingface.co/datasets/FastRUA/ora-traces) · [Agent as Policy](https://huggingface.co/datasets/Agent-as-Policy/agent-as-policy) | 决策轨迹、工具反馈和重试 |
| [SharpaDex](https://huggingface.co/datasets/Sharpa-Robotics/SharpaDex-v1.0) · [T-Rex](https://huggingface.co/datasets/zekaiwang/trex_dataset) | 真机灵巧操作、触觉及语言分段 |
| [Bench2Dex](https://github.com/Bench2Dex/Bench2Dex) | 双手仿真和阶段评估 |

RUABench 的评测配置与有公开示范的任务范围不同。按[任务表](https://ruabench.github.io/docs/task-id-map.html)核对编号，再查[本体划分](https://ruabench.github.io/docs/embodiments.html)和实际下载目录。单手与双手的动作空间要分别适配。

## 本地索引约定

建议在被忽略的 `datasets/` 下维护索引。每条轨迹保留数据源、机器人、采集编号、任务、划分、时间戳、帧范围和传感器有效掩码。用左闭右开区间记录缓存范围和轨迹内的恢复片段，明确两者的基准。没有失败类型标注时保留未知值。

触觉分析要区分空载、缺测和真实零信号。比较工具接触与重试时，以相同运动阶段为条件，并控制握持开度等因素。未经标定的形变量不能直接按牛顿解释。

更多资料见[数据调研与采集建议](../RUA-Sharpa-data.md)。
