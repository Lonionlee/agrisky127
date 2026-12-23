# -*- coding: utf-8 -*-
"""只补 monthly2.json 的当年尾段（不重拉 1991–2020）。

背景：fetch_power2.py 的缓存 key 是 m_<lat>_<lon>，URL 里只有 end=2026 这种相对量，
一旦缓存落盘就永久命中，于是 monthly2.json 的 last 常年停在上个月。
这里单独按「只取 2026 年」重抓（响应很小、不会像 40 年那样超时），
把 2026 各月的 T2M / PRECTOTCORR / GWETTOP / GWETROOT 覆盖回 last 数组，
气候态 clim/min/max（1991–2020）保持不动。

2026-12-04 补：月度产品比逐日落后一两个月（11 月月度仍是 -999，逐日已齐），
所以月度取不到的那几个月，改用**同一套 MERRA-2 逐日格点**聚合（温度取均值、
降水求和、两层土壤湿度取均值），并在 monthly2.json 里记 `tail_src` 说明来源。
判定门槛：一天不缺（≥28 个有效日）才写，否则留空，不猜。

用法：python update_monthly_tail.py [--dry]
"""
import json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cacheP")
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


def fetch(item):
    k, r = item
    # 经纬度从 regions 里没存，用 cacheP 里的文件名反查
    lat, lon = r["_lat"], r["_lon"]
    url = ("https://power.larc.nasa.gov/api/temporal/monthly/point?parameters="
           "T2M,PRECTOTCORR,GWETTOP,GWETROOT&community=AG&longitude=%s&latitude=%s"
           "&start=%d&end=%d&format=JSON" % (lon, lat, YEAR, YEAR))
    tag = "y%d_%s_%.2f_%.2f" % (YEAR, __import__("datetime").date.today().strftime("%Y%m%d"),
                                 round(lat, 2), round(lon, 2))
    try:
        p = get(url, tag)["properties"]["parameter"]
    except Exception as e:
        return k, None, str(e)
    ok = lambda x: x is not None and x > -900
    out = {}
    for s in p["T2M"]:
        if s == "fill_value":
            continue
        m = int(s[4:6])
        if m > 12:
            continue
        t, pr = p["T2M"].get(s), p["PRECTOTCORR"].get(s)
        a, b = p["GWETTOP"].get(s), p["GWETROOT"].get(s)
        out[m] = [round(t, 1) if ok(t) else None,
                  None,  # 2026-12-23：月度接口当年 PRECTOTCORR 口径异常（放大5-10倍），降水一律走逐日聚合
                  round(a * 100, 1) if ok(a) else None,
                  round(b * 100, 1) if ok(b) else None]
    return k, out, None


def era5_month_precip(lat, lon, month):
    """当年月降水仲裁源：ERA5（Open-Meteo archive）。
    2026-12-23 柔佛事故：POWER 当年降水格点活动性损坏——同点同日两次抓值差 12 倍、
    日雨量出现 60-790mm 级荒谬值（ERA5 同期 392mm/月）。ERA5 为独立源、终版再分析，
    柔佛 11 月仲裁 392 vs POWER 3717，数量级正确。"""
    dim = DAYS[month - 1]
    url = ("https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s"
           "&start_date=%d-%02d-01&end_date=%d-%02d-%02d&daily=precipitation_sum&timezone=auto"
           % (lat, lon, YEAR, month, YEAR, month, dim))
    tag = "e%d%02d_%.2f_%.2f" % (YEAR, month, round(lat, 2), round(lon, 2))
    try:
        d = get(url, tag)
    except Exception as e:
        print("  !! era5", lat, lon, month, e)
        return None
    vals = [v for v in (d.get("daily") or {}).get("precipitation_sum") or []
            if v is not None]
    if len(vals) < 28:
        return None
    return round(sum(vals), 1)


def fetch_daily_month(lat, lon, month):
    """温度/湿度：POWER 逐日聚合（2026 年未损坏，柔佛月温 28.0℃ 正常）；
    降水：ERA5 逐日求和。有效日少于 28 天则对应位置 None，不猜。"""
    dim = DAYS[month - 1]
    url = ("https://power.larc.nasa.gov/api/temporal/daily/point?parameters="
           "T2M,PRECTOTCORR,GWETTOP,GWETROOT&community=AG&longitude=%s&latitude=%s"
           "&start=%d%02d01&end=%d%02d%02d&format=JSON"
           % (lon, lat, YEAR, month, YEAR, month, dim))
    tag = "d%d%02d_%.2f_%.2f" % (YEAR, month, round(lat, 2), round(lon, 2))
    # 2026-12-23：key 去掉日期段——已结束月份的数据不变，缓存长期复用；
    # 否则 110 产区 × 11 月每天全量重抓一遍。
    try:
        p = get(url, tag)["properties"]["parameter"]
    except Exception as e:
        print("  !! daily", lat, lon, month, e)
        return None
    ok = lambda x: x is not None and x > -900
    t = [v for v in p["T2M"].values() if ok(v)]
    a = [v for v in p["GWETTOP"].values() if ok(v)]
    b = [v for v in p["GWETROOT"].values() if ok(v)]
    if len(t) < 28:
        return None
    psum = era5_month_precip(lat, lon, month)
    return [round(sum(t) / len(t), 1), psum,
            round(sum(a) / len(a) * 100, 1) if a else None,
            round(sum(b) / len(b) * 100, 1) if b else None]


def main():
    dry = "--dry" in sys.argv
    d = json.load(open(os.path.join(HERE, "monthly2.json"), encoding="utf-8"))
    regs = d["regions"]

    # monthly2 里没有坐标，按「作物·产区」从 fetch_power2.REGIONS 反查
    sys.path.insert(0, HERE)
    import fetch_power2 as F
    probe = {}
    for crop, name, ctry, lat, lon, note in F.REGIONS:
        probe[crop + "·" + name] = (round(lat, 2), round(lon, 2))

    items = []
    for k, r in regs.items():
        if k not in probe:
            print("  ?? 无坐标", k)
            continue
        r["_lat"], r["_lon"] = probe[k]
        items.append((k, r))

    res = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        for k, mo, err in ex.map(fetch, items):
            if err:
                print("  !!", k, err)
            else:
                res[k] = mo

    # 月度产品落后于逐日；且当年月度 PRECTOTCORR 口径异常（2026-12-23 柔佛 3717mm 事故）。
    # 温度/湿度走月度接口，降水（含温度湿度全缺的月份）一律用同源逐日聚合重算。
    today = __import__("datetime").date.today()
    gaps = []
    for k in res:
        for m in range(1, today.month):
            row = res[k].get(m, [None] * 4)
            if row[1] is None or not any(v is not None for v in row):
                gaps.append((k, m))
    filled = 0
    if gaps:
        def job(g):
            k, m = g
            lat, lon = probe[k]
            return k, m, fetch_daily_month(lat, lon, m)
        with ThreadPoolExecutor(max_workers=4) as ex:
            for k, m, v in ex.map(job, gaps):
                if v is None:
                    print("  -- 逐日仍不足", k, m)
                    continue
                res[k][m] = v
                filled += 1
    print("逐日聚合补月", filled, "/", len(gaps))

    changed = 0
    for k, mo in res.items():
        r = regs[k]
        for idx, key in enumerate(["t", "p", "sm10", "sm20"]):
            arr = r[key]["last"]
            if idx == 1:
                # 先清后填：POWER 当年降水不可信（活动性损坏），
                # 一律先置 None，再由 ERA5 聚合值回填；ERA5 失败的月留空，绝不保留坏值。
                for mm in range(12):
                    if arr[mm] is not None:
                        arr[mm] = None
                        changed += 1
            for m, vals in mo.items():
                v = vals[idx]
                if v is None:
                    continue
                if arr[m - 1] != v:
                    if not dry:
                        arr[m - 1] = v
                    changed += 1
    last_month = max((m for k in res for m in res[k]
                      if any(v is not None for v in res[k][m])), default=0)
    print("regions", len(res), "changed cells", changed,
          "latest month", last_month, "| 基准日", today.isoformat())

    if dry:
        return
    d["built"] = today.isoformat()
    d["end"] = "%d-%02d" % (YEAR, last_month)
    d["tail_src"] = ("当年降水为 ERA5 逐日求和（POWER 当年格点活动性损坏，2026-12-23 柔佛 3717mm 事故后切换仲裁源）；"
                     "温度/湿度来自 POWER 月度产品" if last_month >= 1 else "POWER 月度产品")
    json.dump(d, open(os.path.join(HERE, "monthly2.json"), "w"), ensure_ascii=False)
    print("written end =", d["end"])


if __name__ == "__main__":
    main()
