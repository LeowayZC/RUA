# Fast-RUA-27B-Real · 双卡推理验收

**2026-12-26 通过服务验收。** 两张 RTX PRO 5000 72 GB 运行同一个模型。Fast-RUA 原生客户端和随后 3 次网关请求均收到 `python` 工具调用。探针只检查格式和语法，未执行返回代码，未连接机械臂。ARX5 现场工作见[真机接入指南](../../docs/fast_rua_arx5.md)。

## 运行条件

| 组件 | 本次配置 |
| --- | --- |
| 固定源码 | [Fast-RUA 5fcb7f3](https://github.com/roboterax/Fast-RUA/tree/5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1)，原生 `start_eval_server.sh` 和本地网关 |
| 主模型 | [Fast-RUA-27B-Real](https://huggingface.co/Haodong082399/Fast-RUA-27B-Real/tree/77f167782d73a411d4f84646ed8eca9b7bcce2b1)，BF16，TP=2 |
| 草稿 | [Qwen3.8-27B-DFlash2](https://huggingface.co/z-lab/Qwen3.8-27B-DFlash2)，`SPEC_METHOD=dflash`，每次提议 7 个 token |
| 运行时 | vLLM 0.31.0，PyTorch 2.13.0+cu130，Transformers 5.17.0 |
| 服务参数 | 最大上下文 65,536，并发上限 2，显存比例 0.80，温度 0.35，top-p 0.9，关闭 thinking |
| 输入 | 同一时刻的 ARX5 仿真头部、左腕和右腕 RGB 图，含桌面魔方。只读提示，输出上限 512 个 token |
| 感知 | SAM3 独立服务与模型共用第一张卡，文本和点提示都在头部图上验证 |

从 [ModelScope](https://www.modelscope.cn/models/haodong123/Fast-RUA-27B-Real) 获取的主权重分片版本为 `9b832df9b828b8640b0a6c74389e45c576b5313f`。缓存和持久副本分别通过 11/11 文件 SHA-256 校验，两个主分片的摘要与上表固定版本一致。索引与 1,184 个张量逐项匹配。

## 结果

首次通过原生客户端请求耗时 **8,344.61 ms**，输入 1,134 个 token，生成 53 个 token。以下三次请求改用同一个探测提示，每次输入 1,145 个 token，按顺序串行发送。首次客户端请求单列，未计入下表均值。

| 请求 | 生成 token | 首 token (ms) | 引擎 (ms) | 网关往返 (ms) | 接受 / 提议 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 73 | 253.06 | 1,030.63 | 1,415.26 | 49 / 168 |
| 2 | 47 | 252.91 | 545.47 | 780.30 | 38 / 63 |
| 3 | 58 | 252.41 | 577.42 | 939.47 | 48 / 70 |
| **时间均值与累计计数** | **178** | **252.80** | **717.84** | **1,045.01** | **135 / 301** |

- **投机解码**　请求前后 vLLM 计数差显示 43 次草稿提议，累计接受率 **44.85%**。本次未跑关闭投机解码的配对对照，无法推断加速倍数。
- **计时**　首 token 和引擎计时取自 vLLM，网关往返从客户端发起 HTTP 请求算到读完响应，包含引擎时间。三者不能相加。3 次前缀缓存命中计数增量都为 0。
- **分割**　512 × 384 头部图中，文本提示返回覆盖魔方的候选掩码，得分 0.9609。独立文本和点提示各测一次，分别为 81.62 ms 和 11.56 ms。该测试未验证公制定位、闭环任务时间或抓取成功率。

## 复核步骤

先按[仓库安装说明](../../README.md#installation)准备固定子模块和 Python 环境。在仓库根目录运行离线测试，无需启动服务。

```bash
python3 -B -m unittest discover -s experiments/fast27_real -v
```

对接已运行的服务前，按[分机部署步骤](../../docs/fast_rua_arx5.md)核实端口和模型名。设置 `HEAD_RGB`、`LEFT_RGB`、`RIGHT_RGB` 为当前主机上已授权的 PNG 或 JPEG 路径。官方网关会保存输入和回复，勿发送敏感图像。

**客户端**只需转发网关和 SAM3。本步骤使用固定源码的 `Gateway` 类和原生工具定义。

```bash
python3 -B experiments/fast27_real/client.py \
  --gateway-port "$GW_PORT" --sam3-port "$SAM3_PORT" \
  --image "$HEAD_RGB" --image "$LEFT_RGB" --image "$RIGHT_RGB"
```

**推理机**在没有其他请求的时段串行复测。vLLM 指标是服务全局计数，探针会检查每个测量窗口的请求数。

```bash
python3 -B experiments/fast27_real/probe.py \
  --gateway-port "$GW_PORT" --vllm-port "$VLLM_PORT" --sam3-port "$SAM3_PORT" \
  --image "$HEAD_RGB" --image "$LEFT_RGB" --image "$RIGHT_RGB" \
  --repeats 3 --metric-wait 12
```

检查 `ok`、`executed_tools`、`proposed`、`accepted` 和每次请求的 `tool_format_ok`。探针只请求 SAM3 健康接口。实际掩码需另用原生 `Sam3Client.segment` 验证。新图可复核协议，原始观测与日志保留在实验环境，无法据此逐字复现采样结果。
