# Steam 客户端降级工具

简体中文 | [English](README_en.md)

之前用的工具是下载包后删除你steam里面大多数目录文件然后解压进去，会导致查看steam版本时版本显示本地版本，不太喜欢就搞了这个工具。

把windows的Steam 客户端降级到历史版本。**无需 Python、无需外网归档**，从 GitHub 拉清单 → CDN 下载 → SHA256 校验 → 本地服务 → 让 Steam 自己完成降级。
两个工具都在 [v2.0 Release](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/tag/v2.0) 里，按需要选一个：

| | 一键工具（推荐） | 手动分离式工具 |
|---|---|---|
| 下载 | [SteamDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamDowngradeTool_v2.0.zip) | [SteamManualDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamManualDowngradeTool_v2.0.zip) |
| 适合 | 想全自动完成 | 想自己控制每一步，了解降级原理 |
| 依赖 | 无（已编译） | Windows 10/11 + PowerShell 5.1 |

## 一键工具（推荐）

[Download SteamDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamDowngradeTool_v2.0.zip)

解压后双击 `SteamDowngradeTool.exe`，自动打开浏览器界面，按页面操作即可：

1. 点「从 GitHub 拉取版本列表」，选一个历史版本（或直接拖入清单文件）。压缩包文件夹中预留了2个清单样本，点击后也可以下载。
2. 点「开始下载」——多线程下载全部包，自动校验、断点续传
3. 填 Steam 安装目录（或自动检测），点「一键降级」
4. 工具自动校验 → 起本地服务 → 执行降级 → 写防更新配置

特点：文件夹封装（Nuitka 编译，无需装 Python）

源码：`SteamDowngradeTool.py`（仅标准库，可用 Python 3.12/3.13 直接运行）。

## 手动分离式工具

[Download SteamManualDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamManualDowngradeTool_v2.0.zip)

解压后得到四个文件，把「生成链接 / 下载 / 降级」拆开手动操作：

| 文件 | 用途 |
|---|---|
| `index.html` | 导入清单 → 生成下载链接，内含完整操作指南 |
| `本地CDN降级.bat` | 启动器，把下载文件夹拖到它上面 |
| `local_cdn_core.ps1` | 主逻辑：校验文件、起服务、执行降级 |
| `_local_cdn_server.ps1` | PowerShell 本地 HTTP 服务 |

流程：打开 `index.html` → 拖入清单 → 导出「方案 2 package 链接」→ 自己下载全部包 → 包和清单放同一文件夹 → 拖到 `本地CDN降级.bat`。环境要求 Windows 10/11 + PowerShell 5.1（系统自带）。

## 在线网页工具

- [清单转下载链接（在线版）](https://akatsukiw.github.io/Steam-Downgrade-Tools/) — 拖入清单生成两类下载链接。网页只生成链接，实际下载和降级仍需本地工具。
- 若使用网页里的方案一，虽然简单但是会导致更新后steam版本显示为本地。
## 降级原理（简述）

Steam 客户端更新靠一份 manifest 清单 + 内容寻址的 CDN 文件。旧版本的文件永久留在 Valve CDN 上，只要拿到旧清单就能还原整个旧客户端。本工具把旧清单和包放到本地 HTTP 服务，让 Steam 的更新器从本机「下载」，走官方的完整解压流程——比改 `-overridepackageurl` 指外部归档更稳定。

详细踩坑记录和操作步骤见仓库内的 markdown 文档。
