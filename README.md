# arthur-legend-rom-lab · 亚瑟传说超爽版

把世嘉 MD《帝国皇朝 - 亚瑟传说》改成**高属性、快升级、开局 2000G** 的爽版：纯差量改造，原 ROM 一个字节不动，成品经模拟器上机实测通过。

> 📦 差量补丁下载：Gitee Releases(https://gitee.com/johnny-silver-hand123/arthur-legend-rom-lab/releases) ｜ GitHub Releases(https://github.com/JohnnySilverhandV/arthur-legend-rom-lab/releases)

## 源码仓库

| 平台 | 地址 |
|---|---|
| Gitee（国内直连） | https://gitee.com/johnny-silver-hand123/arthur-legend-rom-lab |
| GitHub | https://github.com/JohnnySilverhandV/arthur-legend-rom-lab |

---

## 🆕 更新日志

### v1.0.0 — 真经验表定位，上机通过（2026-12-10）

- 初始金币 200 → **2000G**；
- 5 名角色基础属性强化：HP / MP / 腕力 / 防御 / 速度 / 魔力；
- 锁定战斗升级真正读取的 **4 张经验阈值表**，前 16 级统一压到 `2,4,6,…,32`；
- 交付差量 IPS（464B / 7 记录），回打原版逐字节 0 差异；
- 新增可移植构建脚本 `build_v3.py`，一条命令重建成品与补丁。

---

## ✨ 功能

| 项目 | 效果 |
|---|---|
| 初始金币 | 200 → 2000G |
| 全角色属性 | 主角、新手村同伴、后期加入者一并强化 |
| 升级速度 | 4 张真经验表前 16 级压到 2~32；一把 4 经验时，Lv2 / Lv3 一场即升 |
| 数值安全 | 字段 clamp 1~9999，文件长度不变，无越界 |
| 可复现 | 原版 MD5、成品 MD5、白名单、IPS 回打四重断言 |

## 🚀 使用

### 方式一：直接打 IPS（推荐）

1. 自备合法持有的原版 ROM：**2,097,152 B，MD5 `b075cc0c808403f800f722e68bbdfca2`**；
2. 从 Releases 下载 `arthur-legend-v1.0.0.ips`；
3. 用你常用的 IPS 补丁工具打到原版；
4. 载入成品，开新游戏。

### 方式二：用脚本重建

环境：Python 3.9+，纯标准库，无第三方依赖。

```bash
python build_v3.py "/path/to/original.md"
```

输出到脚本同级 `out/`：

- `arthur-legend-v3.bin` — 免补丁成品；
- `arthur-legend-v3.ips` — 差量补丁。

脚本会校验原版 MD5 / 长度、成品 MD5、白名单边界，并自动回打 IPS 验证。

## 🛠 技术要点

- 角色初始表 `0x1411E`：5 人 × `0x28`，启动与入队例程共用；
- 战斗升级写入点 `0x123802`：`move.w (a3,d0.w),$24(a1)`；
- 4 张真经验表：`0x123B48` / `0x123D46` / `0x123EE2` / `0x124072`；
- `0xFBE3C` 是剧情脚本模板成长表，**不是战斗升级表**——这是前两版改错表的根因。

### 已知限制

- v3 仍含 **89B** v1 误改表遗留（`$FBE3F-$FBEAB`），上机未发现异常，但未经生效验证；本版保留，未擅自改动已验证通过的成品。
- 「移动步数 / 攻击次数」在传统回合 RPG 中无独立字段，未做。

## 📄 License

MIT © 2026 JohnnySilverhandV

> ⚖️ 本项目不含 ROM 本体。补丁与工具仅供已合法持有原版卡带者自用；请勿分发受版权保护的游戏文件。
