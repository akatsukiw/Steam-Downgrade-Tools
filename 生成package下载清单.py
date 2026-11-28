# -*- coding: utf-8 -*-
"""
从 Steam 清单生成「放进 package 目录、让 Steam 自己更新用」的下载清单
- 17 个 zipvz 字段（Steam 更新的标准格式）
- 3 个没有 vz 的包，用 file 字段的原始 zip
- 输出：xxx_package下载清单.txt（含 CDN 直链 + 文件名 + 真实校验值）
"""
import os
import re
import sys

CDN = "https://cdn.steamstatic.com/client/"

def main():
    path = sys.argv[1].strip('"') if len(sys.argv) > 1 else input("请输入清单文件路径: ").strip().strip('"')
    if not os.path.isfile(path):
        print("找不到文件:", path)
        return

    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    ver = re.search(r'"version"\s+"(\d+)"', content)
    ver = ver.group(1) if ver else "unknown"

    # 用相邻 "file" 字段的位置作边界，避免跨条目取到别人的 zipvz
    matches = list(re.finditer(r'"file"\s+"([^"]+)"', content))
    poses = [m.start() for m in matches]
    entries = []
    for i, m in enumerate(matches):
        end = poses[i + 1] if i + 1 < len(poses) else len(content)
        seg = content[m.start():end]
        vz = re.search(r'"zipvz"\s+"([^"]+)"', seg)
        if vz:
            shavz = re.search(r'"sha2vz"\s+"([^"]+)"', seg)
            entries.append((vz.group(1), shavz.group(1) if shavz else ""))
        else:
            sha = re.search(r'"sha2"\s+"([^"]+)"', seg)
            entries.append((m.group(1), sha.group(1) if sha else ""))

    out_path = os.path.splitext(path)[0] + "_package下载清单.txt"
    n_vz = sum(1 for name, _ in entries if ".zip.vz." in name)
    n_zip = len(entries) - n_vz
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("Steam 版本 %s —— 放进 package 目录用的文件清单\n" % ver)
        f.write("共 %d 个：%d 个 zipvz + %d 个无vz的原始zip\n" % (len(entries), n_vz, n_zip))
        f.write("=" * 78 + "\n\n")
        f.write("【下载直链】\n")
        for name, _ in entries:
            f.write(CDN + name + "\n")
        f.write("\n【文件名 | 真实 SHA256（下载后校验用）】\n")
        for name, sha in entries:
            f.write("%s | %s\n" % (name, sha))
        f.write("\n【操作步骤】\n")
        f.write("1. 清空 Steam\\package 目录\n")
        f.write("2. 下载上面 %d 个文件并放进 package 目录\n" % len(entries))
        f.write("3. 把清单文件改名为 steam_client_win64.manifest 也放进 package\n")
        f.write("4. 启动 Steam，在 Extracting package 阶段按取消\n")
        f.write("5. 删除 package\\tmp\n")
        f.write("6. 再启动 Steam，写 steam.cfg 防更新\n")

    print("版本 %s，生成 %d 个 package 文件（%d vz + %d zip）" % (ver, len(entries), n_vz, n_zip))
    print("已生成:", out_path)

if __name__ == "__main__":
    main()
