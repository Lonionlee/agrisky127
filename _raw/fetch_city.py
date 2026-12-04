# -*- coding: utf-8 -*-
"""城市气温关注：POWER 月度（1991-2026）+ Open-Meteo 16 天预报
   用于「热心市民关注」标签页：常年季节循环 + 今年走到哪 + 未来 15 天预期
"""
import json, os, time, urllib.request
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cacheC")
os.makedirs(CACHE, exist_ok=True)

# (城市, 省市, 纬度, 经度, 备注)
CITIES = [
    ("佛山", "广东", 23.02, 113.12, "珠三角西翼"),
    ("深圳", "广东", 22.55, 114.06, "珠三角东岸"),
    ("东莞", "广东", 23.02, 113.75, "珠三角腹地"),
    ("上海徐汇", "上海", 31.19, 121.44, "中心城区"),
    ("杭州", "浙江", 30.27, 120.16, "浙北平原"),
]

DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def get(url, tag):
    key = os.path.join(CACHE, tag + ".json")
    if os.path.exists(key):
        try:
            return json.load(open(key, encoding="utf-8"))
        except Exception:
            pass
    last = None
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=240) as r:
                d = json.loads(r.read().decode())
            json.dump(d, open(key, "w", encoding="utf-8"))
            return d
        except Exception as e:
            last = e
            time.sleep(5 + i * 6)
    raise last


def monthly(lat, lon, tag):
    url = ("https://power.larc.nasa.gov/api/temporal/monthly/point?parameters="
           "T2M,PRECTOTCORR&community=AG&longitude=%s&latitude=%s"
           "&start=1991&end=2026&format=JSON" % (lon, lat))
    p = get(url, tag)["properties"]["parameter"]
    ok = lambda x: x is not None and x > -900
    out = {}
    for k in p["T2M"]:
        if k == "fill_value":
            continue
        y, m = int(k[:4]), int(k[4:6])
        if m > 12:
            continue
        t, pr = p["T2M"].get(k), p["PRECTOTCORR"].get(k)
        out[(y, m)] = [round(t, 1) if ok(t) else None,
                       round(pr * DAYS[m - 1], 0) if ok(pr) else None]
    return out


def stats(mo, idx):
    clim, mn, mx, last = [], [], [], []
    for m in range(1, 13):
        vs = [mo[(y, m)][idx] for y in range(1991, 2021)
              if (y, m) in mo and mo[(y, m)][idx] is not None]
        clim.append(round(sum(vs) / len(vs), 1) if vs else None)
        mn.append(round(min(vs), 1) if vs else None)
        mx.append(round(max(vs), 1) if vs else None)
        lv = mo.get((2026, m), [None, None])[idx]
        last.append(round(lv, 1) if lv is not None else None)
    return {"clim": clim, "min": mn, "max": mx, "last": last}


out = []
for name, prov, lat, lon, note in CITIES:
    tag = "c_%s_%s" % (round(lat, 2), round(lon, 2))
    try:
        mo = monthly(lat, lon, tag)
    except Exception as e:
        print("  !! %s failed: %s" % (name, e), flush=True)
        continue

    t, p = stats(mo, 0), stats(mo, 1)

    # 今年已过月份里最热 / 最冷，以及和常年的差
    got = [(m, t["last"][m - 1]) for m in range(1, 13) if t["last"][m - 1] is not None]
    hot_m, hot_v = max(got, key=lambda x: x[1])
    cold_m, cold_v = min(got, key=lambda x: x[1])
    dev = [t["last"][m - 1] - t["clim"][m - 1] for m, _ in got
           if t["clim"][m - 1] is not None]
    ytd_dev = round(sum(dev) / len(dev), 1) if dev else None

    # 15 天预报
    url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
           "&daily=precipitation_sum,temperature_2m_mean,temperature_2m_max,temperature_2m_min"
           "&forecast_days=16&timezone=auto" % (lat, lon))
    # 15 天预报：URL 里只有 forecast_days，不带日期，缓存 key 必须按天变，否则永远命中旧窗口
    f = get(url, "f_%s_%s" % (tag, date.today().strftime("%Y%m%d")))["daily"]
    days = f["time"][:15]
    fp, ft = f["precipitation_sum"][:15], f["temperature_2m_mean"][:15]
    ftx, ftn = f["temperature_2m_max"][:15], f["temperature_2m_min"][:15]

    tx_m = round(sum(x for x in ftx if x is not None) / len([x for x in ftx if x is not None]), 1)
    tn_m = round(sum(x for x in ftn if x is not None) / len([x for x in ftn if x is not None]), 1)
    # 相对当月常年：11 月的常年均温
    ref = t["clim"][10]
    fdev = round((tx_m + tn_m) / 2 - ref, 1) if ref else None

    # 逐日最低跌破门槛：华南 15℃，华东 10℃
    thr = 15 if prov == "广东" else 10
    first_cool = None
    for i, v in enumerate(ftn):
        if v is not None and v <= thr:
            first_cool = [days[i], v]
            break
    # 最冷那天
    mi = min(range(len(ftn)), key=lambda i: ftn[i] if ftn[i] is not None else 99)
    cold_day = [days[mi], ftn[mi]]
    rain = round(sum(x for x in fp if x), 1)
    wet = sum(1 for x in fp if x and x >= 1)

    out.append({
        "name": name, "prov": prov, "note": note, "lat": lat, "lon": lon,
        "t": t, "p": p,
        "hot": [hot_m, hot_v], "cold": [cold_m, cold_v], "ytd_dev": ytd_dev,
        "f15": {"days": days, "p": fp, "t": ft, "tx": ftx, "tn": ftn,
                "txm": tx_m, "tnm": tn_m, "dev": fdev,
                "cold_day": cold_day, "first_cool": first_cool,
                "thr": thr, "rain": rain, "wet": wet},
    })
    print("%-8s 冬 %s 夏 %s 年内偏差 %s | 15天 高 %s 低 %s 偏差 %s 雨 %s 冷日 %s" % (
        name, cold_v, hot_v, ytd_dev, tx_m, tn_m, fdev, rain, cold_day), flush=True)
    time.sleep(1.2)

json.dump({"built": date.today().isoformat(), "base": "1991-2020",
           "src_t": "NASA POWER (MERRA-2) 月度", "src_f": "Open-Meteo 16 天 (ECMWF/GFS)",
           "cities": out}, open(os.path.join(HERE, "city.json"), "w", encoding="utf-8"),
          ensure_ascii=False)
print("ok", len(out))
