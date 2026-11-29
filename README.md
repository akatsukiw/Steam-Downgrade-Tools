# Steam 客户端降级工具 / Steam Client Downgrade Tool

把 Steam 客户端降级到历史版本。**无需 Python、无需外网归档**，从 GitHub 拉清单 → CDN 下载 → SHA256 校验 → 本地服务 → 让 Steam 自己完成降级。

Downgrade the Steam client to a historical version. **No Python required, no external archives required**: fetch the manifest from GitHub → download from the CDN → verify with SHA256 → serve locally → let Steam perform the downgrade itself.

两个工具都在 [v2.0 Release](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/tag/v2.0) 里，按需要选一个。
Both tools are available in the [v2.0 Release](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/tag/v2.0). Pick the one that suits you:

| | 一键工具（推荐）<br/>One-Click Tool (recommended) | 手动分离式工具<br/>Manual Step-by-Step Tool |
|---|---|---|
| 下载 / Download | [SteamDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamDowngradeTool_v2.0.zip) | [SteamManualDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamManualDowngradeTool_v2.0.zip) |
| 适合 / Best for | 想全自动完成 / Fully automatic | 想自己控制每一步 / Control every step |
| 依赖 / Requirements | 无（已编译）/ None (pre-compiled) | Windows 10/11 + PowerShell 5.1 |

## 一键工具（推荐）/ One-Click Tool (recommended)

[Download SteamDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamDowngradeTool_v2.0.zip)

解压后双击 `SteamDowngradeTool.exe`，自动打开浏览器界面，按页面操作即可：

1. 点「从 GitHub 拉取版本列表」，选一个历史版本（或直接拖入清单文件）
2. 点「开始下载」——多线程下载全部包，自动校验、断点续传
3. 填 Steam 安装目录（或自动检测），点「一键降级」
4. 工具自动校验 → 起本地服务 → 执行降级 → 写防更新配置

特点：单文件封装（Nuitka 编译，无需装 Python）、浏览器界面、自动校验、只关你选中的那个 Steam 实例。
源码：`SteamDowngradeTool.py`（仅标准库，可用 Python 3.12/3.13 直接运行）。

Unzip and double-click `SteamDowngradeTool.exe`. A browser interface opens automatically; just follow the on-screen steps:

1. Click "Fetch version list from GitHub", pick a historical version (or drag in a manifest file directly)
2. Click "Start download" — all packages are downloaded with multiple threads, verified automatically, and support resume
3. Enter the Steam install directory (or auto-detect it), then click "One-Click Downgrade"
4. The tool verifies → starts a local service → performs the downgrade → writes a config to block auto-update

Features: single-file packaging (compiled with Nuitka, no Python install needed), browser UI, automatic verification, and it only closes the specific Steam instance you selected.
Source: `SteamDowngradeTool.py` (standard library only, runs directly on Python 3.12/3.13).

## 手动分离式工具 / Manual Step-by-Step Tool

[Download SteamManualDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamManualDowngradeTool_v2.0.zip)

解压后得到四个文件，把「生成链接 / 下载 / 降级」拆开手动操作：

| 文件 / File | 用途 / Purpose |
|---|---|
| `index.html` | 导入清单 → 生成下载链接，内含完整操作指南 / Import a manifest → generate links, with a full walkthrough |
| `本地CDN降级.bat` | 启动器，把下载文件夹拖到它上面 / Launcher — drag your download folder onto it |
| `local_cdn_core.ps1` | 主逻辑：校验文件、起服务、执行降级 / Verify files, start the service, run the downgrade |
| `_local_cdn_server.ps1` | PowerShell 本地 HTTP 服务 / PowerShell local HTTP server |

流程：打开 `index.html` → 拖入清单 → 导出「方案 2 package 链接」→ 自己下载全部包 → 包和清单放同一文件夹 → 拖到 `本地CDN降级.bat`。环境要求 Windows 10/11 + PowerShell 5.1（系统自带）。

Unzip to get four files. The "generate links / download / downgrade" stages are split for manual operation. Workflow: open `index.html` → drag in a manifest → export the "Solution 2 package links" → download all packages → put the packages and the manifest in the same folder → drag that folder onto `本地CDN降级.bat`. Requires Windows 10/11 + PowerShell 5.1 (built into Windows).

## 在线网页工具 / Online Web Tool

[清单转下载链接（在线版）](https://akatsukiw.github.io/Steam-Downgrade-Tools/) — 拖入清单生成两类下载链接。网页只生成链接，实际下载和降级仍需本地工具。

[Manifest to download links (online)](https://akatsukiw.github.io/Steam-Downgrade-Tools/) — drag in a manifest to generate two kinds of download links. The web page only generates links; the download and downgrade still require the local tools.

## 降级原理（简述）/ How It Works (brief)

Steam 客户端更新靠一份 manifest 清单 + 内容寻址的 CDN 文件。旧版本的文件永久留在 Valve CDN 上，只要拿到旧清单就能还原整个旧客户端。本工具把旧清单和包放到本地 HTTP 服务，让 Steam 的更新器从本机「下载」，走官方的完整解压流程——比改 `-overridepackageurl` 指外部归档更稳定。

Steam client updates rely on a manifest plus content-addressed CDN files. Old version files remain permanently on Valve's CDN, so with the old manifest you can restore the entire old client. This tool places the old manifest and packages on a local HTTP service and lets Steam's updater "download" from localhost, going through the official extraction flow — more reliable than pointing `-overridepackageurl` at an external archive.
