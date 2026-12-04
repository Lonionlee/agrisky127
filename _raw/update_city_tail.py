# -*- coding: utf-8 -*-
"""只补 city.json 的当年末月（不重拉 1991–2020）。

背景：fetch_city.py 的月度走 cacheC/c_<lat>_<lon>.json，缓存永久命中，要拿新月份
得把 c_*.json 挪走再整跑——那会重拉 36 年月度，POWER 常超时。PIPELINE 里记的就是这个坑。
这里改成「只补缺的那几个月」：月度产品给的月份直接用，月度还是 -999 的月份
改用同一套 MERRA-2 逐日格点聚合（温度均值、降水求和），口径与 110 产区那边一致。

用法：python update_city_tail.py [--dry]
"""
import json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cacheC")
os.makedirs(CACHE, exist_ok=True)
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
YEAR = 2026


def get(url, tag):
    key = os.path.join(CACHE, tag + ".json")
    if os.path.exists(key):
        try:
            return json.load(open(key))
        except Exception:
            pass
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.loads(r.read().decode())
            json.dump(d, open(key, "w"))
            return d
        except Exception as e:
            last = e
            time.sleep(5 + i * 5)
    raise last


def monthly(lat, lon):
    url = ("https://power.larc.nasa.gov/api/temporal/monthly/point?parameters="
           "T2M,PRECTOTCORR&community=AG&longitude=%s&latitude=%s"
           "&start=%d&end=%d&format=JSON" % (lon, lat, YEAR, YEAR))
    tag = "y%d_%s_%.2f_%.2f" % (YEAR, __import__("datetime").date.today().strftime("%Y%m%d"),
                                 round(lat, 2), round(lon, 2))
    p = get(url, tag)["properties"]["parameter"]
    ok = lambda x: x is not None and x > -900
    out = {}
    for k in p["T2M"]:
        if k == "fill_value":
            continue
        m = int(k[4:6])
        if m > 12:
            continue
        t, pr = p["T2M"].get(k), p["PRECTOTCORR"].get(k)
        out[m] = [round(t, 1) if ok(t) else None,
                  round(pr * DAYS[m - 1], 0) if ok(pr) else None]
    return out


def daily(lat, lon, month):
    dim = DAYS[month - 1]
    url = ("https://power.larc.nasa.gov/api/temporal/daily/point?parameters="
           "T2M,PRECTOTCORR&community=AG&longitude=%s&latitude=%s"
           "&start=%d%02d01&end=%d%02d%02d&format=JSON"
           % (lon, lat, YEAR, month, YEAR, month, dim))
    tag = "d%d%02d_%s_%.2f_%.2f" % (YEAR, month,
                                    __import__("datetime").date.today().strftime("%Y%m%d"),
                                    round(lat, 2), round(lon, 2))
    p = get(url, tag)["properties"]["parameter"]
    ok = lambda x: x is not None and x > -900
    t = [v for v in p["T2M"].values() if ok(v)]
    pr = [v for v in p["PRECTOTCORR"].values() if ok(v)]
    if len(t) < 28 or len(pr) < 28:
        return None
    return [round(sum(t) / len(t), 1), round(sum(pr), 0)]


def work(c):
    lat, lon = c["lat"], c["lon"]
    today = __import__("datetime").date.today()
    try:
        mo = monthly(lat, lon)
    except Exception as e:
        return c["name"], {}, str(e)
    for m in range(1, today.month):
        if m not in mo or all(v is None for v in mo[m]):
            d = daily(lat, lon, m)
            if d:
                mo[m] = d
    return c["name"], mo, None


def main():
    dry = "--dry" in sys.argv
    d = json.load(open(os.path.join(HERE, "city.json"), encoding="utf-8"))
    today = __import__("datetime").date.today()
    res = {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        for name, mo, err in ex.map(work, d["cities"]):
            if err:
                print("  !!", name, err)
                continue
            res[name] = mo

    changed = 0
    for c in d["cities"]:
        mo = res.get(c["name"])
        if not mo:
            continue
        for idx, key in enumerate(["t", "p"]):
            arr = c[key]["last"]
            for m, vals in mo.items():
                v = vals[idx]
                if v is None:
                    continue
                if arr[m - 1] != v:
                    if not dry:
                        arr[m - 1] = v
                    changed += 1
    last_month = max((m for mo in res.values() for m in mo
                      if any(v is not None for v in mo[m])), default=0)
    # 派生字段（最热/最冷月、今年均温偏差）要跟着新月重算，否则页面还用旧分母
    for c in d["cities"]:
        t = c["t"]
        got = [(m, t["last"][m - 1]) for m in range(1, 13) if t["last"][m - 1] is not None]
        if not got:
            continue
        hot_m, hot_v = max(got, key=lambda x: x[1])
        cold_m, cold_v = min(got, key=lambda x: x[1])
        dev = [t["last"][m - 1] - t["clim"][m - 1] for m, _ in got
               if t["clim"][m - 1] is not None]
        c["hot"] = [hot_m, hot_v]
        c["cold"] = [cold_m, cold_v]
        c["ytd_dev"] = round(sum(dev) / len(dev), 1) if dev else None
    print("cities", len(res), "changed cells", changed,
          "latest month", last_month, "| 基准日", today.isoformat())
    if dry:
        return
    d["built"] = today.isoformat()
    json.dump(d, open(os.path.join(HERE, "city.json"), "w"), ensure_ascii=False)
    print("written, built =", d["built"])


if __name__ == "__main__":
    main()
