# HPDSync 开发约定

- 使用 `uv` 管理依赖；用 `uv run` 启动、执行脚本和测试。支持 Python 3.12+、Linux 和 Windows。
- 生产凭据仅存于项目 `.env`，不写入源码或版本控制。源目录只读，测试输入只在 `test_workspace/src/` 内创建和删改。
- 远端验证仅操作经过隔离的 OpenList Base Path 下的唯一测试子目录，并且只清理该目录；存储层拒绝删除 `""`、`"."`、`"/"`。
- 使用 `pathlib`、POSIX 相对路径及显式 UTF-8 编码。扫描不得跟随符号链接或 Windows junction，需在进入目录前应用排除规则；不可读文件不落库。
- WebDAV 使用 `httpx.AsyncClient`，逐段编码、逐级创建目录、分块上传，先上传同级临时文件，再用 `MOVE` 替换。非原子降级需显式授权。禁止引入同步网络库。
- SQLite 使用 WAL；状态绑定任务 ID、目标签名和相对路径。成功传输才更新记录。默认策略 `keep`；`mirror` 需全局确认。`trash` 和 `mirror` 使用异常删除比例熔断。
- RinUI 和 Qt 保持在主线程；独立守护线程运行 asyncio，通过 Qt 信号传递日志及进度。禁止将 asyncio 循环接入 Qt 主线程。修改 QML 前先检查已安装的 RinUI 组件。
- 验收依次运行核心和 OpenList 协议矩阵、离屏 GUI 启动和 Bridge 备份、临时目录清理。命令见 README。
