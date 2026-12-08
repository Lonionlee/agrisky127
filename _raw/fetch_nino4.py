# -*- coding: utf-8 -*-
"""抓 CPC 周度 ENSO 幻灯片，把「Niño 四区相对海温距平」那一页渲染成 PNG。

用法：python fetch_nino4.py
产物：_raw/nino4_page.png（四区页，仅作核对用，不进站点）
      stdout 打印该页文本（含四区相对距平与图题），页面表格的「官方图·相对」列取自这里。
"""
import os, io, re, sys, urllib.request, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(HERE, 'enso_slides.pdf')
OUT = os.path.join(HERE, 'nino4_page.png')
URL = ('https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/lanina/'
       'enso_evolution-status-fcsts-web.pdf')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}


def download(max_age_h=20):
    fresh = (os.path.exists(PDF) and
             (datetime.datetime.now() - datetime.datetime.fromtimestamp(os.path.getmtime(PDF))
              ).total_seconds() < max_age_h * 3600)
    if fresh:
        print('PDF 缓存仍新，跳过下载')
        return
    req = urllib.request.Request(URL + '?_=%d' % int(datetime.datetime.now().timestamp()), headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r:
        b = r.read()
    if len(b) < 1e6 or not b[:4] == b'%PDF':
        raise SystemExit('PDF 下载异常，%d 字节' % len(b))
    open(PDF, 'wb').write(b)
    print('PDF 已更新 %.1f MB' % (len(b) / 1e6))


def find_page(doc):
    """找「Niño Region SST Departures / Recent Evolution」那一页（四区柱状图）。

    注意：目录页也含 'Relative' 与 'Niño'，按关键词模糊匹配会命中封面/目录，
    必须锚定正文里的图题 'Niño Region SST Departures'。
    """
    for i, pg in enumerate(doc):
        t = ' '.join((pg.get_text() or '').split())
        if 'Niño Region SST Departures' in t or 'Nino Region SST Departures' in t:
            return i
    for i, pg in enumerate(doc):
        t = ' '.join((pg.get_text() or '').split())
        if 'Recent Evolution' in t and 'SST' in t:
            return i
    raise SystemExit('未找到四区页，PDF 结构可能变了')


def main():
    download()
    import pymupdf as fitz
    doc = fitz.open(PDF)
    i = find_page(doc)
    pg = doc[i]
    t = ' '.join((pg.get_text() or '').split())
    print('页 %d/%d' % (i + 1, len(doc)))
    print(t[:1200])
    pix = pg.get_pixmap(matrix=fitz.Matrix(2.2, 2.2))
    tmp = OUT + '.tmp.png'
    pix.save(tmp)
    os.replace(tmp, OUT)
    print('图已写 %s  %dx%d  %.0f KB' % (OUT, pix.width, pix.height,
                                        os.path.getsize(OUT) / 1024))
    # 顺便把 PDF 的时次写出来
    m = re.search(r'(\d{1,2}\s+\w+\s+20\d\d)', t)
    if m:
        print('图内日期线索:', m.group(1))


if __name__ == '__main__':
    main()
