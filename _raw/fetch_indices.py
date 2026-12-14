# -*- coding: utf-8 -*-
"""刷新海洋指数原始文件（CPC / PSL 文本产品）。

策略：先下载、再校验，通过才覆盖同名 .txt；任一步失败都保留旧文件，
最后打印 FAILED 列表。绝不写占位数据。

校验三关：① 体积下限 ② 必须含指定关键字（防拿到 404 页面）③ 最新数据年不得倒退。

用法：python fetch_indices.py
"""
import os, re, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

# 文件名 : (URL, 最小体积, 必含关键字)
JOBS = {
    'oni.txt':     ('https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt', 18000, 'ANOM'),
    'roni.txt':    ('https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt', 10000, 'ANOM'),
    'pdo.txt':     ('https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.pdo.dat', 12000, 'PDO'),
    'soi3m.txt':   ('https://www.cpc.ncep.noaa.gov/data/indices/soi.3m.txt', 4000, 'JAN'),
    'soi_m.txt':   ('https://www.cpc.ncep.noaa.gov/data/indices/soi', 4000, 'TAHITI'),
    'ohc.txt':     ('https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ocean/index/heat_content_index.txt', 18000, '300m'),
    'wksst.txt':   ('https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for', 100000, 'Nino34'),
    'dmi.txt':     ('https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data', 15000, '1870'),
    # IOD 主源改 BoM 周值（PSL HadISST 那份 2026-07 起停更，6 月后全是 -9999 占位）
    'iod_bom.txt': ('https://www.bom.gov.au/clim_data/IDCK000072/iod_1.txt', 15000, '2008'),
    'nao.txt':     ('https://www.cpc.ncep.noaa.gov/products/precip/CWlink/pna/norm.nao.monthly.b5001.current.ascii.table', 5000, 'Jan'),
    'wpac850.txt': ('https://www.cpc.ncep.noaa.gov/data/indices/wpac850', 2000, '19'),
    'epac850.txt': ('https://www.cpc.ncep.noaa.gov/data/indices/epac850', 2000, '19'),
}

def latest_year(txt):
    """取有实际数值的行里最大的四位年份；全 -999.9 的占位行不算（SOI 文件会有）。"""
    best = 0
    for line in txt.splitlines():
        if line.count('-999.9') >= 6:      # 占位行
            continue
        for m in re.finditer(r'(19|20)\d{2}', line):
            y = int(m.group(0))
            if 1900 <= y <= 2100:
                best = max(best, y)
    return best

def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode('utf-8', 'replace')

def main():
    ok, same, bad = [], [], []
    for name, (url, minsize, must) in JOBS.items():
        path = os.path.join(HERE, name)
        old = open(path, encoding='utf-8', errors='replace').read() if os.path.exists(path) else ''
        try:
            new = fetch(url)
        except Exception as e:
            bad.append(f'{name}: 下载失败 {type(e).__name__} {e}')
            continue
        if len(new) < minsize:
            bad.append(f'{name}: 体积 {len(new)}B < {minsize}B，疑被截断，保留旧文件')
            continue
        if must not in new:
            bad.append(f'{name}: 缺关键字「{must}」，格式异常，保留旧文件')
            continue
        if latest_year(new) < latest_year(old):
            bad.append(f'{name}: 最新年 {latest_year(new)} 早于旧文件 {latest_year(old)}，保留旧文件')
            continue
        if new == old:
            same.append(f'{name}: 未更新（最新年 {latest_year(new)}）')
            continue
        open(path, 'w', encoding='utf-8', newline='').write(new)
        ok.append(f'{name}: {len(new)}B，最新年 {latest_year(new)}')

    print('== 已更新 ==')
    for x in ok: print(' ', x)
    if same:
        print('== 内容未变 ==')
        for x in same: print(' ', x)
    if bad:
        print('== 失败（旧文件已保留）==')
        for x in bad: print(' ', x)
        print('FAILED', len(bad))
    else:
        print('ALL_OK')

if __name__ == '__main__':
    main()
