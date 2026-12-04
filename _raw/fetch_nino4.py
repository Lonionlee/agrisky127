# -*- coding: utf-8 -*-
"""抓 CPC 周度 ENSO 幻灯片，把「Niño 四区相对海温距平」那一页渲染成 PNG。

用法：python fetch_nino4.py
产物：agrisky/assets/img/cpc_nino4_regions.png（封面页，2 倍分辨率）
      stdout 打印该页文本（含四区数值与图题），供页面文案核对。
"""
import os, io, re, sys, urllib.request, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(HERE, 'enso_slides.pdf')
OUT = os.path.join(HERE, '..', 'agrisky', 'assets', 'img', 'cpc_nino4_regions.png')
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
    """优先找带 Relative SST Anomalies 图题的页，退而求其次找 p4。"""
    for i, pg in enumerate(doc):
        t = pg.get_text() or ''
        if 'Relative SST' in t or 'Relative' in t and 'Ni' in t:
            return i
    return 3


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
