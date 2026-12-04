# -*- coding: utf-8 -*-
"""逐日预报 + 逐日气候态，供天气展望页图文使用。"""
import json, os, time, hashlib, urllib.request
from datetime import date, timedelta
import statistics as st

REGIONS = [
    ("玉米", "美国玉米带·爱荷华", "美国", 42.0, -93.5, "北美"),
    ("玉米", "中国东北·长春", "中国", 43.9, 125.3, "中国"),
    ("玉米", "巴西·帕拉纳", "巴西", -24.5, -51.5, "南美"),
    ("大豆", "巴西·马托格罗索", "巴西", -12.5, -55.8, "南美"),
    ("大豆", "阿根廷·潘帕斯", "阿根廷", -33.0, -60.7, "南美"),
    ("大豆", "美国·伊利诺伊", "美国", 40.0, -88.6, "北美"),
    ("小麦", "乌克兰·赫尔松", "乌克兰", 46.6, 32.6, "黑海"),
    ("小麦", "俄罗斯·罗斯托夫", "俄罗斯", 47.2, 39.7, "黑海"),
    ("小麦", "美国·堪萨斯", "美国", 38.5, -98.4, "北美"),
    ("小麦", "中国·石家庄", "中国", 38.0, 114.5, "中国"),
    ("白糖", "巴西·圣保罗", "巴西", -21.5, -48.0, "南美"),
    ("白糖", "印度·马哈拉施特拉", "印度", 18.5, 74.0, "南亚"),
    ("白糖", "泰国·那空沙旺", "泰国", 15.7, 100.1, "东南亚"),
    ("棉花", "中国·新疆石河子", "中国", 44.3, 86.0, "中国"),
    ("棉花", "美国·德州拉伯克", "美国", 33.6, -101.8, "北美"),
    ("棕榈油", "印尼·廖内", "印尼", 0.5, 101.5, "东南亚"),
    ("棕榈油", "马来·柔佛", "马来", 1.9, 103.3, "东南亚"),
]

CACHE = "cache2"
os.makedirs(CACHE, exist_ok=True)


def get(url, retries=4, fresh=False):
    """fresh=True：把当天日期并进缓存 key。

    预报 URL 里的 past_days/forecast_days 是相对量、URL 本身不带日期，
    只按 md5(url) 做 key 会永久命中第一次抓的那份（2026-11-29 踩到：
    daily.json 的「预报」其实是 11/19 那一版，尾部只剩 4–6 天而且位置全错）。
    气候态（1991–2020，URL 带固定起止日）继续长期命中。
    """
    src = url + (("#" + date.today().isoformat()) if fresh else "")
    key = os.path.join(CACHE, hashlib.md5(src.encode()).hexdigest() + ".json")
    if os.path.exists(key):
        return json.load(open(key))
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=150) as r:
                d = json.loads(r.read().decode())
            json.dump(d, open(key, "w"))
            time.sleep(1.5)
            return d
        except Exception as e:
            last = e
            time.sleep(3 + i * 4)
    raise last


def main():
    today = date.today()
    f0 = today            # 预报首日
    days = [(f0 + timedelta(days=i)).isoformat() for i in range(14)]
    past_n = 7
    past = [(f0 - timedelta(days=i)).isoformat() for i in range(past_n, 0, -1)]

    out = []
    for crop, name, ctry, lat, lon, grp in REGIONS:
        fc = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
              "&daily=temperature_2m_mean,precipitation_sum&past_days=%d&forecast_days=14"
              "&timezone=auto") % (lat, lon, past_n)
        ar = ("https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s"
              "&start_date=1991-11-01&end_date=2020-12-31"
              "&daily=temperature_2m_mean,precipitation_sum&timezone=auto") % (lat, lon)
        try:
            F = get(fc, fresh=True)["daily"]
            A = get(ar)["daily"]
        except Exception as e:
            print("FAIL", name, e)
            continue

        ft = dict(zip(F["time"], F["temperature_2m_mean"]))
        fp = dict(zip(F["time"], F["precipitation_sum"]))

        # 逐日气候态：按 (月,日) 聚合 1991-2020
        tcl = {}
        pcl = {}
        for dt, tv, pv in zip(A["time"], A["temperature_2m_mean"], A["precipitation_sum"]):
            md = dt[5:]
            if tv is not None:
                tcl.setdefault(md, []).append(tv)
            if pv is not None:
                pcl.setdefault(md, []).append(pv)

        def series(daylist):
            t, p, tc, pc, ts = [], [], [], [], []
            for d in daylist:
                md = d[5:]
                t.append(None if ft.get(d) is None else round(ft[d], 1))
                p.append(None if fp.get(d) is None else round(fp[d], 1))
                tv = tcl.get(md, [])
                pv = pcl.get(md, [])
                tc.append(round(st.mean(tv), 1) if tv else None)
                pc.append(round(st.mean(pv), 1) if pv else None)
                ts.append(round(st.pstdev(tv), 1) if len(tv) > 1 else None)
            return t, p, tc, pc, ts

        ot, op, otc, opc, ots = series(past)
        nt, np_, ntc, npc, nts = series(days)

        out.append({
            "crop": crop, "name": name, "ctry": ctry, "group": grp,
            "past": past, "days": days,
            "t": ot + nt, "p": op + np_,
            "tc": otc + ntc, "pc": opc + npc, "ts": ots + nts,
            "cut": len(past),
        })
        print("ok", name, flush=True)

    json.dump({"fcst_start": days[0], "fcst_end": days[-1], "n": len(out), "points": out},
              open("daily.json", "w"), ensure_ascii=False)
    print("points", len(out))


if __name__ == "__main__":
    main()
