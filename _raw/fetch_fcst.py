# -*- coding: utf-8 -*-
"""抓 NOAA/CPC 官方 RONI 展望（分位数）与 ENSO 诊断结论。"""
import json, os, re, html, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "ignore")


def strip_html(seg):
    t = re.sub(r"<(script|style).*?</\1>", " ", seg, flags=re.S)
    t = re.sub(r"</t[dh]>", "|", t)
    t = re.sub(r"</tr>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    return t


SEASON_MONTHS = {
    "OND": ("10-12月", 10), "NDJ": ("11-1月", 11), "DJF": ("12-2月", 12),
    "JFM": ("1-3月", 1), "FMA": ("2-4月", 2), "MAM": ("3-5月", 3),
    "AMJ": ("4-6月", 4), "MJJ": ("5-7月", 5), "JJA": ("6-8月", 6),
}


def main():
    url = "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/outlook/"
    h = get(url)
    m = re.search(r'<table id="outlook-table".*?</table>', h, re.S)
    if not m:
        raise SystemExit("outlook table not found")
    seg = strip_html(m.group(0))
    seasons = []
    for line in seg.split("\n"):
        cells = [c.strip() for c in line.split("|") if c.strip()]
        if len(cells) < 8:
            continue
        head = cells[0].split()[0] if cells[0].split() else ""
        if head not in SEASON_MONTHS:
            continue
        try:
            vals = [float(x) for x in cells[1:8]]
        except ValueError:
            continue
        label, start = SEASON_MONTHS[head]
        seasons.append({
            "code": head, "label": label, "m": start,
            "p5": vals[0], "p15": vals[1], "p25": vals[2], "p50": vals[3],
            "p75": vals[4], "p85": vals[5], "p95": vals[6],
        })

    issued = ""
    mi = re.search(r"Issued\s+([A-Z][a-z]+ \d{4})", html.unescape(re.sub(r"<[^>]+>", " ", h)))
    if mi:
        issued = mi.group(1)

    # 诊断结论
    d = get("https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml")
    dt = re.sub(r"<[^>]+>", " ", d)
    dt = html.unescape(dt)
    dt = re.sub(r"\s+", " ", dt)
    status = ""
    ms = re.search(r"ENSO Alert System Status:\s*(.{0,60}?)\s*Synopsis", dt)
    if ms:
        status = ms.group(1)
    syn = ""
    m2 = re.search(r"Synopsis:\s*(.{0,400}?)(?:Compared to|The |$)", dt)
    if m2:
        syn = m2.group(1).strip()

    out = {"issued": issued or "2026-11", "status": status, "synopsis": syn,
           "src": "NOAA/CPC RONI Outlook", "seasons": seasons,
           "url": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/outlook/"}
    json.dump(out, open(os.path.join(HERE, "fcst.json"), "w"), ensure_ascii=False, indent=1)
    print("issued", out["issued"], "| status", status)
    print("synopsis", syn[:160])
    for s in seasons:
        print("  %s %-8s p5=%.2f p50=%.2f p95=%.2f" % (s["code"], s["label"], s["p5"], s["p50"], s["p95"]))


if __name__ == "__main__":
    main()
