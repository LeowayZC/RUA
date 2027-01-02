# RUA 进展交接

通过 `git log -1 -- docs/progress.md` 查询本次交接的提交和时间。每轮工作更新本页，历史记录保留在 Git 中。

## 当前交接 · Sharpa 归档与续评

2027-01-02，work/sharpa-formal-v1-mac，基于 c9c9586e2c8a0ac6622955c2667e72d1722f6d93。沿用 Fast-RUA 5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1 与 PyRUA-Lean fbabc0e341b0aad39cde12dd5c49e34a112846b3，后者不参评。按[续评协议](../experiments/dexterity/sharpa/FORMAL.md)保留 805 个有效结果，逐项核对 477 个缺项与 158 个上下文异常。采用独立的临时工作目录、对象归档、原判与复跑分层索引。未改原生决策、仿真和判分实现。原等待进程已由独占队列接替，请勿重复启动。

- 执行 resume_audit.py --check-plan、audit_first.py、Sharpa 单测及 bash scripts/check.sh。核验 180 个初态与冻结摘要。对象存储上 12 段验收视频共 1629 帧完整解码。原 Fast 9B、Ora 及续跑 27B Real 首局重放一致。27B Real 首个复跑起点 40 轮后未通过，属于有效失败。第二个起点有一次 65863 输入及 1400 输出，已越过旧窗口并正常返回。
- 继续跟踪归档、其余服务启动和有效覆盖。复跑使用新窗口，不能把合并指标作为全部使用原始配置的结论。保留工作分支，尚未合并或发布主线。

## 既往记录 · Sharpa 正式首轮已启动

2027-01-01，work/sharpa-formal-v1-mac，基于 816e8ded956d7aca51b4f9990ab29000c3f4f2f6。Fast-RUA 5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1 和 PyRUA-Lean fbabc0e341b0aad39cde12dd5c49e34a112846b3 均未修改，后者不参评。按最新决定结束预检阶段，不补缺失预检，不再按模型调优。[正式协议、运行与复核](../experiments/dexterity/sharpa/FORMAL.md)。8 系统各 180 局。已核对 180 个配对起点、服务配置和首批两条完整控制回放。Fast 9B 有上下文超限待复核。保持独立队列，勿重复发车或覆盖待复核局。

验证使用 check_motion、audit_first、六项适配与配对单元测试及 bash scripts/check.sh。下一步跟踪八系统的覆盖、服务异常、配对结果和恢复事件。结果未齐，保留工作分支及稳定主线。

## 既往记录 · Sharpa 双模型 P0 修复及配对复测

2027-01-01，工作分支 work/sharpa-p0-fix-mac，基于 `5257b3cc1717430fa279e2c3139a33d01310414f`。两基线子模块保持下述完整版本，Ora 沿用 `48ba49cf069f6ad93f2c7ff2f89a056604aaecf9`。保留原生工具与推理方式，为固定腕臂单独加载硬件说明，增加关节状态、Ora 指令校验与手形保持。[配对记录与复现步骤](../experiments/dexterity/sharpa/CONTROL.md)。Fast 9B 从 2/18 到 3/18，Ora 从 2/18 到 6/18，仅定角和复位有通过。使用 prepare_hand、screen、control_replay、control_comparison，六项新增单元测试和 bash scripts/check.sh 通过。72 局新旧记录复判一致，原判分未改。

旧预检在 27B-SFT 上下文超限后停于 81/144，此次 36 局另存。正式评测 0 局，暂停标记保留，勿自动续跑。接下来优先核查 9B 选择锁臂工具以及 Ora 非法字段、相对角指令和耗时异常，保持原始记录与判分器。八模型预检未完成，暂保留工作分支。

## 既往记录 · Sharpa 基础控制预检进行中

2027-01-01，分支 work/sharpa-native-mac，基于 c6ff7e53749dfb69d54ee40afc05102a98567c26。Fast-RUA 5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1、PyRUA-Lean fbabc0e341b0aad39cde12dd5c49e34a112846b3 均未改动，后者未参与。四类模拟适配和阶段结果见[预检记录](../experiments/dexterity/sharpa/CONTROL.md)。执行 basischeck.py、screen.py 和 progress_html.py。固定脚本 18/18，9B SFT 和 Ora 均为 2/18，SPAR 进行中。RUA-R1 仅做接口协议、观测和固定指令测试。正式队列等待全部 144 个预检记录，尚无正式成绩。保留运行中的独立目录，勿重复发车。未完成的适配保留工作分支。

## 既往记录 · Sharpa 右手 P1 物理验收

2027-01-01，基于 `480be9b7f1238024d7cf1c08423b0883139dda5a`，分支 `work/sharpa-p1-mac`。沿用 P0 两个子模块版本。新增[十二项任务、固定控制器与判分](../experiments/dexterity/sharpa/README.md)。每项 3 档 × 5 起点，固定脚本 180/180 通过。每个起点重建后续 100 步与原广义位置逐值一致。每档首个起点共 36 条阳性及 108 条离线反例符合预期。12 段挑战档视频已完整解码。私有场景、初始化命令及录像未公开。

- 使用 `scene.py`、`audit.py 5`、`negative.py` 和 `bash scripts/check.sh` 验收。曾修正静态夹具初始化、按键自重、滑轨间隙和圆柱固定脚本闭合量。无模型成绩，不能据此推断真机表现。
- 后续按原生框架扩展手部接口，保留推理方式，先通过独立适配检查并完成六项基础测试。正式评测和恢复能力尚未验证。

## 既往记录 · R1 场景 P0 复现

2027-01-01，基于 `40fd7c4175e04a37f3a276dcad55ba41c5b69bc0`，分支 `work/sharpa-p0-replay-mac`。完成[历史右手搬杯回放及接触复核](../experiments/dexterity/P0.md)。Fast-RUA `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1`、PyRUA-Lean `fbabc0e341b0aad39cde12dd5c49e34a112846b3` 未修改，未调用模型。

- 15 个初态与历史判定全部复现。12 局运动共 164,065 步，3 局视觉拒绝。11 局按原规则成功。一次落桌后支撑中断持续 1 ms，保留原判。未新增评测成绩。
- 验证使用历史场景和记录摘要、重新渲染与定位、逐毫秒回放、两段视频全解码及浏览器检查、`bash scripts/check.sh`。私有报告内含冻结清单。P1 暂停，先与用户讨论任务定义、成功和失败证据，再决定判分方案。

## 既往记录 · 八模型右手精细操作评测设计

2027-01-01，基于 `4a407c4288fddd24356d5193605686f8671b1330`，分支 `work/sharpa-eight-mac`。[方案与雷达模板 v0.2](../experiments/dexterity/protocol.html.in)移除 RUA-R1-Stage1（M10），保留 RUA-R1（M11）。其余编号、任务和配对起点不变。八款全部准入时，先导 144 局，正式 1,440 局，分开统计。旧版计划表需去除 M10 行或重新下载。

- 使用浏览器验证八模型 CSV、拒绝已移除的编号、雷达与 SVG 导出，执行 `bash scripts/check.sh`。未运行模型，未变更权重及两个子模块。接下来仍须验收场景、判分与模型接口。

## 既往记录 · 九模型右手精细操作评测设计

2027-01-01，基于 `62024efb21e39965055a173e7b5b96837f55e072`，分支 `work/sharpa-nine-design-mac`。[评测方案与离线雷达模板](../experiments/dexterity/protocol.html.in)覆盖六维、十二项、每款 180 个配对起点。设计上限为 1,620 局。方案阶段，未启动新一轮模型服务或仿真，未改两个子模块。历史右手搬杯仅作脚本诊断，未沿用夹爪分数。

- 将模板复制为本地 `.html` 即可离线打开。下载计划表后按模板回填正式判分和场景清单项摘要，勾选最多三款比较。使用浏览器验证合成表导入、缺项、重复、摘要错配、非法判定、窄屏显示，并执行 `bash scripts/check.sh`。内部录像、模型库存和路径均未纳入仓库。
- 当前没有模型成绩。先复核 R1 几何和接触，再逐项验收脚本与反例。核验动作接口能否表达独立手指控制，尤其检查原生动作编解码器。先导最多 162 局，与正式集分离。未适配的模型不计零分。

## 既往记录 · 五模型跨平台 855 局报告

2026-12-31，基于 `70839c2baab211c2279f0d8c75778cc822082089` 在 `work/atomic-855-report-mac` 合并[四批已审计结果](../experiments/atomic_robotwin/SUMMARY855.md)，仅做统计与报告生成，无新增模型运行。继承已记录的 Fast-RUA、PyRUA-Lean（未运行）与 SPAR 版本及各批预算。

- 171 组配对，174/855 局通过，30,573 次请求。Fast 27B 与 RL-Fast 各通过 51 局，共同成功 25 局。保留原判据，未重复计入 RoboTwin 首轮。
- 验证使用 `bash scripts/check.sh`、`summary855.py`、浏览器逐局检查、视频读取及 CSV 交叉复算。生成的离线报告含 19 段固定脚本演示，仅在私有工作区保存。后续建议在保留的新初态上检验按技能选模型的实际增益。

## 既往记录 · RoboTwin 五项工具使用同步回放

2026-12-31，基于 `ec428a8db3d0d753ad9a00f0b38157905b921093` 的五模型实测，在 `work/rt-tools5-replay-mac` 制作[五组工具使用回放](../experiments/atomic_robotwin/REPLAY.md#五项工具使用回放)。模型、两个子模块、预抓与判分沿用下方版本，未重新推理。

- 25 个源片、903 次模型请求、34,306 帧成片。倾倒、扫码、舀取各含一个成功样例，灌装和浸入仅有失败对照。同步回放计入请求等待和物理执行，排除渲染及工具额外处理。Fast 短请求用全局偏移区间求解，拒绝存在歧义的帧位置。
- 使用 `bash scripts/check.sh`、`paired_replay.py`、`render_replay.py` 和 `replay_report.py` 核验配对、时间轴、完整解码及浏览器切换和逐轮跳转。私有 HTML 与五个成片需在同一目录。可继续按同一初态分析失败动作。

## 既往记录 · RoboTwin 五项工具使用配对实测

2026-12-31，基于 `3c063985a35853052684224fd96c1e049b231d41` 在 `work/rt-tools5-mac` 完成[倾倒、扫码、接取、舀取和浸入](../experiments/atomic_robotwin/TOOLS5.md)。Fast-RUA 为 `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1`，PyRUA-Lean 为 `fbabc0e341b0aad39cde12dd5c49e34a112846b3`（未运行）。SPAR 2a12a9b，模型与部署沿用无时限复评。

- 通过 `RUA_TOOLS5=1` 启用五项场景。45 个初态逐例固定脚本复跑、静置、反例、双接口观测与预抓等待通过。五路各 45 局，Fast 27B SFT 成功 2 局，RL-Fast、CoSFT 各 1 局，Fast 9B SFT 和 CPT 各 0 局。CPT 两次动作格式错误计失败。全量核验 225 局配对、判分、8,851 次请求与录像，双卡已释放。
- 验证使用 `bash scripts/check.sh`、`unlimited270.py audit270 --full`、`tools_stages.py`、`tools_report.py` 及浏览器逐局切换。原始数据和 HTML 仅保留在私有工作区。三项用离散颗粒，浸入仅测几何。优先诊断出料区对准、浸入深度和扫码停留。

## 既往记录 · RoboTwin 四项原子技能配对实测

2026-12-30，基于 `40ff134b1ea237f88715d9f5ea5ac34b11485c25` 对应的场景与方法，在 `work/rt-easy4-results-mac` 完成[180 局结果与方向复核](../experiments/atomic_robotwin/EASY4.md#五模型实测结果)。两个子模块和模型沿用下方固定版本，运行现场独立于发布目录。

- 五路各 36 局。27B SFT 22、9B SFT 6、RL-Fast 4、CoSFT 2、CPT 0 局成功。CPT 一次动作格式错误按失败计。逐例通过初态核对、计时回查、物理判分重算及录像全帧解码。补充摇晃轴向检查发现两例非目标方向行程更长，原判分未改。
- 验证使用 `bash scripts/check.sh`、`unlimited270.py audit270 --full`、`easy_direction.py`、`easy_report.py` 与浏览器复核。五模型服务已释放，录像和报告保留在私有工作区。下一步可分析推拉失败中的接触及垂直偏差。

## 既往记录 · RoboTwin 追加四项原子技能

2026-12-30，基于 `e047b84255628e87a57277c87c3482cb2cc29d2b` 在 `work/rt-easy4-mac` 完成[推移、拉移、旋转与摇晃](../experiments/atomic_robotwin/EASY4.md)的固定脚本及双接口验收。Fast-RUA 为 `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1`，PyRUA-Lean 为 `fbabc0e341b0aad39cde12dd5c49e34a112846b3`，后者未运行。SPAR 与模型版本及推理配置沿用无时限复评。

- 45 个不同候选保留 36 个。脚本复跑、逐例静置和判分反例、双接口观测与 27 个预抓等待测试均通过。使用 `bash scripts/check.sh` 和四项脚本验收。模型评测按冻结清单启动，完成后用 `unlimited270.py audit270 --full` 核查 180 局。原始控制、录像和模型输出仅保留于私有目录。
- 新任务启用 `RUA_EASY4=1`，不修改上游 harness。三项刚体任务使用红色方块。技能从各自的前置条件计分，不能据此评价完整抓取链。

## 既往记录 · RoboTwin 五路同步回放

2026-12-30 基于 `d8ee5a3888fc5f0342af1e5680e0bd77e7e4ed1d` 在 `work/rt-five-replays` 完成[六组同初态回放](../experiments/atomic_robotwin/REPLAY.md)。使用下方复评的模型、版本和 30 个源片，未重跑模型。六段共 35,394 帧、835 个模型请求。时间轴保留推理等待和物理执行，工具额外处理与渲染未计入。

- 使用 `bash scripts/check.sh`、`paired_replay.py` 和 `replay_report.py` 核验初态、时间轴、判分和解码，在浏览器验证六组切换、模型定位和逐轮跳转。成片与报告仅存私有工作区，首页需与六段视频放在同一目录。示例经过挑选，整体指标请使用下方完整复评。

## 既往记录 · RoboTwin 五模型无仿真时限复评

2026-12-30，基于 `bf58fd6420478bedc040510372ece2a1a8f2b5a6` 在 `work/rt-no-clock` 完成[第二轮 270 局配对复评](../experiments/atomic_robotwin/UNLIMITED.md)。沿用首轮检查点与下方两个固定子模块。取消仿真秒数上限，仅修复 Fast 的 54 局预抓夹爪初始目标。保留原模型轮数与控制步上限。

- 71/270 通过，原轮 55/270。Fast 27B 16/54、9B 15/54，SPAR RL-Fast 23/54、CoSFT 17/54、CPT 0/54。15 局在 30 秒后通过。保留一次动作格式失败与四次长输出。
- 验证使用 `bash scripts/check.sh`、`unlimited270.py audit270 --full`、`compare_unlimited.py` 及浏览器 270 个预览复核。五路原始轨迹、视频及 HTML 留在私有目录，双卡已释放。后续可单独研究开门、交接和敲击。固定开发集的两轮差异包含轨迹变化。

## 既往记录 · Fast-RUA 在 RoboTwin 的失败诊断

2026-12-29，基于 `22903d1a5389a756f182cf287c091747a4a35f66` 在 `work/rt-budget-audit` 完成[双模型配对诊断](../experiments/atomic_robotwin/DIAGNOSIS.md)。沿用下方原始评测的子模块、清单和 SFT 检查点，原始分数未修改。

- 复核 108 局，其中 91 局失败，84 局到达 30 秒。取共同失败的 5 个初态，延至 120 秒后 2/10 通过，均为抓瓶。另做 27 对静止保持和 9 对固定放杯，恢复预抓闭合目标后，固定脚本放杯由 0/9 变为 9/9。相同改动的 6 局模型复测仍为 0/6。
- 通过 `bash scripts/check.sh`、`audit_budget.py`、`controls()` 复核初态、判分、控制指令及 16 段模型录像和 8 段对照录像。已释放实验服务。私有报告和现场留在实验目录。后续在独立适配版验证预抓、可见预算和接触规划。小样本不足以外推整套成绩。

## 既往记录 · RoboTwin 五模型 270 局

2026-12-29 基于 `64179ab247cda58bab0375bd5ec4e2eb110d2de9` 在 `work/atomic-rt270` 完成[六类技能全量配对评测](../experiments/atomic_robotwin/MODELS.md)。沿用下方两项固定子模块版本及原五个检查点。54 组初态和指令一致，270 局均复算判分并全量解码录像，合计 7,039 次正式请求。SPAR RL-Fast 21/54、CoSFT 17/54、Fast 9B SFT 9/54、Fast 27B SFT 8/54、SPAR CPT 0/54。

- 一次服务图片容量中断后同初态重跑，一次模型动作解析失败计入失败。服务已释放。验证使用 `bash scripts/check.sh`、`audit270.py --full`、`report270.py`，Chrome 逐项复查 270 个离线预览。录像和内部报告不入库。
- 这些结果用于固定开发集回归。后续检查 Fast 在 30 秒仿真窗口的动作消耗，以及预抓任务起点下工具反馈是否充分。保留本轮结果不变。

## 既往记录 · RoboTwin 六类原子技能

2026-12-29 基于 `2343412e79336b0e8492003a123afd12d00a90b4`，在 `work/atomic-robotwin` 完成[判分器、固定脚本和双接口联调](../experiments/atomic_robotwin/README.md)。Fast-RUA 固定于 `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1`，PyRUA-Lean 固定于 `fbabc0e341b0aad39cde12dd5c49e34a112846b3`，后者未运行。

- Pick、Place、Open、Press、Handover、Strike 共 18 组、54 个合格开发用例。逐例执行重置、静置和判分反例，双客户端观测复核通过。六段独立示例逐帧解码通过。验证用 `bash scripts/check.sh`、`verify_rt.py`、`probe_views.py` 和脚本回放。
- 五个检查点只在同一抓瓶初态做短测，均返回动作，达到轮次上限时均未完成抓起。后续需单独执行完整五模型配对评测。运行清单、原始数据、回放和 HTML 限私有工作区，测试服务已释放。

## 既往记录 · 原子技能原速回放

2026-12-29 基于 `c69953bd3fbd63a5eda517887931f69bb89908e2`，在 `work/atomic-comparison` 完成[四组配对回放与离线报告](../experiments/atomic_libero/MODELS.md#五路原速对比)。使用原有记录，未重跑模型、改动初态或判分。复核 20 段源文件，合成四段 1920×1200、20 Hz 五路对比。按下方原实验使用相同的固定子模块。新增 `compare.py` 和 `compare_report.py`，用 `bash scripts/check.sh`、全帧解码和 Chrome 离线播放复核。原始轨迹、视频和生成的 HTML 仅留在私有工作区。工具额外耗时未计入。后续留出初态结果应单独汇总。

## 既往记录 · 五模型 LIBERO 原子技能首轮

2026-12-29 在 `work/atomic-180` 完成[闭环评测和复核](../experiments/atomic_libero/MODELS.md)。基于 `70c338f4eeafb9519640c067c5b647a9f6c9e2f5` 的场景和判分器，固定 Fast-RUA `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1` 和 PyRUA-Lean `fbabc0e341b0aad39cde12dd5c49e34a112846b3`，后者未参与评测。SPAR 版本、权重、仿真条件和异常重跑见实验记录及下方清单。

- 五个模型各 36 局。Fast-RUA-27B-SFT 11/36、9B-SFT 10/36、SPAR RL-LIBERO-Fast 23/36、CoSFT 21/36、CPT 0/36。主表含全部 6,294 次正式返回。一次服务容量中断从相同起点重跑，原始中断记录不计入。
- 验证使用 `bash scripts/check.sh`、`bash scripts/check.sh --vision`，仿真端执行 `fast_scene.py smoke`、Fast 工具测试、SPAR 原生控制器测试、逐步录像回放及 `audit_models.py --verify-digest`。全部 180 个起点记录与 180 段录像核验通过，模型与仿真服务已释放。原始回复、录像和连接参数保留在私有实验目录。
- 这是共用开发初态的执行系统对照。后续使用留出初态，另测预抓状态提示与停稳确认对 Place 和 Pick 的影响，保持本轮结果不变。

## 既往记录 · LIBERO 四类原子技能与五个模型

2026-12-28 在 `work/libero-atomic-qa` 完成[固定脚本与判分器](../experiments/atomic_libero/README.md)。Fast-RUA 固定于 `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1`，PyRUA-Lean 固定于 `fbabc0e341b0aad39cde12dd5c49e34a112846b3`。本轮仅使用物理仿真和规则控制，没有调用这两个基线或模型服务。

- 每类 3 个变体，每个变体 3 个有效初态。Pick、Place、Open、Close 各通过 9/9。Place 从已抓稳起算。关微波炉的初态 20 因起始开度不足，按前置条件换为 23。
- 按实验目录中的命令运行 `run.py`、`verify.py --videos` 与 `episode.py`。36 局共 4,746 个控制步，36 局重放一致，无超时或中断。36 局静止对照及 36 条去除关键证据的合成反例均未通过。四段录像逐帧检查通过。仓库检查使用 `bash scripts/check.sh` 和 `bash scripts/check.sh --vision`。
- 下表固定五份模型的来源，覆盖 42 个推理相关文件及模型说明，共 130,092,657,494 字节。忽略仓库管理和上传缓存元数据。核对上游 LFS SHA-256 或 Git blob ID、对象存储回读、张量偏移与分片索引。Transformers 5.17.0 离线加载配置、处理器和分词器，在 meta 设备核对张量名称和形状。没有执行模型前向计算。

| 模型 | 路径变量 | 上游版本 | 张量数 |
| --- | --- | --- | ---: |
| Fast-RUA-27B-SFT | `MODELS_27_SFT` | [`00c03a17e15d7fc08feee49199fb936a84b1a177`](https://huggingface.co/Haodong082399/Fast-RUA-27B-SFT/tree/00c03a17e15d7fc08feee49199fb936a84b1a177) | 1,184 |
| Fast-RUA-9B-SFT | `MODELS_9B` | [`fe3303b771c8ffac285607e38e993d57e4840f80`](https://huggingface.co/Haodong082399/Fast-RUA-9B-SFT/tree/fe3303b771c8ffac285607e38e993d57e4840f80) | 760 |
| SPAR-9B-CPT | `SPAR_CPT` | [`4c2106721e95c90b6a0a512396baf71fedcb15f7`](https://huggingface.co/manyuan97/SPAR-9B-CPT/tree/4c2106721e95c90b6a0a512396baf71fedcb15f7) | 760 |
| SPAR-9B-CoSFT | `SPAR_COSFT` | [`910300522e370b6189c3f1a0d5868b282689b90c`](https://huggingface.co/manyuan97/SPAR-9B-CoSFT/tree/910300522e370b6189c3f1a0d5868b282689b90c) | 760 |
| SPAR-9B-RL-LIBERO-Fast | `SPAR_LIBERO` | [`a19d1a20647ebfb1e4577878308d1cddf9f2c649`](https://huggingface.co/manyuan97/SPAR-9B-RL-LIBERO-Fast/tree/a19d1a20647ebfb1e4577878308d1cddf9f2c649) | 760 |

在已设置 `RUA_MODEL_ROOT` 的部署环境，从仓库根目录复核独立清单。原部署清单保持不变。

```bash
set -eu
source scripts/model_paths.sh
(
    cd "$RUA_MODEL_ROOT"
    echo '604c6401387ba2f7bdb976c1a248eba53686a6467b87f16a051c7c86d72bd628  SHA256SUMS.atomic5' | sha256sum -c -
    sha256sum -c SHA256SUMS.atomic5
)
```

当时的计划是先冻结评测初态与观测接口，再分模型验证工具协议和单次请求计时。开发集成功率只用于回归。模型侧不能获得模拟器真值或固定脚本轨迹。

## 既往记录 · Qwen3.8-27B 训练权重

2026-12-27 核验 [Qwen/Qwen3.8-27B 固定版本](https://huggingface.co/Qwen/Qwen3.8-27B/tree/37561816e66b5b9153b1b64c10968c18c1e6f4a0) 的完整快照。32 个文件共 55,586,107,015 字节，含 18 个权重分片。核对官方 LFS SHA-256 或 Git blob ID，写入后从对象存储另行全量回读。训练权重单独使用 `SHA256SUMS.Qwen3.8-27B`，原部署清单不变。

Transformers 5.17.0 离线加载配置和处理器，在 meta 设备构建模型并核对 1,184 个张量的名称和形状。官方索引包含 1,199 个张量，另有 15 个 MTP 张量，均保留在权重中。本次未运行训练或前向计算。训练前需另行准备数据、算力和输出目录。

在单独的训练终端中设置 `RUA_MODEL_ROOT` 后，从仓库根目录执行以下检查。最后一行只设置当前终端的训练输入路径，供上游 `Fast-RUA/sft/scripts/run_sft_qwen27b.sh` 使用。

```bash
set -eu
source scripts/model_paths.sh
(
  cd "$RUA_MODEL_ROOT"
  printf '%s  SHA256SUMS.Qwen3.8-27B\n' 'effc39443ce5adc1be2b9153aeeb15ff86d32674eff9a6a4e0378c6d57c77f3f' | sha256sum -c -
  sha256sum -c SHA256SUMS.Qwen3.8-27B
)
export MODEL_PATH="$QWEN_27B_BASE"
```

## 既往记录 · 部署权重统一存放到对象存储

2026-12-27 完成 9 套主模型和辅助权重的迁移校验。64 个文件共 196,120,205,156 字节，包含配置、分词器与索引。在挂载目录独占写入 16 KiB，关闭后读回并删除测试对象。随后逐文件对比源端与目标端 SHA-256，再由独立进程按清单重读全量。13 个 safetensors 文件的数据范围、3 份分片索引和 27B-Real 的 1,184 个张量均通过检查。共享来源保留原件。

部署前按[统一权重目录](fast_rua_arx5.md#统一权重目录)设置私有环境变量并核验清单。9B 实验脚本支持统一目录和原来的独立路径。27B-Real 在隔离内存盘执行冷启动准备，主权重、DFlash2、SAM3 均通过校验，临时副本已释放。原生 harness 和两份基线版本保持不变。运行 `bash scripts/check.sh` 和 `bash scripts/check.sh --vision` 分别通过 31 和 51 项单测。本轮未启动推理服务，未进行真机操作。下次上线时按部署文档重新检查端口、模型身份及只读探针。

## 既往记录 · Fast-RUA-27B-Real 双卡服务通过验收

[项目 Mac 部署文档](fast_rua_arx5.md)使用独立的 Fast-RUA 硬件适配方案。2026-12-26 双卡释放后，27B-Real 自动启动并通过[服务验收](../experiments/fast27_real/README.md)。2026-12-27 再次检查了模型身份、服务参数和健康状态。固定 Fast-RUA `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1`、PyRUA-Lean `fbabc0e341b0aad39cde12dd5c49e34a112846b3`，后者未参与。两卡 RTX PRO 5000 72 GB 均通过 BF16 计算和 P2P 可用性检查。实测配置为 vLLM 0.31.0、TP=2、Qwen3.8-27B-DFlash2、7 个提议 token、温度 0.35、top-p 0.9，关闭 thinking，最大长度 65,536，最大并发 2。

[ModelScope 主权重](https://www.modelscope.cn/models/haodong123/Fast-RUA-27B-Real)版本 `9b832df9b828b8640b0a6c74389e45c576b5313f`。缓存与持久副本均通过 11/11 文件 SHA-256 校验，两分片摘要与 [Hugging Face 固定版本](https://huggingface.co/Haodong082399/Fast-RUA-27B-Real/tree/77f167782d73a411d4f84646ed8eca9b7bcce2b1)一致。索引与 1,184 个 BF16 张量逐项匹配。原生 SAM3 用一张 512×384 的存档仿真图做文本及点提示，均返回覆盖魔方的掩码。只验证接口可用性。

原生客户端首个三视图请求耗时 8,344.61 ms。随后 3 个相同输入的请求均返回格式有效的 Python 工具调用，平均首 token 252.80 ms、引擎 717.84 ms、网关往返 1,045.01 ms。接受 135 / 301 个草稿 token（44.85%）。仅在仿真图上核对协议和计数，未执行生成代码，未测实机动作、成功率或配对加速倍数。接下来开发 Fast-RUA 原生 ARX5 只读 Session 与假控制器。

[仓库首页](../README.md)现按评测、模型、数据与部署组织。运行 `bash scripts/check.sh` 检查固定版本、两份评测方案、桥接、推理探针和计时工具。安装可选视觉依赖后用 `bash scripts/check.sh --vision` 增测标定、几何和仿真评分。基础检查通过 31 项单测，含视觉的完整检查通过 51 项。离线测试使用模拟响应，连接既有服务的命令见[复核步骤](../experiments/fast27_real/README.md#复核步骤)。

## 既往记录 · 双臂夹爪

[右爪搬运魔方](../experiments/cube_sim/README.md)完成 12 局仿真配对。三个固定起点各跑一次，已知位置脚本和带 RGB 定位、几何约束的双臂模型各通过 3/3。模型直接给增量和只加坐标、抓取提示均为 0/3。约束版平均落点平面误差 0.38 mm，平均逻辑时长 12.15 s。采用 AsyncRUA 校正和预测接口、SPAR-9B-RL-RoboDojo 和自定义仿真执行层，未连接实机。

验证使用 `bash scripts/check.sh` 和仿真环境中的 `python -B -m unittest discover -s experiments/cube_sim -v`。11 项单测通过，12 局控制量重放、3 局受约束模型动作复算和 7 条视频解码均通过。结果限于已知尺寸、无遮挡黄色顶面和仿真相机。下一步测朝向、颜色和标定扰动，实际硬件参数仍待确认。

已整理[项目 Mac 接手清单](bimanual_mac_handoff.md)，区分项目 Mac、推理服务器和现场控制电脑的职责。换机后先复核只读访问和双臂格式测试，再核对带采集时刻的真实观测。首轮尚缺现场控制电脑的连接信息，实机模型回复和执行结果均未测。

[双臂离线接口检查](../experiments/bimanual_observation/README.md)已完成。用 `python -B -m unittest discover -s experiments/bimanual_observation -v` 验证，5 项通过。上游单臂预测器不能直接消费双臂字段。优先核对实时观测的时间戳、双臂公共坐标系与夹持中心，按完整回复检查非操作侧。尚无实机推理或抓放成绩。当前仅做协议验证，未运行 Real2Sim。

## 上一轮 · 真机灵巧手

[R1 复测和容错](../experiments/tabletop_rgb/r1.md)完成。保持抓放脚本和判分器不变，15 个初始位置的严格成功率与 V2 相同，均为 11/15。R1 返回定位 12/15，公共 11 点 XY 均值从 0.135 变为 0.153 mm。另测 288 组偏移，14 mm 是抓起并搬运全部通过的最大已测半径，严格整局在 0.25 mm 就有失败。216 局出现松手后再接触。仅仿真，优先复核拇指卸载与撤指。验证使用 `bash scripts/check.sh`、桌面及 RGB 测试、初始观测复算、实际控制量重放及全量配对检查。

[右手 Real2Sim 几何对齐](../experiments/real2sim_rgb/README.md)已完成 6 局历史 RGB 录像的离线拟合、选型与验证。最终两局中，头部看右手的平均轮廓距离从 3.21 降至 2.81 px，右腕从 11.75 降至 10.94 px。独立仿真副本使用 P2 安装与头部参数、单独拟合的右腕相机位姿。接触时右腕误差仍大，头部看左手退步。未验证真机物体定位或抓放。下一步核对独立桌面基准。验证使用 `bash scripts/check.sh`、仿真环境中的 `python -B -m unittest discover -s experiments/real2sim_rgb -v` 和逐帧配对汇总。仅在机器人模型和完整场景上比对正运动学，原版本保留。

右手无盖钢杯搬运已完成[固定脚本仿真](../experiments/tabletop/README.md)和[纯 RGB 定位对照](../experiments/tabletop_rgb/README.md)。后者锁定同一套抓放动作与判分器。改进版原网格严格通过 8/9，新增位置 3/6，合计 11/15。14 局返回定位，平均 XY 误差 0.147 mm，另有 1 局定位拒绝。末秒稳定 14/15。已知尺寸、仿真标定、静态目标，每位置一次。尚未验证模型与真机。

验证使用 `bash scripts/check.sh`、`python -B -m unittest discover -s experiments/tabletop -v` 和仿真环境中的 `python -B -m unittest discover -s experiments/tabletop_rgb -v`。复核初始图像和关节读数，独立重放每一局已执行的控制量。下一步检查标定扰动、遮挡及松手接触。设备准备与三模型接入背景参见[真机交接入口](real_robot_handoff.md)。精确入架和纸盒入篮后置。

## L20Z 与 RTX PRO 5000 的 LIBERO-PRO 配对评测

[跨硬件方法、汇总和对照脚本](../experiments/hardware_libero_pro/README.md)沿用同一批 80 个组合各 3 个初态。Fast-RUA 固定在 `5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1`，PyRUA-Lean 固定在 `fbabc0e341b0aad39cde12dd5c49e34a112846b3`，后者未参与本次评测。AsyncRUA 使用原有冻结清单。

L20Z 的 27B DFlash2 双卡和 9B DFlash 单卡各已完成 240 局。27B 成功 198 局，2,395 轮，51,748 步。9B 成功 153 局，2,590 轮，58,650 步。480 条视频逐局核验通过。每局都记录到草稿提议，未把编译或初始化错误计为任务失败。两组均比同任务的 RTX PRO 5000 推理快，分别少成功 4 局和 11 局。

AsyncRUA 单卡已完成 240 局，188 局成功，32 局耗尽控制步预算，20 局达到轮数上限。8,218 轮，含等待共 56,865 步，240 条视频共 57,105 帧。L20Z 三组合计 720 局，全部视频已核验。两种硬件的样本按任务与初态完整配对。AsyncRUA 有 236 组双视角初始图像跨机器逐字节相同。4 组有差异，另报图像相同子集。详见[配对与成功局统计](../experiments/hardware_libero_pro/README.md)。

验证使用 `bash scripts/check.sh`、`python -B -m unittest discover -s experiments/hardware_libero_pro -v` 和 `python -B -m unittest discover -s experiments/fast9_libero_pro -v`。正式汇总不加 `--partial`。回放脚本、逐局记录、权重和视频按各自访问范围管理，公开文档仅含方法和汇总。

## RTX PRO 5000 上的 Fast-RUA 9B DFlash v1 复测

[复测协议及整局计时](../experiments/fast9_libero_pro/README.md)已归档。普通 9B 在 171 局时按要求停止，成功 113 局。加速版前 84 局单副本，后 156 局双副本，每个副本独立使用一张卡。总计 240 个唯一结果，成功 164 局，2,528 轮，56,674 步。27B 双卡成功 202 局，2,340 轮，50,326 步。整局时间扣除仿真物理和渲染，加入 20 Hz 动作执行，保留工具调用和反馈处理。

## RTX PRO 5000 上的 AsyncRUA 子集评测

[清单、复现命令和计时口径](../experiments/async_libero_pro/README.md)已整理。运行时保留上游模型与调度，采用 80 个任务与扰动组合，每项使用初态 20、21、22。全部 240 局已完成。成功 184 局（76.67%），56 局用完控制步预算。未出现无效指令终止或基础设施中断。6,341 轮，79,077 个控制步。初始画面与预检一致，240 条录像解码共 79,317 帧。原始数据与视频保留在实验机。

每轮更新和预测合计 611.02 ms，每局平均等待 4.37 s，官方逻辑时长 16.47 s，主机实耗 50.00 s。以上包含失败局。当前结果仅代表清单内的样本，未运行同步对照。下一次对比应复用同一清单和计时方式。

## 当前可复用的工作

- 固定 Fast-RUA 和 PyRUA-Lean Coder 两个基线，分别使用原生决策循环。[接入说明](../codex_bridge/README.md)记录 Codex 桥接的边界和运行方式。
- [评测清单](../eval50/README.md)包含 LIBERO 的 20 个任务、每任务 5 个初态，以及 RoboDojo 的 27 个任务、每任务 5 个布局。合计 235 个配置，每个后端单独执行。清单行数不能用于推断成功率。
- [数据](data.md)和[技能](skills.md)分别记录资源用途、调用条件和待实现能力。
- 两台 Mac 使用同一份交接记录。发布脚本从已推送的 main 生成独立服务器副本，随附固定版本的两个子模块。

## 验证和接手

[AsyncRUA 配对实验](../experiments/async_libero_pro/README.md)在对应实验目录中另用 `python3 scenes.py --manifest-only` 核对清单，运行后用 `python -B report.py --check-video --final` 核对计时、步数和视频。

接手时先按[协作说明](sync.md)更新本地副本并核对服务器版本。准备新增评测前，先对照已有实验记录确认后端、环境、任务、seed 和布局的完成情况，再分配尚未执行的组合。真实运行的结果按[交接模板](handoff.md)记录，区分预演、有效局与中断局。
