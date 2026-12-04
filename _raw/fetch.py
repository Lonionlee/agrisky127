# -*- coding: utf-8 -*-
"""按产区取 Open-Meteo 实况+预报，与 1991-2020 同期气候态对比，算距平与风险。"""
import json, urllib.request, statistics as st, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

REGIONS = [
    # 作物, 产区, 国家, lat, lon, 当前农事阶段
    # 美国取 8 个（玉米带 4 + 大豆 1 + 小麦 2 + 棉花 1），与季节循环那套「按产量取前 5 州」的口径对齐
    ("玉米", "美国玉米带·爱荷华", "美国", 42.0, -93.5, "收获尾期"),
    ("玉米", "美国玉米带·内布拉斯加", "美国", 41.5, -99.0, "收获尾期"),
    ("玉米", "美国玉米带·明尼苏达", "美国", 44.0, -94.0, "收获尾期"),
    ("玉米", "美国玉米带·印第安纳", "美国", 40.0, -86.5, "收获尾期"),
    ("玉米", "中国东北·长春", "中国", 43.9, 125.3, "收获晾晒"),
    ("玉米", "巴西·帕拉纳", "巴西", -24.5, -51.5, "播种—出苗"),
    # 巴西取 5 个（大豆 3 + 玉米 1 + 白糖 1）
    ("大豆", "巴西·马托格罗索", "巴西", -12.5, -55.8, "播种—出苗"),
    ("大豆", "巴西·戈亚斯", "巴西", -16.0, -50.0, "播种—出苗"),
    ("大豆", "巴西·南里奥格兰德", "巴西", -28.5, -52.5, "播种—出苗"),
    ("大豆", "阿根廷·潘帕斯", "阿根廷", -33.0, -60.7, "播种"),
    ("大豆", "美国·伊利诺伊", "美国", 40.0, -88.6, "收获尾期"),
    ("小麦", "乌克兰·赫尔松", "乌克兰", 46.6, 32.6, "出苗—分蘖"),
    ("小麦", "俄罗斯·罗斯托夫", "俄罗斯", 47.2, 39.7, "出苗—分蘖"),
    ("小麦", "美国·堪萨斯", "美国", 38.5, -98.4, "出苗—分蘖"),
    ("小麦", "美国·北达科他", "美国", 47.5, -99.5, "已收 · 封冻前"),
    ("小麦", "中国·石家庄", "中国", 38.0, 114.5, "出苗—分蘖"),
    ("白糖", "巴西·圣保罗", "巴西", -21.5, -48.0, "宿根蔗生长"),
    ("白糖", "印度·马哈拉施特拉", "印度", 18.5, 74.0, "榨季前生长"),
    ("白糖", "泰国·那空沙旺", "泰国", 15.7, 100.1, "榨季前生长"),
    ("棉花", "中国·新疆石河子", "中国", 44.3, 86.0, "采收"),
    ("棉花", "美国·德州拉伯克", "美国", 33.6, -101.8, "采收"),
    ("棕榈油", "印尼·廖内", "印尼", 0.5, 101.5, "雨季生长"),
    ("棕榈油", "马来·柔佛", "马来", 1.9, 103.3, "雨季生长"),
]

# 可选：`python fetch.py 产区名 [产区名...]` 只补指定产区，结果按「作物+产区」合并回 agri.json，
# 不动其余产区（限流时单点重试用，别拿它当日常刷新）。
ONLY = [a for a in sys.argv[1:] if not a.startswith('-')]
if ONLY:
    REGIONS = [r for r in REGIONS if r[1] in ONLY]

import os, time, hashlib
CACHE = "cache"
os.makedirs(CACHE, exist_ok=True)

def get(url, fresh=False):
    # 气候态 URL 固定（1991–2020，永远不变），缓存可长期命中；
    # 实况/预报 URL 里的 past_days / forecast_days 是相对量，URL 本身不带日期，
    # 若直接按 URL 缓存就会永久命中上一轮结果（2026-11-24 踩到：17 个产区里 16 个
    # 仍在用 11-20 抓的窗口，30 天只到 11-19，降水被低估）。故 fresh=True 时把当天日期并入 key。
    k = url + ("|" + date.today().isoformat() if fresh else "")
    key = os.path.join(CACHE, hashlib.md5(k.encode()).hexdigest() + ".json")
    if os.path.exists(key):
        return json.load(open(key))
    last = None
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.loads(r.read().decode())
            json.dump(d, open(key, "w"))
            time.sleep(1.2)
            return d
        except Exception as e:
            last = e
            time.sleep(2 + i * 3)
    raise last

def idx(daily):
    t = daily["time"]
    return {k: {d: v for d, v in zip(t, daily[k])} for k in daily if k != "time"}

def window_sum(d, m1, d1, m2, d2):
    v = [x for dt, x in d.items() if x is not None and (m1, d1) <= (int(dt[5:7]), int(dt[8:10])) <= (m2, d2)]
    return v

def run(reg):
    crop, name, ctry, lat, lon, stage = reg
    base = ("https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s"
            "&start_date=1991-01-01&end_date=2020-12-31"
            "&daily=temperature_2m_mean,precipitation_sum,et0_fao_evapotranspiration&timezone=auto") % (lat, lon)
    obs = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
           "&daily=temperature_2m_mean,precipitation_sum,et0_fao_evapotranspiration"
           "&past_days=45&forecast_days=14&timezone=auto") % (lat, lon)
    try:
        A = idx(get(base)["daily"]); O = idx(get(obs, True)["daily"])
    except Exception as e:
        return {"crop": crop, "name": name, "err": str(e)}

    today = date.today()
    end_obs = today - timedelta(days=1)
    start_obs = end_obs - timedelta(days=29)
    # 近30天实况（按日历年月日窗口）
    m1, d1 = start_obs.month, start_obs.day
    m2, d2 = end_obs.month, end_obs.day
    def pick(dic):
        return [v for dt, v in dic.items() if v is not None and (m1, d1) <= (int(dt[5:7]), int(dt[8:10])) <= (m2, d2)]

    def clim(dic, agg):
        """逐年同期窗口聚合，返回 (气候均值, 逐年序列)"""
        ys = {}
        for dt, v in dic.items():
            if v is None: continue
            md = (int(dt[5:7]), int(dt[8:10]))
            if (m1, d1) <= md <= (m2, d2):
                ys.setdefault(dt[:4], []).append(v)
        ser = [agg(v) for v in ys.values() if len(v) >= 25]
        return (st.mean(ser) if ser else None), ser

    # 实况窗口只取最近这一轮
    cur_p = sum(pick(O["precipitation_sum"]))
    cur_t = st.mean(pick(O["temperature_2m_mean"]))
    cur_e = sum(pick(O["et0_fao_evapotranspiration"]))

    p_mean, p_ser = clim(A["precipitation_sum"], sum)
    t_mean, t_ser = clim(A["temperature_2m_mean"], st.mean)
    e_mean, e_ser = clim(A["et0_fao_evapotranspiration"], sum)

    # 未来 14 天
    futs = [d for d in O["precipitation_sum"] if d > today.isoformat()]
    fp = sum(O["precipitation_sum"][d] for d in futs if O["precipitation_sum"][d] is not None)
    ft = st.mean([O["temperature_2m_mean"][d] for d in futs if O["temperature_2m_mean"][d] is not None])
    fe = sum(O["et0_fao_evapotranspiration"][d] for d in futs if O["et0_fao_evapotranspiration"][d] is not None)
    fm1, fd1 = int(futs[0][5:7]), int(futs[0][8:10])
    fm2, fd2 = int(futs[-1][5:7]), int(futs[-1][8:10])
    def fclim(dic, agg):
        ys = {}
        for dt, v in dic.items():
            if v is None: continue
            md = (int(dt[5:7]), int(dt[8:10]))
            if (fm1, fd1) <= md <= (fm2, fd2):
                ys.setdefault(dt[:4], []).append(v)
        ser = [agg(v) for v in ys.values() if len(v) >= 12]
        return st.mean(ser) if ser else None
    fp_mean = fclim(A["precipitation_sum"], sum)
    ft_mean = fclim(A["temperature_2m_mean"], st.mean)

    def pct(cur, base):
        if not base: return None
        return round((cur - base) / base * 100, 0)

    pa, ta = pct(cur_p, p_mean), (cur_t - t_mean if t_mean is not None else None)
    fpa = pct(fp, fp_mean)
    fta = (ft - ft_mean) if ft_mean is not None else None
    wb = round((cur_p - cur_e) - (p_mean - e_mean), 1) if p_mean and e_mean else None

    # 风险规则（可复核，不掺人工判断）
    score, flags = 0, []
    if pa is not None and pa <= -35: score += 2; flags.append("降水偏少%d%%" % abs(pa))
    elif pa is not None and pa <= -20: score += 1; flags.append("降水偏少%d%%" % abs(pa))
    if pa is not None and pa >= 60: score += 2; flags.append("降水偏多%d%%" % pa)
    elif pa is not None and pa >= 30: score += 1; flags.append("降水偏多%d%%" % pa)
    if ta is not None and ta >= 2.0: score += 2; flags.append("均温偏高%.1f℃" % ta)
    elif ta is not None and ta <= -2.0: score += 2; flags.append("均温偏低%.1f℃" % abs(ta))
    if wb is not None and wb <= -15: score += 1; flags.append("水分亏缺%.0fmm" % abs(wb))
    lvl = "高" if score >= 4 else ("中高" if score == 3 else ("中" if score in (1, 2) else "低"))

    return {
        "crop": crop, "name": name, "ctry": ctry, "stage": stage,
        "p": round(cur_p), "p_clim": round(p_mean) if p_mean else None, "pa": pa,
        "t": round(cur_t, 1), "t_clim": round(t_mean, 1) if t_mean else None,
        "ta": round(ta, 1) if ta is not None else None,
        "wb": wb, "risk": lvl, "score": score, "flags": flags,
        "fp": round(fp), "fp_clim": round(fp_mean) if fp_mean else None, "fpa": fpa,
        "ft": round(ft, 1), "ft_clim": round(ft_mean, 1) if ft_mean else None,
        "fta": round(fta, 1) if fta is not None else None,
        "obs_end": end_obs.isoformat(), "fcst_end": futs[-1],
        "p_ser": [round(x) for x in p_ser], "t_ser": [round(x, 1) for x in t_ser],
    }

res = []
for i, r in enumerate(REGIONS):
    res.append(run(r))
    print("  [%d/%d] %s" % (i + 1, len(REGIONS), r[1]), flush=True)

ok = [r for r in res if "err" not in r]
bad = [r for r in res if "err" in r]
if ONLY:
    # 只补某一两个产区时不要整体覆盖 agri.json，按「作物+产区」合并回去
    base = json.load(open("agri.json", encoding="utf-8")) if os.path.exists("agri.json") else {"regions": [], "failed": []}
    idx = {"%s|%s" % (r["crop"], r["name"]): r for r in base.get("regions", [])}
    for r in ok:
        idx["%s|%s" % (r["crop"], r["name"])] = r
    got = {r["name"] for r in ok}
    fails = [f for f in (base.get("failed") or [])
             if (f.get("name") if isinstance(f, dict) else f) not in got] + bad
    json.dump({"regions": list(idx.values()), "failed": fails},
              open("agri.json", "w"), ensure_ascii=False)
else:
    json.dump({"regions": ok, "failed": bad}, open("agri.json", "w"), ensure_ascii=False)
print("ok", len(ok), "fail", len(bad))
for r in ok:
    print("%-4s %-14s 降水%4s/%4s(%s%%) 温%s/%s(%s) 风险%s %s" % (
        r["crop"], r["name"], r["p"], r["p_clim"], r["pa"], r["t"], r["t_clim"], r["ta"], r["risk"], ",".join(r["flags"])))
for r in bad:
    print("FAIL", r["name"], r["err"])
