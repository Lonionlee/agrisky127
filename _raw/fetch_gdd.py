# -*- coding: utf-8 -*-
"""中国玉米产区生长季积温（4/1–10/15），按农业气象标准口径测算。

口径说明
--------
窗口：4 月 1 日 – 10 月 15 日（198 天）。这是「生长季热量资源」口径，全产区可比；
      黄淮海夏玉米实际 6 月中旬播种，另给一个播期口径（6/11–10/15）作对照。
日平均气温：(Tmax + Tmin) / 2，Tmax 按标准截断到 30℃（高于 30℃ 对玉米无效，
      美式 GDD 通行做法），Tmin 不低于 10℃（低于下限按 10 计，保证不出现负贡献）。
积温两套：
      act = Σ T日均（仅统计日均 ≥ 10℃ 的日）—— ≥10℃ 活动积温，表示热量资源总量
      eff = Σ (T日均 − 10)        —— ≥10℃ 有效积温，表示剔除下限后的有效部分
输出 gdd.json：逐年序列、常年（1991–2020）均值与区间、当年值、累积曲线。
"""
import json, os, time, hashlib, urllib.request, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cacheGdd")
os.makedirs(CACHE, exist_ok=True)

# 产区：省 / 部位 / 代表站 / lat / lon / 熟制
PTS = [
    ("黑龙江", "东部", "佳木斯", 46.80, 130.32, "春玉米"),
    ("黑龙江", "中部", "绥化", 46.65, 126.97, "春玉米"),
    ("黑龙江", "西部", "齐齐哈尔", 47.35, 123.92, "春玉米"),
    ("吉林", "东部", "敦化", 43.37, 128.23, "春玉米"),
    ("吉林", "中部", "长春", 43.90, 125.30, "春玉米"),
    ("吉林", "西部", "白城", 45.62, 122.84, "春玉米"),
    ("内蒙古", "东部", "通辽", 43.62, 122.24, "春玉米"),
    ("辽宁", "北部", "铁岭", 42.29, 123.84, "春玉米"),
    ("山东", "鲁中", "潍坊", 36.71, 119.10, "夏玉米"),
    ("河南", "豫东", "周口", 33.62, 114.70, "夏玉米"),
]

START = "1991-01-01"
END = (dt.date.today() - dt.timedelta(days=1)).isoformat()   # archive 只到昨天
CAP, BASE = 30.0, 10.0
SOW = {"春玉米": (4, 25), "夏玉米": (6, 11)}      # 各熟制的实际播种期（对照口径）
END_M, END_D = 10, 15                            # 统一窗口终点：10 月中旬

Y0, Y1 = 1991, 2020                              # 常年基准
NOW = 2026


def season_days(m0=4, d0=1):
    out, d = [], dt.date(2001, m0, d0)
    while (d.month, d.day) <= (END_M, END_D):
        out.append((d.month, d.day))
        d += dt.timedelta(days=1)
    return out


DAYS = season_days()


def _get(url):
    """带磁盘缓存的单次抓取（key = URL 的 md5）。"""
    key = os.path.join(CACHE, hashlib.md5(url.encode()).hexdigest() + ".json")
    if os.path.exists(key):
        try:
            return json.load(open(key))
        except Exception:
            pass
    last = None
    for i in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=240) as r:
                d = json.loads(r.read().decode())
            json.dump(d, open(key, "w"))
            time.sleep(6)
            return d
        except Exception as e:
            last = e
            time.sleep(18 + i * 20)
    raise last


def fetch(lat, lon):
    """两级抓取：锚点段（1991→上月末，缓存 key 月内稳定）+ 尾巴（本月→昨天，小请求）。

    原先把「昨天」编进整段 URL，key 每天全变，10 个点每天全量重拉 35 年序列，
    本地勉强能跑，CI 上被 archive API 限流直接爆 30 分钟超时。改两级后
    每天只重拉当月小尾巴，全史大段一个月才动一次。
    """
    q = ("https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s"
         "&start_date=%s&end_date=%s&daily=temperature_2m_max,temperature_2m_min"
         "&timezone=auto")
    today = dt.date.today()
    anchor_end = today.replace(day=1) - dt.timedelta(days=1)   # 上月最后一天
    big = _get(q % (lat, lon, START, anchor_end.isoformat()))
    tail_start = anchor_end + dt.timedelta(days=1)
    if tail_start.isoformat() <= END:
        try:
            tail = _get(q % (lat, lon, tail_start.isoformat(), END))
            for k in ("time", "temperature_2m_max", "temperature_2m_min"):
                big["daily"][k] = (big["daily"].get(k) or []) + (tail["daily"].get(k) or [])
        except Exception:
            pass   # 尾巴拉不到不影响全史主体；当月缺测超两成的年份自动不参与统计
    return big


def daily_gdd(d):
    """-> {(y,m,dd): (act, eff)}，缺测返回 None"""
    day = d.get("daily") or {}
    tx, tn = day.get("temperature_2m_max") or [], day.get("temperature_2m_min") or []
    out = {}
    for i, ds in enumerate(day.get("time") or []):
        hi = tx[i] if i < len(tx) else None
        lo = tn[i] if i < len(tn) else None
        if hi is None or lo is None or hi < -90 or lo < -90:
            out[(int(ds[:4]), int(ds[5:7]), int(ds[8:10]))] = None
            continue
        hi = min(hi, CAP)
        lo = max(lo, BASE)
        t = (hi + lo) / 2.0
        act = t if t >= BASE else 0.0
        out[(int(ds[:4]), int(ds[5:7]), int(ds[8:10]))] = (act, max(0.0, t - BASE))
    return out


def accumulate(g, year, days):
    """窗口内累积：返回 (act, eff, 曲线[逐日累积 act])，缺测日沿用前值"""
    a = e = 0.0
    curve, ok_n = [], 0
    for m, dd in days:
        v = g.get((year, m, dd))
        if v is not None:
            a += v[0]
            e += v[1]
            ok_n += 1
        curve.append(round(a))
    return a, e, curve, ok_n


def main():
    out_pts, errs = [], []
    for prov, part, stn, lat, lon, sysn in PTS:
        try:
            g = daily_gdd(fetch(lat, lon))
        except Exception as ex:
            errs.append("%s%s %s" % (prov, part, stn))
            print("  !! %s%s %s 取数失败 %s" % (prov, part, stn, ex), flush=True)
            continue

        years, series, curves = range(Y0, Y1 + 1), [], []
        acts, effs = [], []
        for y in years:
            a, e, cv, ok = accumulate(g, y, DAYS)
            if ok < len(DAYS) * 0.8:          # 缺测超两成，这一年不参与统计
                continue
            acts.append(a)
            effs.append(e)
            curves.append(cv)
            series.append([y, round(a), round(e)])
        # 逐年柱状图要画到当年：2021–2026 只进序列，不进常年统计（常年仍是 1991–2020）
        for y in range(Y1 + 1, NOW + 1):
            a, e, _, ok = accumulate(g, y, DAYS)
            if ok >= len(DAYS) * 0.8:
                series.append([y, round(a), round(e)])

        a_now, e_now, cv_now, _ = accumulate(g, NOW, DAYS)
        mean = sum(acts) / len(acts)
        sd = (sum((v - mean) ** 2 for v in acts) / len(acts)) ** 0.5

        clim = [round(sum(c[i] for c in curves) / len(curves)) for i in range(len(DAYS))]
        lo = [round(min(c[i] for c in curves)) for i in range(len(DAYS))]
        hi = [round(max(c[i] for c in curves)) for i in range(len(DAYS))]

        # 对照口径：按实际播期起算
        sm, sd_ = SOW[sysn]
        days_sow = season_days(sm, sd_)
        sa, se, _, _ = accumulate(g, NOW, days_sow)
        base_sow = [accumulate(g, y, days_sow)[0] for y in years]
        base_sow = [v for v in base_sow if v > 0]

        item = {
            "prov": prov, "part": part, "stn": stn, "sys": sysn, "lat": lat, "lon": lon,
            "series": series,
            "act": round(a_now), "eff": round(e_now),
            "clim": round(mean), "eff_clim": round(sum(effs) / len(effs)),
            "min": round(min(acts)), "max": round(max(acts)),
            "sd": round(sd), "n": len(acts),
            "anom": round(a_now - mean),
            "pct": round((a_now - mean) / mean * 100),
            # 与 30 年区间比：百分位（0 = 最冷，100 = 最热）
            "rank": round(sum(1 for v in acts if v < a_now) / len(acts) * 100),
            "curve": {"clim": clim, "min": lo, "max": hi, "last": cv_now},
            "sow": {"from": "%02d-%02d" % (sm, sd_), "act": round(sa), "eff": round(se),
                    "clim": round(sum(base_sow) / len(base_sow)) if base_sow else None},
        }
        out_pts.append(item)
        print("  %s%s %-4s %s  %s  4/1-10/15 活动积温 %d（常年 %d，%+d，%d 分位）；播期口径 %d"
              % (prov, part, stn, sysn, "2026", round(a_now), round(mean),
                 round(a_now - mean), item["rank"], round(sa)), flush=True)

    out = {
        "built": dt.date.today().isoformat(),
        "base": "%d-%d" % (Y0, Y1), "src": "Open-Meteo ERA5 archive（Tmax/Tmin 日值）",
        "season": {"start": "04-01", "end": "10-15", "days": len(DAYS)},
        "rule": {"cap": CAP, "base": BASE, "note": "Tmax 截断 30℃、Tmin 不低于 10℃，日均≥10℃ 计入"},
        "days": ["%02d-%02d" % (m, d) for m, d in DAYS],
        "corn": out_pts, "failed": errs,
    }
    json.dump(out, open(os.path.join(HERE, "gdd.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("ok", len(out_pts), "点", len(DAYS), "天", "失败", len(errs))


if __name__ == "__main__":
    main()
