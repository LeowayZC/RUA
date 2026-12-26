# 用 ChatGPT 登录的 Codex CLI 对比两个冻结的 RUA Harness

本目录与两套上游仓库平级。只有模型请求通过适配器，返回的 Python 始终交给各项目原有执行器。适用于本人控制的仿真环境。不要直接连真实机器人，也不要在公网或多人共享网段暴露端口。

| 上游 | 固定提交 | 连接点 |
|---|---|---|
| [Fast-RUA main](https://github.com/roboterax/Fast-RUA/tree/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1) | `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1` | [Gateway.ask](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/harness/src/rua_harness/runtime/llm.py) 取结构化 tool_calls。用 `API_BASE=http://127.0.0.1:8765/fast/v1` 和 MODEL，保持 MODEL_PATH 为空，不拉起本地 vLLM |
| [PyRUA-Lean Coder](https://github.com/DAGroup-PKU/PyRUA-Lean/tree/fbabc0e341b0aad39cde12dd5c49e34a112846b3) | `fbabc0e341b0aad39cde12dd5c49e34a112846b3` | [run_openai_agent](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/fbabc0e341b0aad39cde12dd5c49e34a112846b3/src/pyrualean/openai_runtime.py) 取文本，交给 [qwen_layout](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/fbabc0e341b0aad39cde12dd5c49e34a112846b3/src/pyrualean/qwen_layout.py) 解析。使用 `--base-url http://127.0.0.1:8765/pyrua/v1`，关闭官方服务专用的增量上传 |

两条路径的后缀均为 `/chat/completions`。适配器接收非流式请求，按顺序提取 PNG/JPEG，用编号保留图文对应关系，工具定义和消息传入全新的 Codex CLI 进程。两边共用输出格式约束。Fast 使用 `robot`，PyRUA 使用 `robo`。两边的 finish 参数、工具执行、规划历史、重试和终止逻辑都保留。适配器既不填补漏掉的动作，也不判任务成功。

**对比口径**　CLI 有内置指令，将消息列表作为一次文本输入，图片集中附加。角色层级和原始图文交错位置无法完全还原。CLI 通过启动参数固定模型和推理强度，未映射 temperature、top_p、top_k、max_tokens 等采样参数，也无法等价执行 PyRUA 的 Qwen 特定模板开关。应报告“同一 Codex CLI 后端下两套系统的表现”。保留原始动作预算，额外报告等 CLI 调用预算下的结果。

## 本地验证

从 RUA 根目录执行。桥接服务仅依赖 Python 标准库和已使用 ChatGPT 登录的 Codex CLI。回放测试用 Python 3.11+ 和 httpx。请先按照根目录说明创建测试环境。

```bash
python3 -m unittest discover -s codex_bridge -v
codex login status
```

下面的检查实际使用一次账号额度，只提交两张合成色块和一个格式测试，不执行任何动作。文中的模型标识是历史配置，请按账号可用模型调整。客户端测试替代了 CLI 子进程和机器人，分别经过 Fast 原生 HTTP 客户端和 PyRUA 原生两轮循环。这两项验证尚未覆盖 Linux 仿真实机联调。

```bash
python3 codex_bridge/probe.py --model gpt-6.3-astra
```

## 连接 Linux 仿真服务器

1. 在模拟器实例运行 `bash codex_bridge/check_host.sh`。核对设备型号、驱动、单卡空闲显存、Vulkan 和 CPU / 内存配额。PyRUA 的 [eval/run.py](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/fbabc0e341b0aad39cde12dd5c49e34a112846b3/eval/run.py) 在能读取显存时会等待 RoboDojo 所在卡至少有 25000 MiB 空闲。该阈值是调度条件，不能当成实际峰值。无 RT Core 的卡不支持 [Isaac Sim 5.1](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/requirements.html)。
2. 按各自文档安装 [Fast-RUA 仿真依赖](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/docs/getting_started/installation.md) 和 [PyRUA 仿真依赖](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/fbabc0e341b0aad39cde12dd5c49e34a112846b3/install/README.md)，两套环境分别激活。Fast 按 [模板](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/harness/config/env.example.sh) 准备外部文件并用 RUA_HARNESS_ENV 指向它，不要在其中配置 MODEL_PATH、API key 或覆盖桥接地址。Fast 需另启自己的 SAM3 服务。PyRUA 的 LIBERO 需启动其 SAM3 服务，默认 127.0.0.1:8455，RoboDojo 由策略进程加载 SAM3。检查两边所用资产和重置姿态，Fast 单布局需验证 [布局补丁](https://github.com/roboterax/Fast-RUA/blob/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1/harness/scripts/patches/robodojo-layout-ids.patch) 与 RoboDojo 版本相容。
3. Mac 负责 CLI，Linux 负责模拟器。在 Mac 同一个 shell 里生成临时口令并启动桥接服务。口令仅验证本地请求，由原生客户端以 Bearer 形式发送。它与 OpenAI 账号凭证无关。每次工作结束后关闭服务并丢弃口令。

```bash
export RUA_BRIDGE_TOKEN="$(openssl rand -hex 32)"
python3 codex_bridge/bridge.py --model gpt-6.3-astra --effort high
```

4. 如果实例允许 SSH 反向转发，可在 Mac 另一终端建立加密通道。把 SSH_TARGET 替换成已配置的主机别名。保持隧道和本地进程运行，无需把 ChatGPT 登录文件传到服务器。

```bash
ssh -N -o ExitOnForwardFailure=yes -R 127.0.0.1:8765:127.0.0.1:8765 SSH_TARGET
```

两端通过自己的秘密管理工具使用同一临时口令。也可先在 Mac 终端生成口令后用 `printf %s "$RUA_BRIDGE_TOKEN" | pbcopy` 本机复制，再在 Linux Bash 里用 `read -rs RUA_BRIDGE_TOKEN; export RUA_BRIDGE_TOKEN` 输入。不要在聊天中发送口令。若两边在同一台可信机器，用相同环境变量即可，无需隧道。

5. 在 Linux 上进入同样的目录结构。以下命令默认只检查 git 版本和已跟踪文件变更，打印参数。安装完成后逐条加 `--run` 才会请求模型。两项调试任务与正式子集互斥。PyRUA 的 LIBERO 命令使用已安装 pyrualean 的 LIBERO 环境 Python。RoboDojo 先加载该项目的 pyrua-robodojo.env。Fast 需要自己的 RUA_HARNESS_ENV。不要混用两边的环境变量。

```bash
python3 codex_bridge/run_case.py fast libero --model gpt-6.3-astra
python3 codex_bridge/run_case.py pyrua libero --model gpt-6.3-astra
python3 codex_bridge/run_case.py fast robodojo --model gpt-6.3-astra
python3 codex_bridge/run_case.py pyrua robodojo --model gpt-6.3-astra
```

正式清单通过 `--index N` 选择 [manifest.csv](../eval50/manifest.csv) 中对应 benchmark 内从 1 开始的行号，LIBERO 为 1–100，RoboDojo 为 1–135。PyRUA 在 runs/ 下按次复制原始 eval/run.py 和生成单条 TSV，Fast 调用原生 single 模式。用独立输出目录保留各次结果。不要使用已登录个人账户的 CLI 直接执行模型返回的机器人代码。

## 吞吐与异常

桥接默认串行，单次上限 300 秒，回环 HTTP 请求体上限 48 MiB。先测一个环境，一次一条。诊断是否卡在模型、图像上传、显存或冷启动，优先比较每小时完成的有效试验数。如果实测为仿真瓶颈且额度允许，第二张卡可另开一个独立端口、隧道和进程，用 `--gpu 1 --port 8766` 指定，保持两组并发条件相同。Fast 的 SAM3 服务 GPU 另行配置。闲时实例用持久盘，按完整试验记录完成状态。

输出日志包含请求 ID、入口、图像数、CLI token 用量和耗时。限定只读、关闭 shell、禁用子代理和搜索，检测到额外工具事件拒收。仍需使用可信环境。401 检查临时口令，413 检查消息体，422 检查 CLI 登录、额度、返回结构或超时。桥接错误不要作为动作失败训练，另外统计格式不合规、模型服务中断和环境故障。原生进程退出码不能代替任务成功判定。

## PPU 实例先试 LIBERO

在已装 PyRUA LIBERO 依赖的 Linux 环境执行以下命令。第一行检查设备，并调用 PyRUA 自带的 Mesa 设备选择代码，实际渲染一张 MuJoCo RGB 图和深度图。后两行仅打印启动配置，将 0 换成检查返回的索引。两套项目分别激活对应环境，通过后再加 `--run`。

```bash
bash codex_bridge/check_host.sh --libero
python3 codex_bridge/run_case.py pyrua libero --mesa-index 0
python3 codex_bridge/run_case.py fast libero --mesa-index 0
```

PyRUA 原生支持 CPU 模式。Fast 依赖 EGL 设备索引，此处通过环境变量尝试 Mesa 软件渲染。检查 Fast 的 RUA_HARNESS_LIBERO_ENV 文件是否写死 NVIDIA 的 __EGL_VENDOR_LIBRARY_FILENAMES，若有则用外部环境文件副本指向 Mesa。不要改上游仓库。两套都要复核一次完整调试任务的画面、深度和耗时。CPU 渲染通过不能证明 SAM3 或 Isaac Sim 可用。

SAM3 先各自在匹配的环境尝试一次实际分割。若 PPU 不兼容，分别用 SAM3_URL 和 PYRUALEAN_SAM3_ENDPOINT 指向各自的远程服务，通过受控内网或 SSH 转发。两个服务的请求协议不同，不能互换。RoboDojo 的 PyRUA 策略还会在本机加载 SAM3。未确认 RTX 和 Isaac Sim 可用前，不在 PPU 上批量启动 RoboDojo。
