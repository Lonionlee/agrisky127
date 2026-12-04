# -*- coding: utf-8 -*-
"""一次抓中央气象台三张降水 + 三张最高气温，落盘到站点 assets/img。

用法：python fetch_nmc.py [yyyymmdd]
  - 降水用 01UTC（北京 09 时）起报的 24/48/72 小时产品，发布时次 06 时；
  - 最高气温用 08 时起报的产品，当天 08UTC 前还没出，取不到就回退到前一天。
  - 每张间隔 5 秒，带随机参数防 CDN 截断；PIL 校验通过才覆盖站点文件。
"""
import os, sys, time, random, datetime, urllib.request
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, '..', 'agrisky', 'assets', 'img')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
FFFS = ['024', '048', '072']


def url(kind, fff, day):
    y, m, d = day[:4], day[4:6], day[6:8]
    if kind == 'rain':
        name = f'SEVP_NMC_STFC_SFER_ER24_ACHN_L88_P9_{day}0100{fff}00.JPG'
        return f'https://image.nmc.cn/product/{y}/{m}/{d}/STFC/medium/{name}'
    name = f'SEVP_NMC_RFFC_SNWFD_ETM_ACHN_L88_P9_{day}0800{fff}12.jpg'
    return f'https://image.nmc.cn/product/{y}/{m}/{d}/RFFC/medium/{name}'


def grab(kind, fff, day, out):
    u = url(kind, fff, day) + f'?v={random.randint(100000, 999999)}'
    try:
        raw = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
    except Exception as e:
        return f'FAIL {out} {e}'
    tmp = os.path.join(HERE, '_nmc_new', out + '.tmp')
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    open(tmp, 'wb').write(raw)
    try:
        im = Image.open(tmp)
        im.load()
    except Exception as e:
        os.remove(tmp)
        return f'FAIL {out} 图片损坏 {e}'
    if im.width < 600 or im.height < 400:
        os.remove(tmp)
        return f'FAIL {out} 尺寸可疑 {im.size}'
    os.replace(tmp, os.path.join(IMG, out))
    return f'ok  {out}  {len(raw)//1024}KB  {im.width}x{im.height}  {day}'


def grab_set(kind, prefix):
    """先试今天，失败整体回退到昨天。"""
    today = datetime.date.today()
    for back in (0, 1):
        day = (today - datetime.timedelta(days=back)).strftime('%Y%m%d')
        res = []
        for i, fff in enumerate(FFFS):
            res.append(grab(kind, fff, day, f'{prefix}{i+1}.jpg'))
            time.sleep(5)
        if all(r.startswith('ok') for r in res):
            return day, res
        print(f'     {kind} {day} 未取全，回退前一天')
    return None, res


def main():
    day_arg = sys.argv[1] if len(sys.argv) > 1 else None
    if day_arg:
        for kind, prefix in (('rain', 'nmc_rain'), ('tmax', 'nmc_tmax')):
            for i, fff in enumerate(FFFS):
                print(grab(kind, fff, day_arg, f'{prefix}{i+1}.jpg'))
                time.sleep(5)
        return 0
    for kind, prefix in (('rain', 'nmc_rain'), ('tmax', 'nmc_tmax')):
        d, res = grab_set(kind, prefix)
        for r in res:
            print(r)
        print(f'     {kind} 采用时次 {d or "未更新，保留旧图"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
