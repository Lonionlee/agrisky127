# -*- coding: utf-8 -*-
"""取 1991-2026 逐日序列，聚合为月值，算季节统计（气候态/min/max/最新年）。
   玉米积温已拆到 fetch_gdd.py（4/1–10/15 标准口径），这里不再重复计算。"""
import json, os, time, hashlib, urllib.request
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cacheM")
os.makedirs(CACHE, exist_ok=True)

REGIONS = [
    ("玉米", "美国玉米带·爱荷华", "美国", 42.0, -93.5),
    ("玉米", "中国东北·长春", "中国", 43.9, 125.3),
    ("玉米", "巴西·帕拉纳", "巴西", -24.5, -51.5),
    ("大豆", "巴西·马托格罗索", "巴西", -12.5, -55.8),
    ("大豆", "阿根廷·潘潘斯", "阿根廷", -33.0, -60.7),
    ("大豆", "美国·伊利诺伊", "美国", 40.0, -88.6),
    ("小麦", "乌克兰·赫尔松", "乌克兰", 46.6, 32.6),
    ("小麦", "俄罗斯·罗斯托夫", "俄罗斯", 47.2, 39.7),
    ("小麦", "美国·堪萨斯", "美国", 38.5, -98.4),
    ("小麦", "中国·石家庄", "中国", 38.0, 114.5),
    ("白糖", "巴西·圣保罗", "巴西", -21.5, -48.0),
    ("白糖", "印度·马哈拉施特拉", "印度", 18.5, 74.0),
    ("白糖", "泰国·那空沙旺", "泰国", 15.7, 100.1),
    ("棉花", "中国·新疆石河子", "中国", 44.3, 86.0),
    ("棉花", "美国·德州拉伯克", "美国", 33.6, -101.8),
    ("棕榈油", "印尼·廖内", "印尼", 0.5, 101.5),
    ("棕榈油", "马来·柔佛", "马来", 1.9, 103.3),
]

# 春玉米积温分区：省 / 部位 / 代表站 / lat / lon
CORN = [
    ("黑龙江", "东部", "佳木斯", 46.80, 130.32),
    ("黑龙江", "中部", "绥化", 46.65, 126.97),
    ("黑龙江", "西部", "齐齐哈尔", 47.35, 123.92),
    ("吉林", "东部", "敦化", 43.37, 128.23),
    ("吉林", "中部", "长春", 43.90, 125.30),
    ("吉林", "西部", "白城", 45.62, 122.84),
]

GROUP = {"美国": "北美", "巴西": "南美", "阿根廷": "南美", "乌克兰": "黑海", "俄罗斯": "黑海",
         "印度": "南亚", "泰国": "东南亚", "印尼": "东南亚", "马来": "东南亚", "中国": "中国"}

START, END = "1991-01-01", "2026-11-18"
VARS = "temperature_2m_mean,precipitation_sum,soil_moisture_0_to_7cm_mean,soil_moisture_7_to_28cm_mean"


def fetch(lat, lon):
    url = ("https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s"
           "&start_date=%s&end_date=%s&daily=%s&timezone=auto" % (lat, lon, START, END, VARS))
    key = os.path.join(CACHE, hashlib.md5(url.encode()).hexdigest() + ".json")
    if os.path.exists(key):
        return json.load(open(key))
    last = None
    for i in range(7):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read().decode())
            json.dump(d, open(key, "w"))
            time.sleep(8)
            return d
        except Exception as e:
            last = e
            time.sleep(20 + i * 20)
    raise last


def monthly(d):
    """-> {(y,m): [t_mean, p_sum, sm10_mean, sm20_mean, n]}"""
    day = d["daily"]
    dates = day["time"]
    T = day.get("temperature_2m_mean") or []
    P = day.get("precipitation_sum") or []
    S1 = day.get("soil_moisture_0_to_7cm_mean") or []
    S2 = day.get("soil_moisture_7_to_28cm_mean") or []
    buck = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0, 0, 0, 0])
    for i, ds in enumerate(dates):
        y, m = int(ds[:4]), int(ds[5:7])
        b = buck[(y, m)]
        t = T[i] if i < len(T) else None
        p = P[i] if i < len(P) else None
        a = S1[i] if i < len(S1) else None
        c = S2[i] if i < len(S2) else None
        if t is not None:
            b[0] += t; b[5] += 1
        if p is not None:
            b[1] += p; b[6] += 1
        if a is not None:
            b[2] += a; b[7] += 1
        if c is not None:
            b[3] += c
            b[4] += 1
    out = {}
    for k, b in buck.items():
        out[k] = [
            round(b[0] / b[5], 2) if b[5] else None,
            round(b[1], 1) if b[6] else None,
            round(b[2] / b[7], 4) if b[7] else None,
            round(b[3] / b[4], 4) if b[4] else None,
        ]
    return out


def stats(mo, idx, base=(1991, 2020), last_year=2026):
    """按自然月统计：气候态均值、最小、最大、最新年份值"""
    clim, mn, mx, last, cnt = [], [], [], [], []
    for m in range(1, 13):
        vs = [mo[(y, m)][idx] for y in range(base[0], base[1] + 1)
              if (y, m) in mo and mo[(y, m)][idx] is not None]
        clim.append(round(sum(vs) / len(vs), 2) if vs else None)
        mn.append(round(min(vs), 2) if vs else None)
        mx.append(round(max(vs), 2) if vs else None)
        cnt.append(len(vs))
        lv = mo.get((last_year, m), [None] * 4)[idx]
        last.append(round(lv, 2) if lv is not None else None)
    return {"clim": clim, "min": mn, "max": mx, "last": last, "n": cnt}


def gdd(d, base_temp=10.0):
    """4-10 月 ≥10℃ 积温，逐年；返回 {year: gdd}"""
    day = d["daily"]
    T = day.get("temperature_2m_mean") or []
    out = defaultdict(float)
    for i, ds in enumerate(day["time"]):
        m, dd = int(ds[5:7]), int(ds[8:10])
        if not ((m == 4) or (5 <= m <= 9) or (m == 10)):
            continue
        y = int(ds[:4])
        t = T[i] if i < len(T) else None
        if t is None:
            continue
        out[y] += max(0.0, t - base_temp)
    return {y: round(v) for y, v in out.items()}


def main():
    regions = {}
    for i, (crop, name, ctry, lat, lon) in enumerate(REGIONS):
        d = fetch(lat, lon)
        mo = monthly(d)
        regions[name] = {
            "crop": crop, "ctry": ctry, "grp": GROUP.get(ctry, "其他"),
            "t": stats(mo, 0), "p": stats(mo, 1),
            "sm10": stats(mo, 2), "sm20": stats(mo, 3),
        }
        print("  [%d/%d] %s  t2026-10=%s  sm10=%s" %
              (i + 1, len(REGIONS), name, mo.get((2026, 10), [None])[0],
               mo.get((2026, 10), [None] * 3)[2]), flush=True)

    out = {"built": END, "base": "1991-2020", "regions": regions}
    json.dump(out, open(os.path.join(HERE, "monthly.json"), "w"), ensure_ascii=False)
    print("regions", len(regions),
          "size", len(json.dumps(out, ensure_ascii=False)))


if __name__ == "__main__":
    main()
