# Building the Steam Downgrade Tool with Nuitka (Standalone Folder Mode)

## Why Nuitka

Nuitka translates your Python code into C and then compiles it to native machine code. It is not like PyInstaller, which "bundles bytecode and unpacks it at runtime". As a result:

- **Fewer false positives**: there is no self-extracting-to-temp behavior, so heuristic signatures look much cleaner to antivirus software
- Faster startup; the output may be slightly larger (it ships its own `python313.dll`)
- The output is still a folder (`.dist` folder); zip up the whole folder when distributing

## 1. Environment Setup (one time only)

### 1.1 Install Nuitka

```
python -m pip install nuitka
```

Version 4.4 is installed here. To check:

```
python -m nuitka --version
```

### 1.2 Compiler: Nuitka downloads it for you; no manual install needed

**Important pitfall**: with the current setup of Python 3.13 + Nuitka 4.4:

- The `--mingw64` option is **hard-disabled** (it errors with `cannot use --mingw64 on Python version 3.13 or higher`)
- Even if MinGW-w64 is installed on the system, Nuitka will **ignore any compiler it did not download itself** (it reports `Non downloaded winlibs-gcc ... is being ignored`)
- If the Visual Studio installation on the machine is a stub (no real `cl.exe`), MSVC cannot be used either

**Solution**: add `--assume-yes-for-downloads`. Nuitka will automatically download the **Zig compiler** it needs (about 40 MB, cached in `%LOCALAPPDATA%\Nuitka\Nuitka\Cache`) and use it as the C backend. It only downloads once; later builds reuse the cache.

> I initially installed MinGW-w64 via choco (102 MB), but Nuitka did not use it at all — that step was unnecessary. If you have installed it too, it will not hurt, but you do not need to rely on it.

## 2. Building (after each edit to the .py file)

### Option A: Double-click the .bat file (recommended)

Double-click `打包_Nuitka.bat` and wait for `[OK]`. The command it runs internally is shown below.

### Option B: Run the command manually

Open a cmd window in the tool directory and run:

```
python -m nuitka --standalone --assume-yes-for-downloads ^
  --company-name="OpenSteamTools" ^
  --product-name="Steam Client Downgrade Tool" ^
  --file-version="1.0.0.0" ^
  --file-description="Steam Client One-Click Downgrade Tool" ^
  --output-dir="dist_nuitka" ^
  SteamDowngradeTool.py
```

Option reference:

| Option | Purpose |
|---|---|
| `--standalone` | Folder mode (as opposed to `--onefile` single-file mode) |
| `--assume-yes-for-downloads` | Allow automatic download of the Zig compiler (required on first run) |
| `--company-name` / `--product-name` / `--file-version` / `--file-description` | Write version resources into the exe to reduce false positives |
| `--output-dir` | Output directory |

## 3. Output Location and Structure

```
dist_nuitka/
├── SteamDowngradeTool.build/      <- intermediate build files (can be deleted)
└── SteamDowngradeTool.dist/       <- this is the folder to distribute
    ├── SteamDowngradeTool.exe     <- main executable
    ├── python313.dll              <- Python runtime
    ├── unicodedata.pyd
    ├── vcruntime140.dll
    └── ...
```

When distributing, zip up the **entire `.dist` folder**. The recipient unzips it and runs `SteamDowngradeTool.exe` from inside. **Do not send only the exe.**

Cleanup: after a successful build, the `.build` directory and intermediate files under `dist_nuitka` can be deleted; keep only `.dist`.

## 4. BASE Path Compatibility (verified)

Around line 24 of `SteamDowngradeTool.py`:

```python
if getattr(sys, 'frozen', False):
    BASE = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE = os.path.dirname(os.path.abspath(__file__))
```

Measured behavior after a Nuitka build (verified with a probe):

- `sys.frozen` = **False** (unlike PyInstaller, where it is True)
- `__file__` = `...\SteamDowngradeTool.dist\SteamDowngradeTool.py`
- `sys.executable` = `...\SteamDowngradeTool.dist\python.exe`

Because `frozen=False`, the `else` branch is taken and `__file__` is used. Under Nuitka, `__file__` happens to be inside the `.dist` folder (next to the exe), so **the download directory correctly lands next to the exe** — no problem.

Note: if you later change the logic to depend on `sys.executable`, keep in mind that under Nuitka it points to `python.exe`, not the main program exe. Do not confuse the two.

## 5. Verification Checklist

Check after every build:

- [ ] The build log contains `Successfully created ...SteamDowngradeTool.exe`
- [ ] Right-click the exe → Properties → Details: company `OpenSteamTools`, version `1.0.0.0`
- [ ] Double-clicking the exe starts it and opens the browser UI
- [ ] Pick a manifest and download it; confirm the `steam<version>` folder is created next to the exe (not buried deep inside `.dist`)
- [ ] When distributing, zip up the entire `.dist` folder

## 6. Comparison with the PyInstaller Version

| | PyInstaller (old) | Nuitka (this guide) |
|---|---|---|
| Build method | Bundles bytecode, unpacks at runtime | Translates to C and compiles to machine code |
| False-positive signature | onefile self-extraction looks like a trojan | No self-extraction; much cleaner |
| Output | `dist\Steam一键降级\` | `dist_nuitka\SteamDowngradeTool.dist\` |
| Compiler | None needed | Nuitka downloads Zig automatically |
| Startup speed | Slower (needs unpacking) | Fast |
| Version info | Via `version_info.txt` | Via command-line options |
