# Steam Client Downgrade Tool

[简体中文](README.md) | English

Downgrade the Steam client to a historical version. **No Python required, no external archives required**: fetch the manifest from GitHub → download from the CDN → verify with SHA256 → serve locally → let Steam perform the downgrade itself.

Both tools are available in the [v2.0 Release](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/tag/v2.0). Pick the one that suits you:

| | One-Click Tool (recommended) | Manual Step-by-Step Tool |
|---|---|---|
| Download | [SteamDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamDowngradeTool_v2.0.zip) | [SteamManualDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamManualDowngradeTool_v2.0.zip) |
| Best for | Fully automatic operation | Controlling every step yourself |
| Requirements | None (pre-compiled) | Windows 10/11 + PowerShell 5.1 |

## One-Click Tool (recommended)

[Download SteamDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamDowngradeTool_v2.0.zip)

Unzip and double-click `SteamDowngradeTool.exe`. A browser interface opens automatically; just follow the on-screen steps:

1. Click "Fetch version list from GitHub", pick a historical version (or drag in a manifest file directly)
2. Click "Start download" — all packages are downloaded with multiple threads, verified automatically, and support resume
3. Enter the Steam install directory (or auto-detect it), then click "One-Click Downgrade"
4. The tool verifies → starts a local service → performs the downgrade → writes a config to block auto-update

Features: single-file packaging (compiled with Nuitka, no Python install needed), browser UI, automatic verification, and it only closes the specific Steam instance you selected.

Source: `SteamDowngradeTool.py` (standard library only, runs directly on Python 3.12/3.13).

## Manual Step-by-Step Tool

[Download SteamManualDowngradeTool_v2.0.zip](https://github.com/akatsukiw/Steam-Downgrade-Tools/releases/download/v2.0/SteamManualDowngradeTool_v2.0.zip)

Unzip to get four files. The "generate links / download / downgrade" stages are split for manual operation:

| File | Purpose |
|---|---|
| `index.html` | Import a manifest → generate download links; includes a full walkthrough |
| `本地CDN降级.bat` | Launcher — drag your download folder onto it |
| `local_cdn_core.ps1` | Main logic: verify files, start the service, run the downgrade |
| `_local_cdn_server.ps1` | PowerShell local HTTP server |

Workflow: open `index.html` → drag in a manifest → export the "Solution 2 package links" → download all packages yourself → put the packages and the manifest in the same folder → drag that folder onto `本地CDN降级.bat`. Requires Windows 10/11 + PowerShell 5.1 (built into Windows).

## Online Web Tool

[Manifest to download links (online)](https://akatsukiw.github.io/Steam-Downgrade-Tools/) — drag in a manifest to generate two kinds of download links. The web page only generates links; the actual download and downgrade still require the local tools.

## How It Works (brief)

Steam client updates rely on a manifest plus content-addressed CDN files. Old version files remain permanently on Valve's CDN, so as long as you have the old manifest you can restore the entire old client. This tool places the old manifest and packages on a local HTTP service and lets Steam's updater "download" from localhost, going through the official full extraction flow — more reliable than pointing `-overridepackageurl` at an external archive.

For detailed troubleshooting notes and step-by-step instructions, see the markdown docs in this repository.
