# 技能与工具

## 原生接口

下表列模型写 Python 时使用的对象名。参数细节以各自版本和环境的 API 文档为准。

| 能力 | Fast-RUA | PyRUA-Coder |
| --- | --- | --- |
| 观察 | `robot.look()`、`robot.image()` | `robo.show()`、`robo.image()` |
| 分割与定位 | `robot.find()`、`robot.measure()` | `robo.segment()`、`robo.locate()` |
| 像素反投影 | `robot.to_world()` | `robo.back_project()` |
| 位姿控制 | `robot.goto()` | `robo.move_to()` |
| 夹爪控制 | `robot.gripper()` | `robo.set_gripper()` |
| 复位与反馈 | `robot.home()`、`robot.state()` | `robo.home()`、`robo.state()` |

PyRUA 执行日志里的 `move_pose` 和 `grip` 对应表里的 `move_to` 和 `set_gripper`。Fast 提供的 holding、blocked、dropped 可用于判断夹爪动作结果。多指接触和微滑移需要另行验证。

| 可在子模块中查阅 | 位置 |
| --- | --- |
| Fast 通用接口 | `Fast-RUA/harness/src/rua_harness/robot/proxy.py` |
| Fast LIBERO 接口 | `Fast-RUA/harness/src/rua_harness/benches/libero/proxy.py` |
| Fast 环境提示词 | `Fast-RUA/harness/prompts/` |
| FR3 / RoboLab 任务提示 | `Fast-RUA/harness/skills/franka/` |
| LIBERO 四项任务提示 | `Fast-RUA/src/fast_rua/envs/rua_harness/skills/four_tasks_v1/` |
| PyRUA 模型接口 | `PyRUA-Lean/src/pyrualean/robodojo.py` 和 `libero_xpl.py` |
| PyRUA 工具实现 | `PyRUA-Lean/src/pyrualean/hosts/` |

任务提示是可选文档。启用它们会改变模型得到的信息，实验中应单独记录。接口能够调用也不代表模型能稳定完成组合任务。

## 灵巧手方向

| 目标 | 可利用的证据 | 验收时应看什么 |
| --- | --- | --- |
| 多指抓稳与换握 | 关节位置、指尖接触、物体相对位移 | 提起后是否稳定，单手松开时另一手能否独立支撑 |
| 双手对齐、合盖、插架 | 对齐前后观测、接触事件、插入深度 | 是否真正入座，撤手后是否站稳 |
| 工具接触和调力 | 触觉形变、夹爪宽度、关节力矩 | 接触检测延迟、滑脱、误报和过载 |
| 失败重试 | 失败发生、回撤和重新接触的分段 | 重试触发率、重试后成功率和多余动作 |

这些条目是实验设计。仓库不包含专用真机控制器或已训练的恢复策略。扩展技能时建议在自己的适配器中定义先决条件、观测、动作、超时、成功判据与中断处理，保留原生基线。
