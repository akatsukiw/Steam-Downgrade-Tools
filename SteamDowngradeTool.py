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
import shutil
import threading
import subprocess
import webbrowser
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import quote, unquote, parse_qs, urlsplit

PORT = 0  # 由操作系统分配空闲端口，避免旧版本占用固定端口
# 打包后 __file__ / sys.executable 在 Windows 上可能是 8.3 短路径（如 WORKBU~1），
# 用 pathlib.resolve() 展开成完整路径，界面和日志里显示的就是可读的完整目录名。
# 同时保证下载包落在 exe 所在目录（源码运行时用脚本所在目录）。
from pathlib import Path as _Path
if getattr(sys, 'frozen', False):
    _base_raw = os.path.dirname(os.path.abspath(sys.executable))
else:
    _base_raw = os.path.dirname(os.path.abspath(__file__))
try:
    BASE = str(_Path(_base_raw).resolve())
except Exception:
    BASE = _base_raw

GH_API = 'https://api.github.com'
GH_RAW = 'https://raw.githubusercontent.com'
REPO = 'SteamTracking/SteamTracking'
MANIFEST_PATH = 'ClientManifest/steam_client_win64'

# MoreTools GitHub 文件加速器公开列出的候选代理前缀（选取其中一组常见节点）。
# 这些地址仅作为候选；每次测速都由本机分别验证 Raw 与 GitHub API，不信任远端显示的可用状态。
MORETOOLS_PROXY_CANDIDATES = [
    'https://gh-proxy.net/',
    'https://github.cnxiaobai.com/',
    'https://hub.gitmirror.com/',
    'https://www.5555.cab/',
    'https://git.tangbai.cc/',
    'https://gh.ddlc.top/',
    'https://ghproxy.xiaopa.cc/',
    'https://ghproxy.cfd/',
    'https://ghproxy.cc/',
    'https://ghproxy.monkeyray.net/',
    'https://cf.ghproxy.cc/',
    'https://gitproxy.mrhjx.cn/',
    'https://gh.xxooo.cf/',
    'https://github.xxlab.tech/',
    'https://ghproxy.1888866.xyz/',
    'https://github.mlmle.cn/',
    'https://fastgit.cc/',
    'https://gh.1k.ink/',
    'https://ghproxy.net/',
    'https://github.boringhex.top/',
    'https://ghfast.top/',
    'https://y.whereisdoge.work/',
    'https://ghproxy.imciel.com/',
    'https://gh.jdck.fun/',
    'https://xiaomo-station.top/',
    'https://gh.monlor.com/',
    'https://g.blfrp.cn/',
    'https://gh.con.sh/',
    'https://gh.b52m.cn/',
    'https://github.dpik.top/',
    'https://github.geekery.cn/',
    'https://gh.halonice.com/',
    'https://github.limoruirui.com/',
    'https://git.yylx.win/',
    'https://github.tbedu.top/',
    'https://ghproxy.vansour.top/',
    'https://ghproxy.xzhouqd.com/',
    'https://github-proxy.memory-echoes.cn/',
    'https://gh.catmak.name/',
    'https://hub.ddayh.com/',
    'https://github.ruojian.space/',
    'https://ghproxy.cxkpro.top/',
    'https://ghp.keleyaa.com/',
    'https://github-proxy.lixxing.top/',
    'https://gh.padao.fun/',
    'https://gp.871201.xyz/',
    'https://gh.wsmdn.dpdns.org/',
    'https://ggg.clwap.dpdns.org/',
    'https://gh-proxy.com/',
    'https://gh.dpik.top/',
    'https://gp.zkitefly.eu.org/',
    'https://gh.bugdey.us.kg/',
    'https://code-hub-hk.freexy.top/',
    'https://github.chenc.dev/',
    'https://ghfile.geekertao.top/',
    'https://kenyu.ggff.net/',
    'https://gh.nxnow.top/',
    'https://github.bullb.net/',
    'https://gitproxy.197545.xyz/',
    'https://gitproxy.127731.xyz/',
    'https://gitproxy1.127731.xyz/',
    'https://jiashu.1win.eu.org/',
    'https://ghproxy.mf-dust.dpdns.org/',
    'https://j.1lin.dpdns.org/',
    'https://gh.jasonzeng.dev/',
    'https://proxy.baguoyuyan.com/',
    'https://github.1ms.xx.kg/',
    'https://gh.198962.xyz/',
    'https://github.880824.xyz/',
    'https://ghps.cc/',
    'https://30006000.xyz/',
    'https://github.tianrld.top/',
    'https://getgit.love8yun.eu.org/',
    'https://github.788787.xyz/',
    'https://ghm.078465.xyz/',
    'https://github-proxy.com/',
    'https://proxy.yaoyaoling.net/',
    'https://ghproxy.sakuramoe.dev/',
    'https://ghproxy.053000.xyz/',
    'https://gh.chjina.com/',
    'https://git.zeas.cc/',
    'https://ghpxy.hwinzniej.top/',
    'https://gh.echofree.xyz/',
    'https://github.zzrbk.xyz/',
    'https://git.669966.xyz/',
    'https://github.ihnic.com/',
    'https://gh.996986.xyz/',
    'https://gh.idayer.com/',
    'https://github.ednovas.xyz/',
    'https://gh.chalin.tk/',
    'https://j.1win.ggff.net/',
    'https://github.lsdfxdk.nyc.mn/',
    'https://gh.aaa.team/',
    'https://github.crdz.eu.org/',
    'https://gh.shiina-rimo.cafe/',
    'https://ghproxy.mirror.skybyte.me/',
    'https://gh.llkk.cc/',
    'https://git.40609891.xyz/',
    'https://github.oterea.top/',
    'https://gh.noki.icu/',
    'https://gh.39.al/',
    'https://ghproxy.cn/',
    'https://down.npee.cn/',
    'https://github.kkproxy.dpdns.org/',
    'https://free.cn.eu.org/',
    'https://git.951959483.xyz/',
    'https://git.820828.xyz/',
    'https://ghproxy.fangkuai.fun/',
    'https://github.cn86.dev/',
    'https://github.zjzzy.cloudns.org/',
    'https://ghb.nilive.top/',
    'https://gitproxy.click/',
    'https://proxy.atoposs.com/',
]
# 加速仅在用户主动选择或直连失败后才启用；快速检测只测前 12 个候选，降低等待时间。
MORETOOLS_PROXY_CANDIDATES = MORETOOLS_PROXY_CANDIDATES[:12]
GH_PROXY_PROBE_TIMEOUT = 2.5
GH_PROXY_PROBE_WORKERS = 12
GH_PROXY_READ_LIMIT = 256 * 1024
CDN_BASES = [
    'https://cdn.steamstatic.com/client/',
    'https://media.steampowered.com/client/',
    'https://steamcdn-a.akamaihd.net/client/',
    'https://cdn.cloudflare.steamstatic.com/client/',
]

# 全局状态
state = {
    'versions': [],          # GitHub 提交列表（成功读取的清单元数据会缓存）
    'versions_api_error': '', # 最近一次 GitHub 提交列表请求错误
    'github_proxy_mode': 'direct', # 默认直连；auto / 手动选择的代理前缀由用户主动启用
    'github_proxy_raw_ranked': [], # 本机测速通过的 Raw 代理，按速度排序
    'github_proxy_api_ranked': [], # 本机测速通过的 API 代理，按速度排序
    'github_proxy_results': [],
    'github_proxy_tested': False,
    'manifest': None,        # 当前清单文本
    'version': '',           # 清单版本号
    'entries': [],           # 解析出的条目
    'downloading': False,
    'downgrading': False,
    'restart_pending': False,
    'progress': {},
    'file_progress': {},       # 每个正在处理/刚完成的文件的实时进度
    'log': [],
    'log_seq': 0,               # 日志递增序号，避免日志达到上限后前端停止刷新
    'cdn_server': None,
    'steam_dir': '',
    'cdn_ranked': [],        # CDN 按速度排序
    'cdn_mode': 'auto',      # auto=竞速，或具体 CDN URL
    'paused': False,         # 暂停标志
    'dl_cancel': False,      # 换 CDN 时取消当前下载
    'last_browser_heartbeat': None,  # 最近一次网页心跳（monotonic 时间）
    'shutdown_requested': False,    # 是否已请求退出
    'app_server': None,             # 主网页 HTTP 服务实例
}

APP_IDLE_TIMEOUT = 60
app_shutdown_lock = threading.Lock()

# 所有会切换当前清单/下载/降级状态的操作都通过同一把锁协调。
task_lock = threading.RLock()
file_progress_lock = threading.RLock()

# 下载并发采用接近常见下载器的设置：最多 5 个文件任务同时工作，
# 每个大文件最多拆成 8 段；全局 HTTP 下载连接上限为 40（5 × 8）。
# 40 是理论上限，不代表每个文件都会占满 8 条连接；小文件仍使用单连接。
MAX_PARALLEL_FILES = 5
MAX_DOWNLOAD_CONNECTIONS = 40
DOWNLOAD_CONNECTIONS = threading.BoundedSemaphore(MAX_DOWNLOAD_CONNECTIONS)
CDN_PROBE_BYTES = 256 * 1024

def get_pkg_dir(version=None):
    """下载目录：BASE/steam+版本号，如 steam1792618285。可传入固定版本快照。"""
    ver = version if version is not None else (state.get('version') or 'unknown')
    return os.path.join(BASE, 'steam' + str(ver))

def rank_cdns(sample_name):
    """使用小段 Range GET 测量 CDN 实际吞吐，并优先排列支持 Range 的节点。"""
    results = []

    def probe_one(base):
        url = base + quote(sample_name, safe='/')
        headers = {
            'User-Agent': 'Mozilla/5.0',
            'Range': f'bytes=0-{CDN_PROBE_BYTES - 1}',
            'Accept-Encoding': 'identity',
            'Connection': 'close',
        }
        req = urllib.request.Request(url, headers=headers)
        started = time.monotonic()
        response = None
        try:
            response = urllib.request.urlopen(req, timeout=10)
            status = getattr(response, 'status', response.getcode())
            supports_range = status == 206
            if status not in (200, 206):
                return {'base': base, 'ok': False, 'range': False,
                        'mbps': 0.0, 'elapsed': time.monotonic() - started,
                        'error': f'HTTP {status}'}

            if supports_range:
                content_range = response.headers.get('Content-Range', '')
                if not re.fullmatch(r'bytes\s+0-\d+/\d+', content_range.strip(), re.I):
                    return {'base': base, 'ok': False, 'range': False,
                            'mbps': 0.0, 'elapsed': time.monotonic() - started,
                            'error': 'Content-Range 无效'}

            # 最多读取 256 KiB，未支持 Range 的节点也不会被完整下载。
            received = 0
            while received < CDN_PROBE_BYTES:
                chunk = response.read(min(64 * 1024, CDN_PROBE_BYTES - received))
                if not chunk:
                    break
                received += len(chunk)
            elapsed = max(time.monotonic() - started, 0.001)
            if received <= 0:
                return {'base': base, 'ok': False, 'range': supports_range,
                        'mbps': 0.0, 'elapsed': elapsed, 'error': '没有收到数据'}
            return {'base': base, 'ok': True, 'range': supports_range,
                    'mbps': (received / 1048576) / elapsed,
                    'elapsed': elapsed, 'bytes': received, 'error': ''}
        except Exception as ex:
            return {'base': base, 'ok': False, 'range': False,
                    'mbps': 0.0, 'elapsed': time.monotonic() - started,
                    'error': str(ex)[:100]}
        finally:
            if response is not None:
                response.close()

    threads = []
    result_lock = threading.Lock()

    def runner(base):
        result = probe_one(base)
        with result_lock:
            results.append(result)

    for base in CDN_BASES:
        thread = threading.Thread(target=runner, args=(base,), daemon=True)
        thread.start()
        threads.append(thread)
    for thread in threads:
        thread.join(timeout=12)

    # 线程异常超时/未返回的 CDN 不加入可用列表。
    results.sort(key=lambda item: (not item['ok'], not item['range'], -item['mbps'], item['elapsed']))
    available = [item for item in results if item['ok']]
    state['cdn_ranked'] = [item['base'] for item in available]
    if not state['cdn_ranked']:
        # 测速服务不可用时保留原始节点顺序，下载阶段仍会逐个尝试。
        state['cdn_ranked'] = list(CDN_BASES)

    labels = []
    for item in results:
        host = item['base'].split('//', 1)[-1].split('/', 1)[0]
        if item['ok']:
            mode = 'Range' if item['range'] else '无 Range'
            labels.append(f"{host} {item['mbps']:.2f} MB/s ({mode})")
        else:
            labels.append(f"{host} 不可用")
    log('CDN 实测速率：' + ' | '.join(labels))
    return state['cdn_ranked']

def log(msg):
    line = f'[{time.strftime("%H:%M:%S")}] {msg}'
    state['log'].append(line)
    state['log_seq'] = state.get('log_seq', 0) + 1
    if len(state['log']) > 500:
        del state['log'][:len(state['log']) - 500]
    print(line, flush=True)

# ---------- GitHub 清单 ----------

def _github_proxy_url(prefix, url):
    """MoreTools 列出的 URL 前缀代理格式：代理前缀 + 完整 GitHub URL。"""
    return prefix.rstrip('/') + '/' + url


def _validate_github_response(url, body):
    """拒绝代理返回的 HTML 错误页或非预期内容，避免把错误响应当作清单。"""
    try:
        text = body.decode('utf-8-sig', errors='replace')
    except Exception:
        return False
    if url.startswith(GH_RAW + '/'):
        return bool(re.search(r'"version"\s+"\d+"', text) and
                    re.search(r'"file"\s+"[^"]+"', text))
    if url.startswith(GH_API + '/'):
        try:
            data = json.loads(text)
            return isinstance(data, list) and (not data or isinstance(data[0], dict) and bool(data[0].get('sha')))
        except Exception:
            return False
    return True


def github_get(url, timeout=25):
    """读取 GitHub API/Raw；按用户选择使用本机测速通过的代理，失败自动回退直连。"""
    mode = state.get('github_proxy_mode', 'auto')
    host_allowed = url.startswith(GH_API + '/') or url.startswith(GH_RAW + '/')
    prefixes = []
    if host_allowed and mode != 'direct':
        if mode == 'auto':
            if url.startswith(GH_RAW + '/'):
                prefixes = list(state.get('github_proxy_raw_ranked') or [])[:3]
            else:
                prefixes = list(state.get('github_proxy_api_ranked') or [])[:3]
        elif mode in MORETOOLS_PROXY_CANDIDATES:
            caps = next((x for x in state.get('github_proxy_results', []) if x.get('url') == mode), {})
            if url.startswith(GH_RAW + '/') and caps.get('raw_ok'):
                prefixes = [mode]
            elif url.startswith(GH_API + '/') and caps.get('api_ok'):
                prefixes = [mode]

    headers = {
        'User-Agent': 'Steam-Downgrade-Tool/1.0',
        'Accept': 'application/vnd.github+json' if url.startswith(GH_API + '/') else 'text/plain,*/*',
        'Accept-Encoding': 'identity',
        'Connection': 'close',
    }
    last_proxy_error = None
    for prefix in prefixes:
        proxy_url = _github_proxy_url(prefix, url)
        try:
            req = urllib.request.Request(proxy_url, headers=headers)
            with urllib.request.urlopen(req, timeout=min(float(timeout), 8.0)) as response:
                body = response.read()
            if not _validate_github_response(url, body):
                raise RuntimeError('代理返回内容不是有效的 GitHub 数据')
            return body
        except Exception as ex:
            last_proxy_error = ex

    # 代理不可用、被限流或不支持当前路由时自动回退官方域名。
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = response.read()
        if not _validate_github_response(url, body):
            raise RuntimeError('GitHub 返回内容格式不正确')
        return body
    except Exception:
        if last_proxy_error is not None:
            log(f'GitHub 加速节点不可用，已尝试回退直连（{str(last_proxy_error)[:100]}）')
        raise


def _probe_github_proxy_route(prefix, url, route):
    """本机实测一个代理到 Raw 或 API 的真实请求，不依赖 MoreTools 的远端状态。"""
    started = time.monotonic()
    headers = {
        'User-Agent': 'Steam-Downgrade-Tool/1.0',
        'Accept': 'application/vnd.github+json' if route == 'api' else 'text/plain,*/*',
        'Accept-Encoding': 'identity',
        'Connection': 'close',
    }
    if route == 'raw':
        headers['Range'] = f'bytes=0-{GH_PROXY_READ_LIMIT - 1}'
    request = urllib.request.Request(_github_proxy_url(prefix, url), headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=GH_PROXY_PROBE_TIMEOUT) as response:
            status = getattr(response, 'status', response.getcode())
            if status not in (200, 206):
                raise RuntimeError(f'HTTP {status}')
            body = response.read(GH_PROXY_READ_LIMIT)
        if route == 'raw':
            valid = _validate_github_response(GH_RAW + '/probe', body)
        else:
            valid = _validate_github_response(GH_API + '/probe', body)
        if not valid:
            raise RuntimeError('响应内容校验失败')
        elapsed = max(time.monotonic() - started, 0.001)
        return {'ok': True, 'ms': round(elapsed * 1000),
                'mbps': round((len(body) / 1048576) / elapsed, 2), 'error': ''}
    except Exception as ex:
        return {'ok': False, 'ms': 0, 'mbps': 0.0, 'error': str(ex)[:100]}


def probe_github_proxies():
    """测试 MoreTools 公布的候选节点；分别确认 Raw 清单与 GitHub API 路由。"""
    raw_probe_url = f'{GH_RAW}/{REPO}/master/{MANIFEST_PATH}'
    api_probe_url = f'{GH_API}/repos/{REPO}/commits?path={MANIFEST_PATH}&per_page=1'

    tasks = []
    for prefix in MORETOOLS_PROXY_CANDIDATES:
        tasks.append((prefix, raw_probe_url, 'raw'))
        tasks.append((prefix, api_probe_url, 'api'))

    def run_task(task):
        prefix, url, route = task
        return prefix, route, _probe_github_proxy_route(prefix, url, route)

    # 每条 HTTP 路由独立测速，最多 24 个并发请求，避免对公共节点造成突发压力。
    with ThreadPoolExecutor(max_workers=GH_PROXY_PROBE_WORKERS) as pool:
        route_results = list(pool.map(run_task, tasks))

    by_prefix = {prefix: {'url': prefix, 'host': urlsplit(prefix).hostname or prefix,
                          'raw_ok': False, 'raw_ms': 0, 'raw_mbps': 0.0,
                          'api_ok': False, 'api_ms': 0, 'available': False}
                 for prefix in MORETOOLS_PROXY_CANDIDATES}
    for prefix, route, result in route_results:
        item = by_prefix[prefix]
        if route == 'raw':
            item['raw_ok'] = result['ok']
            item['raw_ms'] = result['ms']
            item['raw_mbps'] = result['mbps']
        else:
            item['api_ok'] = result['ok']
            item['api_ms'] = result['ms']
        item['available'] = item['raw_ok'] or item['api_ok']

    results = list(by_prefix.values())
    raw_ranked = sorted((x for x in results if x['raw_ok']), key=lambda x: (x['raw_ms'], -x['raw_mbps']))
    api_ranked = sorted((x for x in results if x['api_ok']), key=lambda x: x['api_ms'])
    state['github_proxy_results'] = results
    state['github_proxy_raw_ranked'] = [x['url'] for x in raw_ranked]
    state['github_proxy_api_ranked'] = [x['url'] for x in api_ranked]
    state['github_proxy_tested'] = True

    available = sum(1 for x in results if x['available'])
    log(f'GitHub 代理测速完成：{available}/{len(results)} 个节点至少有一条路由可用；Raw {len(raw_ranked)} 个，API {len(api_ranked)} 个')
    return {
        'ok': True,
        'total': len(results),
        'available': available,
        'raw_available': len(raw_ranked),
        'api_available': len(api_ranked),
        'results': results,
        'raw_fastest': raw_ranked[0] if raw_ranked else None,
        'api_fastest': api_ranked[0] if api_ranked else None,
    }


def manifest_date_from_version(version):
    """Steam 清单 version 是构建完成时间的 Unix 秒时间戳，统一显示 UTC 日期。"""
    try:
        stamp = int(str(version))
        # 防止把异常版本号误当成时间戳。
        if stamp < 946684800 or stamp > 4102444800:
            return ''
        return time.strftime('%Y-%m-%d', time.gmtime(stamp))
    except (TypeError, ValueError, OverflowError, OSError):
        return ''


def fetch_manifest_metadata(sha):
    """读取单条历史清单的版本、构建日期、包数量和所需下载总大小。"""
    url = f'{GH_RAW}/{REPO}/{sha}/{MANIFEST_PATH}'
    empty = {
        'manifest_version': '', 'manifest_date': '',
        'package_total': 0, 'package_vz': 0, 'package_zip': 0,
        'total_size': 0,
    }
    try:
        text = github_get(url, timeout=10).decode('utf-8-sig', errors='replace')
        match = re.search(r'"version"\s+"(\d+)"', text)
        if not match:
            raise ValueError('清单中没有有效 version 字段')

        version = match.group(1)
        entries = parse_manifest(text)
        if not entries:
            raise ValueError('清单中没有解析到 package 条目')
        vz_count = sum(1 for entry in entries if entry.get('vz'))
        zip_count = len(entries) - vz_count
        total_size = sum(int(entry.get('size') or 0) for entry in entries)
        if total_size <= 0:
            raise ValueError('清单 package 总大小无效')
        return {
            'manifest_version': version,
            'manifest_date': manifest_date_from_version(version),
            'package_total': len(entries),
            'package_vz': vz_count,
            'package_zip': zip_count,
            'total_size': total_size,
        }
    except Exception as ex:
        log(f'读取历史清单信息失败（{sha[:7]}）：{ex}')
        return empty


def _manifest_metadata_complete(item):
    """只有版本号、包数和总大小均有效，才缓存为成功；失败项下次拉取时重试。"""
    try:
        return bool(
            item.get('manifest_version')
            and int(item.get('package_total') or 0) > 0
            and int(item.get('total_size') or 0) > 0
        )
    except (TypeError, ValueError):
        return False


def fetch_versions(per_page=30):
    """每次重新拉取 GitHub 提交列表；复用成功的清单元数据，只重试失败/缺失项。"""
    url = f'{GH_API}/repos/{REPO}/commits?path={MANIFEST_PATH}&per_page={per_page}'
    old_by_sha = {
        item.get('sha'): dict(item)
        for item in state.get('versions', [])
        if item.get('sha') and _manifest_metadata_complete(item)
    }
    state['versions_api_error'] = ''
    try:
        data = json.loads(github_get(url, timeout=12))
        if not isinstance(data, list):
            raise ValueError('GitHub API 返回格式不是提交列表')
    except Exception as e:
        state['versions_api_error'] = str(e)
        log(f'获取版本列表失败: {e}')
        # 保留上次已有记录，界面会明确标记本次 API 刷新失败，下一次点击仍会重新请求。
        return list(state.get('versions') or [])

    out = []
    pending = []
    for c in data:
        try:
            sha = c['sha']
            dt = c['commit']['committer']['date'][:10]
            item = {
                'sha': sha, 'date': dt,
                'url': f'{GH_RAW}/{REPO}/{sha}/{MANIFEST_PATH}',
                'manifest_version': '', 'manifest_date': '',
                'package_total': 0, 'package_vz': 0, 'package_zip': 0,
                'total_size': 0,
            }
            cached = old_by_sha.get(sha)
            if cached:
                # 成功项复用上次结果；失败项不进入缓存，点击拉取时会自动重试。
                for key in ('manifest_version', 'manifest_date', 'package_total',
                            'package_vz', 'package_zip', 'total_size'):
                    item[key] = cached.get(key, item[key])
            else:
                pending.append(item)
            out.append(item)
        except (KeyError, TypeError, ValueError) as ex:
            log(f'忽略格式异常的 GitHub 提交记录：{ex}')

    if pending:
        # 首次读取所有版本；再次点击时只请求此前失败或新出现的 SHA。
        workers = min(8, len(pending))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            metadata = list(pool.map(lambda item: fetch_manifest_metadata(item['sha']), pending))
        pending_by_sha = {item['sha']: meta for item, meta in zip(pending, metadata)}
        for item in out:
            meta = pending_by_sha.get(item['sha'])
            if meta:
                item.update(meta)

    state['versions'] = out
    known = sum(1 for item in out if _manifest_metadata_complete(item))
    failed = len(out) - known
    log(f'获取到 {len(out)} 条 GitHub 历史记录；清单读取成功 {known}，失败/待重试 {failed}')
    return out

def _safe_package_name(name):
    """清单文件名必须是单层文件名，禁止路径穿越和绝对路径。"""
    if not isinstance(name, str) or not name or name in ('.', '..'):
        return False
    if any(ch in name for ch in ('/', '\\', ':', '\x00')):
        return False
    if os.path.basename(name) != name or any(ord(ch) < 32 for ch in name):
        return False
    return True

def validate_manifest(text, entries, expected_version=None):
    """在写入目录或开始下载前，严格验证清单的版本、文件名、大小和 SHA256。"""
    vm = re.search(r'"version"\s+"(\d+)"', text)
    if not vm:
        return None, '清单缺少有效的 version 字段'
    version = vm.group(1)
    if expected_version is not None and version != str(expected_version):
        return None, f'清单版本 {version} 与目录版本 {expected_version} 不一致'
    if not entries:
        return None, '清单中没有可下载的 file 条目'

    seen = set()
    for index, entry in enumerate(entries, 1):
        name = entry.get('name', '')
        source_name = entry.get('file', '')
        if not _safe_package_name(name) or not _safe_package_name(source_name):
            return None, f'第 {index} 个条目的文件名不安全：{name!r}'
        if name in seen:
            return None, f'清单存在重复文件名：{name}'
        seen.add(name)
        if not isinstance(entry.get('size'), int) or entry['size'] <= 0:
            return None, f'文件 {name} 缺少有效的文件大小'
        sha = entry.get('sha', '')
        if not re.fullmatch(r'[0-9a-fA-F]{64}', sha or ''):
            return None, f'文件 {name} 缺少有效的 SHA256（64 位十六进制）'
    return version, ''

def apply_manifest(text, rank=True, expected_version=None):
    """验证并应用清单；下载/降级过程中拒绝切换，避免全局状态被并发修改。"""
    with task_lock:
        if state.get('downloading') or state.get('downgrading') or state.get('restart_pending'):
            return {'ok': False, 'error': '当前正在下载或降级，不能切换清单'}

        try:
            entries = parse_manifest(text)
            version, error = validate_manifest(text, entries, expected_version)
        except Exception as ex:
            return {'ok': False, 'error': f'清单解析失败：{ex}'}
        if error:
            return {'ok': False, 'error': error}

        pkg = get_pkg_dir(version)
        temp_path = None
        try:
            os.makedirs(pkg, exist_ok=True)
            mf_path = os.path.join(pkg, 'steam_client_win64')
            temp_path = mf_path + '.tmp'
            with open(temp_path, 'w', encoding='utf-8', newline='') as f:
                f.write(text)
            os.replace(temp_path, mf_path)
        except Exception as ex:
            try:
                if temp_path and os.path.exists(temp_path):
                    os.remove(temp_path)
            except Exception:
                pass
            return {'ok': False, 'error': f'清单写入失败：{ex}'}

        # 所有校验和落盘成功后，才一次性更新当前清单状态。
        state['manifest'] = text
        state['entries'] = entries
        state['version'] = version
        nvz = sum(1 for e in entries if e['vz'])
        log(f'清单版本 {version}，{len(entries)} 个条目（{nvz} vz + {len(entries)-nvz} zip）')
        log(f'清单已写入: {mf_path}')
        log(f'下载目录: {pkg}')
        if rank and entries:
            rank_cdns(entries[0]['name'])
        return {'ok': True, 'version': version, 'total': len(entries),
                'vz': nvz, 'zip': len(entries)-nvz, 'dir': pkg}

def fetch_manifest(sha):
    """按 commit SHA 下载并验证清单；失败时不触碰当前已加载的清单。"""
    if not re.fullmatch(r'[0-9a-fA-F]{7,40}', str(sha or '')):
        return {'ok': False, 'error': 'GitHub commit SHA 无效'}
    url = f'{GH_RAW}/{REPO}/{sha}/{MANIFEST_PATH}'
    try:
        text = github_get(url).decode('utf-8-sig')
    except Exception as e:
        log(f'下载清单失败: {e}')
        return {'ok': False, 'error': f'下载清单失败：{e}'}
    return apply_manifest(text)

def scan_existing():
    """扫描工具目录下的 steam+版本 文件夹，返回已有清单列表"""
    out = []
    try:
        names = os.listdir(BASE)
    except Exception:
        return out
    base_real = os.path.realpath(BASE)
    for name in sorted(names):
        m = re.fullmatch(r'steam(\d+)', name)
        if not m:
            continue
        d = os.path.join(BASE, name)
        if os.path.islink(d) or not os.path.isdir(d):
            continue
        # 只列出工具目录的直接子目录，不跟随指向外部位置的链接/联接点。
        if os.path.dirname(os.path.realpath(d)) != base_real:
            continue
        mf = os.path.join(d, 'steam_client_win64')
        files = [f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))]
        pkgs = [f for f in files if f != 'steam_client_win64']
        size = sum(os.path.getsize(os.path.join(d, f)) for f in files)
        # 目录名 steam+version 本身保存了清单 version；该数字是 Unix 时间戳，
        # 因此无需联网即可换算清单构建日期。日期统一使用 UTC，避免本机时区产生歧义。
        manifest_date = manifest_date_from_version(m.group(1))
        out.append({
            'version': m.group(1),
            'name': name,
            'has_manifest': os.path.isfile(mf),
            'manifest_date': manifest_date,
            'pkg_count': len(pkgs),
            'size_mb': round(size / 1048576, 1),
        })
    return out

def load_existing(version):
    """加载已有清单文件夹，要求目录版本与清单内部版本一致。"""
    if not re.fullmatch(r'\d+', str(version)):
        return {'ok': False, 'error': '版本号无效'}
    d = get_pkg_dir(version)
    mf = os.path.join(d, 'steam_client_win64')
    if not os.path.isfile(mf):
        return {'ok': False, 'error': '目录里没有 steam_client_win64 清单文件'}
    try:
        with open(mf, encoding='utf-8-sig', errors='strict') as f:
            text = f.read()
    except Exception as ex:
        return {'ok': False, 'error': f'读取清单失败：{ex}'}

    result = apply_manifest(text, rank=True, expected_version=version)
    if not result.get('ok'):
        return result

    have = ok = 0
    for e in state['entries']:
        st, _ = check_file(e, pkg_dir=d)
        if st == 'ok':
            ok += 1
        if st != 'missing':
            have += 1
    result['have'] = have
    result['ok_count'] = ok
    result['dir'] = d
    log(f'已加载目录 {d}：清单 {len(state["entries"])} 条，完好 {ok} 个')
    return result

def clean_packages(version):
    """清理指定版本目录里的包和断点文件（保留清单）；任务运行时禁止清理。"""
    if not re.fullmatch(r'\d+', str(version)):
        return {'ok': False, 'error': '版本号无效'}
    with task_lock:
        if state.get('downloading') or state.get('downgrading') or state.get('restart_pending'):
            return {'ok': False, 'error': '下载或降级任务运行中，暂时不能清理文件'}
        d = get_pkg_dir(version)
        if not os.path.isdir(d):
            return {'ok': False, 'error': '目录不存在'}
        removed = 0
        errors = []
        for f in os.listdir(d):
            if f == 'steam_client_win64':
                continue
            p = os.path.join(d, f)
            if os.path.isfile(p):
                try:
                    os.remove(p)
                    removed += 1
                except Exception as ex:
                    errors.append(f'{f}: {ex}')
        log(f'已清理 {d} 的 {removed} 个包/断点文件')
        if errors:
            return {'ok': False, 'error': '部分文件删除失败：' + '；'.join(errors[:5]),
                    'removed': removed, 'dir': d}
        return {'ok': True, 'removed': removed, 'dir': d}

def delete_all_manifest_folders():
    """删除工具目录下所有直接匹配 steam+数字 的清单文件夹。任务运行时拒绝执行。"""
    with task_lock:
        if state.get('downloading') or state.get('downgrading') or state.get('restart_pending'):
            return {'ok': False, 'error': '下载或降级任务运行中，不能删除清单文件夹'}

        try:
            names = os.listdir(BASE)
        except Exception as ex:
            return {'ok': False, 'error': f'无法读取工具目录：{ex}'}

        base_real = os.path.realpath(BASE)
        targets = []
        for name in names:
            if not re.fullmatch(r'steam\d+', name):
                continue
            path = os.path.join(BASE, name)
            # 不删除符号链接、目录联接点或不在工具目录第一层的路径。
            if os.path.islink(path) or not os.path.isdir(path):
                continue
            if os.path.dirname(os.path.realpath(path)) != base_real:
                continue
            targets.append(path)

        removed = []
        errors = []
        for path in targets:
            try:
                shutil.rmtree(path)
                removed.append(os.path.basename(path))
            except Exception as ex:
                errors.append(f'{os.path.basename(path)}：{ex}')

        # 如果当前载入的清单目录已被删除，清空内存中的选择状态，避免后续误操作旧版本。
        current_pkg = get_pkg_dir()
        current_cleared = not os.path.isdir(current_pkg)
        if current_cleared:
            state['manifest'] = None
            state['version'] = ''
            state['entries'] = []
            state['progress'] = {}
            with file_progress_lock:
                state['file_progress'] = {}

        log(f'批量删除清单文件夹：成功 {len(removed)} 个，失败 {len(errors)} 个')
        result = {
            'ok': not errors,
            'removed': len(removed),
            'current_cleared': current_cleared,
            'folders': removed,
            'errors': errors[:10],
        }
        if errors:
            result['error'] = '部分文件夹删除失败：' + '；'.join(errors[:5])
        return result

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

def verify_file_path(e, path):
    """验证指定文件的大小和 SHA256。"""
    if not os.path.isfile(path):
        return 'missing', ''
    actual_size = os.path.getsize(path)
    if actual_size != e['size']:
        return 'wrongsize', f'期望 {e["size"]}，实际 {actual_size}'
    try:
        if sha256_file(path).lower() != e['sha'].lower():
            return 'wronghash', 'SHA256 不匹配'
    except Exception as ex:
        return 'wronghash', str(ex)
    return 'ok', ''

def check_file(e, pkg_dir=None):
    """返回 (状态, 消息)：ok / missing / wrongsize / wronghash。"""
    folder = pkg_dir or get_pkg_dir()
    return verify_file_path(e, os.path.join(folder, e['name']))

def get_bases(mode=None, ranked=None):
    """当前下载使用的 CDN 列表：auto=竞速排序，指定=该节点优先+其他兜底。"""
    mode = mode if mode is not None else state.get('cdn_mode', 'auto')
    ranked = list(ranked if ranked is not None else (state.get('cdn_ranked') or CDN_BASES))
    if mode == 'auto':
        return ranked or list(CDN_BASES)
    others = [b for b in ranked if b != mode]
    return [mode] + others

def wait_if_paused():
    """暂停时等待；切换 CDN 时返回 False，让当前请求保存断点并退出。"""
    while state.get('paused'):
        if state.get('dl_cancel'):
            return False
        time.sleep(0.2)
    return not state.get('dl_cancel')

SEGMENT_THRESHOLD = 50 * 1024 * 1024  # 大于等于 50MB 才分段
SEGMENT_COUNT = 8

def _acquire_download_slot():
    """获取全局 HTTP 下载连接名额；换节点/取消时不会永久卡在队列里。"""
    while True:
        if not wait_if_paused():
            return False
        if DOWNLOAD_CONNECTIONS.acquire(timeout=0.25):
            if not wait_if_paused():
                DOWNLOAD_CONNECTIONS.release()
                return False
            return True


def _file_part_paths(entry, pkg_dir):
    """返回一个文件对应的断点文件路径。"""
    dest = os.path.join(pkg_dir, entry['name'])
    if int(entry.get('size') or 0) >= SEGMENT_THRESHOLD:
        return [dest + f'.part{i}' for i in range(SEGMENT_COUNT)]
    return [dest + '.part']


def _file_partial_bytes(entry, pkg_dir):
    """从磁盘统计当前文件已经保存的断点字节数。"""
    total = 0
    for path in _file_part_paths(entry, pkg_dir):
        try:
            if os.path.isfile(path):
                total += os.path.getsize(path)
        except OSError:
            pass
    return min(total, max(0, int(entry.get('size') or 0)))


def _begin_file_progress(entry, pkg_dir, order=0):
    """按清单顺序创建文件进度记录，并把已有断点计入已下载量。"""
    name = entry['name']
    total = max(0, int(entry.get('size') or 0))
    now = time.monotonic()
    done = _file_partial_bytes(entry, pkg_dir)
    with file_progress_lock:
        files = state.setdefault('file_progress', {})
        files[name] = {
            'name': name, 'order': int(order), 'total': total, 'done': done,
            'percent': int(done * 100 / total) if total else 0,
            'speed': 0.0,
            'status': ('等待中' if not done else '等待续传'),
            'updated': now, 'sample_time': now, 'sample_bytes': done,
            'finished': False,
        }


def _refresh_file_progress(entry, pkg_dir, force=False):
    """只更新界面进度数据，不向运行日志输出周期性下载进度。"""
    name = entry['name']
    total = max(0, int(entry.get('size') or 0))
    now = time.monotonic()
    with file_progress_lock:
        files = state.setdefault('file_progress', {})
        record = files.get(name)
        if record is None:
            _begin_file_progress(entry, pkg_dir, order=len(files))
            record = files.get(name)
        if not force and now - record.get('updated', 0) < 0.35:
            return

        done = _file_partial_bytes(entry, pkg_dir)
        dest = os.path.join(pkg_dir, name)
        try:
            if os.path.isfile(dest) and os.path.getsize(dest) == total and total > 0:
                done = total
        except OSError:
            pass
        done = min(total, max(0, done))
        previous_bytes = record.get('sample_bytes', done)
        previous_time = record.get('sample_time', now)
        elapsed = max(0.001, now - previous_time)
        delta = done - previous_bytes
        speed = (delta / 1048576 / elapsed) if delta >= 0 else 0.0
        percent = int(done * 100 / total) if total else 0
        record.update({
            'done': done, 'percent': percent, 'speed': max(0.0, speed),
            'updated': now, 'sample_time': now, 'sample_bytes': done,
        })
        if done > 0 and record.get('status') in ('等待中', '等待续传', '准备下载', '续传中'):
            record['status'] = '下载中'


def _finish_file_progress(entry, pkg_dir, status, message=''):
    """记录单文件最终结果；成功只输出一条完成日志。"""
    _refresh_file_progress(entry, pkg_dir, force=True)
    name = entry['name']
    with file_progress_lock:
        record = state.setdefault('file_progress', {}).get(name)
        if record is not None:
            record['status'] = {'ok': '已完成', 'paused': '已暂停',
                                'error': '下载失败'}.get(status, status)
            record['finished'] = status != 'paused'
            record['updated'] = time.monotonic()
            if status == 'ok':
                record['done'] = record['total']
                record['percent'] = 100
                record['speed'] = 0.0
            percent = record.get('percent', 0) if record else 0
    if status == 'ok':
        log(f'下载完成：{name}（{int(entry.get("size") or 0) / 1048576:.1f} MB）')
    elif status == 'error':
        log(f'下载失败：{name}（{percent}%）{message}')


def download_range(url, start, end, part_path, total_size, entry=None, pkg_dir=None):
    """下载字节区间并安全续传；严格校验 Range 响应和分段长度。"""
    expected_length = (end - start + 1) if end is not None else (total_size - start)
    if expected_length <= 0:
        raise ValueError('下载区间长度无效')

    have = os.path.getsize(part_path) if os.path.isfile(part_path) else 0
    if have > expected_length:
        os.remove(part_path)
        have = 0
    if have == expected_length:
        return 'done', ''

    current = start + have
    headers = {'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'identity'}
    range_required = current > 0 or end is not None
    if range_required:
        headers['Range'] = f'bytes={current}-' + (str(end) if end is not None else '')

    if not _acquire_download_slot():
        return 'paused', ''

    response = None
    try:
        req = urllib.request.Request(url, headers=headers)
        response = urllib.request.urlopen(req, timeout=60)
        if range_required:
            if response.status != 206:
                raise RuntimeError(f'服务器未正确支持 Range（HTTP {response.status}）')
            content_range = response.headers.get('Content-Range', '')
            match = re.fullmatch(r'bytes\s+(\d+)-(\d+)/(\d+)', content_range.strip(), re.I)
            if not match:
                raise RuntimeError('服务器未返回有效 Content-Range')
            got_start, got_end, got_total = map(int, match.groups())
            expected_end = end if end is not None else total_size - 1
            if (got_start != current or got_end != expected_end or got_total != total_size):
                raise RuntimeError(
                    f'Content-Range 不匹配：收到 {content_range}，'
                    f'期望 bytes {current}-{expected_end}/{total_size}')
        else:
            if response.status != 200:
                raise RuntimeError(f'服务器返回异常状态码：HTTP {response.status}')
            content_length = response.headers.get('Content-Length')
            if content_length and int(content_length) != total_size:
                raise RuntimeError('服务器返回的 Content-Length 与清单大小不符')

        mode = 'ab' if have else 'wb'
        remaining = expected_length - have
        with open(part_path, mode) as f:
            while remaining > 0:
                if not wait_if_paused():
                    return 'paused', ''
                chunk = response.read(min(1 << 18, remaining))
                if not chunk:
                    raise IOError(f'连接提前结束，尚缺 {remaining} 字节')
                f.write(chunk)
                remaining -= len(chunk)
                if entry is not None and pkg_dir is not None:
                    _refresh_file_progress(entry, pkg_dir)
            f.flush()
            os.fsync(f.fileno())
    finally:
        try:
            if response is not None:
                response.close()
        finally:
            # 即使连接关闭时抛出异常，也必须归还全局并发名额。
            DOWNLOAD_CONNECTIONS.release()

    if state.get('dl_cancel'):
        return 'paused', ''
    actual = os.path.getsize(part_path)
    if actual != expected_length:
        raise IOError(f'分段长度不正确：期望 {expected_length}，实际 {actual}')
    return 'done', ''

def _download_segmented_once(url, entry, dest, size, pkg_dir):
    """执行一次分段下载；返回 ok / paused / error / bad（整文件校验失败）。"""
    seg_size = size // SEGMENT_COUNT
    ranges = []
    for i in range(SEGMENT_COUNT):
        begin = i * seg_size
        finish = size - 1 if i == SEGMENT_COUNT - 1 else begin + seg_size - 1
        ranges.append((begin, finish, dest + f'.part{i}'))

    results = [None] * SEGMENT_COUNT
    errors = []
    result_lock = threading.Lock()

    def seg_worker(i, begin, finish, part_path):
        try:
            status, _ = download_range(url, begin, finish, part_path, size, entry, pkg_dir)
            results[i] = status
        except Exception as ex:
            results[i] = 'error'
            with result_lock:
                errors.append(str(ex))

    threads = [threading.Thread(target=seg_worker,
               args=(i, begin, finish, part_path))
               for i, (begin, finish, part_path) in enumerate(ranges)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    if 'paused' in results or state.get('dl_cancel'):
        return 'paused', ''
    if 'error' in results or any(result != 'done' for result in results):
        return 'error', '; '.join(errors)[:180] if errors else '分段下载不完整'

    assembling = dest + '.assembling'
    try:
        with open(assembling, 'wb') as out:
            for _, _, part_path in ranges:
                with open(part_path, 'rb') as src:
                    while True:
                        chunk = src.read(1 << 20)
                        if not chunk:
                            break
                        out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        status, message = verify_file_path(entry, assembling)
        if status != 'ok':
            return 'bad', f'{status}: {message}'
        os.replace(assembling, dest)
        for _, _, part_path in ranges:
            try:
                os.remove(part_path)
            except OSError:
                pass
        return 'ok', ''
    finally:
        try:
            if os.path.exists(assembling):
                os.remove(assembling)
        except OSError:
            pass

def _download_single_once(url, entry, dest, size, pkg_dir):
    """执行一次单连接下载；SHA256 校验通过后才替换正式文件。"""
    part = dest + '.part'
    status, _ = download_range(url, 0, None, part, size, entry, pkg_dir)
    if status == 'paused':
        return 'paused', ''
    status, message = verify_file_path(entry, part)
    if status != 'ok':
        return 'bad', f'{status}: {message}'
    os.replace(part, dest)
    return 'ok', ''

def download_one(e, pkg_dir, bases):
    """下载单个文件；允许同一 CDN 在全文件校验失败后进行一次干净重试。"""
    dest = os.path.join(pkg_dir, e['name'])
    size = e['size']
    segmented = size >= SEGMENT_THRESHOLD
    last_err = ''

    # 全文件哈希失败时，清除本文件断点，并给当前 CDN 一次干净重试机会。
    attempts = [(base, False) for base in bases]
    index = 0
    while index < len(attempts):
        base, clean_retry = attempts[index]
        index += 1
        if state.get('dl_cancel'):
            return 'paused', ''
        url = base + e['name']
        try:
            if segmented:
                status, message = _download_segmented_once(url, e, dest, size, pkg_dir)
            else:
                status, message = _download_single_once(url, e, dest, size, pkg_dir)

            if status == 'paused':
                return 'paused', ''
            if status == 'ok':
                # 再检查最终文件，确保临时文件到正式文件的替换后仍完整。
                final_status, final_message = check_file(e, pkg_dir=pkg_dir)
                if final_status == 'ok':
                    return 'ok', ''
                status, message = 'bad', f'{final_status}: {final_message}'

            last_err = message or status
            if status == 'bad':
                if segmented:
                    for i in range(SEGMENT_COUNT):
                        try:
                            os.remove(dest + f'.part{i}')
                        except OSError:
                            pass
                else:
                    try:
                        os.remove(dest + '.part')
                    except OSError:
                        pass
                try:
                    os.remove(dest)
                except OSError:
                    pass
                if not clean_retry:
                    attempts.insert(index, (base, True))
        except Exception as ex:
            last_err = str(ex)
            if state.get('dl_cancel'):
                return 'paused', ''

    return 'error', last_err[:180]

def do_download(_reserved=False):
    """下载全部文件。任务开始后固定清单和目录，避免后台线程跟随全局版本变化。"""
    if not _reserved:
        with task_lock:
            if state.get('downloading') or state.get('downgrading') or state.get('restart_pending'):
                log('已有下载或降级任务，忽略重复请求')
                return
            if not state['entries']:
                log('请先选择清单')
                return
            state['downloading'] = True
            state['paused'] = False
            state['dl_cancel'] = False

    try:
        with task_lock:
            entries = [dict(e) for e in state['entries']]
            version = str(state['version'])
            pkg = get_pkg_dir(version)
            mode = state.get('cdn_mode', 'auto')
            ranked = list(state.get('cdn_ranked') or CDN_BASES)
            bases = get_bases(mode, ranked)

        if not entries:
            log('请先选择清单')
            return
        os.makedirs(pkg, exist_ok=True)

        todo, skipped = [], []
        for entry in entries:
            status, msg = check_file(entry, pkg_dir=pkg)
            if status == 'ok':
                skipped.append(entry)
            else:
                todo.append((entry, status, msg))

        if skipped:
            log(f'跳过 {len(skipped)} 个已完好的文件（无需重下）')
        if not todo:
            log('全部文件已完好，无需下载')
            state['progress'] = {'total': 0, 'done': 0, 'ok': 0, 'fail': 0,
                                 'skip': len(skipped), 'paused': 0}
            return

        state['progress'] = {'total': len(todo), 'done': 0, 'ok': 0, 'fail': 0,
                             'skip': len(skipped), 'paused': 0}
        with file_progress_lock:
            state['file_progress'] = {}
        # 先按清单顺序建立完整列表，线程启动/完成先后不再影响网页显示顺序。
        for order, (entry, _old_status, _old_msg) in enumerate(todo):
            _begin_file_progress(entry, pkg, order=order)
        if mode == 'auto':
            cdn_info = '自动竞速 → ' + ('最快: ' + bases[0].split('//')[1].split('/')[0]
                                         if bases else '未测速')
        else:
            cdn_info = '手动指定: ' + mode.split('//')[1].split('/')[0]
        log(f'开始下载 {len(todo)} 个文件到 {pkg}（缺失 '
            f'{sum(1 for _, st, _ in todo if st == "missing")} / '
            f'损坏 {sum(1 for _, st, _ in todo if st != "missing")}）')
        log(f'并发设置：最多 {MAX_PARALLEL_FILES} 个文件任务 / 最多 {MAX_DOWNLOAD_CONNECTIONS} 条 HTTP 连接；'
            f'单个 ≥{SEGMENT_THRESHOLD // (1024 * 1024)}MB 文件最多分 {SEGMENT_COUNT} 段')
        log(f'CDN: {cdn_info}')

        progress_lock = threading.Lock()
        semaphore = threading.Semaphore(MAX_PARALLEL_FILES)

        def worker(entry, old_status, old_msg):
            with semaphore:
                with file_progress_lock:
                    record = state.setdefault('file_progress', {}).get(entry['name'])
                    if record is not None:
                        record['status'] = '下载中' if record.get('done', 0) else '准备下载'
                        record['updated'] = time.monotonic()
                try:
                    status, message = download_one(entry, pkg, bases)
                except Exception as ex:
                    status, message = 'error', str(ex)
                _finish_file_progress(entry, pkg, status, message)
                with progress_lock:
                    progress = state['progress']
                    if status == 'paused':
                        progress['paused'] = progress.get('paused', 0) + 1
                        return
                    progress['done'] += 1
                    if status == 'ok':
                        progress['ok'] += 1
                    else:
                        progress['fail'] += 1

        threads = [threading.Thread(target=worker, args=item, daemon=True) for item in todo]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        progress = state['progress']
        log(f'下载结束：成功 {progress["ok"]}，失败 {progress["fail"]}，'
            f'暂停 {progress.get("paused", 0)}（断点已保存）')
    except Exception as ex:
        log(f'下载任务异常：{ex}')
    finally:
        with task_lock:
            state['downloading'] = False

# ---------- 后续补全：本地服务 / 降级 / 网页界面 ----------

# ---------- Steam 路径 ----------

def norm_path(p):
    """规范化路径：盘符大写（e:\\→E:\\，其余保持不变）"""
    p = os.path.normpath(p)
    if len(p) >= 2 and p[1] == ':' and p[0].isalpha():
        p = p[0].upper() + p[1:]
    return p

def find_steam_installs():
    """返回 [{'path':路径, 'source':'注册表'|'扫描'}]，注册表优先"""
    reg_paths, scan_paths = [], []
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
                    reg_paths.append(norm_path(v))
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
            scan_paths.append(norm_path(p))
    # 去重：注册表优先，扫描路径中若与注册表重复则丢弃
    seen = set()
    result = []
    for p, src in [(p, '注册表') for p in reg_paths] + [(p, '扫描') for p in scan_paths]:
        key = p.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append({'path': p, 'source': src})
    return result

# ---------- 本地 CDN HTTP 服务 ----------

class CDNHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self._serve(False)

    def do_HEAD(self):
        self._serve(True)

    def _serve(self, head_only):
        rel = unquote(urlsplit(self.path).path.lstrip('/'))
        root = os.path.realpath(get_pkg_dir())
        target = os.path.realpath(os.path.join(root, rel))
        try:
            if os.path.commonpath([root, target]) != root:
                self.send_error(403)
                return
        except ValueError:
            self.send_error(403)
            return
        if not rel or not os.path.isfile(target):
            self.send_error(404)
            return

        size = os.path.getsize(target)
        start, end = 0, max(size - 1, 0)
        status = 200
        content_range = None
        range_header = self.headers.get('Range')
        if range_header:
            match = re.fullmatch(r'bytes=(\d*)-(\d*)', range_header.strip(), re.I)
            if not match or ',' in range_header or size == 0:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{size}')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            first, last = match.groups()
            if not first and not last:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{size}')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            if not first:
                suffix_length = int(last)
                if suffix_length <= 0:
                    self.send_response(416)
                    self.send_header('Content-Range', f'bytes */{size}')
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                start = max(size - suffix_length, 0)
                end = size - 1
            else:
                start = int(first)
                end = int(last) if last else size - 1
                if start >= size or end < start:
                    self.send_response(416)
                    self.send_header('Content-Range', f'bytes */{size}')
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                end = min(end, size - 1)
            status = 206
            content_range = f'bytes {start}-{end}/{size}'

        total = max(end - start + 1, 0) if size else 0
        self.send_response(status)
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Cache-Control', 'no-cache')
        if content_range:
            self.send_header('Content-Range', content_range)
        self.send_header('Content-Length', str(total))
        self.end_headers()
        if head_only or total == 0:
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
        except (BrokenPipeError, ConnectionResetError):
            pass
        except OSError:
            pass

def start_cdn(port=0):
    srv = ThreadingHTTPServer(('127.0.0.1', port), CDNHandler)
    port = srv.server_address[1]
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

def verify_packages(log_detail=True, entries=None, pkg_dir=None):
    """完整预检：逐文件检查存在性、大小和 SHA256。可使用任务快照。"""
    entries = entries if entries is not None else state['entries']
    pkg_dir = pkg_dir or get_pkg_dir()
    results = []
    for entry in entries:
        status, msg = check_file(entry, pkg_dir=pkg_dir)
        results.append({'name': entry['name'], 'status': status, 'msg': msg,
                        'size': entry['size'], 'has_sha': bool(entry['sha'])})
    counts = {}
    for result in results:
        counts[result['status']] = counts.get(result['status'], 0) + 1
    bad = [result for result in results if result['status'] != 'ok']
    if log_detail:
        log(f'预检：{len(results)} 个文件，'
            f'正常 {counts.get("ok",0)} / 缺失 {counts.get("missing",0)} / '
            f'大小错 {counts.get("wrongsize",0)} / 哈希错 {counts.get("wronghash",0)}')
        for result in bad[:15]:
            log(f'  [{result["status"]}] {result["name"][:55]} {result["msg"]}')
    return {'ok': bool(results) and not bad, 'total': len(results),
            'counts': counts, 'bad': bad}

def _steam_version_from_install(steam_dir):
    manifest = os.path.join(steam_dir, 'package', 'steam_client_win64.manifest')
    if not os.path.isfile(manifest):
        return '未知'
    try:
        with open(manifest, 'r', encoding='utf-8', errors='ignore') as f:
            head = f.read(4096)
        match = re.search(r'"version"\s+"(\d+)"', head)
        return match.group(1) if match else '未知'
    except OSError:
        return '未知'

def _find_steam_pids_under(steam_dir):
    """仅查询所选 Steam 安装目录内的进程，避免结束其他 Steam 实例。"""
    root = os.path.normpath(os.path.abspath(steam_dir)).replace("'", "''")
    ps = (
        "$root = [IO.Path]::GetFullPath('" + root + "').TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar; "
        "$names = @('steam.exe','steamwebhelper.exe','steamerrorreporter.exe','steamupdate.exe','steamservice.exe'); "
        "Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and "
        "$_.ExecutablePath.StartsWith($root, [StringComparison]::OrdinalIgnoreCase) -and "
        "$names -contains $_.Name } | "
        "ForEach-Object { '{0}|{1}' -f $_.ProcessId, $_.Name }"
    )
    try:
        result = subprocess.run(
            ['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', ps],
            capture_output=True, text=True, timeout=15, encoding='utf-8', errors='replace')
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or '无法查询 Steam 进程')
        processes = []
        for line in result.stdout.splitlines():
            parts = line.strip().split('|', 1)
            if len(parts) == 2 and parts[0].isdigit():
                processes.append((int(parts[0]), parts[1]))
        return processes
    except Exception as ex:
        raise RuntimeError(f'无法安全识别所选 Steam 实例的进程：{ex}')

def _stop_target_steam(steam_dir):
    """只结束可执行文件位于所选 Steam 安装目录内的进程。"""
    processes = _find_steam_pids_under(steam_dir)
    if not processes:
        log('所选 Steam 目录没有正在运行的进程')
        return True
    log('正在关闭所选 Steam 实例：' + ', '.join(f'{name}({pid})' for pid, name in processes))
    for pid, _ in processes:
        result = subprocess.run(['taskkill', '/F', '/PID', str(pid)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if result.returncode not in (0, 128):
            log(f'警告：关闭进程 PID {pid} 返回代码 {result.returncode}')
    deadline = time.time() + 20
    while time.time() < deadline:
        remaining = _find_steam_pids_under(steam_dir)
        if not remaining:
            log('所选 Steam 实例已退出')
            return True
        time.sleep(1)
    log('错误：所选 Steam 实例未能在 20 秒内完全退出')
    return False

def _unique_cfg_sidecar(cfg_path, suffix):
    """生成不覆盖既有文件的 cfg 旁路备份名。"""
    candidate = cfg_path + suffix
    if not os.path.exists(candidate):
        return candidate
    stamp = time.strftime('%Y%m%d_%H%M%S')
    candidate = f'{cfg_path}{suffix}.{stamp}'
    index = 1
    while os.path.exists(candidate):
        candidate = f'{cfg_path}{suffix}.{stamp}.{index}'
        index += 1
    return candidate


def _write_steam_cfg(path):
    temp = path + '.localcdn.tmp'
    try:
        with open(temp, 'w', encoding='utf-8', newline='') as f:
            f.write('BootStrapperInhibitAll=Enable\r\nBootStrapperForceSelfUpdate=Disable\r\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        try:
            if os.path.exists(temp):
                os.remove(temp)
        except OSError:
            pass

def do_downgrade(steam_dir, create_cfg=True, _reserved=False):
    """一键降级；以任务快照执行，并在任何异常路径上关闭服务、恢复原 cfg。"""
    if not _reserved:
        with task_lock:
            if state.get('downloading') or state.get('downgrading') or state.get('restart_pending'):
                log('已有下载或降级任务，拒绝重复启动')
                return False
            if not state.get('entries'):
                log('请先选择清单')
                return False
            state['downgrading'] = True

    cfg = None
    cfg_backup = None
    cfg_moved = False
    server_started = False
    success = False
    try:
        with task_lock:
            entries = [dict(e) for e in state['entries']]
            target_version = str(state['version'])
            pkg = get_pkg_dir(target_version)
        steam_dir = os.path.normpath(os.path.abspath(steam_dir))
        if not os.path.isfile(os.path.join(steam_dir, 'steam.exe')):
            log(f'错误：steam.exe 不存在于 {steam_dir}')
            return False
        state['steam_dir'] = steam_dir

        # 1. 预检：必须所有文件均完成大小和 SHA256 校验。
        log('=== 启动前预检：核对全部 package 文件 ===')
        verification = verify_packages(entries=entries, pkg_dir=pkg)
        if not verification['ok']:
            counts = verification['counts']
            log(f'[停止] 预检未通过：缺 {counts.get("missing",0)} / '
                f'大小错 {counts.get("wrongsize",0)} / 哈希错 {counts.get("wronghash",0)}。')
            log('不会启动 Steam 更新，请先补齐或重新下载文件。')
            return False
        log(f'✓ 预检通过：{verification["total"]} 个文件全部存在，大小与 SHA256 校验正确')

        # 2. 确认清单文件存在，并再次验证版本。
        manifest_path = os.path.join(pkg, 'steam_client_win64')
        if not os.path.isfile(manifest_path):
            if state.get('manifest') and target_version == state.get('version'):
                with open(manifest_path, 'w', encoding='utf-8', newline='') as f:
                    f.write(state['manifest'])
                log('清单文件丢失，已从内存重建')
            else:
                log('错误：找不到 steam_client_win64 清单文件')
                return False
        with open(manifest_path, 'r', encoding='utf-8-sig', errors='strict') as f:
            manifest_text = f.read()
        manifest_version, manifest_error = validate_manifest(
            manifest_text, entries, expected_version=target_version)
        if manifest_error:
            log(f'错误：降级清单复核失败：{manifest_error}')
            return False
        log(f'✓ steam_client_win64 清单已就位（版本 {manifest_version}）')

        # 3. 仅关闭当前选择的 Steam 安装目录下的进程。
        log('关闭所选 Steam 实例...')
        if not _stop_target_steam(steam_dir):
            return False

        # 4. 先检测原配置。若存在，先改名备份；无论更新成功或失败，finally 都会恢复原文件名。
        cfg = os.path.join(steam_dir, 'steam.cfg')
        if os.path.isfile(cfg):
            cfg_backup = _unique_cfg_sidecar(cfg, '.localcdn.bak')
            os.replace(cfg, cfg_backup)
            cfg_moved = True
            log(f'检测到原 steam.cfg，已改名备份：{cfg_backup}')
        else:
            log('未检测到原 steam.cfg，本次不需要备份原配置')

        # 5. 先启动本地 CDN，再启动 Steam。使用系统分配的空闲端口。
        _, cport = start_cdn(port=0)
        server_started = True
        blog = os.path.join(steam_dir, 'logs', 'bootstrap_log.txt')
        try:
            start_pos = os.path.getsize(blog) if os.path.isfile(blog) else 0
        except OSError:
            start_pos = 0

        cmd = [os.path.join(steam_dir, 'steam.exe'),
               '-forcesteamupdate', '-forcepackagedownload',
               f'-overridepackageurl=http://127.0.0.1:{cport}',
               '-exitsteam', '-textmode']
        log('启动 Steam 降级...')
        try:
            subprocess.Popen(cmd, cwd=steam_dir,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as ex:
            log(f'启动 Steam 失败：{ex}')
            return False

        # 6. 只读取本次启动后追加的日志内容，不移动/覆盖用户旧日志。
        log('只读取本次 Steam 启动后新增的 bootstrap 日志内容')
        waited = 0
        log_done_seen = False
        cancelled = False
        no_process_since = None
        log_buffer = ''
        last_wait_log = 0
        log('等待 Steam 完成本地 package 应用；超过 10 分钟只提示，不会因超时提前关闭本地 CDN')
        while True:
            time.sleep(3)
            waited += 3
            try:
                if os.path.isfile(blog):
                    current_size = os.path.getsize(blog)
                    if current_size < start_pos:
                        start_pos = 0  # 日志被 Steam 重新创建/截断
                        log_buffer = ''
                    with open(blog, 'r', encoding='utf-8', errors='ignore') as f:
                        f.seek(start_pos)
                        new_part = f.read()
                        start_pos = f.tell()
                    # 保留尾部缓冲，避免完成标志刚好被分成两次写入而漏检。
                    log_buffer = (log_buffer + new_part)[-512:]
                    if '更新完成，正在启动 Steam' in log_buffer:
                        log_done_seen = True
                    if 'Cancelling download' in log_buffer and not cancelled:
                        log('警告：Steam 日志报告下载被取消；等待所选 Steam 进程退出后再关闭本地 CDN')
                        cancelled = True
            except Exception as ex:
                log(f'读取 bootstrap 日志时出现问题：{ex}')

            processes = _find_steam_pids_under(steam_dir)
            if log_done_seen and not processes:
                break

            if processes:
                no_process_since = None
                if waited >= 600 and waited - last_wait_log >= 60:
                    log(f'Steam 更新仍在运行，已等待 {waited // 60} 分钟；继续保留本地 CDN 服务')
                    last_wait_log = waited
            else:
                if no_process_since is None:
                    no_process_since = waited
                # 进程已退出但完成日志可能稍晚落盘，留出 30 秒缓冲后再判失败。
                if waited >= 60 and waited - no_process_since >= 30:
                    if cancelled:
                        log('Steam 更新流程被取消，相关进程已退出')
                    elif not log_done_seen:
                        log('所选 Steam 进程已退出，但未发现本次更新完成标志')
                    break

            if waited % 60 == 0 and waited < 600:
                log(f'等待 Steam 更新... {waited // 60} 分钟（完成标志: {"有" if log_done_seen else "无"}，'
                    f'所选 Steam 进程: {"运行中" if processes else "已退出"}）')

        if cancelled:
            log('Steam 更新流程未成功完成')
            return False
        if not log_done_seen:
            log('未检测到 Steam 更新完成标志；本次降级不判定成功')
            return False
        remaining = _find_steam_pids_under(steam_dir)
        if remaining:
            log('Steam 更新完成标志已出现，但所选 Steam 进程仍在运行；继续等待，不关闭本地 CDN')
            return False

        # 7. 必须先核对真实安装版本，版本不符不能报告降级成功。
        actual_version = _steam_version_from_install(steam_dir)
        log(f'目标版本: {target_version} | Steam 实际版本: {actual_version}')
        if actual_version != target_version:
            log('[失败] Steam 实际版本与目标版本不一致；不会写入禁止更新配置')
            return False
        log('✓ Steam 实际版本核对通过')

        # 8. 如果原来没有 steam.cfg，才按复选框决定是否新建禁止更新配置。
        # 原来存在的 steam.cfg 必须在 finally 中恢复原文件名和原内容，不会被新配置覆盖。
        if create_cfg and not cfg_moved:
            _write_steam_cfg(cfg)
            log('✓ 降级完成，原来没有 steam.cfg，已新建禁止更新配置')
        elif cfg_moved:
            log('✓ 降级完成，原 steam.cfg 将在任务收尾时恢复原文件名和内容')
        else:
            log('✓ 降级完成，未创建 steam.cfg')
        success = True
        log(f'✓ 降级任务完成（用时 {waited}s）')
        return True

    except Exception as ex:
        log(f'降级过程发生异常：{type(ex).__name__}: {ex}')
        return False
    finally:
        if server_started or state.get('cdn_server'):
            stop_cdn()
        # 无论降级成功还是失败，只要原 steam.cfg 曾被改名，就恢复回原文件名。
        # 更新期间若 Steam 生成了新的 steam.cfg，则先另存，不覆盖原配置，也不丢弃新文件。
        if cfg_moved and cfg_backup and os.path.exists(cfg_backup):
            try:
                if cfg and os.path.exists(cfg):
                    suffix = '.localcdn.generated' if success else '.localcdn.failed'
                    generated_cfg = _unique_cfg_sidecar(cfg, suffix)
                    os.replace(cfg, generated_cfg)
                    log(f'更新期间生成的 steam.cfg 已另存：{generated_cfg}')
                os.replace(cfg_backup, cfg)
                cfg_moved = False
                log('✓ 原 steam.cfg 已恢复原文件名和原内容')
            except Exception as restore_error:
                log(f'严重警告：恢复 steam.cfg 失败，请手动将备份改回 steam.cfg：{cfg_backup}；原因：{restore_error}')
        with task_lock:
            state['downgrading'] = False

# ---------- 网页界面 ----------

HTML_PAGE = r'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Steam 降级工具</title>
<style>
:root{color-scheme:dark;--bg:#0d1118;--s:#151b25;--s2:#1b2330;--bd:#2b3748;--tx:#edf2f8;--mu:#a0adbd;--bl:#69b4ff;--gn:#58d6a8;--rd:#ff777d;--am:#f0c477}
*{box-sizing:border-box}body{margin:0;color:var(--tx);background:radial-gradient(ellipse at 10% 0%,rgba(62,131,198,.13),transparent 40%),var(--bg);font-family:system-ui,"Microsoft YaHei",sans-serif;font-size:14px;line-height:1.7}
.wrap{max-width:900px;margin:0 auto;padding:36px 20px 60px}
.topbar{display:flex;align-items:center;justify-content:space-between;gap:14px;margin:0 0 6px}.topbar h1{font-size:28px;margin:0}.exit-btn{flex:0 0 auto;padding:6px 11px;border:1px solid rgba(255,119,125,.38);border-radius:7px;background:rgba(255,119,125,.06);color:var(--rd);font-size:11px;font-weight:650;line-height:1.4}.exit-btn:hover:not(:disabled){background:rgba(255,119,125,.14);border-color:rgba(255,119,125,.6)}.exit-btn:disabled{opacity:.38;cursor:not-allowed}
h1{font-size:28px;margin:0 0 6px}.sub{color:var(--mu);margin:0 0 24px}.workflow{display:flex;align-items:center;flex-wrap:wrap;gap:7px;margin:0 0 22px;padding:10px 13px;border:1px solid rgba(105,180,255,.18);border-radius:10px;background:rgba(105,180,255,.055);color:var(--mu);font-size:12px}.workflow-step{padding:4px 9px;border-radius:6px;background:var(--s2);color:var(--tx);font-weight:600}.workflow-step:first-child{color:var(--bl)}.workflow-step:last-child{color:var(--gn)}.workflow-arrow{color:var(--bl);opacity:.8}
.card{background:linear-gradient(145deg,var(--s),#131a25);border:1px solid var(--bd);border-radius:14px;padding:16px 18px;margin-bottom:14px}
.card h2{font-size:16px;margin:0 0 9px;display:flex;align-items:center;gap:10px}
.no{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:8px;background:rgba(105,180,255,.13);color:var(--bl);font-size:12px;font-weight:700}
button{background:var(--bl);color:#071624;border:0;border-radius:8px;padding:9px 17px;font-size:13px;font-weight:700;cursor:pointer}
button:hover{filter:brightness(1.1)}button:disabled{opacity:.45;cursor:not-allowed}
button.gn{background:var(--gn);color:#062017}button.gh{background:transparent;color:var(--bl);border:1px solid rgba(105,180,255,.45)}
select{background:var(--s2);color:var(--tx);border:1px solid var(--bd);border-radius:8px;padding:8px 10px;font-size:13px;max-width:100%}
table{width:100%;border-collapse:collapse;font-size:12.5px;table-layout:fixed}th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--bd);vertical-align:middle}th{color:var(--mu);font-weight:600}#verBox table{width:100%;table-layout:fixed}#verBox th:nth-child(1),#verBox td:nth-child(1){width:18%}#verBox th:nth-child(2),#verBox td:nth-child(2){width:25%}#verBox th:nth-child(3),#verBox td:nth-child(3){width:18%}#verBox th:nth-child(4),#verBox td:nth-child(4){width:39%}#verBox th:nth-child(4){text-align:center}.manifest-cell{display:flex;flex-direction:column;align-items:center;text-align:center;line-height:1.35;gap:3px}.manifest-cell b{font-family:Consolas,monospace;color:var(--gn);font-size:14px}.manifest-cell small{color:var(--mu);font-size:10.5px}.manifest-missing{color:var(--mu);font-size:11px}.package-cell,.size-cell{text-align:center;font-variant-numeric:tabular-nums}.package-cell b{display:block;color:var(--tx);font-size:13px}.package-cell small{display:block;color:var(--mu);font-size:10px}.size-cell{color:var(--tx);font-weight:600;white-space:nowrap}
tr{cursor:pointer}tr:hover td{background:rgba(105,180,255,.06)}tr.sel td{background:rgba(105,180,255,.13)}
.bar{height:8px;background:var(--s2);border-radius:4px;overflow:hidden;margin-top:10px}.bar i{display:block;height:100%;background:var(--gn);width:0;transition:.3s}
.file-progress-list{display:grid;gap:12px;margin-top:12px;max-height:340px;overflow:auto}.fp-section{display:grid;gap:8px}.fp-section-head{display:flex;align-items:center;justify-content:space-between;padding:2px 1px;color:var(--tx);font-size:11px;font-weight:700}.fp-section-head span{color:var(--mu);font-weight:500}.file-progress-item{background:var(--s2);border:1px solid var(--bd);border-radius:9px;padding:10px 12px}.fp-head{display:flex;justify-content:space-between;align-items:flex-start;gap:10px}.fp-name{font-size:12px;overflow-wrap:anywhere;color:var(--tx);font-weight:600}.fp-meta{font-size:11px;color:var(--mu);white-space:nowrap;text-align:right}.fp-track{height:7px;background:#0d131d;border-radius:99px;overflow:hidden;margin-top:7px}.fp-track i{display:block;height:100%;background:var(--gn);width:0;transition:width .25s}.fp-foot{display:flex;justify-content:space-between;gap:8px;margin-top:5px;font-size:11px;color:var(--mu)}
#log{background:#0b1119;border:1px solid var(--bd);border-radius:8px;padding:12px;max-height:220px;overflow:auto;font-family:Consolas,monospace;font-size:11.5px;color:var(--mu);white-space:pre-wrap}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:8px}
.hint{color:var(--mu);font-size:12px}.ok{color:var(--gn)}.err{color:var(--rd)}
code{background:rgba(240,196,119,.08);color:var(--am);padding:1px 5px;border-radius:4px;font-size:12px}
input[type=text]{background:var(--s2);border:1px solid var(--bd);color:var(--tx);border-radius:8px;padding:8px 10px;font-size:13px;width:100%;outline:none}
.pathbtn{display:inline-block;margin:3px 6px 3px 0;padding:6px 11px;border:1px solid var(--bd);border-radius:7px;background:var(--s2);color:var(--mu);font-size:12px;cursor:pointer;word-break:break-all}
.pathbtn:hover{border-color:var(--bl);color:var(--tx)}
.pathbtn.on{border-color:var(--gn);background:rgba(88,214,168,.13);color:var(--gn)}
.chk{display:flex;align-items:center;gap:8px;margin-top:10px;color:var(--tx);font-size:13px;cursor:pointer}
.chk input{width:15px;height:15px;accent-color:var(--gn);cursor:pointer}
button.big{width:100%;padding:13px;font-size:15px}
.srcgrid{display:grid;grid-template-columns:minmax(0,.72fr) minmax(0,.72fr) minmax(0,1.56fr);gap:12px;margin-top:12px;min-width:0}
.srcbox{min-width:0;padding:13px;border:1px solid var(--bd);border-radius:10px;background:var(--s2)}
.srcbox h4{margin:0 0 7px;font-size:12px;color:var(--tx);font-weight:500}
.srcbox .hint{font-size:11px;line-height:1.5;display:block;margin-bottom:8px}
.srcbox button{padding:7px 11px;font-size:12px;width:100%}
.gh-proxy-controls{display:grid;grid-template-columns:minmax(0,1fr);gap:6px;align-items:stretch;margin-top:9px;min-width:0}.gh-proxy-controls label{font-size:11px;color:var(--mu);white-space:normal}.gh-proxy-controls select,.gh-proxy-controls button{display:block;width:100%;max-width:100%;min-width:0;padding:7px 9px;font-size:11px;white-space:normal}.gh-proxy-status{margin-top:5px;line-height:1.45;overflow-wrap:anywhere}.gh-proxy-status.busy{color:var(--am)}.gh-proxy-status.good{color:var(--gn)}.gh-proxy-status.bad{color:var(--rd)}
.srcbox:nth-child(2){display:flex;flex-direction:column;min-height:100%}
.srcbox:nth-child(2) h4{flex:0 0 auto}
.dropfile{flex:1;align-self:stretch;width:100%;min-height:220px;margin-top:7px;padding:24px 16px;border:1.5px dashed #40516a;border-radius:10px;text-align:center;color:var(--mu);font-size:13px;cursor:pointer;background:linear-gradient(145deg,rgba(11,17,26,.58),rgba(17,27,40,.45));display:flex;flex-direction:column;align-items:center;justify-content:center;gap:9px;line-height:1.65;transition:border-color .16s,background .16s,color .16s,box-shadow .16s}
.dropfile:hover,.dropfile.over{border-color:var(--gn);color:var(--tx);background:rgba(38,91,75,.16);box-shadow:inset 0 0 0 1px rgba(88,214,168,.12)}
.dropfile .drop-glyph{display:grid;place-items:center;width:48px;height:48px;border-radius:14px;background:rgba(88,214,168,.11);border:1px solid rgba(88,214,168,.25);color:var(--gn);font-size:25px;line-height:1}
.dropfile strong{font-size:14px;color:var(--tx);font-weight:650}
.dropfile small{font-size:11px;color:var(--mu)}
.existing{max-height:200px;overflow:auto hidden;margin-top:8px;width:100%;min-width:0}
.existing .exhead,.existing .exrow{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,.78fr) minmax(0,.76fr) 42px;align-items:center;gap:6px;padding:7px 10px 7px 8px;border-bottom:1px solid var(--bd);font-size:11px;min-width:0}
.existing .exhead{padding-top:3px;padding-bottom:5px;color:var(--mu);font-size:9.5px;white-space:nowrap}
.existing .exhead span:nth-child(2){text-align:left;padding-left:4px}
.existing .exrow:hover{background:rgba(105,180,255,.05)}
.existing .exname{cursor:pointer;color:var(--bl);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:11px;min-width:0}
.existing .exdate{color:var(--tx);text-align:left;padding-left:4px;font-size:10.5px;line-height:1.25;white-space:nowrap;font-variant-numeric:tabular-nums;min-width:0}
.existing .exmeta{color:var(--mu);text-align:center;font-size:10px;line-height:1.35;min-width:0}
.existing .exdel{color:var(--rd);cursor:pointer;font-size:10px;padding:4px 1px;width:100%;min-width:0;white-space:nowrap;border:1px solid rgba(255,119,125,.3);border-radius:5px;background:transparent;text-align:center;justify-self:stretch}
.existing .exdel:hover{background:rgba(255,119,125,.1)}
button.exrefresh{margin-top:8px;padding:5px 10px;font-size:11px;background:transparent;color:var(--bl);border:1px solid rgba(105,180,255,.4)}
button.exrefresh:hover{background:rgba(105,180,255,.08)}
button.exdeleteall{display:block;width:100%;margin-top:7px;padding:6px 10px;font-size:11px;background:rgba(255,119,125,.06);color:var(--rd);border:1px solid rgba(255,119,125,.38)}
button.exdeleteall:hover:not(:disabled){background:rgba(255,119,125,.14)}
.target-box{margin-top:10px;padding:10px 13px;border:1px solid var(--bd);border-radius:9px;background:var(--s2);color:var(--mu);font-size:12.5px}
.target-box.ready{border-color:rgba(88,214,168,.4);background:rgba(88,214,168,.07);color:var(--tx)}
.target-box b{color:var(--gn);font-size:15px}
.verify-box{margin-top:12px;padding:12px 14px;border:1px solid var(--bd);border-radius:9px;background:var(--s2);font-size:12px}
.verify-box.good{border-color:rgba(88,214,168,.4);background:rgba(88,214,168,.07)}
.verify-box.bad{border-color:rgba(255,119,125,.4);background:rgba(255,119,125,.07)}
.verify-box b{font-size:13px}
.verify-box .vbad{color:var(--rd);font-family:Consolas,monospace;font-size:11px;display:block;margin-top:4px;word-break:break-all}
#toast{position:fixed;top:20px;left:50%;transform:translateX(-50%) translateY(-100px);z-index:99;max-width:min(520px,92vw);padding:14px 18px;border-radius:11px;background:var(--s2);border:1px solid var(--bd);color:var(--tx);font-size:13px;line-height:1.65;box-shadow:0 12px 40px rgba(0,0,0,.45);opacity:0;transition:.25s;white-space:pre-wrap;pointer-events:none}
#toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
#toast.ok{border-color:var(--gn)}#toast.err{border-color:var(--rd)}#toast.warn{border-color:var(--am)}
#mask{position:fixed;inset:0;background:rgba(3,7,12,.76);backdrop-filter:blur(5px);-webkit-backdrop-filter:blur(5px);z-index:100;display:none;align-items:center;justify-content:center;padding:20px}
#mask.show{display:flex}
.dlg{width:100%;max-width:540px;background:linear-gradient(155deg,#1a2432,#141b26 72%);border:1px solid #3a4b61;border-radius:16px;padding:0;overflow:hidden;box-shadow:0 24px 80px rgba(0,0,0,.58);animation:dlgAppear .16s ease-out}
@keyframes dlgAppear{from{opacity:0;transform:translateY(7px) scale(.985)}to{opacity:1;transform:translateY(0) scale(1)}}
.dlg-head{display:flex;align-items:center;gap:13px;padding:19px 23px 17px;border-bottom:1px solid rgba(150,175,205,.13);background:linear-gradient(110deg,rgba(105,180,255,.09),transparent 70%)}
.dlg-icon{flex:0 0 42px;width:42px;height:42px;display:grid;place-items:center;border-radius:12px;background:rgba(105,180,255,.14);border:1px solid rgba(105,180,255,.25);color:var(--bl);font-size:21px;font-weight:700}
.dlg.dlg-downgrade .dlg-icon{background:rgba(88,214,168,.12);border-color:rgba(88,214,168,.28);color:var(--gn)}
.dlg-head-copy{min-width:0}.dlg-kicker{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--mu);font-weight:700;margin-bottom:3px}
.dlg h3{margin:0;color:var(--tx);font-size:19px;line-height:1.35;font-weight:700}
.dlg-body{padding:19px 23px 8px}
.dlg-msg{margin:0 0 15px;color:#c5d0de;font-size:14px;line-height:1.8;white-space:pre-wrap}
.dlg-msg[hidden],.dlg-custom[hidden]{display:none!important}
.dlg-custom{display:grid;gap:13px}
.dlg-status-line{display:flex;align-items:center;gap:11px;padding:11px 13px;border:1px solid rgba(88,214,168,.28);border-radius:10px;background:rgba(88,214,168,.075)}
.dlg-status-icon{flex:0 0 28px;width:28px;height:28px;display:grid;place-items:center;border-radius:50%;background:rgba(88,214,168,.16);color:var(--gn);font-size:16px;font-weight:800}
.dlg-status-copy{display:grid;gap:2px}.dlg-status-copy b{font-size:13px;color:#a5f0d2}.dlg-status-copy small{font-size:11.5px;color:#b4c6c4;line-height:1.45}
.dlg-target-panel{padding:14px 16px;border:1px solid rgba(105,180,255,.3);border-radius:11px;background:linear-gradient(120deg,rgba(105,180,255,.12),rgba(105,180,255,.035))}
.dlg-label{display:block;color:var(--mu);font-size:11px;font-weight:600;margin-bottom:5px}
.dlg-target-panel strong{display:block;color:#8fc9ff;font-size:22px;line-height:1.35;font-family:Consolas,Monaco,monospace;letter-spacing:.01em;overflow-wrap:anywhere}
.dlg-target-row{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap}
.dlg-target-row strong{display:block;min-width:0;color:#8fc9ff;font-size:22px;line-height:1.35;font-family:Consolas,Monaco,monospace;letter-spacing:.01em;overflow-wrap:anywhere}
.dlg-target-date{flex:0 0 auto;color:#a5f0d2;font-size:13px;font-weight:700;white-space:nowrap;padding:4px 9px;border:1px solid rgba(88,214,168,.25);border-radius:7px;background:rgba(88,214,168,.08)}
.dlg-details{display:grid;grid-template-columns:1fr 1fr;gap:9px}
.dlg-detail{padding:10px 12px;border:1px solid rgba(150,175,205,.15);border-radius:9px;background:rgba(8,14,22,.28)}
.dlg-detail span{display:block;color:var(--mu);font-size:11px;margin-bottom:4px}.dlg-detail b{display:block;color:var(--tx);font-size:14px;font-weight:650}
.dlg-path{padding:11px 13px;border-radius:9px;background:#0e1621;border:1px solid #2e3b4d}
.dlg-path code{display:block;margin-top:5px;padding:0;background:transparent;color:#f0cc8c;font-size:12px;line-height:1.6;overflow-wrap:anywhere;white-space:normal}
.dlg-warning{padding:10px 12px;border-left:3px solid var(--am);border-radius:0 8px 8px 0;background:rgba(240,196,119,.07);color:#d4c5a7;font-size:12px;line-height:1.65}
.dlg-warning b{display:block;color:var(--am);font-size:12px;margin-bottom:2px}
.dlg-footer{display:flex;justify-content:flex-end;gap:10px;padding:14px 23px 20px;margin:0}
.dlg-footer button{min-width:104px;min-height:40px;padding:9px 17px;font-size:13px}
.dlg-footer button.gh{color:#c5d2e1;border-color:#465a72;background:rgba(255,255,255,.015)}
.dlg.dlg-downgrade #dlgOk{background:var(--gn);color:#062017;box-shadow:0 5px 16px rgba(88,214,168,.15)}
@media(max-width:520px){.dlg{max-width:100%;border-radius:13px}.dlg-head{padding:17px 17px 14px}.dlg-body{padding:16px 17px 6px}.dlg-footer{padding:12px 17px 17px}.dlg-target-panel strong{font-size:19px}.dlg-details{gap:7px}}
@media(max-width:760px){.srcgrid{grid-template-columns:1fr 1fr}.srcbox:nth-child(3){grid-column:1/-1}}
@media(max-width:520px){.srcgrid{grid-template-columns:1fr}.srcbox:nth-child(3){grid-column:auto}}
</style></head><body>
<div id="toast"></div>
<div id="mask"><div class="dlg" id="dlg" role="dialog" aria-modal="true" aria-labelledby="dlgTitle">
  <div class="dlg-head"><div class="dlg-icon" id="dlgIcon">?</div><div class="dlg-head-copy"><div class="dlg-kicker" id="dlgKicker">操作确认</div><h3 id="dlgTitle"></h3></div></div>
  <div class="dlg-body"><p class="dlg-msg" id="dlgMsg"></p><div class="dlg-custom" id="dlgCustom" hidden></div></div>
  <div class="dlg-footer"><button class="gh" id="dlgCancel">取消</button><button class="gn" id="dlgOk">确定</button></div>
</div></div>
<div class="wrap">
<div class="topbar"><h1>Steam 降级工具</h1><button class="exit-btn" id="exitBtn" type="button" title="退出工具（下载或降级任务运行期间不可用）">× 退出</button></div>
<div class="workflow" aria-label="使用流程">
  <span class="workflow-step">01 选择清单</span><span class="workflow-arrow">→</span>
  <span class="workflow-step">02 下载 package 文件</span><span class="workflow-arrow">→</span>
  <span class="workflow-step">03 选择 Steam 安装目录</span><span class="workflow-arrow">→</span>
  <span class="workflow-step">04 一键降级</span>
</div>

<div class="card"><h2><span class="no">1</span>选择要降级的版本</h2>
<p class="hint" id="verInfo">三种方式任选其一。清单来源：<a href="https://github.com/SteamTracking/SteamTracking/commits/master/ClientManifest/steam_client_win64" target="_blank" rel="noopener">GitHub 清单仓库 ↗</a>（下载时保留文件名 <code>steam_client_win64</code>，无扩展名）</p>
<div class="srcgrid">
  <div class="srcbox">
    <h4>从 GitHub 拉取</h4>
    <span class="hint">自动列出历史版本，并读取对应清单版本号和 UTC 日期</span>
    <button onclick="loadVersions()">拉取版本列表</button>
    <div class="gh-proxy-controls">
      <label for="ghProxyMode">GitHub 获取方式（默认直连）</label>
      <select id="ghProxyMode" onchange="onGitHubProxyModeChange()">
        <option value="direct" selected>直连 GitHub（默认）</option>
        <option value="auto">自动加速（测速后启用）</option>
      </select>
      <button class="gh" id="btnGhProxyProbe" onclick="probeGitHubProxies()">手动测速加速节点</button>
    </div>
    <span class="hint gh-proxy-status" id="ghProxyStatus">默认直接连接 GitHub。若拉取超时或部分历史清单读取失败，工具会询问是否测速并启用加速。</span>
  </div>
  <div class="srcbox">
    <h4>拖入本地清单</h4>
    <div class="dropfile" id="mfDrop" role="button" tabindex="0" aria-label="拖放或选择 steam_client_win64 清单文件">
      <span class="drop-glyph" aria-hidden="true">⇧</span>
      <strong>拖放清单文件到这里</strong>
      <span>或者点击选择文件</span>
      <small>steam_client_win64（无扩展名）</small>
    </div>
    <input type="file" id="mfFile" style="display:none">
  </div>
  <div class="srcbox">
    <h4>用已有的清单文件夹</h4>
    <span class="hint">检测到 <span id="exCount">0</span> 个，点名称加载，点清理删包</span>
    <div class="existing" id="exList"></div>
    <button class="exrefresh" onclick="loadExistingList()">↻ 刷新列表</button>
    <button class="exdeleteall" id="btnDeleteAll" onclick="deleteAllFolders()" disabled>删除所有清单文件夹</button>
  </div>
</div>
<div id="verBox" style="margin-top:12px;display:none;max-height:300px;overflow:auto">
<table><thead><tr><th>提交日期</th><th>清单版本 / 日期（UTC）</th><th>包数（vz + zip）</th><th>下载总大小</th></tr></thead><tbody id="verList"></tbody></table>
<p class="hint" style="margin:7px 2px 0">清单日期和包数量来自对应历史 Raw 清单；下载总大小按清单中选用的 package 文件大小合计。</p></div>
<div id="mfStatus" class="hint" style="margin-top:10px"></div>
</div>

<div class="card"><h2><span class="no">2</span>下载 package 文件</h2>
<p class="hint" id="dlInfo"></p>
<div class="row">
  <span class="hint">CDN：</span>
  <select id="cdnSel" onchange="onCdnChange()" style="padding:7px 9px">
    <option value="auto">自动竞速（推荐）</option>
  </select>
  <button class="gn" id="btnDl" onclick="startDownload()" disabled>开始下载</button>
  <button class="gh" id="btnPause" onclick="togglePause()" style="display:none">暂停</button>
  <button class="gh" id="btnSwitch" onclick="switchCdn()" style="display:none">换节点重下</button>
  <button class="gh" id="btnVerify" onclick="runVerify()" disabled>预检文件</button>
  <span id="dlStat" class="hint"></span>
</div>
<div class="bar"><i id="dlBar"></i></div>
<div id="fileProgress" class="file-progress-list"><div class="hint">等待下载任务；开始后会显示每个正在下载的文件及其进度。</div></div>
<div id="verifyBox" class="verify-box" style="display:none"></div>
</div>

<div class="card"><h2><span class="no">3</span>执行降级</h2>
<div class="row">
  <input type="text" id="steamDir" placeholder="Steam 安装目录（留空自动检测，多个时弹列表）" style="flex:1;min-width:180px">
  <button onclick="detectSteam()" style="white-space:nowrap">检测 Steam 路径</button>
</div>
<div id="steamList" class="hint" style="margin-top:8px"></div>
<label class="chk"><input type="checkbox" id="makeCfg" checked> 若原本没有 <code>steam.cfg</code>，降级成功后创建禁止更新配置 <span class="hint">（原本存在的 cfg 无论成功或失败都会恢复原文件）</span></label>
<div id="targetBox" class="target-box">未选择清单 —— 请先在上方选版本 / 拖入清单 / 加载已有目录</div>
<div class="row" style="margin-top:12px"><button class="gn big" id="btnGo" onclick="startDowngrade()" disabled>一键降级</button></div>
</div>

<div class="card"><h2><span class="no">4</span>运行日志</h2>
<div id="log"></div></div>
</div>
<script>
let versions=[],sel=null,logTimer=null,toastTimer=null;
let githubProxyProbed=false,githubProxyResults=[];
const esc=v=>String(v??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}[c]));
async function j(url,opt){const r=await fetch(url,opt);if(!r.ok)throw new Error('HTTP '+r.status);return await r.json()}
function fmtBytes(n){
  n=Number(n)||0;
  if(n>=1073741824)return (n/1073741824).toFixed(2)+' GB';
  if(n>=1048576)return (n/1048576).toFixed(1)+' MB';
  if(n>=1024)return (n/1024).toFixed(0)+' KB';
  return n+' B';
}
function renderFileProgress(files){
  const box=document.getElementById('fileProgress');
  if(!files||!files.length){box.innerHTML='<div class="hint">当前没有活动文件。下载开始后，这里会优先显示正在下载的文件。</div>';return;}

  const active=new Set(['下载中','准备下载','续传中']);
  const waiting=new Set(['等待中','等待续传']);
  const paused=new Set(['已暂停']);
  const failed=new Set(['下载失败']);
  const groups=[
    {title:'正在下载',items:files.filter(f=>active.has(f.status||''))},
    {title:'等待下载',items:files.filter(f=>waiting.has(f.status||''))},
    {title:'已暂停',items:files.filter(f=>paused.has(f.status||''))},
    {title:'下载失败',items:files.filter(f=>failed.has(f.status||''))},
    {title:'已下载完成',items:files.filter(f=>(f.status||'')==='已完成')}
  ];

  const renderItem=f=>{
    const pct=Math.max(0,Math.min(100,Number(f.percent)||0));
    const speed=Number(f.speed)||0;
    const stateText=esc(f.status||'下载中');
    return `<div class="file-progress-item">
      <div class="fp-head"><div class="fp-name">${esc(f.name)}</div><div class="fp-meta">${stateText} · ${pct}%</div></div>
      <div class="fp-track"><i style="width:${pct}%"></i></div>
      <div class="fp-foot"><span>${fmtBytes(f.done)} / ${fmtBytes(f.total)}</span><span>${speed>0?speed.toFixed(2)+' MB/s':'— MB/s'}</span></div>
    </div>`;
  };

  box.innerHTML=groups.filter(g=>g.items.length).map(g=>
    `<section class="fp-section"><div class="fp-section-head">${g.title}<span>${g.items.length} 个文件</span></div>${g.items.map(renderItem).join('')}</section>`
  ).join('');
}
function toast(msg,type){
  const t=document.getElementById('toast');
  t.className='show '+(type||'');t.textContent=msg;
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>t.className='',type==='err'?6000:3800);
}
function ask(title,msg,options={}){
  return new Promise(resolve=>{
    const m=document.getElementById('mask');
    const dlg=document.getElementById('dlg');
    const msgEl=document.getElementById('dlgMsg');
    const custom=document.getElementById('dlgCustom');
    const bOk=document.getElementById('dlgOk'),bCancel=document.getElementById('dlgCancel');
    dlg.className='dlg'+(options.variant?' dlg-'+options.variant:'');
    document.getElementById('dlgTitle').textContent=title;
    document.getElementById('dlgKicker').textContent=options.kicker||(options.variant==='downgrade'?'FINAL CHECK · STEAM CLIENT':'操作确认');
    document.getElementById('dlgIcon').textContent=options.variant==='downgrade'?'↓':'?';
    msgEl.textContent=msg||'';
    msgEl.hidden=!!options.html;
    custom.hidden=!options.html;
    custom.innerHTML=options.html||'';
    bCancel.textContent=options.cancelText||'取消';
    bOk.textContent=options.confirmText||'确定';
    m.classList.add('show');
    const done=v=>{m.classList.remove('show');bOk.onclick=null;bCancel.onclick=null;resolve(v)};
    bOk.onclick=()=>done(true);bCancel.onclick=()=>done(false);
    bOk.focus();
  });
}
function escapeDialogHtml(value){
  return String(value??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
}
function showManifest(d,extra){
  const status=document.getElementById('mfStatus');
  if(!d || !d.ok){
    status.textContent='清单加载失败：'+(d?.error||'未知错误');
    document.getElementById('btnDl').disabled=true;
    document.getElementById('btnVerify').disabled=true;
    document.getElementById('btnGo').disabled=true;
    document.getElementById('targetBox').className='target-box';
    document.getElementById('targetBox').textContent='未加载有效清单';
    return;
  }
  let s=`清单版本 ${esc(d.version)}，${d.total} 个包（${d.vz} vz + ${d.zip} zip）`;
  if(extra!==undefined) s+=`，已有完好 ${extra.ok}/${extra.total} 个`;
  s+=`。目录：<code>${esc(d.dir||'')}</code>`;
  status.innerHTML=s;
  document.getElementById('dlInfo').innerHTML=`清单 <b style="color:var(--gn)">${esc(d.version)}</b> 已就绪，点击下面按钮开始下载。`;
  document.getElementById('btnDl').disabled=false;
  document.getElementById('btnVerify').disabled=false;
  document.getElementById('verifyBox').style.display='none';
  const tb=document.getElementById('targetBox');
  tb.className='target-box ready';
  tb.innerHTML=`目标清单：<b>${esc(d.version)}</b>　·　${d.total} 个包　·　目录 <code>${d.dir||''}</code>`;
  document.getElementById('btnGo').disabled=false;
}
async function setGitHubMode(mode){
  const d=await j('/api/github_proxy_mode?mode='+encodeURIComponent(mode));
  if(!d.ok) throw new Error(d.error||'无法切换 GitHub 获取方式');
  return d;
}

async function onGitHubProxyModeChange(){
  const sel=document.getElementById('ghProxyMode');
  const mode=sel.value;
  const status=document.getElementById('ghProxyStatus');
  try{
    if(mode==='auto'&&!githubProxyProbed){
      const probe=await probeGitHubProxies(true);
      if(!probe||!(probe.raw_available||probe.api_available)){
        sel.value='direct';
        await setGitHubMode('direct');
        status.textContent='没有检测到可用加速节点，已保持直连。';
        status.className='hint gh-proxy-status bad';
        return;
      }
    }
    await setGitHubMode(mode);
    if(mode==='direct') status.textContent='已选择直连 GitHub（默认方式）。';
    else status.textContent='已启用自动加速；API 和 Raw 清单分别使用本机测速通过的节点。';
    status.className='hint gh-proxy-status';
  }catch(e){toast('切换 GitHub 获取方式失败：'+e.message,'err');}
}

async function probeGitHubProxies(silent=false){
  const btn=document.getElementById('btnGhProxyProbe');
  const status=document.getElementById('ghProxyStatus');
  btn.disabled=true;
  status.className='hint gh-proxy-status busy';
  status.textContent='正在快速检测 12 个候选节点（分别检查 Raw 和 API），稍候…';
  try{
    const d=await j('/api/github_proxy_probe');
    githubProxyProbed=true;
    githubProxyResults=d.results||[];
    const sel=document.getElementById('ghProxyMode');
    const previous=sel.value;
    const healthy=githubProxyResults.filter(x=>x.available);
    sel.innerHTML='<option value="direct">直连 GitHub（默认）</option><option value="auto">自动加速（按 Raw / API 分别择优）</option>'+
      healthy.map(x=>`<option value="${esc(x.url)}">${esc(x.host)} · ${x.raw_ok?'Raw '+x.raw_ms+'ms':'Raw 不支持'} / ${x.api_ok?'API '+x.api_ms+'ms':'API 不支持'}</option>`).join('');
    if(previous==='direct'||previous==='auto'||healthy.some(x=>x.url===previous)) sel.value=previous;
    else sel.value='direct';
    await setGitHubMode(sel.value);
    const fastestRaw=githubProxyResults.filter(x=>x.raw_ok).sort((a,b)=>a.raw_ms-b.raw_ms)[0];
    const fastestApi=githubProxyResults.filter(x=>x.api_ok).sort((a,b)=>a.api_ms-b.api_ms)[0];
    if(!healthy.length){
      status.textContent=`测速完成：${d.total} 个候选节点均未通过本机检测；已保持直连。`;
      status.className='hint gh-proxy-status bad';
    }else{
      status.textContent=`检测到 ${d.available}/${d.total} 个可用节点（Raw ${d.raw_available}，API ${d.api_available}）。`+
        (fastestRaw?` Raw 最快 ${fastestRaw.host}（${fastestRaw.raw_ms}ms）；`:'')+
        (fastestApi?` API 最快 ${fastestApi.host}（${fastestApi.api_ms}ms）。`:'');
      status.className='hint gh-proxy-status good';
    }
    if(!silent) toast('GitHub 加速节点测速完成','ok');
    return d;
  }catch(e){
    status.textContent='测速失败：'+e.message+'。仍可使用直连 GitHub。';
    status.className='hint gh-proxy-status bad';
    if(!silent) toast('GitHub 节点测速失败：'+e.message,'err');
    return null;
  }finally{btn.disabled=false;}
}

function renderGitHubVersions(d){
  versions=d.versions||[];
  const complete=v=>!!(v.manifest_version&&Number(v.package_total)>0&&Number(v.total_size)>0);
  const metadataCount=versions.filter(complete).length;
  const metadataFailed=versions.length-metadataCount;
  const apiFailed=!d.ok;
  let statusText=`共 ${versions.length} 条 GitHub 历史记录；清单信息成功 ${metadataCount} 条`+
    (metadataFailed?`，${metadataFailed} 条失败/待重试`:'，全部成功');
  if(apiFailed) statusText+=`；提交列表刷新失败：${d.error||'网络错误'}`;
  else statusText+='。点选一个版本继续。';
  document.getElementById('mfStatus').textContent=statusText;

  const tb=document.getElementById('verList');tb.innerHTML='';
  versions.forEach((v,i)=>{
    const tr=document.createElement('tr');tr.onclick=()=>selectVer(i);tr.id='vr'+i;
    const ready=complete(v);
    const manifestCell=ready
      ? `<div class="manifest-cell"><b>${esc(v.manifest_version)}</b><small>${esc(v.manifest_date||'日期未知')}</small></div>`
      : `<span class="manifest-missing">清单信息读取失败，可再次拉取</span>`;
    const packageCell=ready
      ? `<div class="package-cell"><b>${Number(v.package_vz)||0} + ${Number(v.package_zip)||0}</b><small>${Number(v.package_total)||0} 个包</small></div>`
      : `<div class="package-cell">—</div>`;
    const sizeCell=ready ? `<div class="size-cell">${fmtBytes(v.total_size)}</div>` : `<div class="size-cell">—</div>`;
    tr.innerHTML=`<td>${esc(v.date)}</td><td>${manifestCell}</td><td>${packageCell}</td><td>${sizeCell}</td>`;
    tb.appendChild(tr);
  });
  document.getElementById('verBox').style.display='block';
  return {metadataCount,metadataFailed,apiFailed,failed:metadataFailed>0||apiFailed};
}

async function fetchAndRenderVersions(){
  document.getElementById('mfStatus').textContent='正在直连 GitHub 获取提交记录，并读取尚未成功的历史清单…';
  const d=await j('/api/versions?refresh=1');
  const result=renderGitHubVersions(d);
  return {...result,data:d};
}

async function retryVersionsWithAcceleration(){
  const sel=document.getElementById('ghProxyMode');
  const status=document.getElementById('ghProxyStatus');
  sel.value='auto';
  const probe=await probeGitHubProxies(true);
  if(!probe||!(probe.raw_available||probe.api_available)){
    sel.value='direct';
    await setGitHubMode('direct');
    status.textContent='没有可用加速节点，已保留直连模式。再次点击拉取仍会重试失败的清单。';
    status.className='hint gh-proxy-status bad';
    return null;
  }
  sel.value='auto';
  await setGitHubMode('auto');
  status.textContent='正在使用本机测速通过的节点重新获取失败项…';
  status.className='hint gh-proxy-status busy';
  const result=await fetchAndRenderVersions();
  if(result.failed){
    status.textContent='加速重试后仍有失败项；可再次点击拉取，程序只会重试失败的清单。';
    status.className='hint gh-proxy-status bad';
  }else{
    status.textContent='加速重试完成，历史清单信息已全部读取。';
    status.className='hint gh-proxy-status good';
  }
  return result;
}

async function loadVersions(){
  const btn=document.querySelector('.srcbox button[onclick="loadVersions()"]');
  const sel=document.getElementById('ghProxyMode');
  const status=document.getElementById('ghProxyStatus');
  if(btn) btn.disabled=true;
  try{
    const selectedMode=sel.value;
    if(selectedMode==='auto'&&!githubProxyProbed){
      const probe=await probeGitHubProxies(true);
      if(!probe||!(probe.raw_available||probe.api_available)){
        sel.value='direct';
      }
    }
    await setGitHubMode(sel.value);
    const result=await fetchAndRenderVersions();
    if(result.failed&&sel.value==='direct'){
      const reason=result.apiFailed
        ? 'GitHub 提交列表直连失败或超时。'
        : `有 ${result.metadataFailed} 条历史清单未能读取。`;
      toast(reason+'\n可点上方「手动测速加速节点」或把获取方式切到「自动加速」后重试。','err');
      status.textContent='直连获取不完整；可手动测速或切换自动加速后重试。';
      status.className='hint gh-proxy-status bad';
    }else if(result.failed&&sel.value!=='direct'){
      status.textContent='加速模式下仍有请求失败。再次点击拉取会刷新提交列表并重试失败项，也可以切回直连。';
      status.className='hint gh-proxy-status bad';
    }else if(!result.failed){
      status.textContent=sel.value==='direct'?'直连获取成功；已缓存成功清单，后续只重试失败或新出现的清单。':'GitHub 加速获取成功。';
      status.className='hint gh-proxy-status good';
    }
  }catch(e){
    document.getElementById('mfStatus').textContent='拉取 GitHub 版本列表失败：'+e.message;
    if(sel.value==='direct'){
      toast('GitHub 直连失败：'+e.message+'\n可点上方「手动测速加速节点」或切到「自动加速」后重试。','err');
      status.textContent='直连失败；可手动测速或切换自动加速后重试。';
      status.className='hint gh-proxy-status bad';
    }
  }finally{
    if(btn) btn.disabled=false;
  }
}
async function selectVer(i){
  sel=i;
  document.querySelectorAll('#verList tr').forEach((t,n)=>t.className=n===i?'sel':'');
  document.getElementById('mfStatus').textContent='正在读取清单...';
  showManifest(await j('/api/manifest?i='+i));
}
async function loadExistingList(){
  const d=await j('/api/existing');
  const dirs=d.dirs||[];
  const box=document.getElementById('exList');
  const deleteAllBtn=document.getElementById('btnDeleteAll');
  document.getElementById('exCount').textContent=dirs.length;
  if(deleteAllBtn) deleteAllBtn.disabled=dirs.length===0;
  if(!dirs.length){box.innerHTML='<div class="hint">没有已下载的清单文件夹</div>';return;}
  box.innerHTML='<div class="exhead"><span>清单文件夹</span><span>清单日期（UTC）</span><span>文件 / 大小</span><span></span></div>'+dirs.map(x=>`<div class="exrow">
    <span class="exname" title="steam${esc(x.version)}" onclick="loadExisting('${esc(x.version)}')">steam${esc(x.version)}</span>
    <span class="exdate">${esc(x.manifest_date||'未知')}</span>
    <span class="exmeta">${Number(x.pkg_count)||0} 包<br>${Number(x.size_mb)||0} MB</span>
    <button class="exdel" onclick="cleanPkg('${esc(x.version)}')">清理</button>
  </div>`).join('');
}
async function deleteAllFolders(){
  const count=Number(document.getElementById('exCount').textContent)||0;
  if(!count){toast('没有可删除的清单文件夹','warn');return;}
  const confirmed=await ask('删除所有清单文件夹',
    `确定删除工具目录下的全部 ${count} 个 steam+版本 文件夹吗？\n\n这会永久删除这些文件夹中的清单、已下载 package 和断点文件。\n不会删除 Steam 安装目录。此操作无法撤销。`);
  if(!confirmed) return;
  const btn=document.getElementById('btnDeleteAll');
  btn.disabled=true;btn.textContent='正在删除…';
  try{
    const d=await j('/api/clean_all',{method:'POST'});
    if(d.ok) toast(`已删除 ${d.removed} 个清单文件夹`,'ok');
    else toast(d.error||`已删除 ${d.removed||0} 个，部分文件夹删除失败`,'err');
    await loadExistingList();
    if(d.current_cleared){
      const tb=document.getElementById('targetBox');
      if(tb) {tb.className='target-box';tb.textContent='未选择清单 —— 请先在上方选择版本或导入清单';}
      document.getElementById('btnDl').disabled=true;
      document.getElementById('btnVerify').disabled=true;
      document.getElementById('btnGo').disabled=true;
      document.getElementById('mfStatus').textContent='当前选择的清单文件夹已删除，请重新选择清单。';
    }
  }catch(e){toast('删除请求失败：'+e.message,'err');}
  finally{btn.textContent='删除所有清单文件夹';btn.disabled=(Number(document.getElementById('exCount').textContent)||0)===0;}
}
async function loadExisting(v){
  document.getElementById('mfStatus').textContent='正在加载已有清单...';
  const d=await j('/api/load_existing?v='+v);
  showManifest(d,{ok:d.ok_count,total:d.total});
}
async function cleanPkg(v){
  if(!await ask('清理 package 文件','确定清理 steam'+v+' 里的 package 文件吗？\n清单文件会保留。')) return;
  const d=await j('/api/clean?v='+v);
  if(d.ok){toast('已清理 '+d.removed+' 个文件','ok');await loadExistingList();}
  else toast('清理失败: '+d.error,'err');
}
async function uploadManifest(text){
  document.getElementById('mfStatus').textContent='正在解析清单...';
  const r=await fetch('/api/manifest_text',{method:'POST',body:text});
  showManifest(await r.json());
}
async function loadCdns(){
  const d=await j('/api/cdns');
  const sel=document.getElementById('cdnSel');
  sel.innerHTML='<option value="auto">自动竞速（推荐）</option>'+
    (d.list||[]).map(x=>`<option value="${x.url}">${x.host}${x.rank?' (第'+x.rank+'快)':''}</option>`).join('');
  sel.value=d.current||'auto';
}
async function onCdnChange(){
  const v=document.getElementById('cdnSel').value;
  await j('/api/set_cdn?m='+encodeURIComponent(v));
  const sw=document.getElementById('btnSwitch');
  sw.style.display=(v==='auto'||!document.getElementById('btnPause').dataset.started)?'none':'inline-block';
  toast('CDN 已切换，下次下载生效','ok');
}
async function switchCdn(){
  const v=document.getElementById('cdnSel').value;
  if(v==='auto'){toast('请先在下拉框选一个具体 CDN','warn');return;}
  await j('/api/switch_cdn?m='+encodeURIComponent(v));
  toast('已切换到 '+v.split('//')[1].split('/')[0]+'，保留断点继续下载','ok');
  const bp=document.getElementById('btnPause');
  bp.style.display='inline-block';bp.dataset.started='1';bp.textContent='暂停';
  document.getElementById('btnSwitch').style.display='none';
  pollProgress();
}
async function startDownload(){
  document.getElementById('btnDl').disabled=true;
  const bp=document.getElementById('btnPause');
  bp.style.display='inline-block';bp.dataset.started='1';bp.textContent='暂停';
  const result=await j('/api/download');
  if(!result.ok){bp.style.display='none';document.getElementById('btnDl').disabled=false;toast(result.error||'无法开始下载','err');return;}
  document.getElementById('btnSwitch').style.display='inline-block';
  pollProgress();
}
async function togglePause(){
  const bp=document.getElementById('btnPause');
  if(bp.textContent==='暂停'){
    await j('/api/pause');bp.textContent='继续';toast('已暂停，断点已保存','warn');
  }else{
    await j('/api/resume');bp.textContent='暂停';toast('继续下载','ok');
  }
}
async function pollProgress(){
  const d=await j('/api/progress');
  const skip=d.skip||0, paused=d.paused;
  const parts=d.part_mb?`（断点已存 ${d.part_mb}MB）`:'';
  document.getElementById('dlStat').textContent=
    `需下载 ${d.total} 个（跳过 ${skip}）：完成 ${d.done} / 成功 ${d.ok} / 失败 ${d.fail}${paused?' [已暂停]':''} ${parts}`;
  document.getElementById('dlBar').style.width=(d.total?d.done/d.total*100:0)+'%';
  renderFileProgress(d.files||[]);
  if(d.running) setTimeout(pollProgress,500);
  else{
    document.getElementById('btnDl').disabled=false;
    document.getElementById('btnPause').style.display='none';
    document.getElementById('btnSwitch').style.display='none';
    loadExistingList();
    if(d.total>0) toast(`下载结束：成功 ${d.ok}，失败 ${d.fail}，跳过 ${skip}`,d.fail?'warn':'ok');
  }
}
async function runVerify(){
  const box=document.getElementById('verifyBox');
  box.style.display='block';box.className='verify-box';box.textContent='正在校验大小和 SHA256（约 1-2 秒）...';
  const d=await j('/api/verify');
  const c=d.counts||{};
  if(d.ok){
    box.className='verify-box good';
    box.innerHTML=`<b class="ok">✓ 预检通过：${d.total} 个文件齐全，大小 + SHA256 全部正确</b><br>目录 <code>${d.dir}</code>`;
  }else{
    box.className='verify-box bad';
    box.innerHTML=`<b class="err">✗ 预检未通过：缺 ${c.missing||0} / 大小错 ${c.wrongsize||0} / 哈希错 ${c.wronghash||0}，不能启动降级</b>`+
      (d.bad||[]).map(x=>`<span class="vbad">[${esc(x.status)}] ${esc(x.name)} ${esc(x.msg)}</span>`).join('');
  }
}
async function detectSteam(){
  const d=await j('/api/steam');
  const box=document.getElementById('steamList');
  if(!d.paths.length){box.textContent='没检测到 Steam，请手动填路径';return;}
  // 注册表路径优先自动填入
  const reg=d.paths.find(x=>x.source==='注册表');
  if(reg) document.getElementById('steamDir').value=reg.path;
  else if(d.paths.length===1) document.getElementById('steamDir').value=d.paths[0].path;
  // 渲染可选按钮
  box.innerHTML='<div class="hint" style="margin-bottom:6px">点选要降级的 Steam（注册表默认已填）：</div>'+
    d.paths.map(x=>{
      const active=(document.getElementById('steamDir').value===x.path);
      return `<span class="pathbtn${active?' on':''}" onclick="pickPath(this,'${x.path.replace(/\\/g,'\\\\').replace(/'/g,"\\'")}')">`+
             `${x.source==='注册表'?'★ ':''}${x.path}</span>`;
    }).join('');
}
function pickPath(el,p){
  document.getElementById('steamDir').value=p;
  document.querySelectorAll('.pathbtn').forEach(b=>b.classList.remove('on'));
  el.classList.add('on');
}
async function startDowngrade(){
  const dir=document.getElementById('steamDir').value.trim();
  const tb=document.getElementById('targetBox');
  if(!tb.classList.contains('ready')){toast('请先在上方选择清单','warn');return;}
  if(!dir){toast('请先填 Steam 安装目录或点检测','warn');return;}
  // 先预检：文件没下齐绝不启动更新
  document.getElementById('btnGo').disabled=true;
  const v=await j('/api/verify');
  document.getElementById('btnGo').disabled=false;
  if(!v.ok){
    const c=v.counts||{};
    toast('不能降级：package 文件还没准备好！\n缺失 '+(c.missing||0)+' 个 / 大小错 '+(c.wrongsize||0)+' 个 / 哈希错 '+(c.wronghash||0)+' 个\n请先点「开始下载」，下载完成后再降级。','err');
    return;
  }
  const target=tb.querySelector('b')?.textContent||'';
  // 确认弹窗只显示纯数字清单号，不显示下载目录使用的 steam 前缀。
  const versionMatch=target.match(/(\d{10})/);
  const displayVersion=versionMatch ? versionMatch[1] : target.replace(/^steam(?=\d)/, '');
  const safeTarget=escapeDialogHtml(displayVersion);
  // 清单版本号本身是 Unix 秒级时间戳，确认弹窗直接换算为 UTC 日期，无需额外请求。
  let manifestDate='日期未知';
  if(versionMatch){
    const stamp=Number(versionMatch[1]);
    if(Number.isFinite(stamp)&&stamp>=946684800&&stamp<=4102444800){
      manifestDate=new Date(stamp*1000).toISOString().slice(0,10)+' UTC';
    }
  }
  const safeDate=escapeDialogHtml(manifestDate);
  const safeDir=escapeDialogHtml(dir);
  const fileCount=Number(v.total)||0;
  const confirmHtml=`
    <div class="dlg-status-line"><span class="dlg-status-icon">✓</span><div class="dlg-status-copy"><b>预检通过</b><small>${fileCount} 个 package 文件已通过完整性校验（文件大小 + SHA256）</small></div></div>
    <div class="dlg-target-panel"><span class="dlg-label">目标 Steam 清单版本</span><div class="dlg-target-row"><strong>${safeTarget}</strong><span class="dlg-target-date">${safeDate}</span></div></div>
    <div class="dlg-details"><div class="dlg-detail"><span>待应用文件</span><b>${fileCount} 个 package</b></div><div class="dlg-detail"><span>校验结果</span><b>全部正确</b></div></div>
    <div class="dlg-path"><span class="dlg-label">Steam 安装目录</span><code>${safeDir}</code></div>
    <div class="dlg-warning"><b>即将开始降级</b>继续后将关闭所选 Steam 实例，并使用已准备好的 package 文件执行更新。请确认目标版本和安装目录无误。</div>`;
  if(!await ask('确认降级','',{variant:'downgrade',html:confirmHtml,confirmText:'开始降级',kicker:'FINAL CHECK · STEAM CLIENT'})) return;
  const cfg=document.getElementById('makeCfg').checked?'1':'0';
  document.getElementById('btnGo').disabled=true;
  const d=await j('/api/downgrade?dir='+encodeURIComponent(dir)+'&cfg='+cfg);
  document.getElementById('btnGo').disabled=false;
  toast(d.msg||'已提交',d.ok?'ok':'err');
}
async function pollLog(){
  const d=await j('/api/log');
  const el=document.getElementById('log');
  const lines=d.log||[];
  const seq=String(d.seq??lines.length);
  if(el.dataset.seq!==seq){el.textContent=lines.join('\n');el.dataset.seq=seq;el.scrollTop=el.scrollHeight;}
}
setInterval(pollLog,1500);pollLog();
const mfDrop=document.getElementById('mfDrop'),mfFile=document.getElementById('mfFile');
mfDrop.onclick=()=>mfFile.click();
mfDrop.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();mfFile.click();}};
mfDrop.ondragover=e=>{e.preventDefault();mfDrop.classList.add('over')};
mfDrop.ondragleave=()=>mfDrop.classList.remove('over');
mfDrop.ondrop=e=>{e.preventDefault();mfDrop.classList.remove('over');if(e.dataTransfer.files[0])readManifest(e.dataTransfer.files[0])};
mfFile.onchange=e=>{if(e.target.files[0])readManifest(e.target.files[0])};
function readManifest(f){
  const r=new FileReader();
  r.onload=()=>uploadManifest(r.result);
  r.readAsText(f,'utf-8');
}

// 网页每 10 秒发送一次心跳；关闭网页后，服务端会在 60 秒后自动退出。
async function sendAppHeartbeat(){
  try{
    const r=await fetch('/api/heartbeat',{method:'POST',cache:'no-store'});
    const d=await r.json();
    const btn=document.getElementById('exitBtn');
    if(btn){
      btn.disabled=!!d.busy;
      btn.title=d.busy?'下载或降级任务正在运行，暂时不能退出':'退出工具';
    }
  }catch(e){ /* 服务正在退出或短暂不可用时忽略心跳错误 */ }
}
sendAppHeartbeat();
setInterval(sendAppHeartbeat,10000);

function closeAppTab(){
  // 优先尝试关闭当前标签页。浏览器可能禁止脚本关闭由外部程序打开的标签页，
  // 因此失败时再尝试同窗口关闭；若仍被浏览器拦截，则退到空白页，避免停留在已退出界面。
  try{ window.close(); }catch(e){}
  setTimeout(()=>{
    if(window.closed) return;
    try{
      const current=window.open('about:blank','_self');
      if(current) current.close();
    }catch(e){}
    setTimeout(()=>{
      if(!window.closed){
        try{ window.location.replace('about:blank'); }catch(e){}
      }
    },250);
  },350);
}

document.getElementById('exitBtn').addEventListener('click',async()=>{
  const btn=document.getElementById('exitBtn');
  btn.disabled=true;
  btn.textContent='正在退出…';
  try{
    const r=await fetch('/api/exit',{method:'POST',cache:'no-store'});
    const d=await r.json();
    if(!d.ok){
      btn.disabled=false;
      btn.textContent='× 退出';
      btn.title=d.error||'当前无法退出';
      toast(d.error||'当前无法退出','warn');
    }else{
      btn.textContent='已退出';
      document.title='Steam 降级工具已退出';
      closeAppTab();
    }
  }catch(e){
    // 服务可能已完成关闭；仍尝试关闭已经失效的工具标签页。
    btn.textContent='已退出';
    document.title='Steam 降级工具已退出';
    closeAppTab();
  }
});

loadExistingList();loadCdns();detectSteam();
</script></body></html>'''

def _file_progress_priority(status):
    """活动文件优先，其次等待文件，最后显示暂停/失败和已完成文件。"""
    if status in ('下载中', '准备下载', '续传中'):
        return 0
    if status in ('等待中', '等待续传'):
        return 1
    if status == '已暂停':
        return 2
    if status == '下载失败':
        return 3
    if status == '已完成':
        return 4
    return 1


def request_app_shutdown(reason):
    """在独立线程中关闭 HTTP 服务，避免请求线程调用 shutdown 导致死锁。"""
    with app_shutdown_lock:
        if state.get('shutdown_requested'):
            return
        state['shutdown_requested'] = True
    log(reason)
    srv = state.get('app_server')
    if srv:
        threading.Thread(target=srv.shutdown, name='AppServerShutdown', daemon=True).start()


def app_idle_monitor():
    """网页心跳中断 60 秒且没有运行任务时，自动关闭工具。"""
    while not state.get('shutdown_requested'):
        time.sleep(1)
        last = state.get('last_browser_heartbeat')
        if last is None or (time.monotonic() - last) < APP_IDLE_TIMEOUT:
            continue
        with task_lock:
            busy = bool(state.get('downloading') or state.get('downgrading') or state.get('restart_pending'))
        if busy:
            # 正在下载、降级或切换任务时不退出；任务结束后继续检查心跳。
            continue
        request_app_shutdown('网页已关闭超过 60 秒，工具自动退出')
        return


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
        qs = self.path.split('?', 1)[1] if '?' in self.path else ''
        params = {k: values[-1] for k, values in parse_qs(qs, keep_blank_values=True).items()}
        if path == '/':
            body = HTML_PAGE.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == '/api/versions':
            # 每次用户点击都会刷新 GitHub 提交列表；成功的 Raw 清单信息复用缓存，失败项自动重试。
            versions = fetch_versions()
            self._json({'ok': not bool(state.get('versions_api_error')),
                        'error': state.get('versions_api_error', ''),
                        'versions': versions})
        elif path == '/api/github_proxy_probe':
            result = probe_github_proxies()
            self._json(result)
        elif path == '/api/github_proxy_mode':
            mode = params.get('mode', 'auto')
            if mode not in ('auto', 'direct') and mode not in MORETOOLS_PROXY_CANDIDATES:
                self._json({'ok': False, 'error': '无效的 GitHub 加速节点'})
                return
            state['github_proxy_mode'] = mode
            label = '自动选择最快节点' if mode == 'auto' else '直连 GitHub' if mode == 'direct' else (urlsplit(mode).hostname or mode)
            log(f'GitHub 获取方式：{label}')
            self._json({'ok': True, 'mode': mode})
        elif path == '/api/manifest':
            try:
                i = int(params.get('i', 0))
            except (TypeError, ValueError):
                self._json({'ok': False, 'error': '版本索引无效'})
                return
            versions = state.get('versions') or fetch_versions()
            if i < 0 or i >= len(versions):
                self._json({'ok': False, 'error': '版本不存在'})
                return
            result = fetch_manifest(versions[i]['sha'])
            self._json(result if result else {'ok': False, 'error': '下载清单失败'})
        elif path == '/api/existing':
            self._json({'dirs': scan_existing()})
        elif path == '/api/load_existing':
            ver = params.get('v', '')
            if not re.fullmatch(r'\d+', ver):
                self._json({'ok': False, 'error': '版本号无效'})
                return
            self._json(load_existing(ver))
        elif path == '/api/clean':
            ver = params.get('v', state.get('version', ''))
            self._json(clean_packages(ver))
        elif path == '/api/verify':
            with task_lock:
                if state.get('downloading') or state.get('downgrading') or state.get('restart_pending'):
                    self._json({'ok': False, 'error': '当前任务运行中，暂时不能单独预检'})
                    return
                entries = [dict(e) for e in state['entries']]
                pkg = get_pkg_dir()
            if not entries:
                self._json({'ok': False, 'error': '请先选择清单'})
                return
            vr = verify_packages(entries=entries, pkg_dir=pkg)
            self._json({'ok': vr['ok'], 'total': vr['total'], 'counts': vr['counts'],
                        'bad': vr['bad'][:30], 'dir': pkg})
        elif path == '/api/cdns':
            ranked = state.get('cdn_ranked') or []
            rank_map = {b: i + 1 for i, b in enumerate(ranked)}
            self._json({'list': [{'url': b, 'host': b.split('//')[1].split('/')[0],
                                  'rank': rank_map.get(b, 0)}
                                 for b in CDN_BASES],
                        'current': state.get('cdn_mode', 'auto')})
        elif path == '/api/set_cdn':
            mode = params.get('m', 'auto')
            if mode != 'auto' and mode not in CDN_BASES:
                self._json({'ok': False, 'error': '无效 CDN'})
                return
            state['cdn_mode'] = mode
            label = '竞速（最快节点）' if mode == 'auto' else mode.split('//')[1].split('/')[0]
            log(f'CDN 模式切换为: {label}')
            self._json({'ok': True, 'mode': mode})
        elif path == '/api/pause':
            with task_lock:
                if not state.get('downloading'):
                    self._json({'ok': False, 'error': '当前没有正在运行的下载任务'})
                    return
                state['paused'] = True
            log('暂停下载（断点已保留）')
            self._json({'ok': True})
        elif path == '/api/resume':
            with task_lock:
                if not state.get('downloading'):
                    self._json({'ok': False, 'error': '下载任务已结束，请重新点击开始下载'})
                    return
                state['paused'] = False
                state['dl_cancel'] = False
            log('继续下载')
            self._json({'ok': True})
        elif path == '/api/switch_cdn':
            mode = params.get('m', 'auto')
            if mode != 'auto' and mode not in CDN_BASES:
                self._json({'ok': False, 'error': '无效 CDN'})
                return
            with task_lock:
                if not state.get('downloading') or state.get('restart_pending'):
                    self._json({'ok': False, 'error': '当前没有可切换的下载任务，或切换已在进行'})
                    return
                state['cdn_mode'] = mode
                state['paused'] = False
                state['dl_cancel'] = True
                state['restart_pending'] = True
            log(f'切换 CDN 并重新下载（保留断点）: {mode}')

            def restart():
                while True:
                    with task_lock:
                        if not state.get('downloading'):
                            if state.get('downgrading') or not state.get('entries'):
                                state['restart_pending'] = False
                                return
                            state['dl_cancel'] = False
                            state['paused'] = False
                            state['downloading'] = True
                            state['restart_pending'] = False
                            break
                    time.sleep(0.2)
                do_download(_reserved=True)

            threading.Thread(target=restart, daemon=True).start()
            self._json({'ok': True})
        elif path == '/api/download':
            with task_lock:
                if state.get('downloading') or state.get('downgrading') or state.get('restart_pending'):
                    self._json({'ok': False, 'error': '已有任务正在运行'})
                    return
                if not state.get('entries'):
                    self._json({'ok': False, 'error': '请先选择清单'})
                    return
                state['paused'] = False
                state['dl_cancel'] = False
                state['downloading'] = True
            threading.Thread(target=do_download, kwargs={'_reserved': True}, daemon=True).start()
            self._json({'ok': True})
        elif path == '/api/progress':
            p = dict(state['progress'])
            p['running'] = state['downloading'] or state.get('restart_pending', False)
            p['paused'] = state.get('paused', False)
            p['cdn'] = state.get('cdn_mode', 'auto')
            # 统计 .part 断点总大小
            pkg = get_pkg_dir()
            part_size = sum(os.path.getsize(os.path.join(pkg, f))
                            for f in os.listdir(pkg)
                            if f.endswith('.part') or re.search(r'\.part\d+$', f)) if os.path.isdir(pkg) else 0
            p['part_mb'] = round(part_size / 1048576, 1)
            with file_progress_lock:
                files = [dict(item) for item in state.get('file_progress', {}).values()]
            # 固定按清单顺序显示，不按线程更新时间或完成时间重新排列。
            files.sort(key=lambda item: (_file_progress_priority(item.get('status', '')), item.get('order', 0)))
            p['files'] = files
            self._json(p)
        elif path == '/api/steam':
            self._json({'paths': find_steam_installs()})
        elif path == '/api/downgrade':
            d = params.get('dir', '').strip()
            if not d:
                ps = find_steam_installs()
                reg = [x for x in ps if x['source'] == '注册表']
                d = (reg[0] if reg else ps[0])['path'] if ps else ''
            if not d:
                self._json({'ok': False, 'msg': '未指定 Steam 路径，请在输入框填写'})
                return
            create_cfg = params.get('cfg', '1') != '0'
            with task_lock:
                if state.get('downloading') or state.get('downgrading') or state.get('restart_pending'):
                    self._json({'ok': False, 'msg': '已有下载或降级任务正在运行'})
                    return
                if not state.get('entries'):
                    self._json({'ok': False, 'msg': '请先选择有效清单'})
                    return
                state['downgrading'] = True
            threading.Thread(target=do_downgrade,
                             args=(d, create_cfg, True), daemon=True).start()
            self._json({'ok': True, 'msg': '已开始降级，请看日志'})
        elif path == '/api/log':
            self._json({'log': state['log'], 'seq': state.get('log_seq', 0)})
        else:
            self.send_error(404)

    def do_POST(self):
        path = self.path.split('?', 1)[0]
        if path == '/api/heartbeat':
            state['last_browser_heartbeat'] = time.monotonic()
            with task_lock:
                busy = bool(state.get('downloading') or state.get('downgrading') or state.get('restart_pending'))
            self._json({'ok': True, 'busy': busy, 'idle_timeout': APP_IDLE_TIMEOUT})
        elif path == '/api/exit':
            with task_lock:
                busy = bool(state.get('downloading') or state.get('downgrading') or state.get('restart_pending'))
            if busy:
                self._json({'ok': False, 'error': '下载或降级任务正在运行，暂时不能退出。'})
                return
            self._json({'ok': True, 'msg': '工具正在退出'})
            request_app_shutdown('用户通过网页退出按钮关闭工具')
        elif path == '/api/manifest_text':
            try:
                n = int(self.headers.get('Content-Length', 0))
                if n <= 0 or n > 5 * 1024 * 1024:
                    self._json({'ok': False, 'error': '清单文件为空或超过 5 MB'})
                    return
                raw = self.rfile.read(n)
                text = raw.decode('utf-8-sig', errors='strict')
            except Exception as ex:
                self._json({'ok': False, 'error': f'读取清单失败：{ex}'})
                return
            self._json(apply_manifest(text))
        elif path == '/api/clean_all':
            self._json(delete_all_manifest_folders())
        else:
            self.send_error(404)

def main():
    log('Steam 降级工具启动')
    log(f'GitHub 默认直连；用户主动启用加速时，快速检测 {len(MORETOOLS_PROXY_CANDIDATES)} 个候选节点')
    # 绑定端口 0 时由 Windows 自动分配真正空闲的端口。
    # 这样即使旧版本仍占用 18921，也不会继续打开旧界面。
    srv = ThreadingHTTPServer(('127.0.0.1', 0), AppHandler)
    state['app_server'] = srv
    # 从服务启动时开始计时，浏览器未成功打开时也不会遗留后台进程。
    state['last_browser_heartbeat'] = time.monotonic()
    threading.Thread(target=app_idle_monitor, name='AppIdleMonitor', daemon=True).start()
    actual_port = srv.server_address[1]
    url = f'http://127.0.0.1:{actual_port}/'
    log(f'本次界面端口: {actual_port}')
    log(f'界面地址: {url}')
    threading.Thread(target=lambda: (time.sleep(1), webbrowser.open(url)), daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        log('退出')
    finally:
        stop_cdn()
        srv.server_close()
        state['app_server'] = None
        log('网页服务已关闭，程序退出')

if __name__ == '__main__':
    main()
