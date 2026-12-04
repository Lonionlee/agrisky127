# -*- coding: utf-8 -*-
"""NASA POWER 月度序列（1991-2026）+ 东北春玉米六分区 4-10 月积温。
   POWER 月度接口：T2M(℃)、PRECTOTCORR(mm/day)、GWETTOP(表层 0-5cm 饱和度)、GWETROOT(根区 0-100cm)"""
import json, os, time, urllib.request
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cacheP")
os.makedirs(CACHE, exist_ok=True)

REGIONS = [
    ("玉米", "美国玉米带·爱荷华", "美国", 42.0, -93.5),
    ("玉米", "中国东北·长春", "中国", 43.9, 125.3),
    ("玉米", "巴西·帕拉纳", "巴西", -24.5, -51.5),
    ("大豆", "巴西·马托格罗索", "巴西", -12.5, -55.8),
    ("大豆", "阿根廷·潘帕斯", "阿根廷", -33.0, -60.7),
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

DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def get(url, tag):
    key = os.path.join(CACHE, tag + ".json")
    if os.path.exists(key):
        return json.load(open(key))
    last = None
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read().decode())
            json.dump(d, open(key, "w"))
            time.sleep(1.8)
            return d
        except Exception as e:
            last = e
            time.sleep(5 + i * 6)
    raise last


def monthly(lat, lon, tag):
    url = ("https://power.larc.nasa.gov/api/temporal/monthly/point?parameters="
           "T2M,PRECTOTCORR,GWETTOP,GWETROOT&community=AG&longitude=%s&latitude=%s"
           "&start=1991&end=2026&format=JSON" % (lon, lat))
    p = get(url, tag)["properties"]["parameter"]
    out = {}
    for k, v in p["T2M"].items():
        if k == "fill_value":
            continue
        y, m = int(k[:4]), int(k[4:6])
        if m > 12:      # 年度合计行
            continue
        t = p["T2M"].get(k)
        pr = p["PRECTOTCORR"].get(k)
        a = p["GWETTOP"].get(k)
        b = p["GWETROOT"].get(k)
        ok = lambda x: x is not None and x > -900
        out[(y, m)] = [
            round(t, 2) if ok(t) else None,
            round(pr * DAYS[m - 1], 1) if ok(pr) else None,   # mm/day -> mm/月
            round(a * 100, 1) if ok(a) else None,             # 饱和度 -> %
            round(b * 100, 1) if ok(b) else None,
        ]
    return out


def stats(mo, idx, last_year=2026):
    clim, mn, mx, last = [], [], [], []
    for m in range(1, 13):
        vs = [mo[(y, m)][idx] for y in range(1991, 2021)
              if (y, m) in mo and mo[(y, m)][idx] is not None]
        clim.append(round(sum(vs) / len(vs), 1) if vs else None)
        mn.append(round(min(vs), 1) if vs else None)
        mx.append(round(max(vs), 1) if vs else None)
        lv = mo.get((last_year, m), [None] * 4)[idx]
        last.append(round(lv, 1) if lv is not None else None)
    return {"clim": clim, "min": mn, "max": mx, "last": last}


def gdd_daily(lat, lon, tag):
    url = ("https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M&community=AG"
           "&longitude=%s&latitude=%s&start=19910101&end=20261118&format=JSON" % (lon, lat))
    p = get(url, tag)["properties"]["parameter"]["T2M"]
    acc = defaultdict(float)
    for k, t in p.items():
        if k == "fill_value" or t is None or t < -900:
            continue
        y, m = int(k[:4]), int(k[4:6])
        if 4 <= m <= 10:
            acc[y] += max(0.0, t - 10.0)
    return {y: round(v) for y, v in acc.items()}


def main():
    regions = {}
    for i, (crop, name, ctry, lat, lon) in enumerate(REGIONS):
        tag = "m_%s_%s" % (round(lat, 2), round(lon, 2))
        mo = monthly(lat, lon, tag)
        regions[name] = {
            "crop": crop, "ctry": ctry, "grp": GROUP.get(ctry, "其他"),
            "t": stats(mo, 0), "p": stats(mo, 1),
            "sm10": stats(mo, 2), "sm20": stats(mo, 3),
        }
        print("  [%d/%d] %-18s 10月: T=%s P=%s SMtop=%s SMroot=%s" % (
            i + 1, len(REGIONS), name,
            mo.get((2026, 10), [None] * 4)[0], mo.get((2026, 10), [None] * 4)[1],
            mo.get((2026, 10), [None] * 4)[2], mo.get((2026, 10), [None] * 4)[3]), flush=True)

    corn = []
    for prov, part, stn, lat, lon in CORN:
        tag = "d_%s_%s" % (round(lat, 2), round(lon, 2))
        g = gdd_daily(lat, lon, tag)
        series = [[y, g[y]] for y in sorted(g) if 1991 <= y <= 2026 and y in g]
        base = [g[y] for y in range(1991, 2021) if y in g]
        mean = round(sum(base) / len(base))
        sd = (sum((v - mean) ** 2 for v in base) / len(base)) ** 0.5
        corn.append({
            "prov": prov, "part": part, "stn": stn, "series": series,
            "clim": mean, "min": round(min(base)), "max": round(max(base)),
            "sd": round(sd), "now": g.get(2026),
            "anom": round((g.get(2026) or 0) - mean),
        })
        print("  corn %s%s %s: 2026=%s 常年=%s (%+d)" % (
            prov, part, stn, g.get(2026), mean, round((g.get(2026) or 0) - mean)), flush=True)

    out = {"built": "2026-11-18", "base": "1991-2020", "src": "NASA POWER (MERRA-2)",
           "regions": regions, "corn": corn}
    json.dump(out, open(os.path.join(HERE, "monthly.json"), "w"), ensure_ascii=False)
    print("ok regions", len(regions), "corn", len(corn),
          "size", len(json.dumps(out, ensure_ascii=False)))


if __name__ == "__main__":
    main()
