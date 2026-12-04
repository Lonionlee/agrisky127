# -*- coding: utf-8 -*-
"""乌克兰 / 巴西 16 天逐日预报（Open-Meteo forecast，独立配额）"""
import json, os, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PTS = [
    ("乌克兰", "赫尔松", 46.6, 32.6),
    ("巴西", "马托格罗索", -12.5, -55.8),
    ("巴西", "帕拉纳", -24.5, -51.5),
]
VARS = "precipitation_sum,temperature_2m_mean,temperature_2m_max,temperature_2m_min"


def get(url):
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except Exception:
            time.sleep(3 + i * 3)
    raise SystemExit("failed " + url)


out = []
for ctry, name, lat, lon in PTS:
    url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&daily=%s"
           "&forecast_days=16&timezone=auto" % (lat, lon, VARS))
    d = get(url)["daily"]
    days = d["time"]
    p = d["precipitation_sum"]
    t = d["temperature_2m_mean"]
    tx = d["temperature_2m_max"]
    tn = d["temperature_2m_min"]
    out.append({
        "ctry": ctry, "name": name, "lat": lat, "lon": lon,
        "days": days, "p": p, "t": t, "tx": tx, "tn": tn,
        "rain": round(sum(x for x in p if x), 1),
        "rain7": round(sum(x for x in p[:7] if x), 1),
        "rain8": round(sum(x for x in p[7:] if x), 1),
        "tmean": round(sum(x for x in t if x is not None) / len([x for x in t if x is not None]), 1),
        "txmax": max(x for x in tx if x is not None),
        "txmean": round(sum(x for x in tx if x is not None) / len([x for x in tx if x is not None]), 1),
        "wet": sum(1 for x in p if x and x >= 1),
    })
    print(ctry, name, "15/16天 雨", out[-1]["rain"], "mm | 均温", out[-1]["tmean"],
          "| 最高", out[-1]["txmax"], "| 雨日", out[-1]["wet"])
    time.sleep(1.2)

json.dump({"src": "Open-Meteo (ECMWF/GFS 混合)", "points": out},
          open(os.path.join(HERE, "f15.json"), "w"), ensure_ascii=False)
print("ok", len(out))
