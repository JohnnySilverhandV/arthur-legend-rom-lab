#!/usr/bin/env python3
"""亚瑟传说超爽版 v3 - 可移植构建脚本（纯标准库）

用法：
    python build_v3.py /path/to/original.md
    python build_v3.py /path/to/original.md --out-dir ./out

输入：用户自行合法持有的原版 ROM（2,097,152 B，MD5 见 ORIG_MD5）。
输出：out/arthur-legend-v3.bin + out/arthur-legend-v3.ips。

合规：本脚本不含 ROM 本体、不含下载地址；只对调用者提供的本地文件做差量改造。
自证：校验原版 MD5/长度、成品 MD5、白名单边界，并把生成的 IPS 回打原版做逐字节比对。
"""
import argparse
import hashlib
import sys
from pathlib import Path

ROM_SIZE = 2_097_152
ORIG_MD5 = "b075cc0c808403f800f722e68bbdfca2"
OUT_MD5 = "d1565e759b7d5bba9e99bc7f8bdb99a8"
EXP_TABLES = (0x123B48, 0x123D46, 0x123EE2, 0x124072)


def u16(data, off):
    return int.from_bytes(data[off:off + 2], "big")


def put16(data, off, val):
    data[off:off + 2] = int(val).to_bytes(2, "big")


def put32(data, off, val):
    data[off:off + 4] = int(val).to_bytes(4, "big")


def clamp(val, lo=1, hi=9999):
    return max(lo, min(hi, int(val)))


def build(rom):
    """从原版字节流重建 v3。所有写入均在副本上完成，输入只读。"""
    if len(rom) != ROM_SIZE:
        raise ValueError("原版长度应为 2,097,152 B，实际 %d B" % len(rom))
    md5 = hashlib.md5(rom).hexdigest()
    if md5 != ORIG_MD5:
        raise ValueError("原版 MD5 不匹配：%s（期望 %s）" % (md5, ORIG_MD5))

    data = bytearray(rom)

    # 1) 初始金币：move.l #$C8,$FFE77C 的立即数 200 -> 2000
    put32(data, 0x181E, 2000)

    # 2) 5 角色初始属性表：0x1411E，每人 0x28
    for role in range(5):
        base = 0x1411E + role * 0x28
        for off in (0x0C, 0x0E):  # HP 上限 / 当前 HP
            put16(data, base + off, clamp(round(u16(data, base + off) * 3 + 200)))
        for off in (0x10, 0x12):  # MP 上限 / 当前 MP
            put16(data, base + off, clamp(round(u16(data, base + off) * 3 + 100)))
        put16(data, base + 0x14, clamp(round(u16(data, base + 0x14) * 3 + 100)))  # 腕力
        put16(data, base + 0x16, clamp(round(u16(data, base + 0x16) * 3 + 80)))   # 防御
        put16(data, base + 0x18, clamp(round(u16(data, base + 0x18) * 3 + 50)))   # 速度
        put16(data, base + 0x20, clamp(round(u16(data, base + 0x20) * 4 + 100)))  # 魔力
        put16(data, base + 0x24, clamp(round(u16(data, base + 0x24) / 10)))       # 战后升级标志

    # 3) v1 遗留：$FBE3C 剧本模板成长表（非战斗升级生效表，已知未验证，保留原方案）
    #    col0 的 Lv2~Lv8 固定为 2,4,6,8,10,12,14
    for i, val in enumerate((2, 4, 6, 8, 10, 12, 14)):
        put16(data, 0xFBE3E + i * 2, val)
    #    col1~col6 每组 8 级，按既定公式放大
    for base, mul, add in (
        (0xFBE4C, 3, 200),  # HP
        (0xFBE5C, 3, 100),  # MP
        (0xFBE6C, 3, 100),  # 腕力
        (0xFBE7C, 4, 100),  # 魔力
        (0xFBE8C, 3, 80),   # 防御
        (0xFBE9C, 3, 50),   # 速度
    ):
        for i in range(8):
            off = base + i * 2
            put16(data, off, clamp(round(u16(data, off) * mul + add)))

    # 4) 真正的战斗升级经验阈值表：4 张，前 16 级统一为 2,4,...,32
    for base in EXP_TABLES:
        for i in range(16):
            put16(data, base + i * 2, 2 + i * 2)

    return bytes(data)


def make_ips(orig, patched):
    """生成 IPS32；相邻 <=64B 的差异合并，回打验证由调用方负责。"""
    diff = [i for i in range(len(orig)) if orig[i] != patched[i]]
    runs = []
    for x in diff:
        if runs and x - runs[-1][1] <= 64:
            runs[-1][1] = x
        else:
            runs.append([x, x])

    ips = bytearray(b"IPS32")
    for lo, hi in runs:
        new = patched[lo:hi + 1]
        while new and new[-1] == orig[lo + len(new) - 1]:
            new = new[:-1]
            hi -= 1
        if not new:
            continue
        if lo >= 0x1000000 or len(new) > 0xFFFF:
            raise ValueError("差异超出 IPS32 容量")
        ips += lo.to_bytes(3, "big")
        ips += len(new).to_bytes(2, "big")
        ips += new
    ips += b"EOF"
    return bytes(ips)


def apply_ips(rom, ips):
    """IPS 回打（支持 RLE），用于自证。"""
    if ips[:5] != b"IPS32":
        raise ValueError("不是 IPS32 格式")
    out = bytearray(rom)
    p = 5
    while p < len(ips):
        if ips[p:p + 3] == b"EOF":
            break
        off = int.from_bytes(ips[p:p + 3], "big")
        size = int.from_bytes(ips[p + 3:p + 5], "big")
        p += 5
        if size == 0:
            rlen = int.from_bytes(ips[p:p + 2], "big")
            val = ips[p + 2]
            p += 3
            out[off:off + rlen] = bytes([val]) * rlen
        else:
            out[off:off + size] = ips[p:p + size]
            p += size
    return bytes(out)


def verify(orig, patched, ips):
    """交付验证清单：长度 / 白名单 / MD5 / IPS 回打。"""
    if len(patched) != len(orig):
        raise AssertionError("成品长度变化")
    md5 = hashlib.md5(patched).hexdigest()
    if md5 != OUT_MD5:
        raise AssertionError("成品 MD5 不匹配：%s（期望 %s）" % (md5, OUT_MD5))

    diff = [i for i in range(len(orig)) if orig[i] != patched[i]]
    confirmed = set(range(0x181E, 0x1822))
    for role in range(5):
        base = 0x1411E + role * 0x28
        confirmed |= set(range(base + 0x0C, base + 0x26))
    for base in EXP_TABLES:
        confirmed |= set(range(base, base + 32))
    legacy = set(range(0xFBE3E, 0xFBEAC))
    outside = [x for x in diff if x not in confirmed and x not in legacy]
    legacy_hit = [x for x in diff if x in legacy]
    if outside:
        raise AssertionError("白名单外改动：%s" % outside[:10])
    if len(legacy_hit) != 89:
        raise AssertionError("遗留区差异应为 89B，实际 %dB" % len(legacy_hit))

    restored = apply_ips(orig, ips)
    if restored != patched:
        raise AssertionError("IPS 回打与成品不一致")
    return len(diff), len(legacy_hit)


def main():
    ap = argparse.ArgumentParser(description="从合法原版 ROM 重建亚瑟传说超爽版 v3")
    ap.add_argument("rom", type=Path, help="原版 ROM 路径（.md/.bin 均可）")
    ap.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent / "out",
                    help="输出目录（默认脚本同级 out/）")
    args = ap.parse_args()

    if not args.rom.is_file():
        ap.error("找不到原版 ROM：%s" % args.rom)
    orig = args.rom.read_bytes()
    patched = build(orig)
    ips = make_ips(orig, patched)
    diff_n, legacy_n = verify(orig, patched, ips)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    bin_path = args.out_dir / "arthur-legend-v3.bin"
    ips_path = args.out_dir / "arthur-legend-v3.ips"
    bin_path.write_bytes(patched)
    ips_path.write_bytes(ips)

    print("原版 MD5 :", ORIG_MD5)
    print("成品 MD5 :", OUT_MD5)
    print("长度     :", len(patched), "B（不变）")
    print("差异     :", diff_n, "B = 确认靶子", diff_n - legacy_n, "B + 已知遗留", legacy_n, "B")
    print("IPS      :", len(ips), "B，回打逐字节 0 差异")
    print("已写出   :", bin_path)
    print("已写出   :", ips_path)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, AssertionError) as exc:
        print("构建失败：%s" % exc, file=sys.stderr)
        sys.exit(1)
