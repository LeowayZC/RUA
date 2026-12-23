# 两台 Mac 如何交接

## 第一次使用

两台机器各维护一个独立的 Git 工作副本。按[首页](../README.md)拉取子模块并安装测试依赖。已有普通克隆时运行 `bash scripts/bootstrap.sh`，直接拉取固定提交。不要使用 GitHub 的源码 ZIP 替代含子模块的克隆。

每台机器单独完成 GitHub 的写入身份验证。只读克隆公开项目无需写入授权。真实推理时再在本机登录 Codex CLI。

```bash
cp -n .env.example .env
# 编辑 .env 后，在需要它的终端中加载
source .env
```

| 变量 | 作用 |
| --- | --- |
| RUA_HARNESS_ENV | 为 Fast 环境准备的本地配置文件 |
| RUA_CODEX_MODEL | 当前账号可用的模型标识，可用单局的 --model 覆盖 |

SSH 连接保留主机密钥校验。首次连接先独立核对主机指纹。桥接临时口令在启动时生成，详见[桥接说明](../codex_bridge/README.md)。不要通过 Git 同步登录文件、令牌、私钥或内部路径索引。

## 日常协作

在干净的 main 上更新。同步脚本拒绝覆盖未提交的修改，拉取时只允许快进。

```bash
git switch main
bash scripts/sync.sh
source .venv/bin/activate
git switch -c work/observation-tools
```

修改后检查差异，按文件选择要提交的内容。下面以文档为例。

```bash
bash scripts/check.sh
git add docs/skills.md
git diff --cached
git commit -m "Document observation tools"
git push -u origin HEAD
```

另一台 Mac 接手尚未合并的分支时，在干净的副本运行以下命令。若本地已经有该分支，使用 `git switch work/observation-tools` 后执行 `git pull --ff-only`。

```bash
git fetch origin
git switch --track origin/work/observation-tools
git submodule update --init
```

两台机器同时开发时使用两个分支，经 Pull Request 合并。每轮更新[最近进展](progress.md)，实验按[交接模板](handoff.md)记录。Git 只能同步已推送的改动。另一台 Mac 在下次接手时更新工作副本，未保存的编辑和 Codex 对话各自保留。

## 主分支发布到服务器

每台负责发布的 Mac 用自己的 SSH 身份。将连接配置放在仓库内已忽略的 `.private/ssh_config`，使用 OpenSSH 的 `Host rua-release` 别名，填写本机已授权的 HostName、User、IdentityFile 和 IdentitiesOnly。独立核对服务器主机指纹并保存到本机 known_hosts。把服务器上的专用绝对目录写入 `.private/release-root`，单行路径以 `/rua_sync` 结尾。两台 Mac 指向同一个目录。不要提交这些配置。

合并或推送后，在干净的 main 上运行以下命令。新克隆先按首页初始化。

```bash
bash scripts/sync.sh
source .venv/bin/activate
bash scripts/check.sh
python3 scripts/publish.py
git rev-parse HEAD
git submodule status
```

对照发布脚本和最后两条命令的提交号。脚本先从 GitHub 获取 main，确认与本机 HEAD 相同。它通过 SSH 发送三个提交及其对应目录树，不传输提交历史、工作区临时文件、环境或本机 Git 配置。服务器需要 Bash、Git、GNU tar、GNU coreutils 和 flock，无需访问 GitHub。

服务器将版本存入 `releases/<提交号>/`，验证后原子切换 `current` 链接。重复发布同一提交只核验已有副本。遇到并发变更、非快进、校验失败或连接中断时先检查现场，在主线一致后重试。不在副本中写实验结果。长任务启动前用 `readlink -f current` 固定实际目录，输出写入独立运行目录。历史版本保留供复现，发布不会重启任务。

这些步骤在交接时执行，没有常驻后台进程。若当前机器只有 GitHub 权限，先推送进展，明确记录服务器待同步，由有权限的机器接手补发。

## 固定基线

基线实验中不要在子模块内直接改代码。要升级时单独提交两个版本引用、相应的 PINS 和实验变更说明，再验证两套协议。不要使用 `git submodule update --remote` 跟随上游浮动分支。

原始实验目录与公开工作副本相互独立。继续开发应在本仓库编辑。按需从历史目录挑选源码，先移除机器专属参数，再审阅提交内容。
