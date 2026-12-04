# -*- coding: utf-8 -*-
"""对剩余产区改用「逐年窄窗口」取档案，降低单次请求权重，规避限流。"""
import json, os, time, hashlib, urllib.request, statistics as st
from datetime import date, timedelta

CACHE = "cache"
os.makedirs(CACHE, exist_ok=True)

def get(url, tries=6):
    key = os.path.join(CACHE, hashlib.md5(url.encode()).hexdigest() + ".json")
    if os.path.exists(key):
        return json.load(open(key))
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                d = json.loads(r.read().decode())
            json.dump(d, open(key, "w"))
            time.sleep(1.0)
            return d
        except Exception as e:
            last = e
            time.sleep(4 + i * 4)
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

def run(reg):
    crop, name, ctry, lat, lon, stage = reg
    # 逐年窄窗口（10/15–12/10），覆盖实况与预报两个窗口
    merged = {"time": [], "temperature_2m_mean": [], "precipitation_sum": [], "et0_fao_evapotranspiration": []}
    for y in range(1991, 2021):
        u = ("https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s"
             "&start_date=%d-10-15&end_date=%d-12-10"
             "&daily=temperature_2m_mean,precipitation_sum,et0_fao_evapotranspiration&timezone=auto") % (lat, lon, y, y)
        try:
            d = get(u)["daily"]
        except Exception as e:
            return {"crop": crop, "name": name, "err": "%d:%s" % (y, e)}
        for k in merged:
            merged[k] += d[k]
    A = {k: {dt: v for dt, v in zip(merged["time"], merged[k])} for k in merged if k != "time"}

    obs = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
           "&daily=temperature_2m_mean,precipitation_sum,et0_fao_evapotranspiration"
           "&past_days=45&forecast_days=14&timezone=auto") % (lat, lon)
    try:
        O = {k: {dt: v for dt, v in zip(get(obs)["daily"]["time"], get(obs)["daily"][k])}
             for k in ("temperature_2m_mean", "precipitation_sum", "et0_fao_evapotranspiration")}
    except Exception as e:
        return {"crop": crop, "name": name, "err": "fcst:%s" % e}

    def inwin(dt, a1, b1, a2, b2):
        md = (int(dt[5:7]), int(dt[8:10]))
        return (a1, b1) <= md <= (a2, b2)

    cur_p = sum(v for dt, v in O["precipitation_sum"].items() if v is not None and inwin(dt, m1, d1, m2, d2))
    cur_t = st.mean([v for dt, v in O["temperature_2m_mean"].items() if v is not None and inwin(dt, m1, d1, m2, d2)])
    cur_e = sum(v for dt, v in O["et0_fao_evapotranspiration"].items() if v is not None and inwin(dt, m1, d1, m2, d2))

    def clim(dic, agg, a1, b1, a2, b2, minlen):
        ys = {}
        for dt, v in dic.items():
            if v is None or not inwin(dt, a1, b1, a2, b2): continue
            ys.setdefault(dt[:4], []).append(v)
        ser = [agg(v) for v in ys.values() if len(v) >= minlen]
        return (st.mean(ser) if ser else None), ser

    p_mean, p_ser = clim(A["precipitation_sum"], sum, m1, d1, m2, d2, 25)
    t_mean, t_ser = clim(A["temperature_2m_mean"], st.mean, m1, d1, m2, d2, 25)
    e_mean, _ = clim(A["et0_fao_evapotranspiration"], sum, m1, d1, m2, d2, 25)

    futs = [d for d in O["precipitation_sum"] if d > today.isoformat()]
    fp = sum(O["precipitation_sum"][d] for d in futs if O["precipitation_sum"][d] is not None)
    ft = st.mean([O["temperature_2m_mean"][d] for d in futs if O["temperature_2m_mean"][d] is not None])
    fm1, fd1 = int(futs[0][5:7]), int(futs[0][8:10])
    fm2, fd2 = int(futs[-1][5:7]), int(futs[-1][8:10])
    fp_mean, _ = clim(A["precipitation_sum"], sum, fm1, fd1, fm2, fd2, 12)
    ft_mean, _ = clim(A["temperature_2m_mean"], st.mean, fm1, fd1, fm2, fd2, 12)

    pa = round((cur_p - p_mean) / p_mean * 100) if p_mean else None
    ta = round(cur_t - t_mean, 1) if t_mean is not None else None
    fpa = round((fp - fp_mean) / fp_mean * 100) if fp_mean else None
    fta = round(ft - ft_mean, 1) if ft_mean is not None else None
    wb = round((cur_p - cur_e) - (p_mean - e_mean), 1) if (p_mean and e_mean) else None

    score, flags = 0, []
    if pa is not None and pa <= -35: score += 2; flags.append("降水偏少%d%%" % abs(pa))
    elif pa is not None and pa <= -20: score += 1; flags.append("降水偏少%d%%" % abs(pa))
    if pa is not None and pa >= 60: score += 2; flags.append("降水偏多%d%%" % pa)
    elif pa is not None and pa >= 30: score += 1; flags.append("降水偏多%d%%" % pa)
    if ta is not None and ta >= 2.0: score += 2; flags.append("均温偏高%.1f℃" % ta)
    elif ta is not None and ta <= -2.0: score += 2; flags.append("均温偏低%.1f℃" % abs(ta))
    if wb is not None and wb <= -15: score += 1; flags.append("水分亏缺%.0fmm" % abs(wb))
    lvl = "高" if score >= 4 else ("中高" if score == 3 else ("中" if score in (1, 2) else "低"))

    return {"crop": crop, "name": name, "ctry": ctry, "stage": stage,
            "p": round(cur_p), "p_clim": round(p_mean) if p_mean else None, "pa": pa,
            "t": round(cur_t, 1), "t_clim": round(t_mean, 1) if t_mean else None, "ta": ta,
            "wb": wb, "risk": lvl, "score": score, "flags": flags,
            "fp": round(fp), "fp_clim": round(fp_mean) if fp_mean else None, "fpa": fpa,
            "ft": round(ft, 1), "ft_clim": round(ft_mean, 1) if ft_mean else None, "fta": fta,
            "obs_end": end_obs.isoformat(), "fcst_end": futs[-1],
            "p_ser": [round(x) for x in p_ser], "t_ser": [round(x, 1) for x in t_ser]}

old = json.load(open("agri.json"))
regions = old["regions"]
failed = []
for r in REM:
    try:
        out = run(r)
        print("%-14s 降水%s/%s(%s%%) 温%s/%s(%s) 风险%s" % (
            out.get("name"), out.get("p"), out.get("p_clim"), out.get("pa"),
            out.get("t"), out.get("t_clim"), out.get("ta"), out.get("risk")), flush=True)
        if "err" in out: failed.append(out)
        else: regions.append(out)
    except Exception as e:
        print("FAIL", r[1], e, flush=True)
        failed.append({"name": r[1], "err": str(e)})

json.dump({"regions": regions, "failed": failed}, open("agri.json", "w"), ensure_ascii=False)
print("total", len(regions), "failed", len(failed))
for f in failed: print("!", f.get("name"), f.get("err"))
