# -*- coding: utf-8 -*-
"""抓最新一期 U.S. Drought Monitor，缩到 1300 宽落盘，并把 build_data.py 的
usdm_date / usdm_img 一起改掉。

用法：python fetch_usdm.py [--dry]
  USDM 每周四发布、数据截至当周二；这里从今天往回找 10 天，取最近一个存在的周二。
"""
import os, re, sys, urllib.request, datetime
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, '..', 'agrisky', 'assets', 'img')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
W = 1300


def latest_tuesday():
    """本周二往前找 10 天，返回最近一个已发布（周四已过）的周二。"""
    d = datetime.date.today()
    while d.weekday() != 1:          # 1 = Tuesday
        d -= datetime.timedelta(days=1)
    # 周二/周三还没有「本周二」这一期（要等周四发布），退到上周二；
    # 周一仍用上周二那期（上周四已发布），不能一起退——2026-12-14 踩过，退到了两周前。
    if datetime.date.today().weekday() in (1, 2):   # Tue/Wed
        d -= datetime.timedelta(days=7)
    return d


def try_get(day):
    s = day.strftime('%Y%m%d')
    u = f'https://droughtmonitor.unl.edu/data/png/{s}/{s}_usdm.png'
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
            b = r.read()
        if len(b) < 50000:
            return None
        return b
    except Exception:
        return None


def main():
    dry = '--dry' in sys.argv
    d = latest_tuesday()
    got = None
    for i in range(3):
        day = d - datetime.timedelta(days=7 * i)
        got = try_get(day)
        if got:
            break
    if not got:
        print('FAIL 近三周都没有取到 USDM，保留原图')
        return 1
    s = day.strftime('%Y%m%d')
    out = os.path.join(IMG, f'usdm_{s}.png')
    tmp = out + '.tmp'
    open(tmp, 'wb').write(got)
    im = Image.open(tmp)
    im.load()
    h = round(im.height * W / im.width)
    im.resize((W, h), Image.LANCZOS).save(tmp, format='PNG', optimize=True)
    os.replace(tmp, out)
    print(f'ok  USDM {s}  {os.path.getsize(out)//1024}KB  {W}x{h}')
    if dry:
        return 0
    # 改 build_data.py 里的期次
    p = os.path.join(HERE, 'build_data.py')
    src = open(p, encoding='utf-8').read()
    new = re.sub(r"'usdm_date': '[^']*', 'usdm_img': '[^']*'",
                 f"'usdm_date': '{day.isoformat()}', 'usdm_img': 'assets/img/usdm_{s}.png'",
                 src, count=1)
    if new != src:
        open(p, 'w', encoding='utf-8').write(new)
        print(f'    build_data.py 已指向 {day.isoformat()}')
    elif f"'usdm_date': '{day.isoformat()}'" in src:
        print(f'    build_data.py 已是 {day.isoformat()}，无需改动')
    else:
        print('    build_data.py 未匹配到 usdm 字段，需手工确认')
    return 0


if __name__ == '__main__':
    sys.exit(main())
