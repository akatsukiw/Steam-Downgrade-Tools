# -*- coding: utf-8 -*-
"""
Steam 一键降级工具（单文件，零第三方依赖）
用浏览器做界面，Python 标准库完成：拉清单 → 下载包 → 校验 → 起本地 CDN → 降级。
双击运行后自动打开浏览器，按界面操作即可。
"""
import os
import re
import sys
import json
import time
import ssl
import hashlib
import threading
import subprocess
import webbrowser
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import quote, unquote

PORT = 18921
BASE = os.path.dirname(os.path.abspath(__file__))
CDN_DIR = os.path.join(BASE, 'local_cdn_工具下载')
PKG_DIR = os.path.join(BASE, 'package_downloads')

GH_API = 'https://api.github.com'
GH_RAW = 'https://raw.githubusercontent.com'
REPO = 'SteamTracking/SteamTracking'
MANIFEST_PATH = 'ClientManifest/steam_client_win64'
CDN_BASE = 'https://cdn.steamstatic.com/client/'

# 全局状态
state = {
    'versions': [],          # GitHub 提交列表
    'manifest': None,        # 当前清单文本
    'entries': [],           # 解析出的条目
    'downloading': False,
    'progress': {},
    'log': [],
    'cdn_server': None,
    'steam_dir': '',
}

def log(msg):
    line = f'[{time.strftime("%H:%M:%S")}] {msg}'
    state['log'].append(line)
    if len(state['log']) > 300:
        state['log'].pop(0)
    print(line, flush=True)

# ---------- GitHub 清单 ----------

def github_get(url, timeout=25):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0',
        'Accept': 'application/vnd.github+json',
    })
    r = urllib.request.urlopen(req, timeout=timeout)
    return r.read()

def fetch_versions(per_page=30):
    """拉清单文件的提交历史"""
    url = f'{GH_API}/repos/{REPO}/commits?path={MANIFEST_PATH}&per_page={per_page}'
    try:
        data = json.loads(github_get(url))
    except Exception as e:
        log(f'获取版本列表失败: {e}')
        return []
    out = []
    for c in data:
        sha = c['sha']
        dt = c['commit']['committer']['date'][:10]
        msg = c['commit']['message'].split('\n')[0][:60]
        out.append({'sha': sha, 'date': dt, 'msg': msg,
                    'url': f'{GH_RAW}/{REPO}/{sha}/{MANIFEST_PATH}'})
    state['versions'] = out
    log(f'获取到 {len(out)} 个版本')
    return out

def fetch_manifest(sha):
    """按 commit sha 下载清单"""
    url = f'{GH_RAW}/{REPO}/{sha}/{MANIFEST_PATH}'
    try:
        text = github_get(url).decode('utf-8', errors='ignore')
    except Exception as e:
        log(f'下载清单失败: {e}')
        return None
    state['manifest'] = text
    state['entries'] = parse_manifest(text)
    vm = re.search(r'"version"\s+"(\d+)"', text)
    ver = vm.group(1) if vm else '未知'
    nvz = sum(1 for e in state['entries'] if e['vz'])
    log(f'清单版本 {ver}，{len(state["entries"])} 个条目（{nvz} vz + {len(state["entries"])-nvz} zip）')
    return text

def parse_manifest(text):
    """解析清单：vz 优先，无则 file；提取 sha2/sha2vz 和大小"""
    entries = []
    file_matches = list(re.finditer(r'"file"\s+"([^"]+)"', text))
    for i, m in enumerate(file_matches):
        end = file_matches[i+1].start() if i+1 < len(file_matches) else len(text)
        seg = text[m.start():end]
        vz = re.search(r'"zipvz"\s+"([^"]+)"', seg)
        if vz:
            fname = vz.group(1)
            szm = re.search(r'_(\d+)$', fname)
            size = int(szm.group(1)) if szm else 0
            hm = re.search(r'"sha2vz"\s+"([^"]+)"', seg)
        else:
            fname = m.group(1)
            szm = re.search(r'"size"\s+"(\d+)"', seg)
            size = int(szm.group(1)) if szm else 0
            hm = re.search(r'"sha2"\s+"([^"]+)"', seg)
        entries.append({
            'file': m.group(1),
            'name': fname,
            'size': size,
            'sha': hm.group(1) if hm else '',
            'vz': bool(vz),
        })
    return entries

# ---------- 下载 ----------

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def check_file(e):
    """返回 (状态, 消息)：ok / missing / wrongsize / wronghash"""
    p = os.path.join(PKG_DIR, e['name'])
    if not os.path.isfile(p):
        return 'missing', ''
    actual_size = os.path.getsize(p)
    if e['size'] and actual_size != e['size']:
        return 'wrongsize', f'期望 {e["size"]}，实际 {actual_size}'
    if e['sha']:
        try:
            if sha256_file(p).lower() != e['sha'].lower():
                return 'wronghash', ''
        except Exception as ex:
            return 'wronghash', str(ex)
    return 'ok', ''

def download_one(e):
    """下载单个文件（带校验）"""
    url = CDN_BASE + e['name']
    dest = os.path.join(PKG_DIR, e['name'])
    tmp = dest + '.part'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        r = urllib.request.urlopen(req, timeout=60)
        with open(tmp, 'wb') as f:
            while True:
                chunk = r.read(1 << 18)
                if not chunk:
                    break
                f.write(chunk)
        os.replace(tmp, dest)
        status, msg = check_file(e)
        return status, msg
    except Exception as ex:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return 'error', str(ex)

def do_download():
    """下载全部文件（多线程）"""
    if state['downloading']:
        log('正在下载中，忽略重复请求')
        return
    if not state['entries']:
        log('请先选择清单')
        return
    os.makedirs(PKG_DIR, exist_ok=True)
    state['downloading'] = True
    state['progress'] = {'total': len(state['entries']), 'done': 0, 'ok': 0, 'fail': 0}
    log(f'开始下载 {len(state["entries"])} 个文件到 {PKG_DIR}')

    lock = threading.Lock()

    def worker(e):
        status, msg = download_one(e)
        with lock:
            p = state['progress']
            p['done'] += 1
            if status == 'ok':
                p['ok'] += 1
            else:
                p['fail'] += 1
                log(f'  {status}: {e["name"][:50]} {msg}')

    threads = []
    sem = threading.Semaphore(6)
    def wrapped(e):
        with sem:
            worker(e)
    for e in state['entries']:
        t = threading.Thread(target=wrapped, args=(e,), daemon=True)
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
    state['downloading'] = False
    p = state['progress']
    log(f'下载完成：成功 {p["ok"]}，失败 {p["fail"]}')

# ---------- 后续补全：本地服务 / 降级 / 网页界面 ----------

# ---------- Steam 路径 ----------

def find_steam_installs():
    """注册表 + 各盘符标准目录"""
    found = set()
    # 注册表（用 winreg，Windows 自带）
    try:
        import winreg
        keys = [
            (winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam', 'SteamPath'),
            (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Valve\Steam', 'InstallPath'),
            (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node\Valve\Steam', 'InstallPath'),
        ]
        for root, path, name in keys:
            try:
                k = winreg.OpenKey(root, path)
                v = winreg.QueryValueEx(k, name)[0]
                k.Close()
                if v and os.path.isfile(os.path.join(v, 'steam.exe')):
                    found.add(os.path.normpath(v))
            except Exception:
                pass
    except ImportError:
        pass
    # 标准目录
    candidates = [
        os.path.join(os.environ.get('ProgramFiles', ''), 'Steam'),
        os.path.join(os.environ.get('ProgramFiles(x86)', ''), 'Steam'),
        os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Steam'),
    ]
    import string
    for d in string.ascii_uppercase:
        root = d + ':\\'
        if os.path.isdir(root):
            candidates += [os.path.join(root, 'Steam'),
                           os.path.join(root, 'Program Files', 'Steam'),
                           os.path.join(root, 'Program Files (x86)', 'Steam')]
    for p in candidates:
        if p and os.path.isfile(os.path.join(p, 'steam.exe')):
            found.add(os.path.normpath(p))
    # 大小写去重（注册表与盘符扫描可能给出不同大小写）
    uniq = {}
    for p in found:
        uniq[p.lower()] = p
    return sorted(uniq.values(), key=lambda x: x.lower())

# ---------- 本地 CDN HTTP 服务 ----------

class CDNHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_GET(self):
        self._serve(False)
    def do_HEAD(self):
        self._serve(True)
    def _serve(self, head_only):
        rel = unquote(self.path.lstrip('/'))
        target = os.path.normpath(os.path.join(PKG_DIR, rel))
        if not target.startswith(os.path.normpath(PKG_DIR)):
            self.send_error(403); return
        if not os.path.isfile(target):
            self.send_error(404); return
        size = os.path.getsize(target)
        rng = self.headers.get('Range')
        start, end = 0, size - 1
        status = 200
        content_range = None
        if rng:
            m = re.match(r'bytes=(\d+)-(\d*)', rng)
            if m:
                s = int(m.group(1))
                e = int(m.group(2)) if m.group(2) else size - 1
                if e >= size:
                    e = size - 1
                if 0 <= s <= e:
                    start, end, status = s, e, 206
                    content_range = f'bytes {start}-{end}/{size}'
        total = end - start + 1
        # 只调用一次 send_response（重复调用会覆盖状态码）
        self.send_response(status)
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Cache-Control', 'no-cache')
        if content_range:
            self.send_header('Content-Range', content_range)
        self.send_header('Content-Length', str(total))
        self.end_headers()
        if head_only:
            return
        try:
            with open(target, 'rb') as f:
                f.seek(start)
                remaining = total
                while remaining > 0:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except Exception:
            pass

def start_cdn(port=18765):
    srv = ThreadingHTTPServer(('127.0.0.1', port), CDNHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    state['cdn_server'] = srv
    log(f'本地 CDN 服务已启动: http://127.0.0.1:{port}')
    return srv, port

def stop_cdn():
    srv = state.get('cdn_server')
    if srv:
        try:
            srv.shutdown()
            srv.server_close()
        except Exception:
            pass
        state['cdn_server'] = None
        log('本地 CDN 服务已关闭')

# ---------- 降级流程 ----------

def do_downgrade(steam_dir):
    """一键降级：校验 → 起服务 → 跑 Steam → 轮询日志 → 写 cfg"""
    steam_dir = os.path.normpath(steam_dir)
    if not os.path.isfile(os.path.join(steam_dir, 'steam.exe')):
        log(f'错误：steam.exe 不存在于 {steam_dir}')
        return False
    state['steam_dir'] = steam_dir

    # 1. 校验文件
    log('校验 package 文件...')
    problems = []
    for e in state['entries']:
        status, msg = check_file(e)
        if status != 'ok':
            problems.append((e['name'], status, msg))
    if problems:
        log(f'有 {len(problems)} 个文件不合格，请先下载：')
        for name, status, msg in problems[:10]:
            log(f'  {status}: {name[:50]} {msg}')
        return False
    log(f'✓ {len(state["entries"])} 个文件校验通过')

    # 2. 准备清单文件（无扩展名）到 PKG_DIR
    manifest_src = None
    for f in os.listdir(PKG_DIR):
        if f == 'steam_client_win64':
            manifest_src = os.path.join(PKG_DIR, f)
            break
    if not manifest_src and state.get('manifest'):
        manifest_src = os.path.join(PKG_DIR, 'steam_client_win64')
        with open(manifest_src, 'w', encoding='utf-8') as f:
            f.write(state['manifest'])
        log('已从当前清单生成 steam_client_win64 文件')
    if not manifest_src:
        log('错误：找不到 steam_client_win64 清单文件')
        return False

    # 3. 关 Steam + 移走 cfg
    log('关闭 Steam 进程...')
    for proc in ('steam.exe', 'steamwebhelper.exe', 'steamerrorreporter.exe', 'SteamService.exe'):
        subprocess.run(['taskkill', '/F', '/IM', proc, '/T'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    cfg = os.path.join(steam_dir, 'steam.cfg')
    cfg_bak = cfg + '.localcdn.bak'
    if os.path.isfile(cfg):
        try:
            import shutil
            shutil.copy2(cfg, cfg_bak)
            os.remove(cfg)
            log('已备份并移走 steam.cfg')
        except Exception as ex:
            log(f'处理 steam.cfg 失败: {ex}')
            return False

    # 4. 起本地 CDN
    srv, cport = start_cdn()

    # 5. 跑 Steam 命令（前台秒退，后台 updater 继续）
    log('启动 Steam 降级...')
    cmd = [os.path.join(steam_dir, 'steam.exe'),
           '-forcesteamupdate', '-forcepackagedownload',
           f'-overridepackageurl=http://127.0.0.1:{cport}',
           '-exitsteam', '-textmode']
    try:
        subprocess.Popen(cmd, cwd=steam_dir,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as ex:
        log(f'启动 Steam 失败: {ex}')
        stop_cdn()
        return False

    # 6. 轮询 bootstrap 日志等完成
    blog = os.path.join(steam_dir, 'logs', 'bootstrap_log.txt')
    waited, done = 0, False
    while waited < 180:
        time.sleep(2)
        waited += 2
        try:
            if os.path.isfile(blog):
                with open(blog, 'r', encoding='utf-8', errors='ignore') as f:
                    f.seek(max(0, os.path.getsize(blog) - 8192))
                    tail = f.read()
                if '更新完成，正在启动 Steam' in tail or 'Committing NTFS transaction' in tail:
                    done = True
                    break
                if 'Cancelling download' in tail:
                    log('警告：下载被取消')
                    break
        except Exception:
            pass
        if waited % 20 == 0:
            log(f'等待更新完成... {waited}s')

    stop_cdn()

    if done:
        with open(cfg, 'w', encoding='utf-8') as f:
            f.write('BootStrapperInhibitAll=Enable\r\nBootStrapperForceSelfUpdate=Disable\r\n')
        log(f'✓ 降级完成（用时 {waited}s），已写入 steam.cfg 防更新')
        vm = re.search(r'"version"\s+"(\d+)"',
                       open(os.path.join(steam_dir, 'package', 'steam_client_win64.manifest'),
                            encoding='utf-8', errors='ignore').read()[:500]) if os.path.isfile(
                       os.path.join(steam_dir, 'package', 'steam_client_win64.manifest')) else None
        if vm:
            log(f'当前版本: {vm.group(1)}')
    else:
        log('未确认更新完成，请查看 bootstrap_log.txt')
    return done

# ---------- 网页界面 ----------

HTML_PAGE = r'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Steam 一键降级</title>
<style>
:root{color-scheme:dark;--bg:#0d1118;--s:#151b25;--s2:#1b2330;--bd:#2b3748;--tx:#edf2f8;--mu:#a0adbd;--bl:#69b4ff;--gn:#58d6a8;--rd:#ff777d;--am:#f0c477}
*{box-sizing:border-box}body{margin:0;color:var(--tx);background:radial-gradient(ellipse at 10% 0%,rgba(62,131,198,.13),transparent 40%),var(--bg);font-family:system-ui,"Microsoft YaHei",sans-serif;font-size:14px;line-height:1.7}
.wrap{max-width:900px;margin:0 auto;padding:36px 20px 60px}
h1{font-size:28px;margin:0 0 6px}.sub{color:var(--mu);margin:0 0 24px}
.card{background:linear-gradient(145deg,var(--s),#131a25);border:1px solid var(--bd);border-radius:14px;padding:20px;margin-bottom:16px}
.card h2{font-size:16px;margin:0 0 12px;display:flex;align-items:center;gap:10px}
.no{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:8px;background:rgba(105,180,255,.13);color:var(--bl);font-size:12px;font-weight:700}
button{background:var(--bl);color:#071624;border:0;border-radius:8px;padding:9px 17px;font-size:13px;font-weight:700;cursor:pointer}
button:hover{filter:brightness(1.1)}button:disabled{opacity:.45;cursor:not-allowed}
button.gn{background:var(--gn);color:#062017}button.gh{background:transparent;color:var(--bl);border:1px solid rgba(105,180,255,.45)}
select{background:var(--s2);color:var(--tx);border:1px solid var(--bd);border-radius:8px;padding:8px 10px;font-size:13px;max-width:100%}
table{width:100%;border-collapse:collapse;font-size:12.5px}th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--bd)}th{color:var(--mu);font-weight:600}
tr{cursor:pointer}tr:hover td{background:rgba(105,180,255,.06)}tr.sel td{background:rgba(105,180,255,.13)}
.bar{height:8px;background:var(--s2);border-radius:4px;overflow:hidden;margin-top:10px}.bar i{display:block;height:100%;background:var(--gn);width:0;transition:.3s}
#log{background:#0b1119;border:1px solid var(--bd);border-radius:8px;padding:12px;max-height:220px;overflow:auto;font-family:Consolas,monospace;font-size:11.5px;color:var(--mu);white-space:pre-wrap}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:10px}
.hint{color:var(--mu);font-size:12px}.ok{color:var(--gn)}.err{color:var(--rd)}
code{background:rgba(240,196,119,.08);color:var(--am);padding:1px 5px;border-radius:4px;font-size:12px}
input[type=text]{background:var(--s2);border:1px solid var(--bd);color:var(--tx);border-radius:8px;padding:8px 10px;font-size:13px;width:100%;outline:none}
</style></head><body><div class="wrap">
<h1>Steam 一键降级</h1>
<p class="sub">一个工具完成：选版本 → 下载包 → 校验 → 起本地服务 → 自动降级。全部在本机完成，零第三方依赖。</p>

<div class="card"><h2><span class="no">1</span>选择要降级的版本</h2>
<div class="row"><button id="btnVer" onclick="loadVersions()">从 GitHub 拉取版本列表</button><span id="verInfo" class="hint">点一下获取历史清单</span></div>
<div id="verBox" style="margin-top:12px;display:none;max-height:260px;overflow:auto">
<table><thead><tr><th>日期</th><th>说明</th></tr></thead><tbody id="verList"></tbody></table></div>
</div>

<div class="card"><h2><span class="no">2</span>下载 package 文件</h2>
<p class="hint" id="dlInfo">选好版本后，点下面按钮下载全部包（6 线程并发 + SHA256 校验）。</p>
<div class="row"><button class="gn" id="btnDl" onclick="startDownload()" disabled>开始下载</button>
<span id="dlStat" class="hint"></span></div>
<div class="bar"><i id="dlBar"></i></div>
</div>

<div class="card"><h2><span class="no">3</span>执行降级</h2>
<div class="row"><input type="text" id="steamDir" placeholder="Steam 安装目录（留空自动检测，多个时弹列表）"></div>
<div class="row"><button onclick="detectSteam()">检测 Steam 路径</button><button class="gn" id="btnGo" onclick="startDowngrade()">一键降级</button></div>
<div id="steamList" class="hint" style="margin-top:8px"></div>
</div>

<div class="card"><h2><span class="no">4</span>运行日志</h2>
<div id="log"></div></div>
</div>
<script>
let versions=[],sel=null,logTimer=null;
async function j(url,opt){const r=await fetch(url,opt);return await r.json()}
async function loadVersions(){
  document.getElementById('verInfo').textContent='拉取中...';
  const d=await j('/api/versions');
  versions=d.versions||[];
  document.getElementById('verInfo').textContent=`共 ${versions.length} 个版本，点选一个`;
  const tb=document.getElementById('verList');tb.innerHTML='';
  versions.forEach((v,i)=>{
    const tr=document.createElement('tr');tr.onclick=()=>selectVer(i);tr.id='vr'+i;
    tr.innerHTML=`<td>${v.date}</td><td>${v.msg}</td>`;tb.appendChild(tr);
  });
  document.getElementById('verBox').style.display='block';
}
async function selectVer(i){
  sel=i;
  document.querySelectorAll('#verList tr').forEach((t,n)=>t.className=n===i?'sel':'');
  document.getElementById('dlInfo').textContent='正在读取清单...';
  const d=await j('/api/manifest?i='+i);
  if(d.ok){document.getElementById('dlInfo').textContent=`版本 ${d.version}，${d.total} 个包（${d.vz} vz + ${d.zip} zip）。点开始下载。`;
    document.getElementById('btnDl').disabled=false;}
  else document.getElementById('dlInfo').textContent='读取失败: '+d.error;
}
async function startDownload(){
  document.getElementById('btnDl').disabled=true;
  await j('/api/download');
  pollProgress();
}
async function pollProgress(){
  const d=await j('/api/progress');
  document.getElementById('dlStat').textContent=`${d.done}/${d.total} 成功 ${d.ok} 失败 ${d.fail}`;
  document.getElementById('dlBar').style.width=(d.total?d.done/d.total*100:0)+'%';
  if(d.running) setTimeout(pollProgress,800);
  else document.getElementById('btnDl').disabled=false;
}
async function detectSteam(){
  const d=await j('/api/steam');
  document.getElementById('steamList').textContent=d.paths.length?'检测到: '+d.paths.join(' | '):'没检测到 Steam，请手动填路径';
  if(d.paths.length===1) document.getElementById('steamDir').value=d.paths[0];
}
async function startDowngrade(){
  const dir=document.getElementById('steamDir').value.trim();
  document.getElementById('btnGo').disabled=true;
  const d=await j('/api/downgrade?dir='+encodeURIComponent(dir));
  document.getElementById('btnGo').disabled=false;
  alert(d.msg||'已提交');
}
async function pollLog(){
  const d=await j('/api/log');
  const el=document.getElementById('log');
  const lines=d.log||[];
  if(el.dataset.n!==String(lines.length)){el.textContent=lines.join('\n');el.dataset.n=lines.length;el.scrollTop=el.scrollHeight;}
}
setInterval(pollLog,1500);pollLog();
</script></body></html>'''

class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def _json(self, obj):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        path = self.path.split('?')[0]
        qs = self.path.split('?')[1] if '?' in self.path else ''
        params = dict(x.split('=', 1) for x in qs.split('&') if '=' in x)
        if path == '/':
            body = HTML_PAGE.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == '/api/versions':
            if not state['versions']:
                fetch_versions()
            self._json({'versions': state['versions']})
        elif path == '/api/manifest':
            i = int(params.get('i', 0))
            if i >= len(state['versions']):
                self._json({'ok': False, 'error': '版本不存在'})
                return
            fetch_manifest(state['versions'][i]['sha'])
            vm = re.search(r'"version"\s+"(\d+)"', state['manifest'] or '')
            es = state['entries']
            self._json({'ok': True, 'version': vm.group(1) if vm else '未知',
                        'total': len(es), 'vz': sum(1 for e in es if e['vz']),
                        'zip': sum(1 for e in es if not e['vz'])})
        elif path == '/api/download':
            threading.Thread(target=do_download, daemon=True).start()
            self._json({'ok': True})
        elif path == '/api/progress':
            p = dict(state['progress'])
            p['running'] = state['downloading']
            self._json(p)
        elif path == '/api/steam':
            self._json({'paths': find_steam_installs()})
        elif path == '/api/downgrade':
            d = unquote(params.get('dir', ''))
            if not d:
                ps = find_steam_installs()
                d = ps[0] if len(ps) == 1 else ''
            if not d:
                self._json({'ok': False, 'msg': '未指定 Steam 路径，请在输入框填写'})
                return
            threading.Thread(target=do_downgrade, args=(d,), daemon=True).start()
            self._json({'ok': True, 'msg': '已开始降级，请看日志'})
        elif path == '/api/log':
            self._json({'log': state['log']})
        else:
            self.send_error(404)

def main():
    os.makedirs(PKG_DIR, exist_ok=True)
    log('Steam 一键降级工具启动')
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), AppHandler)
    url = f'http://127.0.0.1:{PORT}/'
    log(f'界面地址: {url}')
    threading.Thread(target=lambda: (time.sleep(1), webbrowser.open(url)), daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        log('退出')
    finally:
        stop_cdn()

if __name__ == '__main__':
    main()
