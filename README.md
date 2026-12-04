# AgriSky · 云稼 — 农业气候研判台

固定项目目录：`C:\Users\diana\Documents\云稼研判台`
（从 WorkBuddy 会话目录迁出，此处不再随对话变化。）

## 打开

双击 `agrisky\index.html`，离线可看，无需服务器。五个页面：研判首页 / 海洋指数 / 农业气象 / 天气展望 / 知识科普。

## 刷新数据

```bash
cd _raw
python refresh.py ocean     # 海洋指数（CPC/PSL 十份序列 + RONI 展望 + 四区原图）
python refresh.py agri      # 农业气象（110 产区 + 玉米积温 + 干旱 + 5 城）
python refresh.py outlook   # 天气展望（Open-Meteo 逐日 + 乌巴 16 天 + NOAA/NMC/USDM 图件）
python refresh.py all       # 全部
```

一条命令内部依次完成：取数 → 合并 → 重建 `agrisky/assets/data.js` → `node _smoke.js` 五页自检 → 同步桌面副本 `C:\Users\diana\OneDrive\Desktop\云稼研判台_20261119`。
单步失败不中断，末尾退出码 1；**失败时绝不伪造数据**。`_raw/PIPELINE.md` 记录每个文件的数据源与历史坑。

## 定时任务（WorkBuddy 自动化，需本机客户端在线）

| 时间 | 内容 |
|---|---|
| 每天 09:00 | 天气展望 |
| 每周四 08:30 | 海洋指数 |
| 每周二、周四 08:30 | 农业气象 |

周四两条会撞车，靠 `_raw/.refresh.lock` 互斥排队（后到者最多等 25 分钟）。

## 目录

```
agrisky\          站点本体（HTML + assets\{base.css, common.js, data.js, img\}）
_raw\             数据管线：refresh.py 调度，fetch_*.py 取数，parse.py 解析，build_data.py 合并
.workbuddy\memory\ 工作日志
```

## 积温口径（2026-11 起）

4/1–10/15 共 198 天，日均温 =(Tmax+Tmin)/2，Tmax 截断 30℃、Tmin 下限 10℃，日均 ≥10℃ 才计入；
活动积温 = Σ日均温，有效积温 = Σ(日均温−10)。中国 10 个产区（东北 8 + 黄淮海 2），
黄淮海夏玉米另给 6/11 播期起算的对照值。脚本 `_raw/fetch_gdd.py` → `gdd.json`。

## 两条硬规矩

1. **别手改 `assets/data.js`** —— 它是构建产物，下次刷新会被覆盖。
2. **别单独跑 `fetch.py` / `fetch2.py` / `fetch3.py`** —— 后两个会整体重写 `agri.json`，产区从 23 掉到 5。必须走 `refresh.py` 的合并逻辑。
