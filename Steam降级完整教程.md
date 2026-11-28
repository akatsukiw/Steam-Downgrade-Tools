# Steam 客户端降级完整教程

> 整理日期：2026-11-27
> 适用环境：Windows 10 / 11，64 位 Steam 客户端
> 目标版本示例：1792618285（2026-10-21 构建，即"10/22 版本"）

---

## 目录

- [一、原理速览](#一原理速览)
- [二、方法一：命令行降级（先试，但可能失效）](#二方法一命令行降级先试但可能失效)
- [三、方法二：手动下载覆盖（最可靠，已实测成功）](#三方法二手动下载覆盖最可靠已实测成功)
- [四、工具脚本](#四工具脚本)
- [五、踩坑记录（重点）](#五踩坑记录重点)
- [六、常用版本对照](#六常用版本对照)
- [七、参考链接](#七参考链接)
- [怎么从日志判断成功还是失败](#怎么从日志判断成功还是失败重要)（在第三节末尾）

---

## 一、原理速览

Steam 的"更新"本质是三件事：

1. 客户端读取一份 **manifest 清单**（VDF 格式的纯文本），里面列出这个版本需要哪些包、每个包的文件名、大小、SHA256
2. 按清单里的文件名，从 Valve CDN 下载对应的 zip 包
3. 解压包覆盖到 Steam 安装目录

**降级 = 用旧版本的清单，下载旧版本的包，覆盖掉现在的客户端。**

Valve 的 CDN 是**内容寻址**的：文件名本身就是内容标识，旧文件永久保留、不会被新版覆盖。所以只要拿到旧清单，拼上 CDN 地址就能还原整个旧客户端——清单是"索引"，CDN 是"仓库"。

---

## 二、方法一：命令行降级（先试，但可能失效）

### 2.1 标准命令

```bat
steam.exe -forcesteamupdate -forcepackagedownload -overridepackageurl http://web.archive.org/web/<date>if_/media.steampowered.com/client -exitsteam
```

把 `<date>` 替换成降级表里的 **Wayback Machine date**。

**正确示例**（客户端表，10/21 的版本）：

```bat
steam.exe -forcesteamupdate -forcepackagedownload -overridepackageurl http://web.archive.org/web/20261023074848if_/media.steampowered.com/client -exitsteam
```

### 2.2 参数说明

| 参数 | 作用 |
|---|---|
| `-forcesteamupdate` | 强制执行更新检查 |
| `-forcepackagedownload` | 强制下载完整包（而非增量） |
| `-overridepackageurl` | 把下载源改成指定的存档地址 |
| `-exitsteam` | 更新完自动退出 |
| `-textmode` | 调试用，上面命令不行时可以追加试试 |

### 2.3 怎么查日期（关键！别选错表）

教程的降级表有**两张**，一定要看 `The Downgrade Table`（Steam 客户端），**不要**用 `The Downgrade Table (SteamCMD)`：

| 存档日期 | 对应版本 | 属于哪张表 |
|---|---|---|
| `20261006145653` | 1788652215（10/6） | 客户端表 |
| **`20261023074848`** | **1792618285（10/21）** | **客户端表 ← 常用** |
| `20261023082159` | 1792617903 | **SteamCMD 表 ← 别用** |
| `20261112104447` | 1794424036（11/11） | 客户端表 |

> ⚠️ 注意：`20261023082159` 看起来和客户端日期只差几分钟，但它是 **SteamCMD 表**的值，用在客户端命令里不会生效。

### 2.4 执行方式（两种都行）

**方式 A：快捷方式**
右键 Steam 快捷方式 → 属性 → 目标，在末尾加上上面的参数。

**方式 B：在 Steam 目录开 cmd**
打开 Steam 安装目录 → 地址栏输入 `cmd` 回车 → 粘贴命令：

```bat
steam.exe -forcesteamupdate -forcepackagedownload -overridepackageurl http://web.archive.org/web/20261023074848if_/media.steampowered.com/client -exitsteam
```

### 2.5 备用：换归档源

Wayback 经常失效，可以试试教程作者的另一个归档地址（不受限流影响）：

```bat
steam.exe -forcesteamupdate -forcepackagedownload -overridepackageurl https://archive.org/download/steamcmd_packages/steam_client_win64/1792618285 -exitsteam -textmode
```

> URL 结尾**不要带斜杠**，Steam 会自己拼 `/steam_client_win64`。

### 2.6 完成后必做

降级成功后，在 Steam 根目录建 `steam.cfg`，写入两行防止自动更新：

```ini
BootStrapperInhibitAll=Enable
BootStrapperForceSelfUpdate=Disable
```

### 2.7 为什么命令行会失效

- Wayback Machine 对这种批量下载经常返回 **429 Too Many Requests**，Steam 拿不到包就悄悄回退到最新版
- 社区反馈：`-overridepackageurl` 在较新客户端（1792618285 之后）可能不再生效，总是从官方 URL 下载
- 表现：命令跑完 Steam 自动退出，但重启后还是最新版

**所以命令行方法失败时，直接上方法二。**

---

## 三、方法二：手动下载覆盖（最可靠，已实测成功）

### 3.1 总流程

```
GitHub 下清单 → 转成 20 个 CDN 直链 → 下载
→ 关 Steam + 备份 + 清理 → 7-Zip 解压覆盖 → 写 steam.cfg → 验证
```

### 3.2 逐步骤详解

#### 步骤 1：获取清单文件

打开 SteamTracking 仓库的提交历史：

```
https://github.com/SteamTracking/SteamTracking/commits/master/ClientManifest/steam_client_win64
```

找到目标版本的提交，下载其中的 `steam_client_win64` 文件（纯文本，几 KB）。

#### 步骤 2：清单转成下载链接

把清单文件**拖到 `清单转下载链接.bat` 上**，自动生成 `下载链接输出.txt`，里面是 20 条 CDN 直链。

> 有 Python 的话也可以用 `清单转下载链接.py`，效果一样。

**原理**：清单里每个条目长这样：

```
"tenfoot_images_all"
{
    "file"    "tenfoot_images_all.zip.86419c7a56c12dd107b5e0d46f50c8a9b121f3cc"
    "size"    "6582204"
    "sha2"    "990676bc29d01736477c6b571b5048..."
}
```

取 `"file"` 的值，拼上 CDN 基址就是完整下载地址：

```
https://cdn.steamstatic.com/client/ + tenfoot_images_all.zip.86419c7a56c12dd107b5e0d46f50c8a9b121f3cc
```

`"sha2"` 是下载后校验用的真实 SHA256。

#### 步骤 3：下载 20 个包

用下载器（IDM / aria2 / 迅雷）批量导入 20 条直链，下载到一个专门目录，例如 `D:\Downloads\steam1022`。

Valve CDN 比 archive.org 快很多，这是四季工具用的同一个源。

#### 步骤 4：关闭 Steam、备份、清理

1. **关闭进程**：任务管理器结束 `steam.exe`、`steamwebhelper.exe` 等所有 Steam 进程
2. **备份**：复制 Steam 目录下的这四个文件夹到安全位置
   - `steamapps`（游戏）
   - `config`（配置）
   - `userdata`（存档/设置）
   - `appcache`
3. **清理**：删除 Steam 根目录里**除上述四个文件夹和 `steam.cfg` 之外**的所有内容

#### 步骤 5：7-Zip 解压覆盖

> ⚠️ 这些文件名是 `xxx.zip.<哈希>`，扩展名不是 `.zip`，**双击打不开**。

**批量操作（推荐）**：

1. 打开 7-Zip File Manager
2. 地址栏输入包所在目录（如 `D:\Downloads\steam1022`）
3. `Ctrl+A` 全选 20 个文件
4. 点工具栏"提取到"（Extract To）
5. 目标路径填 **Steam 安装目录**（如 `D:\Program Files\Steam`）
6. 覆盖提示选"全部是"（Yes to All）

**关键点**：包里的路径已经是相对 Steam 根目录的（`steam.exe`、`clientui\`、`resource\`…），所以目标**必须直接选 Steam 根目录**，不能解压到新建子文件夹，否则会多一层路径、Steam 找不到文件。

> 目标目录可以是清理过的空目录，也可以是现有 Steam 目录——包里是干净的客户端文件，覆盖即可。

#### 步骤 6：写 steam.cfg

在 Steam 根目录新建 `steam.cfg`，内容：

```ini
BootStrapperInhibitAll=Enable
BootStrapperForceSelfUpdate=Disable
```

#### 步骤 7：验证

启动 Steam，检查版本号（注册表 `HKLM\SOFTWARE\WOW6432Node\Valve\Steam` 的 `Version` 值，或客户端界面）。更可靠的办法是看日志，见下面专门一节。

---

### 怎么从日志判断成功还是失败（重要）

降级命令跑完，Steam 会退出。它到底成没成功，**不要猜，看日志**。

日志文件：`Steam 安装目录\logs\bootstrap_log.txt`（纯文本，可按时间倒着翻）

**怎么看**：从文件末尾往前找最近一段 `Startup - Steam Client launched with: ...`，从那里往下读，重点看这几类行：

#### 成功的标志（全都要出现）

```
Downloading manifest: http://web.archive.org/web/<date>if_/.../steam_client_win64
Manifest download: finished
Found pending update
正在安装更新... / 正在展开安装包...
Committing NTFS transaction
更新完成，正在启动 Steam...
```

最后再确认 manifest 版本对上了：

```
Steam\package\steam_client_win64.manifest 里的 "version" == 你的目标版本
```

#### 失败的标志（看到任一条就是没成功）

**1. 归档源挂了，Steam 偷偷回退官方源下载最新版**（最常见）：

```
Download failed: http error 503 (archive.org/...)
Downloading manifest: https://client-update.queniuqe.com/steam_client_win64
Downloaded new manifest: /steam_client_win64 version 1794536281
```

关键看 `Downloaded new manifest:` 后面的版本号——**如果不是你的目标版本，就是失败了**。Steam 会用官方节点重新下载最新版覆盖，白忙一场。

**2. 限流**（Wayback 常见）：

```
Download failed: http error 429
```

**3. 什么都不做**：

```
Download skipped: /steam_client_win64 version xxxx, installed version xxxx
Nothing to do
```

通常是因为当前版本已经等于目标版本，或者 `steam.cfg` 把更新抑制了。

#### steam.cfg 是否在生效

```
Suppressing Steam update
```

看到这行说明 `steam.cfg` 的防更新配置起作用了——降级完成后再次启动 Steam 时应该看到它，这样版本才不会被自动升回去。

#### 实战对照（今晚的真实案例）

| 场景 | 日志关键行 | 结论 |
|---|---|---|
| Wayback 命令降级 | `Download failed` 无 → `Found pending update` → `更新完成` | ✅ 成功，版本变 1792618285 |
| archive.org 备用命令 | `http error 503` → fallback 到 queniuqe.com → `version 1794536281` | ❌ 失败，下载了最新版 |
| 删了 cfg 和 installed 后启动 | 无 manifest 来源行 → 直接 `正在下载更新` | ❌ 走官方源升到最新版 |
| 写好 cfg 后启动 | `Suppressing Steam update` | ✅ 防更新生效，版本锁住 |

#### 一句话口诀

> 看 `Downloaded new manifest:` 后面的版本号对不对，再看有没有 `更新完成`。版本号不对或没有"更新完成"，就是没降成功。

---

## 四、工具脚本

工作区里准备了四个工具：

| 文件 | 用途 | 编码 |
|---|---|---|
| `清单转下载链接.bat` | 清单 → 20 条 CDN 直链 | GBK（中文界面） |
| `manifest_to_links.bat` | 同上，备用版 | 纯 ASCII（英文） |
| `清单转下载链接.py` | 同上，有 Python 时用 | UTF-8 |
| `生成package下载清单.py` | 清单 → 放进 package 目录让 Steam 自己更新的 20 个文件（17 vz + 3 zip） | UTF-8 |
| `手动降级_1792618285.bat` | 校验+清理+解压+写配置全自动（依赖 7-Zip） | 纯 ASCII |
| `手动降级_1792618285.ps1` | 同上，PowerShell 版 | UTF-8 BOM |
| `本地CDN降级.bat` | 本地 HTTP 源降级启动器（无 Python 依赖） | 纯 ASCII |
| `local_cdn_core.ps1` | 主逻辑：扫描多 Steam、起服务、跑降级、写 cfg | UTF-8 BOM |
| `_local_cdn_server.ps1` | 纯 PowerShell HttpListener（支持 Range/HEAD） | UTF-8 BOM |

### 本地 CDN 降级法（推荐：最干净、不依赖外网、无需 Python）

这是把 `-overridepackageurl` 指向本机 HTTP 服务，让 Steam 从本地文件走完整更新流程。已实测成功，全程 8 秒、零网络请求。

**为什么需要 HTTP 服务**：`-overridepackageurl` 只认 `http://`/`https://`，传本地路径会 fallback 到官方源。所以"本地"的正确做法是在本机起一个 HTTP 服务，不是传文件夹路径。

**为什么需要 `.vz` 包**：Valve CDN 下载的 `zipvz` 是 `VZa` 开头的 LZMA 专有格式，7-Zip 打不开（实测报 `Cannot open the file as archive`），只有 Steam 更新器能解。而清单转链接工具下的原始 `.zip.<哈希>` 是标准 zip，可以直接 7-Zip 解压——两条路别混。

**用法**：
1. 用 `生成package下载清单.py` 得到 20 个 `.vz` 直链，下载到一个文件夹
2. 把清单文件（无扩展名的 `steam_client_win64`）也放进这个文件夹
   - 只需无扩展名那个；`steam_client_win64.manifest` 是 Steam 下载后自己改名保存的产物，不是输入
   - 证据：日志里只请求 `.../steam_client_win64`，搜 `.manifest` 请求数为 0
3. 把文件夹拖到 `本地CDN降级.bat` 上（或放默认 `local_cdn` 目录后双击）
4. 如果有多个 Steam 安装，脚本会列出全部让你选（注册表 + 常见路径扫描）
5. 脚本自动关进程、备份 cfg、起 PowerShell HTTP 服务、跑降级、写 cfg 锁版本

**四季工具的多 Steam 行为**：它只查注册表 `HKCU\Software\Valve\Steam\SteamPath` **一个**路径，失效就弹窗手选，**不会列出多个让你挑**。新脚本补上了这个多选能力。

**核心脚本依赖**：只需 PowerShell 5.1（Win10/11 自带），不需要 Python、不需要 7-Zip。服务器支持 HEAD 和 Range 请求（`206 Partial Content`），满足 Steam 分片下载。

**踩坑：steam.exe 命令会立即返回（重要）**

`steam.exe -exitsteam ...` 启动后，前台进程**几乎瞬间退出**，真正的下载+解压是后台 updater 在跑，要几十秒。如果脚本在命令返回后就关掉 HTTP 服务器，Steam 后台下载到一半发现源没了，会 `Cancelling download` 并回落官方源拉最新版——降级失败。

所以主脚本必须**轮询 bootstrap 日志**，等出现 `更新完成，正在启动 Steam` 或 `Committing NTFS transaction` 才关服务器，最多等 180 秒。只有确认成功后才写 `steam.cfg`（失败时写会把错误状态锁住）。

日志证据：core 日志里 `[6/6]` 和 `收尾` 若在同一秒，就是没等后台更新。正常应在 `[6/6]` 后等 20~60 秒才收尾。

排查文件：`cdn_core_log.txt`（脚本流程）、`_server_debug.log`（服务器绑定状态）。

### package 离线更新法（让 Steam 自己解压，不用 7-Zip）

这是教程里的 "long, offline way"：不自己解压覆盖，而是把旧版本的包放进 `package` 目录，让 Steam 启动时自己解压。用 `生成package下载清单.py` 处理清单，它会输出 **20 个该下载的文件**（17 个 `zipvz` + 3 个没有 vz 版的原始 zip）及其真实校验值。

步骤：
1. 清单拖到 `生成package下载清单.py` 上，得到 `_package下载清单.txt`
2. 下载这 20 个文件（CDN 直链），放进 Steam 的 `package` 目录
3. 把清单文件改名为 `steam_client_win64.manifest` 也放进 `package`
4. 启动 Steam，在 `Extracting package` 阶段按**取消**
5. 删除 `package\tmp`
6. 再启动 Steam，写 `steam.cfg`

> 注意：这套和"手动解压覆盖"是两条不同的路，别混用。前者包是 `.vz` 格式，后者是 `.zip.<哈希>` 原始包。

### 清单转下载链接.bat 源码

```bat
@echo off
setlocal enabledelayedexpansion
title Steam 清单转下载链接
set "MF=%~1"
if "%MF%"=="" (
echo.
echo   请把清单文件拖到本 bat 文件上，
echo   或把完整路径粘贴到下面后回车。
echo.
set /p "MF=清单文件路径: "
)
set "MF=%MF:"=%"
if not exist "%MF%" (
echo.
echo [错误] 找不到文件:
echo   %MF%
echo.
pause
exit /b 1
)
echo.
echo 输入文件: %MF%
set "OUT=%~dp0下载链接输出.txt"
set "TMPF=%~dp0_dl_tmp.txt"
if exist "%OUT%" del "%OUT%"
if exist "%TMPF%" del "%TMPF%"
echo Steam 清单转 CDN 下载链接 > "%TMPF%"
echo 来源: %MF% >> "%TMPF%"
echo ============================================================ >> "%TMPF%"
echo. >> "%TMPF%"
set /a N=0
for /f "usebackq tokens=*" %%A in (`findstr /c:"file" "%MF%"`) do (
for /f "tokens=2" %%B in ("%%A") do (
set /a N+=1
echo https://cdn.steamstatic.com/client/%%~B >> "%TMPF%"
)
)
echo. >> "%TMPF%"
echo 共提取 !N! 条链接 >> "%TMPF%"
set "OUTENV=%OUT%"
set "TMPENV=%TMPF%"
powershell -NoProfile -Command "$c=Get-Content -Raw -Encoding Default -LiteralPath $env:TMPENV; [System.IO.File]::WriteAllText($env:OUTENV,$c,(New-Object System.Text.UTF8Encoding $false))"
if exist "%TMPF%" del "%TMPF%"
echo.
echo 完成！共提取 !N! 条链接
echo 输出文件: %OUT%
echo.
pause
```

### bat 编码说明（重要）

- cmd 默认代码页是 **GBK（936）**，所以中文 bat 必须存成 **ANSI/GBK 编码**才能正常显示中文
- 存成 UTF-8 会导致中文乱码、命令解析失败、窗口一闪而过
- 用 UTF-8 编辑器（如 VS Code）打开 GBK 的 bat 会看到乱码，这是正常的——**不要保存**，直接双击运行
- 要编辑它，用记事本打开，或让编辑器切换到 GBK/ANSI 编码
- 上面脚本里用 PowerShell 把临时 txt 从 GBK 转成 UTF-8，所以输出文件的中文路径不会乱码

---

## 五、踩坑记录（重点）

### 1. 选错降级表的日期

教程有两张表，客户端表和 SteamCMD 表。`20261023082159` 是 SteamCMD 的，客户端要用 `20261023074848`。选错后命令看似执行了，实际版本不变。

### 2. 文件名里的哈希 ≠ 内容 SHA256

这是最容易搞错的一点：

| 项目 | 示例 | 含义 |
|---|---|---|
| 文件名里的哈希 | `bins_cef_win64.zip.0bad5abe...` | CDN 资源 ID，用来定位文件 |
| 清单里的 `sha2` 字段 | `e5e660226cc5...` | **文件真实的 SHA256** |

四季工具校验用的是 `sha2` 字段。**不要用文件名里的哈希去做 SHA256 校验**，否则所有文件都会误判为损坏。

### 3. 命令行不是在新客户端失效，是归档源抽风

曾以为 `-overridepackageurl` 在 17945 版本上失效，后来实测推翻：同一条命令从 1794536281（11/13）成功降到 1792618285。参数完全有效。

真正的失败原因是**归档源时好时坏**：

- Wayback (`web.archive.org/web/<date>if_`)：有时会 429 限流，但按 IP/时间波动，家庭宽带常能用；实测成功过
- archive.org (`archive.org/download/steamcmd_packages/...`)：实测返回 **503**，Steam 会 fallback 到官方 CDN 下载最新版，导致降级失败

所以命令行失败时先看日志确认是哪种错误（见日志判读一节），别急着判定参数失效。Wayback 那条命令优先；实在不行再上手动方法。

### 4. 7-Zip 解压目标路径

包内路径是相对 Steam 根目录的，必须解压到 Steam 根目录。如果解压到新建子文件夹，会多一层路径导致 Steam 找不到文件。

文件名扩展名不是 `.zip`，双击打不开，必须用 7-Zip 的"打开压缩包内部"或批量"提取到"。

### 5. 清理时保留的游戏数据

只保留 `steamapps`、`config`、`userdata`、`appcache` 四个文件夹和 `steam.cfg`。删掉别的没问题，但这四个删了会丢游戏和存档。

### 6. 三个包没有 vz 版本

清单 20 个条目里只有 17 个有 `zipvz` 字段，`strings_en_all`、`steamui_websrc_movies_all`、`bins_hardware_win64` 只有原始 zip。所以截图里两种格式混在一起是正常的——**手动方法只用那 20 个 `.zip.<哈希>` 原始包**。

### 7. GBK 编码的 bat 不要用 UTF-8 编辑器保存

详见第四节"bat 编码说明"。

### 8. 降级成功后必须立刻写 steam.cfg

`steam.cfg` 不存在时，Steam 每次启动都会联网检查并升回最新版。实测：降级成功后没写 cfg，下次启动又回到 1794536281，`steam.exe` 时间变回 Nov 13——**"关于"对话框若只看 manifest 会骗人，判断真降级要看文件时间**。写完 cfg 才算锁住。

### 9. 清单文件命名：下载名 vs 落地名

- 下载时 Steam 请求的是**无扩展名**的 `steam_client_win64`
- 下载后它自己改名保存为 `package\steam_client_win64.manifest`
- 所以本地 CDN 目录只需放前者；`.manifest` 那个是我早期保险放的，日志证明从未被请求，可删

---

## 六、常用版本对照

| 版本时间戳 | 大致日期 | 说明 |
|---|---|---|
| 1690583737 | 2023 年中 | 老 UI（VGUI）版本 |
| 1685488080 | 2023 年 | 最后一个带老大屏幕模式的版本 |
| 1769731548 | 2026-10-06 | Wayback `20261006145653` |
| **1792618285** | **2026-10-21** | **Wayback `20261023074848`，主用版本** |
| 1794424036 | 2026-11-11 | Wayback `20261112104447` |
| 1794425457 | 2026-11-11 | SteamCMD 版 |
| 17945xxxxx | 2026-11-13 | 比教程表格还新，命令行降级易失败 |

> 版本号 = Unix 时间戳，可以用 Python 换算：
> ```python
> import datetime
> print(datetime.datetime.fromtimestamp(1792618285, datetime.timezone.utc))
> ```

---

## 七、参考链接

- **教程原文**：https://blog.lightwo.net/steam-client-downgrades-survival-kit.html
- **降级表**：https://blog.lightwo.net/steam-client-downgrades-survival-kit.html#the-downgrade-table_1
- **清单仓库**：https://github.com/SteamTracking/SteamTracking/commits/master/ClientManifest/steam_client_win64
- **归档源**：https://archive.org/download/steamcmd_packages
- **视频参考**：https://m.youtube.com/watch?v=QEtGSCJUoaU

---

## 附：一句话总结

> 命令行能成就先试命令行；不行就下清单 → 转直链 → 下 20 个包 → 清目录 → 7-Zip 解压到 Steam 根目录 → 写 `steam.cfg`。踩坑记住三点：**别选 SteamCMD 表的日期、哈希校验用 sha2 字段、bat 要存 GBK**。
