# -*- coding: utf-8 -*-
"""CPC 赤道次表层温度距平 GIF（逐候滚动动画，540×405 / 16 帧）。

源头 https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ocean/anim/wkxzteq_anm.gif
约每周五前后更新。此前是手工抓（2026-12-14 审计时发现 12-11 新版漏抓），
现在进 ocean 段自动跑：下载后与站内文件逐字节比对，不同才覆盖。

图注（ocean.html 的 sec-read）里写的「最新一候中心」要人工按最后一帧核对，
PNG 截图只会截到 GIF 第一帧。
"""
import os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ocean/anim/wkxzteq_anm.gif"
DST = os.path.normpath(os.path.join(HERE, "..", "agrisky", "assets", "img", "cpc_subsurface_eq.gif"))


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    data = urllib.request.urlopen(req, timeout=120).read()
    if len(data) < 50000 or not data[:6] in (b"GIF89a", b"GIF87a"):
        print("FAIL GIF 校验不过：size=%d head=%r" % (len(data), data[:6]))
        return 1
    old = open(DST, "rb").read() if os.path.exists(DST) else b""
    if data == old:
        print("ok GIF 未变（%d B）" % len(data))
        return 0
    tmp = DST + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, DST)
    print("ok GIF 已更新（%d B，旧 %d B）" % (len(data), len(old)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
