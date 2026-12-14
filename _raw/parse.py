# -*- coding: utf-8 -*-
"""把各指数原始文件解析成面板数据：月度序列 + 1991-2020 气候态 + 判读统计。"""
import json, re, statistics as st, datetime

MON = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
       "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}

def series_block(vals):  # [[y,m,v]]
    return vals

def seasonal(ser, y_last=2026):
    """返回 气候态均值 / 标准差 / 逐月最小 / 逐月最大 / 最新年 / 上一年"""
    clim = [[] for _ in range(12)]
    for y, m, v in ser:
        if 1991 <= y <= 2020 and v is not None:
            clim[m - 1].append(v)
    cm = [round(st.mean(c), 2) if c else None for c in clim]
    cs = [round(st.pstdev(c), 2) if len(c) > 1 else None for c in clim]
    lo = [round(min(c), 2) if c else None for c in clim]
    hi = [round(max(c), 2) if c else None for c in clim]
    yl, yp = [None] * 12, [None] * 12
    for y, m, v in ser:
        if y == y_last: yl[m - 1] = v
        if y == y_last - 1: yp[m - 1] = v
    return cm, cs, lo, hi, yp, yl

# ---------------- PDO ----------------
pdo = []
for line in open("pdo.txt"):
    m = re.match(r"^\s*(\d{4})\s+(.*)$", line)
    if not m: continue
    y = int(m.group(1))
    toks = m.group(2).split()[:12]
    # PSL 新版首行是「起年 止年」两列，只有 1 个 token，跳过
    if len(toks) < 2 and toks and re.fullmatch(r"(19|20)\d{2}", toks[0]): continue
    for i, t in enumerate(toks):
        try: v = float(t)
        except ValueError: continue
        miss = abs(v) > 90 or abs(v + 9.999) < 1e-6 or abs(v - 99.99) < 1e-6
        pdo.append([y, i + 1, None if miss else round(v, 2)])
pdo = [x for x in pdo if x[2] is not None]

# ---------------- NAO ----------------
nao = []
for line in open("nao.txt"):
    m = re.match(r"^\s*(\d{4})\s+(.*)$", line)
    if not m: continue
    y = int(m.group(1))
    for i, t in enumerate(m.group(2).split()[:12]):
        nao.append([y, i + 1, round(float(t), 2)])

# ---------------- Niño3.4 周度 -> 月均 ----------------
wk = []
WK4 = []
for line in open("wksst.txt"):
    m = re.match(r"^\s*(\d{2})([A-Z]{3})(\d{4})\s+(.*)$", line)
    if not m: continue
    nums = [float(x) for x in re.findall(r"-?\d+\.\d", m.group(4))]
    if len(nums) < 8: continue
    wk.append((int(m.group(3)), MON[m.group(2)], nums[5]))
    WK4.append((int(m.group(3)), MON[m.group(2)], int(m.group(1)),
                nums[1], nums[3], nums[5], nums[7]))   # 1+2, 3, 3.4, 4 的绝对距平
buck = {}
for y, mo, v in wk: buck.setdefault((y, mo), []).append(v)
nino = [[y, mo, round(st.mean(v), 2)] for (y, mo), v in sorted(buck.items())]
weekly_recent = [round(v, 1) for _, _, v in wk[-12:]]

# ---------------- 四区周度绝对距平（近 52 周，含日期） ----------------
n4 = WK4[-52:]
N4W = {
    "days": ["%d-%02d-%02d" % (y, m, d) for y, m, d, *_ in n4],
    "r12": [a for *_, a, b, c, e in n4],
    "r3":  [b for *_, a, b, c, e in n4],
    "r34": [c for *_, a, b, c, e in n4],
    "r4":  [e for *_, a, b, c, e in n4],
    "week": "%d-%02d-%02d" % n4[-1][:3],
}
for k in ("r12", "r3", "r34", "r4"):
    v = N4W[k]
    N4W[k + "_chg4"] = round(v[-1] - v[-5], 1)
    N4W[k + "_chg12"] = round(v[-1] - v[-13], 1)

# ---------------- ONI / RONI（3 月滑动，按季中心月归到月） ----------------
SEAS = {"DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4, "AMJ": 5, "MJJ": 6,
        "JJA": 7, "JAS": 8, "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12}

def read_oni(path):
    out = []
    for line in open(path):
        p = line.split()
        if len(p) < 3 or p[0] not in SEAS: continue
        try: y = int(p[1])
        except: continue
        try: v = float(p[-1])
        except: continue
        out.append([y, SEAS[p[0]], round(v, 2)])
    return out

oni = read_oni("oni.txt")
roni = read_oni("roni.txt")

# ---------------- IOD DMI ----------------
# 主源：BoM 周值序列（2008 起，每周二随气候驱动简报更新），按月平均；
# 与 Niño3.4 周值口径一致，当月不完整周也照算。
# PSL HadISST 月值（dmi.txt，1870 起）只作兜底——该源头 2026-07 后停更，2026-06 起全是 -9999。
# 注意两套口径有系统差（分析场与基准期不同，2025 年负位相段能差 1℃），不能混接，只能整条切换。
iod = []
if __import__('os').path.exists("iod_bom.txt") and open("iod_bom.txt").read(200).strip():
    _bom = {}
    for line in open("iod_bom.txt"):
        p = line.split(',')
        if len(p) == 3:
            k = p[1].strip()
            try:
                v = float(p[2])
                key = (int(k[:4]), int(k[4:6]))
            except ValueError:
                continue
            _bom.setdefault(key, []).append(v)
    iod = [[y, m, round(st.mean(v), 2)] for (y, m), v in sorted(_bom.items())]
if not iod:
    for line in open("dmi.txt"):
        p = line.split()
        if len(p) == 13 and p[0].isdigit():
            y = int(p[0])
            for i, t in enumerate(p[1:]):
                v = float(t)
                if v > -900: iod.append([y, i + 1, round(v, 2)])

# ---------------- OHC 300m（三个经度带） ----------------
ohc_bands = {0: [], 1: [], 2: []}
ohc = []
for line in open("ohc.txt"):
    p = line.split()
    if len(p) == 5 and p[0].isdigit():
        y, m = int(p[0]), int(p[1])
        for j in range(3):
            v = float(p[2 + j])
            if v > -900:
                ohc_bands[j].append([y, m, round(v, 2)])
        ohc.append([y, m, round(float(p[4]), 2)])
ohc = [x for x in ohc if x[2] > -900]

# ---------------- 850hPa 信风指数（CPC，定宽 6 字符） ----------------
def read_fixed(path, missing=(-999.9, -999.0)):
    """CPC 定宽表：只取第一块（ORIGINAL），遇到空行/换块即停。"""
    out, started = [], False
    for line in open(path):
        head = line[:4].strip()
        if len(head) == 4 and head.isdigit():
            started = True
            y = int(head)
            for i in range(12):
                cell = line[4 + i * 6: 10 + i * 6].strip()
                if not cell:
                    continue
                try: v = float(cell)
                except ValueError: continue
                if any(abs(v - m) < 1e-6 for m in missing):
                    continue
                out.append([y, i + 1, round(v, 2)])
        elif started:
            break
    return out

wpac = read_fixed("wpac850.txt")
epac = read_fixed("epac850.txt")

# SOI：CPC 的 soi.3m 文件发布滞后（2026 年停在 8 月），但月值文件（soi）是及时的；
# 该文件分两块——先 ANOMALY 后 STANDARDIZED，与 soi.3m 口径一致的是第二块。
# 3m 口径就是 STANDARDIZED 月值的居中三个月平均（1990 年以来 440 个月全部核对吻合），
# 所以从月值自己补算，序列能多出两个月；月值文件缺失时退回 3m 原文件。
def _read_soi_m(path):
    lines = open(path).read().splitlines()
    yr = [i for i, l in enumerate(lines) if l.startswith('YEAR')]
    if len(yr) < 2:
        return []
    out, started = [], False
    for line in lines[yr[1] + 1:]:
        head = line[:4].strip()
        if len(head) == 4 and head.isdigit():
            started = True
            y = int(head)
            for i in range(12):
                cell = line[4 + i * 6:10 + i * 6].strip()
                if not cell:
                    continue
                try: v = float(cell)
                except ValueError: continue
                if abs(v + 999.9) < 1e-6:
                    continue
                out.append([y, i + 1, round(v, 2)])
        elif started:
            break
    return out

try:
    soi_m = _read_soi_m("soi_m.txt")
except FileNotFoundError:
    soi_m = []
if len(soi_m) > 24:
    _md = {(y, m): v for y, m, v in soi_m}
    def _kc(y, m):
        if m == 1:   return [(y - 1, 12), (y, 1), (y, 2)]
        if m == 12:  return [(y, 11), (y, 12), (y + 1, 1)]
        return [(y, m - 1), (y, m), (y, m + 1)]
    soi = [[y, m, round(sum(_md[k] for k in _kc(y, m)) / 3, 2)]
           for y, m, v in soi_m if all(k in _md for k in _kc(y, m))]
else:
    soi = read_fixed("soi3m.txt", missing=(-999.9,))

# Walker 合成：两区信风各自按 1991-2020 同月标准化后取平均
def zmap(ser):
    d = {}
    for m in range(1, 13):
        vs = [v for y, mm, v in ser if mm == m and 1991 <= y <= 2020]
        if len(vs) > 1:
            mu = st.mean(vs)
            sd = max(st.pstdev(vs), 1e-6)
            d[m] = (mu, sd)
    return d

zw, ze = zmap(wpac), zmap(epac)
wp_d = {(y, m): v for y, m, v in wpac}
ep_d = {(y, m): v for y, m, v in epac}
walker = []
for (y, m) in sorted(set(wp_d) & set(ep_d)):
    if m not in zw or m not in ze:
        continue
    walker.append([y, m, round(((wp_d[(y, m)] - zw[m][0]) / zw[m][1]
                                + (ep_d[(y, m)] - ze[m][0]) / ze[m][1]) / 2, 2)])

# ---------------- 打包 ----------------
def pack(ser, color, name, sub, unit, src, note=""):
    if not ser: return None
    ser.sort(key=lambda x: (x[0], x[1]))
    cm, cs, lo, hi, yp, yl = seasonal(ser)
    long_ser = [x for x in ser if x[0] >= 2006 and x[2] is not None]
    return {
        "name": name, "sub": sub, "unit": unit, "src": src, "note": note, "color": color,
        "clim": cm, "std": cs, "lo": lo, "hi": hi,
        "y_prev": yp, "y_last": yl, "last_year": 2026,
        "line": [[f"{y}-{m:02d}", v] for y, m, v in long_ser],
        "y0": long_ser[0][0] if long_ser else 2006,
        "latest": [f"{ser[-1][0]}-{ser[-1][1]:02d}", ser[-1][2]],
        "prev": ser[-2][2],
        "mean3": round(st.mean([v for _, _, v in ser[-3:]]), 2),
    }

OC = {
    "nino": pack(nino, "#8f2f24", "Niño3.4", "赤道中东太平洋 · 周度距平的月均值", "℃", "NOAA/CPC 周度 ERSSTv5", "周值取月内平均"),
    "oni":  pack(oni,  "#8f2f24", "ONI", "海温距平 3 个月滑动 · 官方判据", "℃", "NOAA/CPC", "季中心月归档，滞后约 1 个月"),
    "pdo":  pack(pdo,  "#2b5f86", "PDO", "太平洋年代际振荡 · 月度", "", "NOAA/NCEI ERSSTv6", "99.99 为缺测，已剔除"),
    "nao":  pack(nao,  "#94611a", "NAO", "北大西洋涛动 · 月度", "", "NOAA/CPC", "正位相≠偏暖，仅为环流型"),
    "iod":  pack(iod,  "#6d5b72", "IOD DMI", "印度洋偶极子 · BoM 周值月均", "℃", "BoM 澳大利亚气象局（2008 起）", "周值按月平均，含当月不完整周；±0.4 为正/负偶极子阈值"),
    "n4w":  N4W,
    "ohc":  pack(ohc,  "#1c4e73", "OHC 300m", "赤道太平洋上层热含量距平", "℃", "NOAA/CPC 次表层分析", "180°W–100°W，5°S–5°N"),
}

S = {}
# ---------------- 环流：信风 / Walker / SOI ----------------
CIRC = {
    "wpac": pack(wpac, "#2b5f86", "西太信风", "5°S–5°N · 135°E–180°", "m/s", "NOAA/CPC 850hPa",
                 "正值＝东风偏强"),
    "epac": pack(epac, "#94611a", "东太信风", "5°S–5°N · 135°W–120°W", "m/s", "NOAA/CPC 850hPa",
                 "正值＝东风偏强"),
    "walker": pack(walker, "#6d5b72", "Walker 环流", "两区信风按同月标准化的合成 · σ",
                   "σ", "由 CPC 两区信风计算", "正＝环流偏强，负＝塌陷"),
    "soi": pack(soi, "#1c4e73", "SOI", "南方涛动指数 · 塔希提减达尔文气压", "", "NOAA/PSL",
                "负值对应厄尔尼诺"),
}

# ---------------- 海洋热含量：三条经度带 ----------------
BAND = [("130°E–80°W", "全赤道太平洋", "#1c4e73"),
        ("160°E–80°W", "中东太平洋", "#1c4e73"),
        ("180°–100°W", "Niño 核心区", "#8f2f24")]
bands = []
for j, (lab, sub, col) in enumerate(BAND):
    ser = sorted(ohc_bands[j])
    long_ser = [[f"{y}-{m:02d}", v] for y, m, v in ser if y >= 2006]
    bands.append({
        "name": lab, "sub": sub, "color": col,
        "line": long_ser,
        "latest": [f"{ser[-1][0]}-{ser[-1][1]:02d}", ser[-1][2]],
        "mean12": round(st.mean([v for _, _, v in ser[-12:]]), 2),
    })

# OHC 领先海温多久：滞后相关（OHC 领先 Niño3.4 k 个月）
oh_d = {(y, m): v for y, m, v in ohc}
ni_d = {(y, m): v for y, m, v in nino}
def corr(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sx = sum((a - mx) ** 2 for a in xs) ** .5
    sy = sum((b - my) ** 2 for b in ys) ** .5
    if sx == 0 or sy == 0: return 0
    return sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / (sx * sy)

lag = []
for k in range(0, 10):
    xs, ys = [], []
    for (y, m), v in oh_d.items():
        yy, mm = y + (m - 1 + k) // 12, (m - 1 + k) % 12 + 1
        if (yy, mm) in ni_d:
            xs.append(v); ys.append(ni_d[(yy, mm)])
    if len(xs) > 60:
        lag.append([k, round(corr(xs, ys), 2)])
best = max(lag, key=lambda x: x[1]) if lag else [0, 0]

HEAT = {"bands": bands, "lag": lag, "best_lag": best[0], "best_r": best[1],
        "corr0": lag[0][1] if lag else None,
        "end": bands[0]["latest"][0]}

# Niño3.4
hi = 0
for y, mo, v in reversed(wk):
    if v >= 2.0: hi += 1
    else: break
S["nino"] = {"weeks_above2": hi, "last8_min": min(weekly_recent[-8:]), "last8_max": max(weekly_recent[-8:]),
             "latest": nino[-1][2], "prev": nino[-2][2], "peak": max(v for y, m, v in nino if y >= 2025),
             "weekly_recent": weekly_recent}
# PDO
neg = 0
for y, m, v in reversed(pdo):
    if v < 0: neg += 1
    else: break
S["pdo"] = {"neg_months": neg, "latest": pdo[-1][2], "prev": pdo[-2][2],
            "mean12": round(st.mean([v for _, _, v in pdo[-12:]]), 2),
            "min24": min(v for _, _, v in pdo[-24:])}
S["oni"] = {"latest": oni[-1][2], "prev": oni[-2][2], "prev3": oni[-4][2]}
S["roni"] = {"latest": roni[-1][2], "prev": roni[-2][2]}
S["nao"] = {"latest": nao[-1][2], "prev": nao[-2][2], "mean3": round(st.mean([v for _, _, v in nao[-3:]]), 2),
            "aug": [v for y, m, v in nao if y == 2026 and m == 8][0]}
S["iod"] = {"latest": iod[-1][2], "prev": iod[-2][2], "end": f"{iod[-1][0]}-{iod[-1][1]:02d}"}
S["ohc"] = {"latest": ohc[-1][2], "prev": ohc[-2][2], "prev3": ohc[-4][2],
            "mean12": round(st.mean([v for _, _, v in ohc[-12:]]), 2)}

# 环流统计
S["wpac"] = {"latest": wpac[-1][2], "prev": wpac[-2][2], "mean12": round(st.mean([v for _, _, v in wpac[-12:]]), 2),
             "clim": round(st.mean([v for y, m, v in wpac if 1991 <= y <= 2020 and m == wpac[-1][1]]), 2)}
S["epac"] = {"latest": epac[-1][2], "prev": epac[-2][2], "mean12": round(st.mean([v for _, _, v in epac[-12:]]), 2),
             "clim": round(st.mean([v for y, m, v in epac if 1991 <= y <= 2020 and m == epac[-1][1]]), 2)}
S["walker"] = {"latest": walker[-1][2], "prev": walker[-2][2],
               "mean12": round(st.mean([v for _, _, v in walker[-12:]]), 2),
               "low12": round(min(v for _, _, v in walker[-12:]), 2),
               "neg_months": sum(1 for _, _, v in walker[-12:] if v < 0)}
S["soi"] = {"latest": soi[-1][2], "prev": soi[-2][2],
            "mean3": round(st.mean([v for _, _, v in soi[-3:]]), 2),
            "end": f"{soi[-1][0]}-{soi[-1][1]:02d}",
            "pos_months": sum(1 for _, _, v in soi[-12:] if v > 0)}
S["heat"] = {"b0": bands[0]["latest"][1], "b1": bands[1]["latest"][1], "b2": bands[2]["latest"][1],
             "spread": round(bands[2]["latest"][1] - bands[0]["latest"][1], 2)}


# ENSO 强度分级（按 ONI 阈值）
def level(v):
    a = abs(v)
    if a < 0.5: return "中性"
    if a < 1.0: return "弱" + ("厄尔尼诺" if v > 0 else "拉尼娜")
    if a < 1.5: return "中等" + ("厄尔尼诺" if v > 0 else "拉尼娜")
    if a < 2.0: return "强" + ("厄尔尼诺" if v > 0 else "拉尼娜")
    return "超强" + ("厄尔尼诺" if v > 0 else "拉尼娜")
S["level"] = level(S["oni"]["latest"])
S["level_roni"] = level(S["roni"]["latest"])

# NAO 摆动（用近 60 月标准差）
nao_std = st.pstdev([v for _, _, v in nao[-60:]])
S["nao"]["swing"] = round(abs(S["nao"]["latest"] - S["nao"]["aug"]) / nao_std, 1)

# ---------------- 农业 ----------------
ag = json.load(open("agri.json"))
regs = ag["regions"]
order = {"高": 0, "中高": 1, "中": 2, "低": 3}
regs.sort(key=lambda r: (order[r["risk"]], -(r["score"] or 0), r["crop"]))
cnt = {}
for r in regs: cnt[r["risk"]] = cnt.get(r["risk"], 0) + 1

by_crop = {}
for r in regs:
    c = by_crop.setdefault(r["crop"], {"n": 0, "score": 0, "risks": [], "flags": []})
    c["n"] += 1; c["score"] += r["score"]; c["risks"].append(r["risk"])
    c["flags"] += r["flags"]
for c in by_crop.values():
    c["avg"] = round(c["score"] / c["n"], 1)
    top = max(c["risks"], key=lambda x: -order[x])
    c["worst"] = top

# 未来 14 天展望：按区域分组
GROUP = {"美国": "北美", "巴西": "南美", "阿根廷": "南美", "乌克兰": "黑海", "俄罗斯": "黑海",
         "印度": "南亚", "泰国": "东南亚", "印尼": "东南亚", "马来": "东南亚", "中国": "中国"}
for r in regs:
    r["group"] = GROUP.get(r["ctry"], "其他")

out = {
    "meta": {
        "built": datetime.date.today().isoformat(),
        "nino_end": OC["nino"]["latest"][0], "oni_end": OC["oni"]["latest"][0],
        "pdo_end": OC["pdo"]["latest"][0], "nao_end": OC["nao"]["latest"][0],
        "iod_end": OC["iod"]["latest"][0], "ohc_end": OC["ohc"]["latest"][0],
        "wap_end": CIRC["wpac"]["latest"][0], "soi_end": CIRC["soi"]["latest"][0],
        "heat_end": HEAT["end"],
        "obs_end": regs[0]["obs_end"], "fcst_end": regs[0]["fcst_end"],
        "n_region": len(regs),
    },
    "ocean": OC,
    "circ": CIRC,
    "heat": HEAT,
    "stats": S,
    "agri": {"regions": regs, "count": cnt, "by_crop": by_crop},
}
json.dump(out, open("panel.json", "w"), ensure_ascii=False)
print("indices:", {k: (v.get("latest") if isinstance(v, dict) else None) for k, v in OC.items()})
print("level:", S["level"], "| roni level:", S["level_roni"])
print("agri count:", cnt, "| n =", len(regs))
for c, v in by_crop.items():
    print("  %-4s n=%d avg=%.1f worst=%s" % (c, v["n"], v["avg"], v["worst"]))
print("size", len(json.dumps(out, ensure_ascii=False)))
