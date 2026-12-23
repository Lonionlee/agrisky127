# -*- coding: utf-8 -*-
"""合并 panel.json 与 daily.json，产出 site/assets/data.js"""
import json, os
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(HERE, 'panel.json'), encoding='utf-8'))
D = json.load(open(os.path.join(HERE, 'daily.json'), encoding='utf-8'))

G = ['北美', '南美', '黑海', '南亚', '东南亚', '中国']
pts = D['points']
groups = []

for g in G:
    rs = [p for p in pts if p['group'] == g]
    if not rs:
        continue
    n = len(rs)
    L = len(rs[0]['t'])
    cut = rs[0]['cut']

    def avg(key):
        out = []
        for i in range(L):
            vs = [r[key][i] for r in rs if r[key][i] is not None]
            out.append(round(sum(vs) / len(vs), 2) if vs else None)
        return out

    T, Pr, Tc, Pc, Ts = (avg(k) for k in ('t', 'p', 'tc', 'pc', 'ts'))
    fut = slice(cut, L)
    p7 = slice(cut, cut + 7)
    q7 = slice(cut + 7, L)

    def sm(arr, sl):
        v = [x for x in arr[sl] if x is not None]
        return round(sum(v), 1) if v else None

    def mn(arr, sl):
        v = [x for x in arr[sl] if x is not None]
        return round(sum(v) / len(v), 1) if v else None

    def dif(a, b):
        """两边都有值才算差值；后段预报没覆盖到的那几天会让 mn() 返回 None。"""
        return round(a - b, 1) if (a is not None and b is not None) else None

    # 预报只覆盖到第 7–8 天，气候态若按满 14 天求和，分母就被拉大，
    # 距平会系统性偏负（2026-11-26 修）。这里按「有预报的那些天」对齐。
    pidx = [i for i in range(cut, L) if Pr[i] is not None]
    tidx = [i for i in range(cut, L) if T[i] is not None]
    rain14 = round(sum(Pr[i] for i in pidx), 1) if pidx else None
    rain14c = round(sum(Pc[i] for i in pidx), 1) if pidx else None
    t14 = round(sum(T[i] for i in tidx) / len(tidx), 1) if tidx else None
    t14c = round(sum(Tc[i] for i in tidx) / len(tidx), 1) if tidx else None
    groups.append({
        'g': g,
        'n': n,
        'names': [r['name'] for r in rs],
        'crops': sorted({r['crop'] for r in rs}),
        'cut': cut,
        't': T, 'p': Pr, 'tc': Tc, 'pc': Pc, 'ts': Ts,
        'rain14': rain14, 'rain14c': rain14c,
        'dep': round((rain14 - rain14c) / rain14c * 100) if rain14c else None,
        't14': t14, 't14c': t14c, 'ta': dif(t14, t14c),
        'r1': sm(Pr, p7), 'r2': sm(Pr, q7),
        't1': mn(T, p7), 't2': mn(T, q7),
        'a1': dif(mn(T, p7), mn(Tc, p7)),
        'a2': dif(mn(T, q7), mn(Tc, q7)),
        'rd': sum(1 for x in Pr[fut] if x and x >= 1),
        'mx': round(max([x for x in Pr[fut] if x] or [0]), 1),
        'rain7c': sm(Pc, p7), 'rain7c2': sm(Pc, q7),
    })

# monthly.json 是本地遗留中间产物（fetch_monthly.py 产，refresh 清单已不跑该脚本），
# CI 上不存在；这里只取一个 src 展示字符串，缺了就用 monthly2 的 src 兜底。
_monp = os.path.join(HERE, 'monthly.json')
MON = json.load(open(_monp, encoding='utf-8')) if os.path.exists(_monp) else None
MON2 = json.load(open(os.path.join(HERE, 'monthly2.json'), encoding='utf-8'))
FC = json.load(open(os.path.join(HERE, 'fcst.json'), encoding='utf-8'))
F15 = json.load(open(os.path.join(HERE, 'f15.json'), encoding='utf-8'))

out = dict(P)
out['seas'] = MON2['regions']
out['seas_meta'] = {'n': len(MON2['regions']), 'src': MON2['src'], 'base': MON2['base']}

# 季风季（6–9 月）累计降水：常年 vs 2026
MONSOON = [('小麦·北方邦', '印度·北方邦'), ('白糖·马哈拉施特拉', '印度·马哈拉施特拉'),
           ('白糖·卡纳塔克', '印度·卡纳塔克'), ('白糖·那空沙旺', '泰国·那空沙旺'),
           ('白糖·乌隆', '泰国·乌隆'), ('小麦·河北·石家庄', '中国·石家庄'),
           ('玉米·山东·潍坊', '中国·潍坊'), ('玉米·黑龙江·绥化', '中国·绥化')]
mm = []
for k, lab in MONSOON:
    o = MON2['regions'].get(k)
    if not o:
        continue
    p = o['p']
    now = [p['last'][i] for i in (5, 6, 7, 8)]
    cl = [p['clim'][i] for i in (5, 6, 7, 8)]
    if any(v is None for v in now) or any(v is None for v in cl):
        continue
    mm.append({'n': lab, 'now': round(sum(now)), 'clim': round(sum(cl)),
               'dep': round((sum(now) - sum(cl)) / sum(cl) * 100)})
out['monsoon'] = mm
# 玉米产区积温：4/1–10/15 标准口径（Tmax 截断 30℃、Tmin 下限 10℃，活动积温 + 有效积温）
# gdd.json 缺失（如 CI 冷启动且 fetch_gdd 挂掉）时跳过该块，页面 corn 板块沿用前端旧值
_gddp = os.path.join(HERE, 'gdd.json')
if os.path.exists(_gddp):
    GDD = json.load(open(_gddp, encoding='utf-8'))
    out['corn'] = GDD['corn']
    out['corn_days'] = GDD['days']
    out['corn_meta'] = {'season': GDD['season'], 'rule': GDD['rule'],
                        'src': GDD['src'], 'base': GDD['base']}
out['fcst'] = FC
out['f15'] = F15['points']
out['meta']['fcst_src'] = 'NOAA/CPC 官方 RONI 展望（分位数）'
# 2026-12-23：当年降水切 ERA5（POWER 当年格点损坏），源标注带两段口径说明
out['meta']['monthly_src'] = (MON or MON2).get('src', 'NASA POWER (MERRA-2)')
_tail = MON2.get('tail_src')   # 尾段口径说明由 update_monthly_tail 写进 MON2
if _tail:
    out['meta']['monthly_src'] += '；当年降水为 ERA5 逐日求和（POWER 当年格点损坏，12-23 切换）'
# 月度覆盖末月不再写死：优先用 monthly2.json 的 end，否则按各产区 last 的末个非空月推断
_me = MON2.get('end')
if not _me:
    _idx = max((i for o in MON2['regions'].values()
                for i, v in enumerate(o['t']['last']) if v is not None), default=None)
    _me = '%d-%02d' % (2026, _idx + 1) if _idx is not None else '2026-09'
out['meta']['monthly_end'] = _me
out['seas_meta']['end'] = _me
out['meta']['fcst_start'] = D['fcst_start']
out['meta']['fcst_end'] = D['fcst_end']
out['outlook'] = {'groups': groups, 'days': D['points'][0]['days'], 'past': D['points'][0]['past']}

DR = json.load(open(os.path.join(HERE, 'drought.json'), encoding='utf-8'))
out['drought'] = {'pts': DR['pts'], 'last': DR['last'], 'src': DR['src'], 'base': DR['base'],
                  'usdm_date': '2026-12-15', 'usdm_img': 'assets/img/usdm_20261215.png'}

CY = json.load(open(os.path.join(HERE, 'city.json'), encoding='utf-8'))
out['cities'] = {'list': CY['cities'], 'built': CY['built'], 'base': CY['base'],
                 'src_t': CY['src_t'], 'src_f': CY['src_f']}

# 巴拉那河水位（INA 日更）。ina.json 缺失（如 CI 冷启动且 fetch_ina 挂掉）时跳过，
# 页面河运板块沿用前端旧值；序列太长会撑爆 data.js，只带末 92 天（约 3 个月）进页面
_inap = os.path.join(HERE, 'ina.json')
if os.path.exists(_inap):
    INA = json.load(open(_inap, encoding='utf-8'))
    keep = []
    for s in INA['series']:
        keep.append({'name': s['name'], 'alerta': s['alerta'], 'evac': s['evac'],
                     'pts': s['pts'][-92:]})
    _in_last = max(s['pts'][-1][0] for s in INA['series'])
    _in_meta = {'src': INA['src'], 'url': INA['url'], 'last': _in_last,
                'n_st': len(INA['stations'])}
    out['rivers'] = {'meta': _in_meta, 'series': keep,
                     'stations': INA['stations']}

js = 'window.DATA = ' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n'
open(os.path.join(HERE, '..', 'agrisky', 'assets', 'data.js'), 'w', encoding='utf-8').write(js)

print('groups', len(groups), 'bytes', len(js))
def f1(v, spec='+.1f'):
    return format(v, spec) if v is not None else 'NA'
for g in groups:
    print(f"{g['g']:4} 雨{g['rain14']:>6}/{g['rain14c']:>5} 距平{g['dep']:>4}% "
          f"温{g['t14']:>5}/{g['t14c']:>5} ({f1(g['ta'])}) 前7雨{g['r1']} 后7雨{g['r2']} "
          f"距平前{f1(g['a1'])}/后{f1(g['a2'])} 雨日{g['rd']}")
