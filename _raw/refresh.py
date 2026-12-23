# -*- coding: utf-8 -*-
"""数据刷新驱动：一次跑完某一块的取数 → 合并 → 冒烟。

用法：
    python refresh.py outlook    # 天气展望：逐日预报 + 乌巴 16 天
    python refresh.py ocean      # 海洋指数：CPC/PSL 原始序列 + NOAA RONI 展望
    python refresh.py agri       # 农业气象：产区实况 + 110 产区月度 + 积温 + 干旱 + 城市
    python refresh.py all

约定：
- 单个步骤失败不中断，最后汇总；失败步骤写进报告，绝不伪造数据。
- agri 的 fetch.py / fetch2.py / fetch3.py 共用 agri.json 且互相覆盖，
  这里按「作物+产区」合并，后面的结果覆盖前面的。
"""
import json, os, subprocess, sys, shutil, datetime, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, 'agrisky')
DESK = r'C:\Users\diana\OneDrive\Desktop\云稼研判台_20261119'
PY = sys.executable or 'python'

log, failed = [], []

def run(script, note=''):
    t0 = datetime.datetime.now()
    try:
        p = subprocess.run([PY, script], cwd=HERE, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=3600)
        tail = (p.stdout or '').strip().splitlines()[-3:]
        err_txt = (p.stdout or '') + (p.stderr or '')
        ok = p.returncode == 0 and 'Traceback' not in err_txt
    except subprocess.TimeoutExpired as te:
        # 单个脚本挂死不再炸掉整条管线：记失败、沿用其旧产出（缺的环节下次再补）
        log.append(f'FAIL {script:<18} {note}  TIMEOUT(3600s)')
        failed.append({'step': script, 'rc': 'timeout',
                       'err': [str(te)[:200]]})
        return False
    log.append(f"{'OK  ' if ok else 'FAIL'} {script:<18} {note}  {int((datetime.datetime.now()-t0).total_seconds())}s")
    if not ok:
        failed.append({'step': script, 'rc': p.returncode,
                       'err': ((p.stderr or '') or (p.stdout or '')).strip().splitlines()[-6:]})
    else:
        for line in tail:
            log.append('      ' + line)
    return ok

def load(name):
    p = os.path.join(HERE, name)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None

def fname(f):
    """failed 条目是 dict（{crop,name,err}），老版本是字符串，两种都要认。"""
    return f.get('name') if isinstance(f, dict) else f

def save_agri(base):
    seen, fails = set(), []
    for f in base.get('failed') or []:
        k = fname(f)
        if k and k not in seen:
            seen.add(k); fails.append(f)
    base['failed'] = fails
    json.dump({'regions': base['regions'], 'failed': fails},
              open(os.path.join(HERE, 'agri.json'), 'w', encoding='utf-8'), ensure_ascii=False)

def merge_agri():
    base = load('agri.json') or {'regions': [], 'failed': []}
    idx = {f"{r['crop']}|{r['name']}": r for r in base['regions']}
    fails = list(base.get('failed') or [])
    for s in ('fetch2.py', 'fetch3.py'):
        if not os.path.exists(os.path.join(HERE, s)):
            continue
        run(s, '补取剩余产区')
        cur = load('agri.json') or {'regions': [], 'failed': []}
        got = {r.get('name') for r in cur['regions']}
        for r in cur['regions']:
            idx[f"{r['crop']}|{r['name']}"] = r
        failf = [f for f in fails if fname(f) not in got]
        fails = failf + list(cur.get('failed') or [])
    base['regions'] = list(idx.values())
    base['failed'] = fails
    save_agri(base)
    log.append(f'      合并后产区 {len(base["regions"])} 个，缺 {len(base.get("failed", []))} 个')
    return base

def build():
    ok = run('build_data.py', '合并为 data.js')
    if ok:
        # 三道数据校准（跨源一致性/新鲜度/物理合理性），FAIL 会进 failed 列表 → CI 可见
        run('verify_data.py', '三道数据校准 + 写回 meta.audit')
        p = subprocess.run(['node', '_smoke.js'], cwd=HERE, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=180)
        out = (p.stdout or '').strip()
        good = p.returncode == 0 and 'FAIL' not in out.upper()
        log.append(f"{'OK  ' if good else 'FAIL'} _smoke.js          五页渲染自检")
        for line in out.splitlines()[-6:]:
            log.append('      ' + line)
        if not good:
            failed.append({'step': '_smoke.js', 'rc': p.returncode,
                           'err': out.splitlines()[-6:]})
    return ok

def sync_desktop():
    if not os.path.isdir(DESK):
        log.append('SKIP 桌面副本不存在，跳过同步')
        return
    for name in os.listdir(SITE):
        s = os.path.join(SITE, name)
        d = os.path.join(DESK, name)
        if os.path.isdir(s):
            shutil.copytree(s, d, dirs_exist_ok=True)
        else:
            shutil.copy2(s, d)
    log.append(f'OK   已同步桌面副本 {DESK}')

def summary():
    D = load('panel.json') or {}
    out = {}
    for k, v in (D.get('stats') or {}).items():
        if isinstance(v, dict) and 'latest' in v:
            out[k] = v['latest']
    dd = load('daily.json')
    if dd:
        out['fcst'] = f"{dd.get('fcst_start')} ~ {dd.get('fcst_end')}"
        regs = dd.get('points', [])
        hot = []
        for r in regs:
            t, tc = r.get('t') or [], r.get('tc') or []
            p, pc = r.get('p') or [], r.get('pc') or []
            n = int(r.get('cut') or 0)
            # 序列尾部可能有 null（模式未覆盖到的那一天），求和时要剔掉
            tf = [v for v in t[n:] if isinstance(v, (int, float))]
            cf = [v for v in tc[n:] if isinstance(v, (int, float))]
            k = min(len(tf), len(cf))
            if k == 0: continue
            ta = (sum(tf[:k]) - sum(cf[:k])) / k
            if ta >= 2: hot.append(f"{r['name']}({ta:+.1f}℃)")
        out['warm14'] = f'{len(hot)}/{len(regs)} 偏暖≥2℃：' + '、'.join(hot[:6])
    ag = load('agri.json')
    if ag:
        out['regions'] = f"{len(ag['regions'])} 个，缺 {len(ag.get('failed', []))}"
    return out

LOCK = os.path.join(HERE, '.refresh.lock')

def take_lock(wait=1500):
    """两个任务同一时刻触发（周四 08:30 海洋+农业）时排队，避免同时写 data.js。"""
    t0 = time.time()
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode()); os.close(fd)
            return True
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(LOCK) > 3600:   # 超一小时视为死锁
                    os.remove(LOCK); continue
            except FileNotFoundError:
                continue
            if time.time() - t0 > wait:
                print('LOCK_TIMEOUT 另一刷新任务仍在运行，本次放弃')
                return False
            time.sleep(15)

def drop_lock():
    try: os.remove(LOCK)
    except FileNotFoundError: pass

def main():
    what = (sys.argv[1] if len(sys.argv) > 1 else 'all').lower()
    if not take_lock(): sys.exit(2)

    if what in ('outlook', 'all'):
        log.append('---- 天气展望 ----')
        run('fetch_daily.py', '6 区逐日预报 + 气候态')
        run('fetch_f15.py', '乌克兰/巴西 16 天')
        run('fetch_noaa.py', 'NOAA 6–10 天两张图（逐日产品，每次都抓）')
        run('fetch_nmc.py', '中央气象台 3 天降水/气温六图')
        run('fetch_usdm.py', 'USDM 最新一期（周四发布，未更新则保留原图）')

    if what in ('ocean', 'all'):
        log.append('---- 海洋指数 ----')
        run('fetch_indices.py', 'CPC/PSL 十份原始序列')
        run('parse.py', '解析为 panel.json')
        run('fetch_fcst.py', 'NOAA RONI 分位展望')
        run('fetch_nino4.py', 'CPC 四区原图（幻灯片第 5 页）')
        run('fetch_gif.py', 'CPC 次表层剖面 GIF（逐候动画）')

    if what in ('agri', 'all'):
        log.append('---- 农业气象 ----')
        run('fetch.py', '17 产区实况 + 预报')
        merge_agri()
        run('fetch_power2.py', '110 产区月度序列')
        run('update_monthly_tail.py', '110 产区月度尾段补到最新（月度缺月用逐日聚合）')
        run('fetch_gdd.py', '中国玉米产区积温 4/1–10/15')
        run('fetch_drought.py', '干旱百分位')
        run('fetch_city.py', '5 城气温 + 15 天')
        run('update_city_tail.py', '5 城月度尾段补到最新')
        run('fetch_ina.py', '巴拉那河 21 站水位 + 5 站序列（INA 日更）')
        run('parse.py', 'agri 块写入 panel.json（data.js 的 agri 取自这里）')

    log.append('---- 构建 ----')
    if build():
        sync_desktop()

    print('\n'.join(log))
    print('---- 摘要 ----')
    try:
        print(json.dumps(summary(), ensure_ascii=False, indent=1))
    finally:
        drop_lock()
    if failed:
        print('---- 失败 ----')
        for f in failed:
            print(f["step"], f["rc"])
            for e in f['err']:
                print('  ', e)
        sys.exit(1)

if __name__ == '__main__':
    main()
