# -*- coding: utf-8 -*-
"""东北春玉米六点：4/1–10/31 的逐日累积积温曲线（2026 vs 1991–2020 包络）"""
import json, os, time, urllib.request, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cacheG")
os.makedirs(CACHE, exist_ok=True)

CORN = [
    ("黑龙江", "东部", "佳木斯", 46.80, 130.32),
    ("黑龙江", "中部", "绥化", 46.65, 126.97),
    ("黑龙江", "西部", "齐齐哈尔", 47.35, 123.92),
    ("吉林", "东部", "敦化", 43.37, 128.23),
    ("吉林", "中部", "长春", 43.90, 125.30),
    ("吉林", "西部", "白城", 45.62, 122.84),
]


def daily(lat, lon, tag):
    key = os.path.join(CACHE, tag + ".json")
    if os.path.exists(key):
        return json.load(open(key))
    url = ("https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M&community=AG"
           "&longitude=%s&latitude=%s&start=19910101&end=20261231&format=JSON" % (lon, lat))
    last = None
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode())
            json.dump(d, open(key, "w"))
            return d
        except Exception as e:
            last = e
            time.sleep(8 + i * 10)
    raise last


def season_days():
    """4/1–10/31 的 214 个 (月, 日)"""
    out = []
    for m in range(4, 11):
        days = 30 if m in (4, 6, 9) else 31
        for d in range(1, days + 1):
            out.append((m, d))
    return out


DAYS = season_days()


def curves(p, years):
    """返回 {year: [累积值...]}，缺测日沿用前一日累积"""
    by = {}
    for y in years:
        acc, row, ok = 0.0, [], True
        for m, d in DAYS:
            k = "%04d%02d%02d" % (y, m, d)
            t = p.get(k)
            if t is None or t < -900:
                ok = False
            else:
                acc += max(0.0, t - 10.0)
            row.append(round(acc))
        by[y] = row if ok else None
    return by


def main():
    out = []
    for prov, part, stn, lat, lon in CORN:
        tag = "d_%s_%s" % (round(lat, 2), round(lon, 2))
        p = daily(lat, lon, tag)["properties"]["parameter"]["T2M"]
        base = curves(p, range(1991, 2021))
        base = [v for v in base.values() if v]
        last = curves(p, [2026]).get(2026)

        clim, lo, hi = [], [], []
        for i in range(len(DAYS)):
            col = [c[i] for c in base]
            clim.append(round(sum(col) / len(col)))
            lo.append(min(col))
            hi.append(max(col))
        out.append({"prov": prov, "part": part, "stn": stn, "n": len(base),
                    "clim": clim, "min": lo, "max": hi, "last": last})
        print("  %s%s %s  样本 %d 年  10/31 累积 2026=%s 常年=%s" % (
            prov, part, stn, len(base), last[-1] if last else None, clim[-1]), flush=True)

    json.dump({"days": ["%d-%02d" % (m, d) for m, d in DAYS], "pts": out},
              open(os.path.join(HERE, "gdd_curve.json"), "w"), ensure_ascii=False)
    print("ok", len(out), "size", len(json.dumps(out, ensure_ascii=False)))


if __name__ == "__main__":
    main()
