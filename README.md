# HPDSync

基于 **Python 3.12+**、**PySide6** 与 **RinUI（Fluent Design）** 构建的跨平台增量备份桌面工具，支持将本地只读源目录增量同步到 **本地目录** 或 **OpenList / WebDAV** 存储端点。

同一本地源目录可配置多个独立任务，分别备份至不同目标；每个任务拥有独立的 SQLite 状态记录、排除规则、删除策略、定时调度与实时文件监听。

---

## 功能特性

- **多端点管理**：集中配置多个本地存储根目录和 OpenList WebDAV 端点，任务只需绑定端点并指定相对子目录；WebDAV 凭据统一保存在 `.env`，不写入 `config.json`。
- **增量同步引擎**：基于 SQLite WAL 持久化文件状态（绑定任务 ID、目标签名与 POSIX 相对路径），可选 SHA-256 严格哈希校验与目标端大小校验。
- **原子 WebDAV 传输**：基于 `httpx.AsyncClient` 全异步实现，逐段路径编码、逐级创建目录、分块流式上传至同级临时文件再通过 `MOVE` 原子替换；非原子降级需在设置中显式授权。
- **源目录只读与安全删除**：
  - 扫描阶段不跟随符号链接或 Windows Junction，进入目录前即应用类 `.gitignore` 排除规则，不可读文件不落库。
  - 删除策略支持 `keep`（默认，保留目标文件）、`trash`（归档至 `_trash/YYYY-MM-DD/`）与 `mirror`（需全局开关确认）。
  - `trash` 和 `mirror` 均受异常删除比例熔断保护（已有至少 10 项活动记录且缺失超过一半时自动中止）。
- **实时监听与定时调度**：
  - 支持按分钟定时运行（0 表示仅手动）与实时文件监听（基于 `watchdog`，5 秒静默防抖后自动增量备份；任务运行期间触发的变动会自动排队补跑一次）。
  - 关闭或最小化窗口时自动驻留系统托盘，支持 `--silent` 静默启动。
- **Fluent Design 桌面界面**：基于 RinUI 重写，提供「备份任务 / 存储端点 / 运行日志 / 设置」四页式导航、目录选择器、实时进度条、日志筛选与深浅主题切换。

---

## 快速开始

### 环境要求

- Python 3.12+
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Windows 10/11 或带 Qt 兼容窗口系统的 Linux 桌面环境（托盘功能依赖桌面环境支持）

### 安装与运行

在项目根目录执行：

```console
uv sync --extra desktop
uv run --extra desktop main.py
```

静默启动到系统托盘（不主动打开主窗口）：

```console
uv run --extra desktop main.py --silent
```

> 关闭或最小化窗口时，若系统托盘可用，程序会继续驻留后台执行定时与实时监听任务；可通过托盘菜单 **Open HPDSync** 恢复窗口，或点击 **Quit** 完全退出。若系统无托盘，`--silent` 仍会在后台运行，需通过进程管理器结束。

### 开机自启（可选）

HPDSync 不会自动修改系统启动项，可按需手动配置：

- **Windows（任务计划程序）**：新建“登录时”触发的任务，程序填写 `uv.exe` 绝对路径，参数填写 `run --extra desktop main.py --silent`，起始于填写项目根目录的绝对路径。
- **Linux（桌面启动应用）**：将 `<uv 绝对路径> run --extra desktop main.py --silent` 加入启动应用，并将工作目录设为项目根目录。

---

## 界面与配置说明

### 1. 存储端点（`存储端点` 页）

- **本地目录**：填写或浏览选择本地绝对根目录。
- **OpenList / WebDAV**：填写 Base URL、用户名和密码。凭据会写入 `.env` 文件（默认 OpenList 端点对应 `WEBDAV_URL`、`WEBDAV_USER`、`WEBDAV_PASS`，新增端点按端点 ID 独立命名），不会明文保存在任务配置中。
- 正在被任务引用的端点无法直接移除；移除端点不会删除目标端已备份的文件。

### 2. 备份任务（`备份任务` 页）

- 选择只读本地源目录、目标存储端点及相对子目录（本地端点可留空，WebDAV 端点必须指定非空子目录）。目标目录不允许与任何已配置的源目录或应用数据目录重叠。
- 支持配置排除规则（类 `.gitignore` 语法，每行一条；新增排除规则不会删除远端已有备份）、删除策略（`keep` / `trash` / `mirror`）、定时周期（分钟）、SHA-256 严格哈希、远端大小校验以及实时文件监听。
- 开启实时监听后不会立即执行首次备份，建议先手动点击「立即运行」完成基线同步。

### 3. 运行日志（`运行日志` 页）

- 实时展示运行日志，支持按关键词和日志级别（`INFO` / `WARNING` / `ERROR`）筛选、一键复制及快速打开数据目录。
- 完整日志以 UTF-8 编码轮转保存在应用数据目录下的 `hpdsync.log`。

### 4. 设置（`设置` 页）

- **外观**：支持跟随系统、浅色、深色模式切换。
- **备份安全与性能**：
  - `允许镜像任务永久删除目标文件`：未开启时，`mirror` 策略任务会自动降级为 `keep`。
  - `允许非原子 WebDAV 替换`：仅当目标挂载不支持 `MOVE` 且可接受上传失败导致旧备份丢失时开启。
  - `并发上传任务数`：1 ~ 32，默认 4。
- **数据目录**：`config.json`、`state.sqlite` 与 `hpdsync.log` 均保存在操作系统的应用数据目录中；旧版本任务配置会自动迁移至多端点结构。

> 注意：WebDAV 镜像模式不会自动删除空目录（避免 WebDAV 集合 `DELETE` 误删并发写入内容）；本地镜像模式会清理已变空的目录。

---

## 构建发行包

仓库内置 GitHub Actions（`.github/workflows/build.yml`）：

- 推送 `v*` 标签后自动构建并发布 `HPDSync-windows-x64.zip` 与 `HPDSync-linux-x64.tar.gz`。
- 也可在 GitHub Actions 中手动触发 **Build HPDSync** 下载构建产物。

本地复现 PyInstaller 打包：

```console
uv sync --locked --no-dev --python 3.12 --extra desktop --group build
uv run pyinstaller --noconfirm --clean HPDSync.spec
```

运行发行包时请保留完整的 `HPDSync` 目录（含 `_internal`），直接运行 `HPDSync.exe`（Windows）或 `HPDSync`（Linux），支持 `--silent`。发行包不包含源码目录的 `.env`，界面保存的 WebDAV 凭据会写入用户应用数据目录的 `.env`。

> 若后续新增了未白名单化的 Qt QML 模块导入，请同步检查 `packaging/hooks/hook-PySide6.QtQml.py` 并重新验证打包产物启动。

---

## 项目结构

```text
HPDSync/
├── main.py                  # Qt 主线程入口、RinUI 窗口与系统托盘
├── bridge/
│   └── app_bridge.py        # Qt/QML 桥接层、独立 asyncio 守护线程与调度/监听管理
├── core/
│   ├── config.py            # Pydantic 配置模型与旧配置迁移
│   ├── database.py          # SQLite WAL 状态存储
│   ├── engine.py            # 增量同步引擎与异常删除熔断
│   ├── scanner.py           # 只读安全扫描与 pathspec 排除
│   ├── watcher.py           # watchdog 实时目录监听
│   └── storage/             # 本地与 OpenList WebDAV 异步存储后端
├── ui/
│   ├── MainWindow.qml       # FluentWindow 主框架与侧边导航
│   ├── components/
│   │   └── AppPage.qml      # 通用 Fluent 页面容器
│   └── pages/
│       ├── TasksPage.qml    # 备份任务管理与实时进度
│       ├── EndpointsPage.qml# 存储端点管理
│       ├── LogsPage.qml     # 运行日志查看与筛选
│       └── SettingsPage.qml # 主题、安全开关与并发设置
├── packaging/               # PyInstaller Qt QML 裁剪 Hook
├── HPDSync.spec             # PyInstaller 打包配置
└── tests/                   # 单元测试、OpenList 联调测试与离屏 GUI 冒烟测试
```

---

## 测试与验收

### Linux / macOS

```sh
uv run pytest -m 'not live'
uv run pytest -m live
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software uv run --extra desktop -m tests.gui_smoke
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software uv run --extra desktop -m tests.gui_smoke --silent
```

### Windows PowerShell

```powershell
uv run pytest -m "not live"
uv run pytest -m live
$env:QT_QPA_PLATFORM="offscreen"; $env:QT_QUICK_BACKEND="software"; uv run --extra desktop -m tests.gui_smoke
$env:QT_QPA_PLATFORM="offscreen"; $env:QT_QUICK_BACKEND="software"; uv run --extra desktop -m tests.gui_smoke --silent
```

- `pytest -m live` 需要 `.env` 中配置隔离过的 OpenList 测试账号与 Base Path，仅在远端创建并清理随机命名的 `agent_e2e_run_*` 子目录；未配置 `.env` 时自动跳过。
- 离屏 GUI 冒烟测试验证 QML 零警告加载、窗口可见性、进度信号与本地端到端备份，不验证原生系统托盘交互。
