# -*- coding: utf-8 -*-
"""
把 Steam 清单文件（steam_client_win64）转成 CDN 下载直链列表
用法：把清单文件拖到本脚本上，或运行后输入路径
输出：同目录下的 清单名_下载链接.txt
"""
import os
import re
import sys

CDNS = [
    "https://cdn.steamstatic.com/client/",
    "https://cdn.cloudflare.steamstatic.com/client/",
    "https://steamcdn-a.akamaihd.net/client/",
    "https://media.steampowered.com/client/",
]

def main():
    if len(sys.argv) > 1:
        path = sys.argv[1].strip('"')
    else:
        path = input("请输入清单文件路径: ").strip().strip('"')

    if not os.path.isfile(path):
        print("找不到文件:", path)
        return

    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    ver = re.search(r'"version"\s+"(\d+)"', content)
    ver = ver.group(1) if ver else "unknown"

    entries = []
    for m in re.finditer(r'"file"\s+"([^"]+)"', content):
        seg = content[m.start():m.start() + 600]
        size = re.search(r'"size"\s+"(\d+)"', seg)
        sha2 = re.search(r'"sha2"\s+"([^"]+)"', seg)
        entries.append((
            m.group(1),
            int(size.group(1)) if size else 0,
            sha2.group(1) if sha2 else "",
        ))

    out_path = os.path.splitext(path)[0] + "_下载链接.txt"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("Steam 客户端清单版本: %s\n" % ver)
        f.write("条目数: %d\n" % len(entries))
        f.write("=" * 70 + "\n\n")
        for name, size, sha2 in entries:
            f.write(CDNS[0] + name + "\n")
        f.write("\n\n=== 文件名 | 大小(字节) | SHA256（真实内容哈希）===\n")
        for name, size, sha2 in entries:
            f.write("%s | %d | %s\n" % (name, size, sha2))

    print("版本: %s, 条目: %d" % (ver, len(entries)))
    print("已生成:", out_path)
    print("\n示例（前 3 条）:")
    for name, size, sha2 in entries[:3]:
        print(" ", CDNS[0] + name)

if __name__ == "__main__":
    main()
