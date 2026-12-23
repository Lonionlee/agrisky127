# -*- coding: utf-8 -*-
"""NOAA/CPC 6-10 天展望：两张概率距平图 + 发布/有效期。

6-10 天是**逐日**产品（CPC 每工作日下午 3-4 时美东换图），所以不能按
「快照超 5 天才抓」的规则走，否则永远慢一两版。这里每次刷新都抓。

产出：
  ../agrisky/assets/img/noaa_610_prcp.png   (1200x927，原图 3300x2550 缩放)
  ../agrisky/assets/img/noaa_610_temp.png
  noaa610.json  {issue, valid, valid_md, lastmod, bytes}

抓完会顺手比对 ../agrisky/outlook.html 里写的时次，不一致就打印 PAGE_STALE，
提醒人去改正文（正文是手写解读，不自动生成——图变了判断也得重读）。
"""
import io, json, os, re, sys, datetime, urllib.request
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, '..', 'agrisky', 'assets', 'img')
PAGE = os.path.join(HERE, '..', 'agrisky', 'outlook.html')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
BASE = 'https://www.cpc.ncep.noaa.gov/products/predictions/610day/'
FIGS = (('610prcp.new.gif', 'noaa_610_prcp.png'), ('610temp.new.gif', 'noaa_610_temp.png'))
SIZE = (1200, 927)


def grab(url, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout)


def main():
    # 1) 文字产品里的发布时次与有效期（图上也有，但这里能机读）
    html = grab(BASE + 'fxus06.html').read().decode('utf-8', 'replace')
    txt = re.sub(r'<[^>]+>', ' ', html)
    txt = re.sub(r'[\u00a0\s]+', ' ', txt)
    # 有效期有三种写法：跨年「Dec 28, 2026 - Jan 01, 2027」、跨月「Nov 30 - Dec 04, 2026」、同月省略「Dec 01 - 05, 2026」
    m_v = re.search(r'Valid:\s*([A-Z][a-z]{2} \d{1,2}(?:, \d{4})? - (?:[A-Z][a-z]{2} )?\d{1,2}, \d{4})\s*\(6-10 Day', txt)
    m_i = re.search(r'Issued:\s*([A-Z][a-z]{2} \d{1,2}, \d{4})', txt)
    if not (m_v and m_i):
        print('FAIL 解析不到 6-10 天的 Valid/Issued，放弃（不覆盖旧图）')
        return 1
    valid, issue = m_v.group(1), m_i.group(1)

    # 2) 两张图：先下到内存，PIL 校验通过才落盘
    out = {}
    for src, dst in FIGS:
        r = grab(BASE + src)
        lastmod = r.headers.get('Last-Modified')
        raw = r.read()
        im = Image.open(io.BytesIO(raw))
        im.load()
        if im.size != (3300, 2550):
            print(f'FAIL {src} 尺寸异常 {im.size}，期望 (3300, 2550)，保留旧图')
            return 1
        tmp = os.path.join(IMG, dst + '.tmp')
        im.convert('RGB').resize(SIZE, Image.LANCZOS).save(tmp, 'PNG', optimize=True)
        os.replace(tmp, os.path.join(IMG, dst))
        out[dst] = {'bytes': len(raw), 'lastmod': lastmod}
        print(f'ok  {dst:<20} {len(raw)/1024:.0f}KB  Last-Modified={lastmod}')

    # 3) "Nov 28 - Dec 02, 2026" -> "11/28–12/02"
    mm = {'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4, 'May': 5, 'Jun': 6,
          'Jul': 7, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12}
    # 有效期有两种写法：跨月「Nov 30 - Dec 04, 2026」与同月省略「Dec 01 - 05, 2026」
    mv = re.match(r'([A-Z][a-z]{2}) (\d{1,2})(?:, \d{4})? - (?:([A-Z][a-z]{2}) )?(\d{1,2}), (\d{4})$', valid.strip())
    if not mv:
        print(f'FAIL 有效期格式不认识：{valid}')
        return 1
    m1, dd1, m2, dd2 = mv.group(1), mv.group(2), mv.group(3) or mv.group(1), mv.group(4)
    vmd = f'{mm[m1]:02d}/{int(dd1):02d}–{mm[m2]:02d}/{int(dd2):02d}'
    im_ = issue.replace(',', '').split()
    issue_md = f'{mm[im_[0]]}/{int(im_[1]):02d}'

    meta = {'issue': issue, 'valid': valid, 'issue_md': issue_md, 'valid_md': vmd,
            'fetched': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), 'figs': out}
    json.dump(meta, open(os.path.join(HERE, 'noaa610.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(f'     {issue_md} 发布，有效 {vmd}')

    # 4) 页面时次是否跟上了
    try:
        page = open(PAGE, encoding='utf-8').read()
        if vmd in page:
            print('     PAGE_OK 正文时次已是本版')
        else:
            print(f'     PAGE_STALE 正文时次需改为「{issue_md} 发布，有效 {vmd}」，图注也要按新图重读')
    except OSError:
        print('     PAGE_SKIP 读不到 outlook.html')
    return 0


if __name__ == '__main__':
    sys.exit(main())
