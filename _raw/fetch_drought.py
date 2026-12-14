# -*- coding: utf-8 -*-
"""
美国干旱指标（配合 USDM 图件）
- 近 3 个月降水百分位：最新完整月往前推 3 个月合计，与 1991–2020 同窗口比较（经验 SPI-3）
- 根区土壤湿度百分位：最新月 GWETROOT 在 1991–2020 同月分布中的位置
数据来自 NASA POWER 月度缓存（cacheP/m_{lat}_{lon}.json），不发新请求。
"""
import json, os, glob, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cacheP")

PTS = [
    ("美国玉米带·爱荷华", "爱荷华", 42.0, -93.5, "玉米"),
    ("美国·伊利诺伊", "伊利诺伊", 40.0, -88.6, "大豆"),
    ("美国·堪萨斯", "堪萨斯", 38.5, -98.4, "小麦"),
    ("美国·德州拉伯克", "德州拉伯克", 33.6, -101.8, "棉花"),
]

DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def _latest_month(path):
    try:
        p = json.load(open(path, encoding="utf-8"))["properties"]["parameter"]
    except Exception:
        return ""
    last = ""
    for k in p:
        for mm in p[k]:
            if mm == "fill_value":
                continue
            v = p[k][mm]
            if v is not None and v > -900 and mm > last:
                last = mm
    return last

def _stale(path):
    """缓存里最新有效月落后两个月以上 → 过期重抓（POWER 月度发布约滞后 1 个月）。
    2026-12-14 审计发现：缓存一旦落盘永不重抓，干旱序列被锁死在 2026-09。"""
    import datetime
    t = datetime.date.today()
    y, m = (t.year - 1, t.month + 10) if t.month <= 2 else (t.year, t.month - 2)
    return _latest_month(path) < "%04d%02d" % (y, m)

def download(lat, lon):
    tag = "m_%s_%s" % (round(lat, 2), round(lon, 2))
    dst = os.path.join(CACHE, tag + ".json")
    if os.path.exists(dst) and not _stale(dst):
        return dst
    url = ("https://power.larc.nasa.gov/api/temporal/monthly/point?parameters="
           "PRECTOTCORR,GWETROOT&community=AG&longitude=%s&latitude=%s"
           "&start=1991&end=2026&format=JSON" % (lon, lat))
    print("  下载/刷新", tag)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = r.read()
    open(dst, "wb").write(data)
    return dst


def load(lat, lon):
    p = download(lat, lon)
    d = json.load(open(p, encoding="utf-8"))["properties"]["parameter"]
    out = {}
    ok = lambda x: x is not None and x > -900
    for k in d["PRECTOTCORR"]:
        if k == "fill_value":
            continue
        y, m = int(k[:4]), int(k[4:6])
        if m > 12:
            continue
        pr = d["PRECTOTCORR"].get(k)
        sm = d["GWETROOT"].get(k)
        out[(y, m)] = [
            round(pr * DAYS[m - 1], 1) if ok(pr) else None,
            round(sm * 100, 1) if ok(sm) else None,
        ]
    return out


def pct_rank(v, sample):
    s = sorted(x for x in sample if x is not None)
    if v is None or not s:
        return None
    below = sum(1 for x in s if x < v)
    return round(below / len(s) * 100)


def main():
    res = {"pts": [], "src": "NASA POWER 月度（MERRA-2）", "base": "1991–2020"}
    last = None
    for name, short, lat, lon, crop in PTS:
        mo = load(lat, lon)
        # 最新有效月
        latest = max((y, m) for (y, m), v in mo.items() if v[0] is not None)
        if last is None or latest > last:
            last = latest
        y, m = latest
        # 3 个月窗口
        win = []
        for k in range(2, -1, -1):
            mm, yy = m - k, y
            while mm <= 0:
                mm += 12
                yy -= 1
            win.append((yy, mm))
        cur_p = sum(mo[w][0] for w in win if w in mo and mo[w][0] is not None)
        clim_p = []
        for yy in range(1991, 2021):
            vals = []
            for (wy, wm) in win:
                vals.append(mo.get((yy - (y - wy), wm), [None, None])[0])
            if all(v is not None for v in vals):
                clim_p.append(round(sum(vals), 1))
        # 土壤湿度：最新月
        sm = mo[latest][1]
        sm_clim = [mo.get((yy, m), [None, None])[1] for yy in range(1991, 2021)]
        # 12 个月窗口（跨年），用于看长期亏空
        w12 = []
        for k in range(11, -1, -1):
            mm, yy = m - k, y
            while mm <= 0:
                mm += 12
                yy -= 1
            w12.append((yy, mm))
        cur_p12 = sum(mo[w][0] for w in w12 if w in mo and mo[w][0] is not None)
        clim_p12 = []
        for yy in range(1991, 2021):
            vals = [mo.get((yy - (y - wy), wm), [None, None])[0] for (wy, wm) in w12]
            if all(v is not None for v in vals):
                clim_p12.append(round(sum(vals), 1))
        res["pts"].append({
            "name": name, "short": short, "crop": crop,
            "lat": lat, "lon": lon,
            "win": "%d–%d 月" % (win[0][1], win[-1][1]),
            "p3": round(cur_p, 1) if cur_p else None,
            "p3_clim": round(sum(clim_p) / len(clim_p), 1) if clim_p else None,
            "p3_pct": pct_rank(cur_p, clim_p),
            "p12": round(cur_p12, 1),
            "p12_clim": round(sum(clim_p12) / len(clim_p12), 1) if clim_p12 else None,
            "p12_pct": pct_rank(cur_p12, clim_p12),
            "sm": sm, "sm_clim": round(sum(x for x in sm_clim if x is not None) / len([x for x in sm_clim if x is not None]), 1),
            "sm_pct": pct_rank(sm, sm_clim),
        })
    res["last"] = "%d-%02d" % last
    json.dump(res, open(os.path.join(HERE, "drought.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for p in res["pts"]:
        print("%-10s 3月 %6s/%6s p%-3s | 12月 %7s/%7s p%-3s | 根区 %5s p%-3s" % (
            p["short"], p["p3"], p["p3_clim"], p["p3_pct"], p["p12"], p["p12_clim"], p["p12_pct"],
            p["sm"], p["sm_pct"]))
    print("latest", res["last"])


if __name__ == "__main__":
    main()
