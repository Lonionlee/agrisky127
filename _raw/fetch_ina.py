# -*- coding: utf-8 -*-
"""刷新阿根廷巴拉那河水位（INA alerta 系统，日更）。

出口物流链路：罗萨里奥港群承载阿根廷 8 成谷物出口船运，河道水位与吃水直接挂钩。
高水位=洪涝风险（上游城市达撤离线），退水后若转浅（如 2021 与 2025 的拉尼娜干旱）
同样压制装载吃水。故盯两头：当前值 vs 警戒/撤离线，以及 16 个月序列的走势。

接口（2026-12-23 验证）：
  站表  GET https://alerta.ina.gob.ar/geoserver/a5/wfs?service=WFS&version=2.0.0
        &request=GetFeature&typeNames=a5%3Aultimas_alturas_reporte&outputFormat=application/json
        （21 站：valor 当前值、alerta/evacuacion 警戒/撤离线、percentil、fecha、series_id）
  序列  GET https://alerta.ina.gob.ar/pub/datos/datos&seriesId=<id>
        &timeStart=<ISO>&timeEnd=<ISO>     （日度点，单位 m）

校验三关（同 fetch_indices.py 的规矩）：① 站数下限 ② 必含关键字 ③ 末值日期不倒退。
任一步失败保留旧文件，绝不写占位数据。

用法：python fetch_ina.py
"""
import json, os, urllib.request, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'ina.json')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

WFS = ('https://alerta.ina.gob.ar/geoserver/a5/wfs?service=WFS&version=2.0.0'
       '&request=GetFeature&typeNames=a5%3Aultimas_alturas_reporte'
       '&outputFormat=application/json&count=500')
SER = 'https://alerta.ina.gob.ar/pub/datos/datos&seriesId=%d&timeStart=%s&timeEnd=%s'

# 序列只抓研判台关心的 5 站：出口枢纽 2 个 + 上中游洪涝代表 3 个
SERIES = [
    # (站名, series_id)
    ('Rosario',        34),   # 谷物出口主港（警戒 5.00 / 撤离 5.25）
    ('Santa Fe',       30),   # 出口通道上游（警戒 5.30）
    ('Corrientes',     19),   # 上游洪峰代表（警戒 6.50）
    ('Goya',           23),
    ('Puerto Iguazú',   9),   # 最上游，本轮洪峰极值站
]

BACK = 500   # 回溯天数（约 16 个月，覆盖整个厄尔尼诺事件期）


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=75) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def main():
    # --- 站表（21 站全量当前状态）---
    d = fetch(WFS)
    feats = d.get('features', [])
    if len(feats) < 15:
        print('FAIL 站表只拿到 %d 站（<15），放弃' % len(feats))
        return 1
    stations = []
    for f in feats:
        p = f['properties']
        stations.append({
            'name': p['nombre'], 'rio': p['rio'], 'valor': p['valor'],
            'alerta': p['alerta'], 'evac': p['evacuacion'],
            'pctl': p.get('percentil'), 'fecha': p.get('fecha'),
            'sid': p['series_id'],
        })
    dates = [s['fecha'] for s in stations if s.get('fecha')]
    if not dates:
        print('FAIL 站表没有日期字段，放弃')
        return 1

    # --- 5 站历史序列 ---
    end = datetime.date.today().isoformat() + 'T00:00:00'
    start = (datetime.date.today() - datetime.timedelta(days=BACK)).isoformat() + 'T00:00:00'
    series, lines = [], []
    for name, sid in SERIES:
        d2 = fetch(SER % (sid, start, end))
        pts = [[p['timestart'][:10], p['valor']] for p in d2.get('data', [])
               if p.get('valor') is not None]
        if len(pts) < 30:
            print('FAIL %s 序列只有 %d 点（<30），放弃' % (name, len(pts)))
            return 1
        st = next(s for s in stations if s['sid'] == sid)
        series.append({'name': name, 'sid': sid, 'alerta': st['alerta'],
                       'evac': st['evac'], 'pts': pts})
        lines.append('%-14s %5d 点  %s→%s  末值 %.2f（警戒 %.2f）'
                     % (name, len(pts), pts[0][0], pts[-1][0], pts[-1][1], st['alerta']))

    # --- 不倒退检查：与旧文件比末值日期 ---
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT, encoding='utf-8'))
            old_last = max(s['pts'][-1][0] for s in old.get('series', []))
            new_last = max(s['pts'][-1][0] for s in series)
            if new_last < old_last:
                print('FAIL 末值日期倒退（%s < %s），保留旧文件' % (new_last, old_last))
                return 1
        except Exception as e:
            print('旧文件读不了（%s），继续覆盖' % e)

    out = {
        'src': 'INA（阿根廷国家水务研究所）SIyAH alerta 系统 · Prefectura Nacional 水尺',
        'url': 'https://alerta.ina.gob.ar/',
        'updated': datetime.datetime.now().isoformat(timespec='seconds'),
        'stations': stations,
        'series': series,
    }
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    print('OK   %d 站当前状态 + %d 站序列写入 ina.json' % (len(stations), len(series)))
    for l in lines:
        print('     ' + l)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
