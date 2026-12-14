/* =====================================================
   AgriSky · 云稼 — 公共组件
   ===================================================== */
(function () {
  const PAGES = [
    ['index.html', '研判首页', 'home'],
    ['ocean.html', '海洋指数', 'ocean'],
    ['agri.html', '农业气象', 'agri'],
    ['outlook.html', '天气展望', 'outlook'],
    ['knowledge.html', '知识科普', 'know'],
    ['reports.html', '报告口径', 'rep'],
  ];

  const cur = (location.pathname.split('/').pop() || 'index.html');

  function header() {
    const D = window.DATA || {};
    const M = D.meta || {};
    const links = PAGES.map(([h, t]) =>
      `<a href="${h}" class="${h === cur ? 'on' : ''}">${t}</a>`).join('');
    document.getElementById('hdr').outerHTML = `
<header class="top">
  <div class="wrap">
    <a class="brand" href="index.html">
      <img class="mk" src="assets/mark.svg" alt="" width="40" height="36"/>
      <i class="sep"></i>
      <span class="brand-txt"><b>AgriSky · 云稼</b><span>农业气候研判台</span></span>
    </a>
    <nav>${links}</nav>
    <div class="stamp">实况截至 <b>${M.obs_end || M.built || ''}</b><i class="ssep"></i>更新 <b>${M.built || ''}</b></div>
  </div>
</header>`;
  }

  function footer() {
    const D = window.DATA || {};
    const M = D.meta || {};
    const el = document.getElementById('ftr');
    if (!el) return;
    el.innerHTML = `
<div class="brandline">AgriSky · 云稼 &nbsp;|&nbsp; 农业气候研判台</div>
<b>数据口径</b>：海洋指数为逐月序列，线型图展示 2006 年以来（20 年）的完整月值；季节图为 1991–2020 年同月的<b>气候态、历史最小与最大</b>，叠最新一年。热含量取 CPC 赤道 0–300m 温度距平的三个经度带，环流取 CPC 850hPa 两区信风与 PSL 的 SOI；次表层剖面为 CPC 逐候图件快照。<br/>
<b>ENSO 预期</b>：取 NOAA/CPC 官方 RONI 展望中的分位数（5/15/25/50/75/85/95%），中位数为预期路径，5–95% 为 90% 概率区间，非确定性预报。<br/>
<b>产区口径</b>：近 30 天实况为 Open-Meteo（ERA5）再分析；季节图与积温为 NASA POWER（MERRA-2）月度与逐日数据，气候态取 1991–2020。土壤湿度为表层（0–5cm）与根区（0–100cm）饱和度。<br/>
<b>外部图源</b>：NOAA/CPC 6–10 天展望、U.S. Drought Monitor 周度干旱分级图（作者 Jonathan Case / NASA MSFC）、中央气象台全国降水量与最高气温预报，图件均为抓取时次快照。乌克兰、巴西 15 天预期因 WorldAgWeather 为订阅制，改用 Open-Meteo 16 天逐日预报。<br/>
<b>干旱指标</b>：NASA POWER 逐月格点（MERRA-2）算的降水与根区土壤湿度百分位，样本期 1991–2020，按经验分布排位，不是官方 SPI 产品。<br/>
<b>判断边界</b>：季节尺度以上只谈趋势与概率；风险等级由固定规则计算，不含人为调整；置信度标「低」的条目属机理推断，不构成预报。`;
  }

  /* ---------------- 工具 ---------------- */
  const fx = (v, n = 2) => v == null ? '—' : (v > 0 ? '+' : '') + Number(v).toFixed(n);
  const pct = v => v == null ? '—' : (v > 0 ? '+' : '') + Math.round(v) + '%';
  const MON = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12'];
  const GRID = '#e8edf2', AXIS = '#8d9aa6', ZERO = '#c8d2dc';
  const FONT = '9.5px Inter,system-ui,-apple-system,sans-serif';

  function fit(cv) {
    const dpr = window.devicePixelRatio || 1;
    const r = cv.getBoundingClientRect();
    cv.width = Math.max(1, Math.round(r.width * dpr));
    cv.height = Math.max(1, Math.round(r.height * dpr));
    const ctx = cv.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, r.width, r.height);
    return { ctx, W: r.width, H: r.height };
  }

  function extent(vals, pad) {
    const v = vals.filter(x => x != null && isFinite(x));
    if (!v.length) return [0, 1];
    let lo = Math.min(...v), hi = Math.max(...v);
    if (hi === lo) { hi += 1; lo -= 1; }
    const d = (hi - lo) * (pad == null ? .1 : pad);
    return [lo - d, hi + d];
  }

  // 刻度取整：步长落在 1 / 2 / 2.5 / 5 ×10^k
  function niceStep(range, k) {
    const raw = range / Math.max(1, k);
    const p = Math.pow(10, Math.floor(Math.log10(raw)));
    const n = raw / p;
    const s = n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10;
    return s * p;
  }

  function yGrid(ctx, lo, hi, P, W, H, fmt, n) {
    ctx.font = FONT; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    const step = niceStep(hi - lo, n || 4);
    const dec = step < 1 ? (step < 0.25 ? 2 : 1) : 0;
    const start = Math.ceil(lo / step - 1e-9) * step;
    for (let v = start; v <= hi + 1e-9; v += step) {
      const val = Math.abs(v) < step / 1000 ? 0 : v;
      const y = P.t + (hi - val) / (hi - lo) * (H - P.t - P.b);
      ctx.strokeStyle = GRID; ctx.lineWidth = 1; ctx.setLineDash([]);
      ctx.beginPath(); ctx.moveTo(P.l, y); ctx.lineTo(W - P.r, y); ctx.stroke();
      ctx.fillStyle = AXIS;
      ctx.fillText(fmt ? fmt(val) : val.toFixed(dec), P.l - 6, y);
    }
  }

  function zeroLine(ctx, lo, hi, P, W, H) {
    if (!(lo < 0 && hi > 0)) return;
    const y = P.t + (hi - 0) / (hi - lo) * (H - P.t - P.b);
    ctx.strokeStyle = ZERO; ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
    ctx.beginPath(); ctx.moveTo(P.l, y); ctx.lineTo(W - P.r, y); ctx.stroke();
    ctx.setLineDash([]);
  }

  /* ============ 指数线型图（20 年，可联动游标） ============ */
  function lineChart(cv, d, color, hoverDate) {
    const { ctx, W, H } = fit(cv);
    const P = { l: 38, r: 10, t: 12, b: 22 };
    const pts = d.line;
    if (!pts || !pts.length) return;
    const vals = pts.map(p => p[1]);
    const [lo, hi] = extent(vals, .12);
    const n = pts.length;
    const X = i => P.l + (n < 2 ? 0 : i / (n - 1)) * (W - P.l - P.r);
    const Y = v => P.t + (hi - v) / (hi - lo) * (H - P.t - P.b);

    yGrid(ctx, lo, hi, P, W, H, null, 4);
    zeroLine(ctx, lo, hi, P, W, H);

    // 面积
    const grad = ctx.createLinearGradient(0, P.t, 0, H - P.b);
    grad.addColorStop(0, color + '26'); grad.addColorStop(1, color + '02');
    ctx.beginPath();
    ctx.moveTo(X(0), Y(Math.max(lo, Math.min(hi, 0))));
    pts.forEach((p, i) => ctx.lineTo(X(i), Y(p[1])));
    ctx.lineTo(X(n - 1), Y(Math.max(lo, Math.min(hi, 0))));
    ctx.closePath(); ctx.fillStyle = grad; ctx.fill();

    ctx.beginPath();
    pts.forEach((p, i) => i ? ctx.lineTo(X(i), Y(p[1])) : ctx.moveTo(X(i), Y(p[1])));
    ctx.strokeStyle = color; ctx.lineWidth = 1.5; ctx.lineJoin = 'round'; ctx.stroke();

    // 末点
    ctx.beginPath(); ctx.arc(X(n - 1), Y(vals[n - 1]), 2.6, 0, 7); ctx.fillStyle = color; ctx.fill();

    // x 轴：起、中、止
    ctx.fillStyle = AXIS; ctx.textBaseline = 'top'; ctx.font = FONT;
    const lab = s => s.slice(2);   // yyyy-mm -> yy-mm
    ctx.textAlign = 'left'; ctx.fillText(lab(pts[0][0]), P.l, H - P.b + 6);
    ctx.textAlign = 'center'; ctx.fillText(lab(pts[Math.floor(n / 2)][0]), (P.l + W - P.r) / 2, H - P.b + 6);
    ctx.textAlign = 'right'; ctx.fillText(lab(pts[n - 1][0]), W - P.r, H - P.b + 6);

    // 联动游标
    if (hoverDate) {
      let k = pts.findIndex(p => p[0] === hoverDate);
      if (k < 0) {
        // 找最近的日期
        let best = 1e9;
        pts.forEach((p, i) => {
          const dd = Math.abs(+p[0].replace('-', '') - +hoverDate.replace('-', ''));
          if (dd < best) { best = dd; k = i; }
        });
      }
      if (k >= 0) {
        const x = X(k), y = Y(pts[k][1]);
        ctx.strokeStyle = '#8d9aa6'; ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.moveTo(x, P.t); ctx.lineTo(x, H - P.b); ctx.stroke();
        ctx.setLineDash([]);
        ctx.beginPath(); ctx.arc(x, y, 3.2, 0, 7); ctx.fillStyle = '#fff'; ctx.fill();
        ctx.strokeStyle = color; ctx.lineWidth = 1.6; ctx.stroke();
        // 气泡
        const txt = pts[k][0] + '  ' + fx(pts[k][1]);
        ctx.font = '10px Inter,system-ui,sans-serif';
        const tw = ctx.measureText(txt).width + 12;
        let bx = x + 8; if (bx + tw > W - 2) bx = x - tw - 8;
        const by = Math.max(P.t, Math.min(H - P.b - 18, y - 20));
        ctx.fillStyle = 'rgba(16,38,58,.88)';
        ctx.beginPath(); ctx.roundRect(bx, by, tw, 17, 4); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
        ctx.fillText(txt, bx + 6, by + 9);
      }
    }
  }

  /* ============ 指数季节图：气候态 + 历史最小/最大 + 最新年 ============ */
  function seasonChart(cv, d, color) {
    const { ctx, W, H } = fit(cv);
    const P = { l: 38, r: 10, t: 12, b: 22 };
    const cl = d.clim || [], lo = d.lo || [], hi = d.hi || [], last = d.y_last || [];
    const [y0, y1] = extent([...cl, ...lo, ...hi, ...last], .07);
    const X = m => P.l + (m - 1) / 11 * (W - P.l - P.r);
    const Y = v => P.t + (y1 - v) / (y1 - y0) * (H - P.t - P.b);

    yGrid(ctx, y0, y1, P, W, H, null, 4);
    zeroLine(ctx, y0, y1, P, W, H);

    // 历史最小—最大包络
    const seg = [];
    for (let i = 0; i < 12; i++) if (lo[i] != null && hi[i] != null) seg.push([i, lo[i], hi[i]]);
    if (seg.length > 1) {
      ctx.beginPath();
      seg.forEach(([i, a], k) => k ? ctx.lineTo(X(i + 1), Y(a)) : ctx.moveTo(X(i + 1), Y(a)));
      [...seg].reverse().forEach(([i, , b]) => ctx.lineTo(X(i + 1), Y(b)));
      ctx.closePath(); ctx.fillStyle = 'rgba(125,145,165,.14)'; ctx.fill();
    }
    // 气候态
    ctx.beginPath(); let st = false;
    cl.forEach((v, i) => {
      if (v == null) { st = false; return; }
      st ? ctx.lineTo(X(i + 1), Y(v)) : ctx.moveTo(X(i + 1), Y(v)); st = true;
    });
    ctx.strokeStyle = '#8d9aa6'; ctx.lineWidth = 1.3; ctx.setLineDash([4, 3]); ctx.stroke();
    ctx.setLineDash([]);
    // 最新年
    ctx.beginPath(); st = false;
    last.forEach((v, i) => {
      if (v == null) { st = false; return; }
      st ? ctx.lineTo(X(i + 1), Y(v)) : ctx.moveTo(X(i + 1), Y(v)); st = true;
    });
    ctx.strokeStyle = color; ctx.lineWidth = 2.1; ctx.lineJoin = 'round'; ctx.stroke();
    const li = last.reduce((a, v, i) => v != null ? i : a, -1);
    last.forEach((v, i) => {
      if (v == null) return;
      ctx.beginPath(); ctx.arc(X(i + 1), Y(v), i === li ? 3.2 : 2, 0, 7);
      ctx.fillStyle = color; ctx.fill();
    });
    // x 轴
    ctx.fillStyle = AXIS; ctx.textBaseline = 'top'; ctx.textAlign = 'center'; ctx.font = FONT;
    [1, 3, 5, 7, 9, 11].forEach(m => ctx.fillText(MON[m - 1], X(m), H - P.b + 6));
  }

  /* ============ 通用季节包络图（农气：气温/降水/土壤湿度） ============ */
  function bandChart(cv, o) {
    const { ctx, W, H } = fit(cv);
    const P = { l: 40, r: 10, t: 10, b: 20 };
    const cl = o.clim || [], lo = o.min || [], hi = o.max || [], last = o.last || [];
    const [y0, y1] = extent([...cl, ...lo, ...hi, ...last], .06);
    const X = m => P.l + (m - 1) / 11 * (W - P.l - P.r);
    const Y = v => P.t + (y1 - v) / (y1 - y0) * (H - P.t - P.b);
    const fmt = o.fmt || (v => v.toFixed(v >= 100 ? 0 : 1));

    yGrid(ctx, y0, y1, P, W, H, fmt, o.ticks || 3);
    if (o.zero !== false) zeroLine(ctx, y0, y1, P, W, H);

    const seg = [];
    for (let i = 0; i < 12; i++) if (lo[i] != null && hi[i] != null) seg.push([i, lo[i], hi[i]]);
    if (seg.length > 1) {
      ctx.beginPath();
      seg.forEach(([i, a], k) => k ? ctx.lineTo(X(i + 1), Y(a)) : ctx.moveTo(X(i + 1), Y(a)));
      [...seg].reverse().forEach(([i, , b]) => ctx.lineTo(X(i + 1), Y(b)));
      ctx.closePath(); ctx.fillStyle = (o.color || '#1c4e73') + '18'; ctx.fill();
    }
    ctx.beginPath(); let st = false;
    cl.forEach((v, i) => {
      if (v == null) { st = false; return; }
      st ? ctx.lineTo(X(i + 1), Y(v)) : ctx.moveTo(X(i + 1), Y(v)); st = true;
    });
    ctx.strokeStyle = '#8d9aa6'; ctx.lineWidth = 1.2; ctx.setLineDash([4, 3]); ctx.stroke();
    ctx.setLineDash([]);

    ctx.beginPath(); st = false;
    last.forEach((v, i) => {
      if (v == null) { st = false; return; }
      st ? ctx.lineTo(X(i + 1), Y(v)) : ctx.moveTo(X(i + 1), Y(v)); st = true;
    });
    ctx.strokeStyle = o.color || '#1c4e73'; ctx.lineWidth = 2; ctx.lineJoin = 'round'; ctx.stroke();
    const li = last.reduce((a, v, i) => v != null ? i : a, -1);
    last.forEach((v, i) => {
      if (v == null) return;
      ctx.beginPath(); ctx.arc(X(i + 1), Y(v), i === li ? 3 : 1.9, 0, 7);
      ctx.fillStyle = o.color || '#1c4e73'; ctx.fill();
    });

    ctx.fillStyle = AXIS; ctx.textBaseline = 'top'; ctx.textAlign = 'center'; ctx.font = FONT;
    [1, 4, 7, 10].forEach(m => ctx.fillText(MON[m - 1], X(m), H - P.b + 5));
  }

  /* ============ ENSO 概率扇形图 ============ */
  function fanChart(cv, seasons) {
    const { ctx, W, H } = fit(cv);
    const P = { l: 40, r: 12, t: 14, b: 30 };
    const n = seasons.length;
    const [y0, y1] = extent(seasons.flatMap(s => [s.p5, s.p95]), .12);
    const X = i => P.l + (n < 2 ? 0 : i / (n - 1)) * (W - P.l - P.r);
    const Y = v => P.t + (y1 - v) / (y1 - y0) * (H - P.t - P.b);

    yGrid(ctx, y0, y1, P, W, H, v => (v > 0 ? '+' : '') + v.toFixed(1), 4);
    zeroLine(ctx, y0, y1, P, W, H);

    const band = (a, b, fill) => {
      ctx.beginPath();
      seasons.forEach((s, i) => i ? ctx.lineTo(X(i), Y(s[a])) : ctx.moveTo(X(i), Y(s[a])));
      [...seasons].reverse().forEach((s, k) => ctx.lineTo(X(n - 1 - k), Y(s[b])));
      ctx.closePath(); ctx.fillStyle = fill; ctx.fill();
    };
    band('p5', 'p95', 'rgba(214,86,74,.10)');    // 90%
    band('p25', 'p75', 'rgba(214,86,74,.18)');   // 50%

    // 中位数
    ctx.beginPath();
    seasons.forEach((s, i) => i ? ctx.lineTo(X(i), Y(s.p50)) : ctx.moveTo(X(i), Y(s.p50)));
    ctx.strokeStyle = '#8f2f24'; ctx.lineWidth = 2; ctx.lineJoin = 'round'; ctx.stroke();
    seasons.forEach((s, i) => {
      ctx.beginPath(); ctx.arc(X(i), Y(s.p50), 2.6, 0, 7); ctx.fillStyle = '#8f2f24'; ctx.fill();
    });
    // 强度阈值参考线
    [2.0, 1.5, 0.5].forEach(v => {
      if (v > y1 || v < y0) return;
      const y = Y(v);
      ctx.strokeStyle = '#e3cdc7'; ctx.lineWidth = 1; ctx.setLineDash([2, 4]);
      ctx.beginPath(); ctx.moveTo(P.l, y); ctx.lineTo(W - P.r, y); ctx.stroke();
      ctx.setLineDash([]);
    });
    // x 轴
    ctx.font = FONT; ctx.fillStyle = AXIS; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
    seasons.forEach((s, i) => ctx.fillText(s.label, X(i), H - P.b + 6));
  }

  /* ============ 16 天双轴图：降水柱 + 气温带 ============ */
  function f15Chart(cv, d, color) {
    const { ctx, W, H } = fit(cv);
    const P = { l: 32, r: 34, t: 10, b: 20 };
    const n = d.days.length;
    const pmax = Math.max(d.pfloor || 4, ...d.p.filter(v => v != null)) * 1.15;
    const tAll = [...d.tx, ...d.tn].filter(v => v != null);
    const tmin = Math.min(...tAll) - 1, tmax = Math.max(...tAll) + 1;
    const X = i => P.l + (i + .5) / n * (W - P.l - P.r);
    const bw = Math.max(2, (W - P.l - P.r) / n * .58);
    const YP = v => H - P.b - v / pmax * (H - P.t - P.b);
    const YT = v => P.t + (tmax - v) / (tmax - tmin) * (H - P.t - P.b);

    // 网格（左轴降水）
    ctx.font = '9px Inter,system-ui,sans-serif'; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    [0, pmax / 2, pmax].forEach(v => {
      const y = YP(v);
      ctx.strokeStyle = v === 0 ? ZERO : GRID; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(P.l, y); ctx.lineTo(W - P.r, y); ctx.stroke();
      ctx.fillStyle = AXIS; ctx.fillText(v.toFixed(0), P.l - 4, y);
    });
    // 降水柱
    d.p.forEach((v, i) => {
      if (v == null || v <= 0) return;
      const y = YP(v), h = Math.max(1.2, H - P.b - y), r = Math.min(2, bw / 2);
      const x0 = X(i) - bw / 2;
      ctx.fillStyle = (color || '#1c4e73') + 'cc';
      ctx.beginPath();
      ctx.moveTo(x0, H - P.b); ctx.lineTo(x0, y + r);
      ctx.quadraticCurveTo(x0, y, x0 + r, y);
      ctx.lineTo(x0 + bw - r, y);
      ctx.quadraticCurveTo(x0 + bw, y, x0 + bw, y + r);
      ctx.lineTo(x0 + bw, H - P.b);
      ctx.closePath(); ctx.fill();
    });
    // 气温带（最低—最高）：跳过缺测日
    const idx = d.tx.map((v, i) => v != null && d.tn[i] != null ? i : -1).filter(i => i >= 0);
    if (idx.length > 1) {
      ctx.beginPath();
      idx.forEach((i, k) => k ? ctx.lineTo(X(i), YT(d.tx[i])) : ctx.moveTo(X(i), YT(d.tx[i])));
      [...idx].reverse().forEach(i => ctx.lineTo(X(i), YT(d.tn[i])));
      ctx.closePath(); ctx.fillStyle = 'rgba(208,64,60,.13)'; ctx.fill();
    }
    // 均温线
    ctx.beginPath(); let st = false;
    d.t.forEach((v, i) => {
      if (v == null) { st = false; return; }
      st ? ctx.lineTo(X(i), YT(v)) : ctx.moveTo(X(i), YT(v)); st = true;
    });
    ctx.strokeStyle = '#a63a2e'; ctx.lineWidth = 1.8; ctx.lineJoin = 'round'; ctx.stroke();
    // 右轴温度
    ctx.textAlign = 'left'; ctx.fillStyle = '#a8726a';
    [tmax, (tmax + tmin) / 2, tmin].forEach(v => {
      ctx.fillText(v.toFixed(0) + '°', W - P.r + 4, YT(v));
    });
    // x 轴日期
    ctx.fillStyle = AXIS; ctx.textAlign = 'center'; ctx.textBaseline = 'top'; ctx.font = FONT;
    [0, 4, 9, n - 1].forEach(i => {
      ctx.fillText(d.days[i].slice(5).replace('-', '/'), Math.min(W - P.r - 12, X(i)), H - P.b + 5);
    });
    // 全程无有效降水：给一句明说，免得当成图没画出来
    if (d.p.every(v => v == null || v < 0.5)) {
      ctx.save();
      ctx.font = '10px Inter,system-ui,sans-serif';
      ctx.fillStyle = 'rgba(120,140,160,.85)';
      ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
      ctx.fillText('15 天无有效降水（<0.5mm/日）', P.l + (W - P.l - P.r) / 2, H - P.b - 4);
      ctx.restore();
    }
  }

  /* ============ 积温柱状图 ============ */
  function gddChart(cv, o) {
    const { ctx, W, H } = fit(cv);
    const P = { l: 42, r: 10, t: 12, b: 20 };
    const ser = o.series.filter(x => x[0] >= 2011);
    const n = ser.length;
    const vals = ser.map(x => x[1]).concat([o.clim]);
    const lo = Math.min(...vals) - 80, hi = Math.max(...vals) + 60;
    const X = i => P.l + (i + .5) / n * (W - P.l - P.r);
    const bw = Math.max(4, (W - P.l - P.r) / n * .58);
    const Y = v => P.t + (hi - v) / (hi - lo) * (H - P.t - P.b);

    yGrid(ctx, lo, hi, P, W, H, v => Math.round(v), 3);

    ser.forEach(([y, v], i) => {
      const isNow = y === 2026;
      const y0 = Y(v), h = Math.max(1, H - P.b - y0);
      ctx.fillStyle = isNow ? '#1c4e73' : '#cfc7b4';
      const r = Math.min(2, bw / 2);
      const x0 = X(i) - bw / 2;
      ctx.beginPath();
      ctx.moveTo(x0, H - P.b); ctx.lineTo(x0, y0 + r);
      ctx.quadraticCurveTo(x0, y0, x0 + r, y0);
      ctx.lineTo(x0 + bw - r, y0);
      ctx.quadraticCurveTo(x0 + bw, y0, x0 + bw, y0 + r);
      ctx.lineTo(x0 + bw, H - P.b);
      ctx.closePath(); ctx.fill();
      // 只标最新一年与最高年，避免数字挤在一起
      if (isNow) {
        ctx.fillStyle = isNow ? '#1c4e73' : '#8d9aa6';
        ctx.font = '9px Inter,sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
        ctx.fillText(v, X(i), y0 - 2);
      }
    });
    // 常年线
    const yc = Y(o.clim);
    ctx.strokeStyle = '#94611a'; ctx.lineWidth = 1.2; ctx.setLineDash([4, 3]);
    ctx.beginPath(); ctx.moveTo(P.l, yc); ctx.lineTo(W - P.r, yc); ctx.stroke();
    ctx.setLineDash([]);


    ctx.fillStyle = AXIS; ctx.font = FONT; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
    ser.forEach(([y], i) => {
      if (n <= 12 || i % 2 === 0 || i === n - 1) ctx.fillText(String(y).slice(2), X(i), H - P.b + 5);
    });
  }

  /* ============ 展望双图：温度距平 + 日降水 ============ */
  function outlookTemp(cv, p, cut) {
    const { ctx, W, H } = fit(cv);
    const P = { l: 30, r: 6, t: 8, b: 14 };
    const n = p.t.length;
    const an = p.t.map((v, i) => v == null || p.tc[i] == null ? null : +(v - p.tc[i]).toFixed(1));
    const sd = p.ts.map(v => v == null ? 0 : v);
    const absV = an.filter(v => v != null).map(Math.abs).sort((a, b) => a - b);
    const p90 = absV.length ? absV[Math.min(absV.length - 1, Math.round(absV.length * 0.9) - 1)] : 2;
    let lim = Math.max(2, Math.ceil(p90));
    if (lim % 2) lim += 1;
    const X = i => P.l + (i / (n - 1)) * (W - P.l - P.r);
    const cl = v => Math.max(-lim, Math.min(lim, v));
    const Y = v => P.t + (lim - cl(v)) / (2 * lim) * (H - P.t - P.b);

    ctx.font = '9px Inter,system-ui,sans-serif'; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    [lim, lim / 2, 0, -lim / 2, -lim].forEach(v => {
      const y = Y(v);
      ctx.strokeStyle = v === 0 ? ZERO : GRID; ctx.lineWidth = 1;
      ctx.setLineDash(v === 0 ? [] : [2, 3]);
      ctx.beginPath(); ctx.moveTo(P.l, y); ctx.lineTo(W - P.r, y); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = AXIS;
      ctx.fillText((v > 0 ? '+' : '') + v.toFixed(0), P.l - 5, y);
    });
    const band = [];
    for (let i = 0; i < n; i++) if (an[i] != null) band.push([i, sd[i]]);
    if (band.length > 1) {
      ctx.beginPath();
      band.forEach(([i, s], k) => k ? ctx.lineTo(X(i), Y(s)) : ctx.moveTo(X(i), Y(s)));
      [...band].reverse().forEach(([i, s]) => ctx.lineTo(X(i), Y(-s)));
      ctx.closePath(); ctx.fillStyle = 'rgba(125,145,165,.12)'; ctx.fill();
    }
    const xc = X(cut - 0.5);
    ctx.strokeStyle = '#cfc7b4'; ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
    ctx.beginPath(); ctx.moveTo(xc, P.t); ctx.lineTo(xc, H - P.b); ctx.stroke();
    ctx.setLineDash([]);

    ctx.lineWidth = 2; ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    for (let i = 1; i < n; i++) {
      if (an[i] == null || an[i - 1] == null) continue;
      const mid = (an[i] + an[i - 1]) / 2;
      ctx.beginPath();
      ctx.moveTo(X(i - 1), Y(an[i - 1]));
      ctx.lineTo(X(i), Y(an[i]));
      ctx.strokeStyle = mid >= 0 ? '#a63a2e' : '#2b5f86';
      ctx.stroke();
    }
    an.forEach((v, i) => {
      if (v == null) return;
      ctx.beginPath(); ctx.arc(X(i), Y(v), i >= cut ? 2.4 : 1.8, 0, 7);
      ctx.fillStyle = i >= cut ? (v >= 0 ? '#a63a2e' : '#2b5f86') : '#fff';
      ctx.strokeStyle = v >= 0 ? '#a63a2e' : '#2b5f86'; ctx.lineWidth = 1.2;
      ctx.fill(); ctx.stroke();
    });
  }

  function outlookRain(cv, p, cut, color) {
    const { ctx, W, H } = fit(cv);
    const P = { l: 30, r: 10, t: 8, b: 14 };
    const n = p.p.length;
    const mx = Math.max(2, ...p.p.filter(v => v != null), ...p.pc.filter(v => v != null)) * 1.15;
    const X = i => P.l + (i / (n - 1)) * (W - P.l - P.r);
    const bw = Math.max(2, (W - P.l - P.r) / n * 0.52);
    const Y = v => H - P.b - v / mx * (H - P.t - P.b);

    ctx.font = '9px Inter,system-ui,sans-serif'; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    [0, mx / 2, mx].forEach(v => {
      const y = Y(v);
      ctx.strokeStyle = v === 0 ? ZERO : GRID; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(P.l, y); ctx.lineTo(W - P.r, y); ctx.stroke();
      ctx.fillStyle = AXIS; ctx.fillText(v.toFixed(0), P.l - 5, y);
    });
    p.p.forEach((v, i) => {
      if (v == null || v <= 0) return;
      const y = Y(v), h = Math.max(1.2, H - P.b - y);
      const fut = i >= cut;
      ctx.fillStyle = fut ? (color || '#1c4e73') : '#cfc7b4';
      const r = Math.min(2, bw / 2);
      ctx.beginPath();
      const x0 = X(i) - bw / 2;
      ctx.moveTo(x0, H - P.b); ctx.lineTo(x0, y + r);
      ctx.quadraticCurveTo(x0, y, x0 + r, y);
      ctx.lineTo(x0 + bw - r, y);
      ctx.quadraticCurveTo(x0 + bw, y, x0 + bw, y + r);
      ctx.lineTo(x0 + bw, H - P.b);
      ctx.closePath(); ctx.fill();
    });
    ctx.beginPath();
    let st = false;
    p.pc.forEach((v, i) => {
      if (v == null) { st = false; return; }
      st ? ctx.lineTo(X(i), Y(v)) : ctx.moveTo(X(i), Y(v)); st = true;
    });
    ctx.strokeStyle = '#8d9aa6'; ctx.lineWidth = 1.3; ctx.setLineDash([3, 3]); ctx.stroke();
    ctx.setLineDash([]);
    ctx.strokeStyle = '#cfc7b4'; ctx.setLineDash([3, 3]); ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(X(cut - 0.5), P.t); ctx.lineTo(X(cut - 0.5), H - P.b); ctx.stroke();
    ctx.setLineDash([]);
  }

  /* ============ 多序列线型图（同一条时间轴，可悬停读数） ============ */
  function multiChart(cv, series, opts) {
    opts = opts || {};
    const draw = () => {
      const { ctx, W, H } = fit(cv);
      const P = { l: 38, r: 10, t: 12, b: 22 };
      const axis = series[0].pts.map(p => p[0]);
      const n = axis.length;
      const values = [];
      series.forEach(s => {
        const map = new Map(s.pts);
        s._v = axis.map(d => map.has(d) ? map.get(d) : null);
        values.push(...s._v);
      });
      const [lo, hi] = extent(values, .12);
      const X = i => P.l + (n < 2 ? 0 : i / (n - 1)) * (W - P.l - P.r);
      const Y = v => P.t + (hi - v) / (hi - lo) * (H - P.t - P.b);

      yGrid(ctx, lo, hi, P, W, H, null, 4);
      zeroLine(ctx, lo, hi, P, W, H);

      series.forEach(s => {
        ctx.beginPath(); let st = false;
        s._v.forEach((v, i) => {
          if (v == null) { st = false; return; }
          st ? ctx.lineTo(X(i), Y(v)) : ctx.moveTo(X(i), Y(v)); st = true;
        });
        ctx.strokeStyle = s.color; ctx.lineWidth = s.w || 1.5;
        ctx.lineJoin = 'round'; ctx.stroke();
      });
      // 末点
      series.forEach(s => {
        for (let i = n - 1; i >= 0; i--) {
          if (s._v[i] == null) continue;
          ctx.beginPath(); ctx.arc(X(i), Y(s._v[i]), 2.4, 0, 7);
          ctx.fillStyle = s.color; ctx.fill();
          break;
        }
      });

      ctx.fillStyle = AXIS; ctx.textBaseline = 'top'; ctx.font = FONT;
      const lab = s => s.slice(2);
      ctx.textAlign = 'left'; ctx.fillText(lab(axis[0]), P.l, H - P.b + 6);
      ctx.textAlign = 'center'; ctx.fillText(lab(axis[Math.floor(n / 2)]), (P.l + W - P.r) / 2, H - P.b + 6);
      ctx.textAlign = 'right'; ctx.fillText(lab(axis[n - 1]), W - P.r, H - P.b + 6);

      const k = cv._hi;
      if (k != null && k >= 0 && k < n) {
        ctx.strokeStyle = '#8d9aa6'; ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.moveTo(X(k), P.t); ctx.lineTo(X(k), H - P.b); ctx.stroke();
        ctx.setLineDash([]);
        series.forEach(s => {
          if (s._v[k] == null) return;
          ctx.beginPath(); ctx.arc(X(k), Y(s._v[k]), 3, 0, 7);
          ctx.fillStyle = '#fff'; ctx.fill();
          ctx.strokeStyle = s.color; ctx.lineWidth = 1.5; ctx.stroke();
        });
        // 气泡：一行日期 + 每序列一行
        const rows = series.filter(s => s._v[k] != null)
          .map(s => ({ c: s.color, n: s.name, v: fx(s._v[k]) + (s.unit || '') }));
        ctx.font = '10px Inter,system-ui,sans-serif';
        const w1 = Math.max(...rows.map(r => ctx.measureText(r.n).width));
        const w2 = Math.max(...rows.map(r => ctx.measureText(r.v).width));
        const bw = w1 + w2 + 26, bh = 16 * rows.length + 14;
        let bx = X(k) + 10; if (bx + bw > W - 2) bx = X(k) - bw - 10;
        const by = Math.max(P.t, Math.min(H - P.b - bh, P.t + 4));
        ctx.fillStyle = 'rgba(16,38,58,.9)';
        ctx.beginPath(); ctx.roundRect(bx, by, bw, bh, 4); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
        ctx.font = '9.5px Inter,system-ui,sans-serif';
        ctx.fillText(axis[k], bx + 7, by + 9);
        rows.forEach((r, i) => {
          ctx.textAlign = 'left'; ctx.fillStyle = r.c;
          ctx.fillText(r.n, bx + 7, by + 24 + i * 15);
          ctx.textAlign = 'right'; ctx.fillStyle = '#fff';
          ctx.fillText(r.v, bx + bw - 7, by + 24 + i * 15);
        });
      }
    };
    draw();
    cv._drawMC = draw;
    if (!cv._mb && opts.hover !== false) {
      cv._mb = true;
      cv.addEventListener('mousemove', e => {
        const r = cv.getBoundingClientRect();
        const n = series[0].pts.length;
        const span = r.width - 48;
        let k = Math.round((e.clientX - r.left - 38) / span * (n - 1));
        k = Math.max(0, Math.min(n - 1, k));
        if (k === cv._hi) return;
        cv._hi = k; draw();
      });
      cv.addEventListener('mouseleave', () => { cv._hi = null; draw(); });
    }
  }

  /* ============ 滞后相关柱状图 ============ */
  function lagChart(cv, lag, best, color) {
    const { ctx, W, H } = fit(cv);
    const P = { l: 34, r: 10, t: 14, b: 24 };
    const n = lag.length;
    const lo = -0.1, hi = 1.0;
    const X = i => P.l + (i + .5) / n * (W - P.l - P.r);
    const bw = Math.max(5, (W - P.l - P.r) / n * .58);
    const Y = v => P.t + (hi - v) / (hi - lo) * (H - P.t - P.b);

    ctx.font = FONT; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    [0, 0.25, 0.5, 0.75, 1].forEach(v => {
      const y = Y(v);
      ctx.strokeStyle = v === 0 ? ZERO : GRID; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(P.l, y); ctx.lineTo(W - P.r, y); ctx.stroke();
      ctx.fillStyle = AXIS; ctx.fillText(v.toFixed(2).replace('0.', '.'), P.l - 5, y);
    });
    lag.forEach(([k, r], i) => {
      const y0 = Y(Math.max(0, r)), y1 = Y(0);
      ctx.fillStyle = k === best ? (color || '#1c4e73') : '#cfc7b4';
      ctx.beginPath();
      const x0 = X(i) - bw / 2;
      ctx.rect(x0, Math.min(y0, y1), bw, Math.max(1.2, Math.abs(y1 - y0)));
      ctx.fill();
      ctx.fillStyle = k === best ? '#1c4e73' : AXIS;
      ctx.font = '9px Inter,sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
      ctx.fillText(r.toFixed(2).replace('0.', '.'), X(i), Math.min(y0, y1) - 2);
    });
    ctx.fillStyle = AXIS; ctx.font = FONT; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
    lag.forEach(([k], i) => ctx.fillText(k, X(i), H - P.b + 5));
  }

  /* ============ 生长季累积积温曲线 ============ */
  function gddCurve(cv, o, days) {
    const { ctx, W, H } = fit(cv);
    const P = { l: 40, r: 10, t: 12, b: 20 };
    const n = (o.clim || []).length;
    const all = [...o.min, ...o.max, ...(o.last || []).filter(v => v != null)];
    const y0 = 0, y1 = Math.max(...all) * 1.06;
    const X = i => P.l + (n < 2 ? 0 : i / (n - 1)) * (W - P.l - P.r);
    const Y = v => P.t + (y1 - v) / (y1 - y0) * (H - P.t - P.b);

    yGrid(ctx, y0, y1, P, W, H, v => Math.round(v), 4);

    // 30 年包络
    ctx.beginPath();
    o.max.forEach((v, i) => i ? ctx.lineTo(X(i), Y(v)) : ctx.moveTo(X(i), Y(v)));
    for (let i = n - 1; i >= 0; i--) ctx.lineTo(X(i), Y(o.min[i]));
    ctx.closePath(); ctx.fillStyle = 'rgba(125,145,165,.16)'; ctx.fill();

    // 常年
    ctx.beginPath();
    o.clim.forEach((v, i) => i ? ctx.lineTo(X(i), Y(v)) : ctx.moveTo(X(i), Y(v)));
    ctx.strokeStyle = '#94611a'; ctx.lineWidth = 1.2; ctx.setLineDash([4, 3]); ctx.stroke();
    ctx.setLineDash([]);

    // 2026
    if (o.last) {
      const idx = o.last.map((v, i) => v != null ? i : -1).filter(i => i >= 0);
      if (idx.length > 1) {
        ctx.beginPath();
        idx.forEach((i, k) => k ? ctx.lineTo(X(i), Y(o.last[i])) : ctx.moveTo(X(i), Y(o.last[i])));
        ctx.strokeStyle = '#1c4e73'; ctx.lineWidth = 2; ctx.lineJoin = 'round'; ctx.stroke();
        const li = idx[idx.length - 1];
        ctx.beginPath(); ctx.arc(X(li), Y(o.last[li]), 2.8, 0, 7);
        ctx.fillStyle = '#1c4e73'; ctx.fill();
      }
    }

    // x 轴：每月 1 日
    ctx.fillStyle = AXIS; ctx.font = FONT; ctx.textBaseline = 'top'; ctx.textAlign = 'center';
    let i0 = 0;
    for (let m = 4; m <= 10; m++) {
      ctx.fillText(m + '月', Math.min(W - P.r - 8, X(i0)), H - P.b + 5);
      i0 += (m === 4 || m === 6 || m === 9) ? 30 : 31;
    }
  }

  /* ---------------- 导出 ---------------- */
  window.AGS = {
    PAGES, fx, pct, fit, extent, MON,
    lineChart, seasonChart, bandChart, fanChart, f15Chart, gddChart, gddCurve,
    multiChart, lagChart,
    outlookTemp, outlookRain, header, footer,
  };

  document.addEventListener('DOMContentLoaded', () => {
    header(); footer();
    if (window.__pageInit) window.__pageInit();
  });
})();
