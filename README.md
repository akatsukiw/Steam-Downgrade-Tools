# Steam 本地 CDN 降级工具

无需 Python、无需外网归档。把旧版 Steam 的清单和包文件放到本地，让 Steam 从本机"下载"并完成降级。

## 两种用法

### 方式 A：一键工具（推荐）

`Steam一键降级.py`（或 `dist/Steam一键降级.exe`）单文件搞定全流程：

1. 双击运行，自动打开浏览器界面
2. 点「从 GitHub 拉取版本列表」，选一个历史版本
3. 点「开始下载」——多线程下载 20 个包 + SHA256 校验
4. 填 Steam 目录（或自动检测），点「一键降级」
5. 工具自动校验 → 起本地服务 → 执行降级 → 写 cfg

exe 版无需安装 Python（8MB，双击即用）：[下载 Steam一键降级.exe](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v1.0/Steam.exe)。.py 版需要 Python 3。都只用标准库，零第三方依赖。

### 方式 B：分离式工具

`steam本地CDN降级/` 目录下四个文件：

| 文件 | 用途 |
|---|---|
| `index.html` | 导入清单 → 生成下载链接，内含完整操作指南 |
| `本地CDN降级.bat` | 启动器，把下载文件夹拖到它上面 |
| `local_cdn_core.ps1` | 主逻辑：校验文件、起服务、执行降级 |
| `_local_cdn_server.ps1` | PowerShell 本地 HTTP 服务 |

## 用法

1. 打开 `index.html`，按页面指引下载目标版本的 `steam_client_win64` 清单
2. 拖入清单，导出「方案 2 package 链接」，下载全部包
3. 把包和清单放进同一个文件夹，拖到 `本地CDN降级.bat` 上
4. 脚本自动校验文件、起服务、完成降级并写入防更新配置

环境：Windows 10/11 + PowerShell 5.1（系统自带）。

## 在线打开

网页工具可直接在线使用（拖入清单、生成链接）：<https://akatsukiw.github.io/Steam-Downgrade-Tools/>

注：网页只负责生成链接，实际降级仍需下载脚本文件到本地运行。

详细原理和操作步骤都在 `index.html` 页面里。
