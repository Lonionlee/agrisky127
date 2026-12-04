# -*- coding: utf-8 -*-
"""剩余 5 个产区：气候态与实况改用 NASA POWER（无 Open-Meteo 配额限制），预报仍用 Open-Meteo。"""
import json, os, time, urllib.request, urllib.parse, statistics as st
from datetime import date, timedelta

def get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            last = e; time.sleep(4 + i * 5)
    raise last

REM = [
    ("白糖", "泰国·那空沙旺", "泰国", 15.7, 100.1, "榨季前生长"),
    ("棉花", "中国·新疆石河子", "中国", 44.3, 86.0, "采收"),
    ("棉花", "美国·德州拉伯克", "美国", 33.6, -101.8, "采收"),
    ("棕榈油", "印尼·廖内", "印尼", 0.5, 101.5, "雨季生长"),
    ("棕榈油", "马来·柔佛", "马来", 1.9, 103.3, "雨季生长"),
]

today = date.today()
end_obs = today - timedelta(days=1)
start_obs = end_obs - timedelta(days=29)
m1, d1, m2, d2 = start_obs.month, start_obs.day, end_obs.month, end_obs.day

def power(lat, lon, s, e):
    q = urllib.parse.urlencode({"parameters": "T2M,PRECTOTCORR", "community": "AG",
                                "longitude": lon, "latitude": lat, "start": s, "end": e, "format": "JSON"})
    d = get("https://power.larc.nasa.gov/api/temporal/daily/point?" + q)
    p = d["properties"]["parameter"]
    return p["T2M"], p["PRECTOTCORR"]

def run(reg):
    crop, name, ctry, lat, lon, stage = reg
    # 气候态 1991-2020
    t_all, p_all = power(lat, lon, "19910101", "20201231")
    # 实况
    t_ob, p_ob = power(lat, lon, start_obs.strftime("%Y%m%d"), end_obs.strftime("%Y%m%d"))
    # 预报
    fc = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
          "&daily=temperature_2m_mean,precipitation_sum&forecast_days=14&timezone=auto") % (lat, lon)
    F = get(fc)["daily"]

    def md(k): return (int(k[4:6]), int(k[6:8]))
    def inwin(k, a1, b1, a2, b2): return (a1, b1) <= md(k) <= (a2, b2)

    cur_p = sum(v for k, v in p_ob.items() if v is not None and v > -900 and inwin(k, m1, d1, m2, d2))
    cur_t = st.mean([v for k, v in t_ob.items() if v is not None and v > -900 and inwin(k, m1, d1, m2, d2)])

    def clim(dic, agg, a1, b1, a2, b2, minlen):
        ys = {}
        for k, v in dic.items():
            if v is None or v <= -900 or not inwin(k, a1, b1, a2, b2): continue
            ys.setdefault(k[:4], []).append(v)
        ser = [agg(v) for v in ys.values() if len(v) >= minlen]
        return (st.mean(ser) if ser else None), ser

    p_mean, p_ser = clim(p_all, sum, m1, d1, m2, d2, 25)
    t_mean, t_ser = clim(t_all, st.mean, m1, d1, m2, d2, 25)

    ft_dates = list(F["time"])
    fp = sum(v for v in F["precipitation_sum"] if v is not None)
    ft = st.mean([v for v in F["temperature_2m_mean"] if v is not None])
    fm1, fd1 = int(ft_dates[0][5:7]), int(ft_dates[0][8:10])
    fm2, fd2 = int(ft_dates[-1][5:7]), int(ft_dates[-1][8:10])
    fp_mean, _ = clim(p_all, sum, fm1, fd1, fm2, fd2, 12)
    ft_mean, _ = clim(t_all, st.mean, fm1, fd1, fm2, fd2, 12)

    pa = round((cur_p - p_mean) / p_mean * 100) if p_mean else None
    ta = round(cur_t - t_mean, 1) if t_mean is not None else None
    fpa = round((fp - fp_mean) / fp_mean * 100) if fp_mean else None
    fta = round(ft - ft_mean, 1) if ft_mean is not None else None

    score, flags = 0, []
    if pa is not None and pa <= -35: score += 2; flags.append("降水偏少%d%%" % abs(pa))
    elif pa is not None and pa <= -20: score += 1; flags.append("降水偏少%d%%" % abs(pa))
    if pa is not None and pa >= 60: score += 2; flags.append("降水偏多%d%%" % pa)
    elif pa is not None and pa >= 30: score += 1; flags.append("降水偏多%d%%" % pa)
    if ta is not None and ta >= 2.0: score += 2; flags.append("均温偏高%.1f℃" % ta)
    elif ta is not None and ta <= -2.0: score += 2; flags.append("均温偏低%.1f℃" % abs(ta))
    lvl = "高" if score >= 4 else ("中高" if score == 3 else ("中" if score in (1, 2) else "低"))

    return {"crop": crop, "name": name, "ctry": ctry, "stage": stage,
            "p": round(cur_p), "p_clim": round(p_mean) if p_mean else None, "pa": pa,
            "t": round(cur_t, 1), "t_clim": round(t_mean, 1) if t_mean else None, "ta": ta,
            "wb": None, "risk": lvl, "score": score, "flags": flags,
            "fp": round(fp), "fp_clim": round(fp_mean) if fp_mean else None, "fpa": fpa,
            "ft": round(ft, 1), "ft_clim": round(ft_mean, 1) if ft_mean else None, "fta": fta,
            "obs_end": end_obs.isoformat(), "fcst_end": ft_dates[-1], "src": "POWER",
            "p_ser": [round(x) for x in p_ser], "t_ser": [round(x, 1) for x in t_ser]}

old = json.load(open("agri.json"))
regions = old["regions"]
failed = []
for r in REM:
    try:
        out = run(r)
        print("%-14s 降水%s/%s(%s%%) 温%s/%s(%s) 风险%s | 未来14天 %s/%s(%s%%) %s/%s(%s)" % (
            out["name"], out["p"], out["p_clim"], out["pa"], out["t"], out["t_clim"], out["ta"], out["risk"],
            out["fp"], out["fp_clim"], out["fpa"], out["ft"], out["ft_clim"], out["fta"]), flush=True)
        regions.append(out)
    except Exception as e:
        print("FAIL", r[1], type(e).__name__, e, flush=True)
        failed.append({"name": r[1], "err": str(e)})

json.dump({"regions": regions, "failed": failed}, open("agri.json", "w"), ensure_ascii=False)
print("total", len(regions), "failed", len(failed))
