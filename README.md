# Steam 客户端降级工具集

一套不依赖 Python、不依赖外网归档的 Steam 客户端降级工具。核心思路：把旧版本的清单（manifest）和包文件放到本地，通过 `-overridepackageurl` 指向本机 HTTP 服务，让 Steam 自己走完整更新流程完成降级。

## 原理

Steam 的更新本质是"读清单 → 下载清单里的包 → 校验 → 解压覆盖"。CDN 上的包按内容哈希命名，旧文件永久保留，所以拿到旧版清单就能还原整个旧客户端。

本工具把下载源换成 `127.0.0.1` 上的本地 HTTP 服务，Steam 从本地文件"下载"旧包，全程不碰 Wayback / archive.org，也不受它们限流影响。

## 两种方案

| 方案 | 包格式 | 做法 | 是否需要本工具 |
|---|---|---|---|
| 方案 1 | 原始 `.zip.<哈希>` | 7-Zip 全选解压到 Steam 根目录覆盖，写 `steam.cfg` | 否，只需下载链接 |
| 方案 2 | `.zip.vz.<哈希>_<大小>` | 包 + 清单放一个文件夹，拖到 bat 上自动降级 | 是 |

两条路**不能混用**。方案 1 清理了 package 目录，"关于"对话框版本显示"本地"，真实版本看 `steam.exe` 文件日期；方案 2 保留 manifest，版本显示正常。

## 快速开始（方案 2）

1. 从 [SteamTracking 清单仓库](https://github.com/SteamTracking/SteamTracking/commits/master/ClientManifest/steam_client_win64) 下载目标版本的 `steam_client_win64`（无扩展名）
2. 用 `index.html` 导入清单，导出「方案 2 package 链接」
3. 下载全部包，连同清单放进同一个文件夹
4. 把文件夹拖到 `本地CDN降级.bat` 上
5. 脚本自动：核对文件 → 校验 SHA256 → 起本地 HTTP 服务 → 执行降级 → 轮询等待完成 → 写 `steam.cfg` 防更新

## 文件说明

### `steam本地CDN降级/`（可直接打包分发）

| 文件 | 用途 |
|---|---|
| `index.html` | 网页工具：清单 → 两类下载链接，含完整操作指南 |
| `本地CDN降级.bat` | 启动器（支持拖拽文件夹） |
| `local_cdn_core.ps1` | 主逻辑：扫 Steam 路径、校验文件、起服务、等更新完成 |
| `_local_cdn_server.ps1` | 纯 PowerShell HTTP 服务（支持 HEAD / Range） |

只需 PowerShell 5.1（Win10/11 自带），不需要 Python 或 7-Zip。所有路径相对定位，解压到任意位置都能用。

### 根目录的辅助脚本

- `清单转下载链接.bat` / `.py`：清单 → CDN 直链（无网页时用）
- `生成package下载清单.py`：清单 → package 文件清单
- `Steam降级完整教程.md`：完整原理、踩坑记录、日志判读方法
- `7zip手动解压步骤.txt`：方案 1 的图形界面操作步骤

## 关键坑（详见教程）

- 文件名里的哈希是 **CDN 资源 ID**，不是内容 SHA256；真正的校验值是清单里的 `sha2` / `sha2vz`。脚本用后者校验。
- `-exitsteam` 启动后前台秒退，真正下载要 20~60 秒。脚本会轮询 `bootstrap_log.txt` 等"更新完成"才关服务——提前关会导致下载被取消。
- 降级后必须写 `steam.cfg`，否则下次启动自动升回最新版。
- `steam.exe` 会改写注册表 `SteamPath` 为最后启动的实例；四季工具只读这一个值，本工具会扫描全部安装让你选。

## 免责声明

用于学习研究。降级客户端可能带来账号安全风险，请自行评估。
