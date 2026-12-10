# HPDSync

将本地文件增量备份到本地目录或 OpenList WebDAV。为同一来源配置多个独立任务，即可备份到多个目标。每个任务都有独立的目标状态，可手动运行或按分钟定时运行；程序关闭后不会继续调度。

## Linux 和 Windows 启动

安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，在 `hpdsync` 项目目录下执行：

```console
uv sync --extra desktop
uv run --extra desktop main.py
uv run --extra desktop main.py --silent
```

Linux 桌面须提供 Qt 兼容的窗口系统；托盘需要桌面环境支持。Windows 可用 PowerShell 执行相同命令。关闭或最小化窗口时，若有托盘，程序会继续驻留；使用托盘的 **Open HPDSync** 恢复窗口，使用 **Quit** 完全退出。

开机自启不会自动注册。Windows 可在任务计划程序中创建“登录时”任务：程序使用 `uv.exe` 的绝对路径，参数填 `run --extra desktop main.py --silent`，“起始于”填写项目的绝对路径。Linux 可将同一命令（使用 `uv` 的绝对路径）添加到桌面环境的启动应用，并将工作目录设为项目根目录。`--silent` 从不主动显示窗口；没有托盘时仍会后台调度，需从进程管理器结束。

## 二进制发行包

推送 `v*` 标签后，GitHub Actions 会构建并发布 `HPDSync-windows-x64.zip` 和 `HPDSync-linux-x64.tar.gz`。也可在 Actions 中手动运行 **Build HPDSync**，从运行详情下载构建产物，不会创建 Release。

解压并保留整个 `HPDSync` 目录（含 `_internal`），运行 `HPDSync.exe`（Windows）或 `HPDSync`（Linux）。可在任意工作目录启动，也支持 `--silent`。发行包不包含项目 `.env`，通过界面保存的 WebDAV 凭据会写入用户应用数据目录的 `.env`。Linux 应使用与构建机兼容的发行版，并安装 Qt 所需的 X11/EGL 运行库。

在目标平台复现打包：

```console
uv sync --locked --no-dev --python 3.12 --extra desktop --group build
uv run pyinstaller --noconfirm --clean HPDSync.spec
```

打包配置会排除未使用的 Qt 模块，并限制原生 QML 插件集合。添加新的 Qt QML 导入时，请检查 `packaging/hooks/hook-PySide6.QtQml.py` 并重新验证发行包启动。

## 配置和删除行为

在 **Settings → Storage endpoints** 添加、编辑或移除多个端点。本地端点填写绝对根目录；WebDAV 端点各自填写 Base URL、账号和密码。已有的 `.env` 变量 `WEBDAV_URL`、`WEBDAV_USER` 和 `WEBDAV_PASS` 属于默认的 OpenList 端点；新增端点的连接信息也都独立保存在 `.env`，不写入任务配置。

新建或编辑任务时，选择端点并填写相对于该端点的子目录，例如 `backups/laptop`。本地任务可留空，直接备份到端点根目录；WebDAV 任务须指定非空子目录。目标不能与任何已配置的本地源目录重叠。正在被任务引用的端点不能移除；换绑和移除端点不会清理原有备份。旧任务会自动迁移并保留原目标。任务配置、SQLite 状态及 UTF-8 日志保存在操作系统的应用数据目录。

任务编辑器可开启「实时监听文件变化（自动增量备份）」，默认关闭。程序运行期间（包括静默驻留），增删改或重命名未排除的文件后，连续 5 秒没有新变化才会触发同步。若此时已有备份在运行，请求会排队，同一任务只保留一次补跑。开启监听不会立即执行首次备份，可先手动运行一次。

- `keep`（默认）：备份文件保留；`trash`：归档到 `_trash/YYYY-MM-DD/`；`mirror`：启用全局开关后永久删除，否则按 `keep` 处理。
- 已有至少 10 项活动记录且缺失超过一半时，`trash` 和 `mirror` 会中止。新增排除规则不删除已有备份。
- WebDAV 默认不允许非原子替换。只有挂载不支持 `MOVE` 且接受失败可能导致旧备份丢失时，才在 Settings 启用对应开关。WebDAV 镜像不会自动删除空目录，因为 WebDAV 的集合 `DELETE` 可能递归删除同时被其他客户端新建的内容；本地镜像可清理已空的目录。

## 验收

```sh
uv run pytest -m 'not live'
uv run pytest -m live
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software uv run --extra desktop -m tests.gui_smoke
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software uv run --extra desktop -m tests.gui_smoke --silent
```

真实 WebDAV 测试需要隔离过的账号和 Base Path，只会创建和清理随机命名的 `agent_e2e_run_*` 子目录。没有 `.env` 凭据时会跳过。离屏测试验证窗口、进度信号和本地备份，但不验证原生托盘交互。
