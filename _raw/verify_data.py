# -*- coding: utf-8 -*-
"""三道数据校准：更新流程的最后一道关卡（build_data 之后、_smoke 之前跑）。

用法：python verify_data.py          # 读 agrisky/assets/data.js，三道校准，写回 meta.audit
      exit code：任何 FAIL = 1（refresh.py 会记为失败步骤，CI 可见）

三道校准（对应「更新的时候做 3 次数据校准」）：
  校准一 · 跨源一致性 —— 同一气候状态多口径互证（Niño3.4/ONI/RONI、SOI 反相、
                          分级双口径、河水站表 vs 序列、区域戳 vs 汇总戳）
  校准二 · 新鲜度     —— 每个数据块末值日期 vs 该源发布节奏的容忍窗
  校准三 · 物理合理性 —— 数值域上下限 + 相邻期跳变检测

定级：PASS 正常；WARN 超出经验带宽但尚可解释（记观察）；FAIL 数据可疑（阻断 exit 0）。
阈值都定得宽——宁可少报 FAIL，也别把正常波动标成事故（绿灯陷阱的反面教训）。
"""
import json, os, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
JS = os.path.join(ROOT, 'agrisky', 'assets', 'data.js')

TODAY = datetime.date.today()
items = []          # [(级别, 文本)] 级别 ∈ 'PASS'/'WARN'/'FAIL'
n_fail = n_warn = 0

def rec(level, text):
    global n_fail, n_warn
    if level == 'WARN': n_warn += 1
    if level == 'FAIL': n_fail += 1
    items.append((level, text))

def d(s):
    try: return datetime.date.fromisoformat(str(s)[:10])
    except Exception: return None

def days_ago(s):
    x = d(s)
    return (TODAY - x).days if x else None

def month_lag(ym):
    """月索引距今几个月（'2026-11' → 今 12 月为 1）。"""
    try:
        y, m = str(ym)[:7].split('-')
        return (TODAY.year - int(y)) * 12 + (TODAY.month - int(m))
    except Exception:
        return None

# ---------- 读 ----------
if not os.path.exists(JS):
    print('FAIL data.js 不存在'); sys.exit(1)
raw = open(JS, encoding='utf-8').read()
DATA = json.JSONDecoder().raw_decode(raw, len('window.DATA = '))[0]
M = DATA.get('meta') or {}
ST = DATA.get('stats') or {}
if not M or not ST:
    print('FAIL data.js 缺 meta/stats 块'); sys.exit(1)

# ================= 校准一 · 跨源一致性 =================
rec('PASS', '校准一 · 跨源一致性')
tri = []
for k in ('nino', 'oni', 'roni'):
    v = ST.get(k, {}).get('latest')
    if isinstance(v, (int, float)): tri.append((k, float(v)))
if len(tri) == 3:
    vals = [v for _, v in tri]
    if all(v > 0 for v in vals) or all(v < 0 for v in vals):
        rec('PASS', f"  三口径同号：{' / '.join(f'{k}={v:+.2f}' for k, v in tri)}")
    else:
        rec('FAIL', f"  三口径符号不一致：{' / '.join(f'{k}={v:+.2f}' for k, v in tri)}（多源矛盾，结论降级）")
    spread = max(vals) - min(vals)
    if spread > 1.5:
        rec('WARN', f"  三口径极差 {spread:.2f}℃ > 1.5（口径分歧偏大，引用前核对）")
else:
    rec('WARN', f'  三口径不全（{[k for k, _ in tri]}），跳过互证')

lv1, lv2 = ST.get('level'), ST.get('level_roni')
if lv1 and lv2:
    order = ['中性', '厄尔尼诺', '强厄尔尼诺', '超强厄尔尼诺',
             '拉尼娜', '强拉尼娜', '超强拉尼娜']
    def tier(x):
        for i, t in enumerate(order):
            if t in str(x): return i
        return -1
    a, b = tier(lv1), tier(lv2)
    if a < 0 or b < 0:
        rec('WARN', f'  分级口径无法解析：{lv1} / {lv2}')
    elif abs(a - b) >= 2 and abs(a - b) != 5:
        rec('FAIL', f'  两套分级差两档以上：{lv1} vs {lv2}')
    elif a != b and abs(a - b) != 5:
        rec('WARN', f'  两套分级差一档：{lv1} vs {lv2}（绝对/相对口径常态）')
    else:
        rec('PASS', f'  两套分级一致：{lv1}')

nv, sv = ST.get('nino', {}).get('latest'), ST.get('soi', {}).get('latest')
if isinstance(nv, (int, float)) and abs(nv) >= 1.0 and isinstance(sv, (int, float)):
    if (nv > 0) == (sv > 0):
        rec('FAIL', f'  SOI 与 Niño3.4 同号：nino={nv:+.2f} / soi={sv:+.1f}（强事件下应反相）')
    else:
        rec('PASS', f'  SOI 反相确认：nino={nv:+.2f} / soi={sv:+.1f}')

RV = DATA.get('rivers') or {}
ros = next((s for s in RV.get('series', []) if s.get('name') == 'Rosario'), None)
ros_st = next((s for s in RV.get('stations', []) if s.get('nombre') == 'Rosario'), None)
if ros and ros_st:
    tail = ros['pts'][-1][1] if ros.get('pts') else None
    if isinstance(tail, (int, float)) and isinstance(ros_st.get('valor'), (int, float)):
        gap = abs(tail - ros_st['valor'])
        if gap > 0.3:
            rec('WARN', f'  Rosario 站表 {ros_st["valor"]:.2f} vs 序列末点 {tail:.2f} 差 {gap:.2f}m（两接口不同步）')
        else:
            rec('PASS', f'  Rosario 站表/序列互证一致（{tail:.2f}m）')

obs_ends = [r.get('obs_end') for r in (DATA.get('agri') or {}).get('regions', []) if r.get('obs_end')]
if obs_ends and M.get('obs_end'):
    newest = max(obs_ends)
    if d(newest) != d(M['obs_end']):
        rec('WARN', f"  汇总戳 obs_end={M['obs_end']} vs 区域最新 {newest}（以区域为准看）")
    else:
        rec('PASS', f'  区域戳与汇总戳一致（{newest}）')

# ================= 校准二 · 新鲜度 =================
rec('PASS', '校准二 · 新鲜度')
def fresh(label, val, warn_d, fail_d, kind='date'):
    if kind == 'date':
        x = days_ago(val)
        if x is None: rec('WARN', f'  {label}：{val} 无法解析'); return
        if x > fail_d: rec('FAIL', f'  {label}：{val} 落后 {x} 天 > {fail_d}')
        elif x > warn_d: rec('WARN', f'  {label}：{val} 落后 {x} 天 > {warn_d}')
        else: rec('PASS', f'  {label}：{val}（{x} 天前）')

def fresh_m(label, val, warn_m, fail_m):
    x = month_lag(val)
    if x is None: rec('WARN', f'  {label}：{val} 无法解析'); return
    if x > fail_m: rec('FAIL', f'  {label}：{val} 落后 {x} 个月 > {fail_m}')
    elif x > warn_m: rec('WARN', f'  {label}：{val} 落后 {x} 个月 > {warn_m}')
    else: rec('PASS', f'  {label}：{val}（{x} 个月前）')

b = d(M.get('built'))
if b == TODAY: rec('PASS', f'  built：今天')
elif b == TODAY - datetime.timedelta(days=1): rec('WARN', '  built：昨天（凌晨构建属正常）')
else: rec('FAIL', f"  built：{M.get('built')} 距今 {(TODAY - b).days if b else '?'} 天")

fresh('实况 obs_end', M.get('obs_end'), 2, 4)
fs, fe = d(M.get('fcst_start')), d(M.get('fcst_end'))
if fs:
    off = (fs - TODAY).days
    if not (-2 <= off <= 2): rec('WARN', f'  预报起点 fcst_start={M.get("fcst_start")} 距今 {off:+d} 天')
    else: rec('PASS', f'  预报起点 fcst_start：{M.get("fcst_start")}')
if fe and fe < TODAY: rec('FAIL', f'  预报终点 fcst_end={M.get("fcst_end")} 已成过去')
elif fe: rec('PASS', f'  预报终点 fcst_end：{M.get("fcst_end")}')

fresh_m('Niño3.4 周值', M.get('nino_end'), 1, 2)
fresh_m('IOD 周值', M.get('iod_end'), 1, 2)
fresh_m('ONI 月值', M.get('oni_end'), 2, 4)
fresh_m('SOI 月值', M.get('soi_end'), 2, 4)
for k in ('pdo_end', 'nao_end', 'ohc_end', 'wap_end', 'heat_end', 'monthly_end'):
    fresh_m(k, M.get(k), 1, 3)
fresh('河水 last', (RV.get('meta') or {}).get('last'), 2, 4) if RV else None
DR = DATA.get('drought') or {}
if DR.get('last'): fresh_m('干旱 drought.last（季度滚动）', DR.get('last'), 2, 4)
fresh('USDM', DR.get('usdm_date'), 10, 18) if DR.get('usdm_date') else None
nr = M.get('n_region')
if isinstance(nr, (int, float)):
    if nr < 20: rec('FAIL', f'  产区覆盖 n_region={nr} < 20（大面积抓取失败）')
    else: rec('PASS', f'  产区覆盖：{int(nr)} 个')

# ================= 校准三 · 物理合理性 =================
rec('PASS', '校准三 · 物理合理性')
BOUNDS = {'nino': 6, 'oni': 3.5, 'roni': 3.5, 'pdo': 6, 'nao': 4, 'iod': 3,
          'soi': 50, 'walker': 5, 'wpac': 15, 'epac': 15}
for k, lim in BOUNDS.items():
    v = ST.get(k, {}).get('latest')
    if isinstance(v, (int, float)) and abs(v) > lim:
        rec('FAIL', f'  {k}={v:+.2f} 越界 |x|>{lim}')
hb = (ST.get('heat') or {})
for kk, vv in hb.items():
    if isinstance(vv, (int, float)) and abs(vv) > 15:
        rec('FAIL', f'  heat.{kk}={vv:+.2f} 越界 |x|>15')

JUMPS = {'nino': 1.2, 'oni': 1.0, 'roni': 0.8, 'iod': 1.5, 'pdo': 2.5,
         'nao': 3.5, 'soi': 15, 'ohc': 8, 'walker': 3}
for k, lim in JUMPS.items():
    st = ST.get(k) or {}
    a, c = st.get('latest'), st.get('prev')
    if isinstance(a, (int, float)) and isinstance(c, (int, float)) and abs(a - c) > lim:
        rec('WARN', f'  {k} 相邻期跳变 {c:+.2f}→{a:+.2f}（差 {abs(a-c):.2f} > {lim}）')

wk = (ST.get('nino') or {}).get('weekly_recent') or []
for i in range(1, len(wk)):
    if abs(wk[i] - wk[i-1]) > 1.2:
        rec('FAIL', f'  nino 周序列跳变 wk[{i-1}]={wk[i-1]:+.2f}→wk[{i}]={wk[i]:+.2f}')
        break

bad_ag = 0
for r in (DATA.get('agri') or {}).get('regions', []):
    ta, pa, fta = r.get('ta'), r.get('pa'), r.get('fta')
    if isinstance(ta, (int, float)) and abs(ta) > 25: bad_ag += 1
    if isinstance(pa, (int, float)) and pa < -100: bad_ag += 1
    if isinstance(pa, (int, float)) and pa > 400:
        # 小基数站点（如那空沙旺 30 天常年仅 8mm）百分比天然放大：
        # 绝对距平不足 50mm 的按物理合理放行，只有量级也异常才算越界
        pv, pc = r.get('p'), r.get('p_clim')
        small = isinstance(pv, (int, float)) and isinstance(pc, (int, float)) and abs(pv - pc) < 50
        if not small: bad_ag += 1
    if isinstance(fta, (int, float)) and abs(fta) > 25: bad_ag += 1
if bad_ag:
    rec('FAIL', f'  产区距平越界 {bad_ag} 处（|ta/fta|>25℃ 或 pa 出 [-100,400]%）')
else:
    rec('PASS', f"  产区距平域内（{len((DATA.get('agri') or {}).get('regions', []))} 区）")

bad_dr = 0
for p in (DR.get('pts') or []):
    for f in ('p3_pct', 'p12_pct', 'sm_pct'):
        v = p.get(f)
        if isinstance(v, (int, float)) and not (0 <= v <= 100):
            bad_dr += 1
if bad_dr: rec('FAIL', f'  干旱百分位越界 {bad_dr} 处（出 [0,100]）')

for s in RV.get('stations', []):
    v, al = s.get('valor'), s.get('alerta')
    if not isinstance(v, (int, float)) or not (0 < v < 40):
        rec('FAIL', f"  河站 {s.get('nombre')} valor={v} 越界"); break
    if not isinstance(al, (int, float)) or al <= 0:
        rec('FAIL', f"  河站 {s.get('nombre')} alerta={al} 异常"); break
else:
    if RV.get('stations'): rec('PASS', f"  河站域内（{len(RV['stations'])} 站）")

# 110 产区月度序列：月降水 vs 常年（柔佛 3717mm 事故后新增的关卡）
bad_seas, warn_seas, n_seas = 0, 0, 0
for k, r in (DATA.get('seas') or {}).items():
    p = r.get('p') or {}
    t = r.get('t') or {}
    for m in range(12):
        cl, la = (p.get('clim') or [None]*12)[m], (p.get('last') or [None]*12)[m]
        if isinstance(cl, (int, float)) and cl > 0 and isinstance(la, (int, float)) and la >= 0:
            n_seas += 1
            if la / cl > 6 and la - cl > 50: bad_seas += 1
            elif la / cl > 4 and la - cl > 30: warn_seas += 1
        tc, ta = (t.get('clim') or [None]*12)[m], (t.get('last') or [None]*12)[m]
        if isinstance(ta, (int, float)) and not (-35 <= ta <= 45):
            bad_seas += 1
if bad_seas:
    rec('FAIL', f'  月度序列越界 {bad_seas} 处（月降水超常年 6 倍或月温出 [-35,45]）')
elif warn_seas:
    rec('WARN', f'  月度序列 {warn_seas} 处月降水达常年 4-6 倍（极端事件或口径异常，留意）')
else:
    rec('PASS', f'  月度序列合理（{n_seas} 个产区·月，降水≤常年 4 倍、温度域内）')

# ---------- 汇总与写回 ----------
print('\n'.join(f'{lv} {tx}' for lv, tx in items))
total = 3
score = 3 - (1 if n_fail else 0)
tail = f'{score}/{total} 道{" FAIL" if n_fail else (" 有 WARN" if n_warn else " PASS")}'
print(f'---- 校准汇总：{tail}（FAIL {n_fail} · WARN {n_warn}）----')

M['audit'] = (f'{"FAIL" if n_fail else ("WARN" if n_warn else "PASS")} {TODAY.isoformat()}'
              f'（{3 - min(n_fail, 1)}/3 道，F{n_fail} W{n_warn}）')
out = 'window.DATA = ' + json.dumps(DATA, ensure_ascii=False, separators=(',', ':')) + ';\n'
open(JS, 'w', encoding='utf-8', newline='\n').write(out)
sys.exit(1 if n_fail else 0)
