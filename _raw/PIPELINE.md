# 数据管线备忘

项目根目录：`C://Users//diana//Documents//云稼研判台`（2026-11-24 从 WorkBuddy 会话目录迁入，已固定，不再随对话变化）。

站点 `../agrisky`（纯静态，无依赖）。所有取数脚本在本目录，产出 JSON，最后 `build_data.py` 合并成 `../agrisky/assets/data.js`。

## 一条命令刷新

```bash
python refresh.py outlook   # 天气展望：每天 09:00
python refresh.py ocean     # 海洋指数：每周四 08:30
python refresh.py agri      # 农业气象：每周二、周四 08:30
python refresh.py all       # 全量（约 8–12 分钟，Open-Meteo 配额紧张时更久）
```

`refresh.py` 会依次取数 → 合并 → 构建 → `node _smoke.js` 五页自检 → 同步桌面副本
`C:\Users\diana\OneDrive\Desktop\云稼研判台_20261119`（副本不存在则跳过）。
单步失败不中断，末尾打印失败清单并以退出码 1 结束；失败时不伪造数据。

## 各块的数据源与产出

| 块 | 脚本 | 产出 | 源 |
|---|---|---|---|
| 天气展望 | `fetch_daily.py` | `daily.json` | Open-Meteo forecast + archive（1991–2020 气候态） |
| | `fetch_f15.py` | `f15.json` | Open-Meteo 16 天（乌克兰/巴西） |
| | `fetch_noaa.py` | `noaa_610_{prcp,temp}.png`、`noaa610.json` | CPC 6–10 天概率距平（**逐日产品，每次都抓**） |
| | `fetch_nmc.py` | `nmc_{rain,tmax}{1,2,3}.jpg` | 中央气象台 3 天降水（06 时发布）/最高气温（07 时发布），取不到回退前一天 |
| | `fetch_usdm.py` | `usdm_YYYYMMDD.png` | USDM 周报，自动回填 `build_data.py` 的 `usdm_date/usdm_img` |
| 海洋指数 | `fetch_indices.py` | 十个 `.txt` | CPC `oni/RONI/soi.3m/wksst/heat_content/850 信风`；PSL `dmi`；NCEI `ersst.v5.pdo`；CPC `nao` |
| | `parse.py` | `panel.json` | 解析上表 → 月度序列 + 季节统计 + 判读统计 |
| | `fetch_fcst.py` | `fcst.json` | NOAA/CPC RONI 分位展望 |
| | `fetch_nino4.py` | `cpc_nino4_regions.png` | CPC 周度幻灯片 PDF → 第 5 页渲染（2.2 倍），含四区最新周值 |
| 农业气象 | `fetch.py` | `agri.json` | 23 产区实况/预报（Open-Meteo） |
| | `fetch2.py` / `fetch3.py` | 追加同上 | 被限流的产区改用窄窗口 / NASA POWER 兜底 |
| | `fetch_power2.py` | `monthly2.json` | NASA POWER 月度，110 产区 |
| | `fetch_gdd.py` | `gdd.json` | 中国 10 产区玉米积温（4/1–10/15，Tmax 截 30℃、Tmin 下限 10℃） |
| | `fetch_drought.py` | `drought.json` | POWER 降水/根区土壤湿度百分位 |
| | `fetch_city.py` | `city.json` | 佛山/深圳/东莞/上海徐汇/杭州 |
| 构建 | `build_data.py` | `assets/data.js` | 合并上列全部 JSON |
| 校对 | `_dump.py` | —（只打印） | 把 `data.js` 的分区逐日、15 天卡、城市、统计摊平，改文案时对数字用 |

## 坑（都已踩过）

- **无日期的 URL 缓存会永久命中（2026-11-24 踩到，影响最大）**：`fetch.py` 的实况 URL 里
  `past_days=45&forecast_days=14` 是相对量、URL 本身不带日期，而缓存 key 是 `md5(url)`，
  于是第二天再跑仍读上一轮抓的文件——17 个产区里 16 个的「近 30 天」窗口停在 11/19（少了 4 天），
  降水被系统性低估，风险等级跟着偏。已改：`get(url, fresh=True)` 把当天日期并入 key，实况/预报走
  `fresh=True`，气候态（1991–2020，URL 固定）继续长期命中。`fetch_city.py` 的 15 天预报同理，
  tag 改成 `f_<tag>_<yyyymmdd>`，不再需要手删 `cacheC/f_c_*`。
  **判定方法**：跑完看 `agri.json` 的 `obs_end` 不可靠（它是 `today-1` 算出来的，不是数据末日期），
  要直接看某个产区缓存文件的 `daily.time` 末值是否等于昨天。
- **agri.json 会被覆盖**：`fetch.py` 管 23 个产区，`fetch2/3` 只管尾部 5 个并整体重写。`refresh.py` 按「作物+产区」合并，直接手跑三个脚本会把产区砍到 5 个。
- **单点重试走 `python fetch.py <产区名>`**（2026-11-25 加）：带参数时只跑指定产区，结果按「作物+产区」并回 `agri.json`，
  不动其余产区。加产区时常见某个点的 30 年档案请求 429，用它补一次即可，不要为此整体重跑 23 个点。
- **农业气象的 23 个样点口径**（2026-11-25 定）：美国 8 个（玉米带 4：爱荷华/内布拉斯加/明尼苏达/印第安纳，
  大豆 1：伊利诺伊，小麦 2：堪萨斯/北达科他，棉花 1：德州拉伯克），巴西 5 个（大豆 3：马托格罗索/戈亚斯/南里奥格兰德，
  玉米 1：帕拉纳，白糖 1：圣保罗），中国 3 个，其余国家各 1 个。**这套点位与 `fetch_daily.py`（天气展望的 17 点）是两套，
  互不影响**：改这里不会动 outlook 页的分区平均，反之亦然。
- **水分盈亏不再缺测**：早前拉伯克/那空沙旺/石河子/柔佛/廖内五点的 et0 为 null，`agri.html` 有一段「五个样点蒸散缺失」的说明；
  2026-11-25 复跑时 Open-Meteo 已给出全部 et0（59/59 有值），该段说明已改写，别再按旧说法写。
- **PDO 只能用 NCEI**：`psl.noaa.gov/pdo/data/pdo.timeseries.ersstv5.data` 是另一套（2x2 网格重算，产出日期滞后两三个月，格式首行是「起年 止年」两列）。站点口径用 `ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.pdo.dat`，缺测写 `99.99`。
- **信风文件没有 `.txt` 后缀**：`/data/indices/wpac850`、`epac850`、`cpac850`。
- **CPC 定宽 6 字符**：`wpac850`/`epac850` 含 ORIGINAL/ANOMALY/STANDARDIZED 三块，`read_fixed` 只能取第一块，遇空行 break。
- **WWV 公开序列已下线**：PMEL `wwv.dat` 不再更新，改 OHC 300m + CPC 次表层剖面图。
- **NMC 图件截断**：下载常在整 KB 边界断掉，需加 `?v=随机` 重下并用 PIL `load()` 校验。
  2026-11-26 起用 `_nmc_grab.py <rain|tmax> <fff> <out>` 单张抓：一次一个进程、间隔 4 s，先落
  `_nmc_new/` 校验再拷进站点；直链别再加别的参数。
- **CPC `fxus06.html` 的有效期有两种写法**（2026-11-26）：跨月是「Nov 30 - Dec 04, 2026」，
  同月会省略后一个月份写成「Dec 01 - 05, 2026」，旧正则只认前一种，直接 `FAIL 解析不到 Valid/Issued`
  并把整个 `fetch_noaa` 打断。已改成月份可选的正则 + `re.match` 拆日期，`vmd` 两种都能出。
- **最高气温 `data-id` 的时次是 0800**：11/26 那期是 `..._20261126080002412`（024/048/072 三张都要拼），
  页面 `data-id` 可能仍停在 11/24 20:00，**别信页面**，按 0800 探 HEAD（200 且约 120 KB 才算有）。
- **NMC 两个页面的缓存行为不一样**（2026-11-22 发现）：`/publish/precipitation/1-day.html`（2-day/3-day 同理）的 `img#imgpath` 会跟着更新，
  直接读 `data-id` 就能拿到当天的 `SEVP_NMC_STFC_SFER_ER24_ACHN_L88_P9_<yyyymmddhh><fff>000`；但 `/publish/temperature/hight.html` 的 HTML
  一直停在 11/19，`data-id` 是旧的，而 `.../RFFC/medium/SEVP_NMC_RFFC_SNWFD_ETM_ACHN_L88_P9_<yyyymmdd>0800<fff>12.jpg` 在服务器上
  已有 11/22 08:00 的新图。所以最高气温**不能信页面的 data-id**，要按 `0800` + `02412/04812/07212` 拼 URL 先探 HEAD，
  200 且体积约 120KB 才算有。图件按「有效期」而不是「发布日」判新旧：1–3 天预报的窗口一过，哪怕只隔三天也该重抓。
- **`fetch_daily.py` 也踩了「无日期 URL 永久命中」这个坑**（2026-11-29 发现并修）：预报 URL 里只有
  `past_days=7&forecast_days=14` 这种相对量，缓存 key 是 `md5(url)`，于是 `daily.json` 的「预报」其实一直是
  11/19 那份缓存——尾部只剩 4–6 天、日期还整体错位，11/27–11/29 三天的 outlook 数字全建在这上面（北美显示 −32%、
  南美 −28%，真值是 +104%、+69%）。已改：`get(url, fresh=True)` 把当天日期并进 key，预报走 fresh，气候态
  （1991–2020，URL 带固定起止日）继续长期命中。**修完 17 个样点全部拿到完整 14 天**，页面「14 天」这个标签这才名副其实。
  判定方法：跑完看 `daily.json` 里 `days[-1]` 那天各点是否都有值；或直接查 `cache2/` 里预报缓存文件 `time` 的首值是否等于今天−7。
- **Open-Meteo 免费配额**：连续大批量会 429。失败产区交给 `fetch2/3`，`.cache/` 下有按坐标缓存，重跑会命中。
- **PDF/图中数字别凭印象**：图注要放大原图核对（NOAA 6–10 天气温图是「西部+东北偏暖、德州偏冷」，容易写反）。每次换图都要重读一遍，别沿用上一版的描述。
- **次表层剖面图没有脚本抓，要手抓**（2026-11-26 补记）：`https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ocean/anim/wkxzteq_anm.gif`，
  16 帧动画、末帧是最新一候（标题写「Pentad centered on …」）。判定新旧要 `PIL` 打开末帧看图上的日期，别看文件 mtime
  （站点文件是整站拷贝时间）。图注里的「最新一候中心」必须跟着改。
- **`ocean.html` 的正文判断依赖图，不依赖数值**：四区表每周一换周（周四跑时最新周是「上周三为中心」），
  官方幻灯片 PDF 也是周一出新版；确认版本看 PDF 首页「Update prepared by … <date>」。
- **`meta.built` 曾写死 "2026-11-19"**（2026-11-26 发现并修）：`parse.py` 里是常量，于是全站页脚「数据截至」一直停在 11/19。
  已改为 `datetime.date.today().isoformat()`，每次 parse 自动跟上。

- **NOAA 6–10 天是逐日产品，别用「5 天」规则卡**（2026-11-23 定案）：CPC 每工作日下午 3–4 时（美东）换图，
  发广州时间次日凌晨。之前靠人工「超 5 天才抓」，结果常年停在上一两版（11/23 页面上还是 11/21 发布那版）。
  现在 `fetch_noaa.py` 已进 `refresh.py outlook`，每次刷新都抓，并会比对 `outlook.html` 里写的有效期，
  不一致就打印 `PAGE_STALE`——图变了图注必须重读，不能沿用上一版描述。
  有效期与发布时次从 `fxus06.html` 的 `Valid: ... (6-10 Day Outlook)` / `Issued: ...` 机读，别靠图猜。
- **NOAA/USDM 直链（2026-11-22 实测）**：
  `https://www.cpc.ncep.noaa.gov/products/predictions/610day/610prcp.new.gif`（另有 `610temp.new.gif`），原图 3300×2550，缩到 **1200×927** 存 PNG；
  USDM 是 `https://droughtmonitor.unl.edu/data/png/<YYYYMMDD>/<YYYYMMDD>_usdm.png`，日期取周二（11/22 当天最新为 11/17 期，11/19 周四发布），
  原图 3300×2550 缩到 **1300×1005**。USDM 的期次写在 `build_data.py` 的 `drought` 块（`usdm_date`/`usdm_img`），换图必须同步改，否则页脚和 alt 对不上。
- **NMC 拼 URL 别多补 0**（2026-11-23 踩到）：`data-id` 已经含「起报时次 + fffmm + 后缀」，降水是
  `SEVP_NMC_STFC_SFER_ER24_ACHN_L88_P9_<yyyymmddhh><fff>00`（如 `20261123010002400`，01 UTC＝09 时），
  最高气温是 `<yyyymmdd>0800<fff>12`（如 `20261123080002412`）。照模板再补一个 0 会 404。
  降水的 `...02400.JPG` 实际是 PNG（文件头 `\x89PNG`），扩展名骗人，但浏览器照常解码，沿用即可。
- **降水 1/2/3 天页的 `data-id` 会跟着更新**（11/23 复核：三页都是当次 09 时起报的 024/048/072）；
  图内页脚写的发布时次是「06 时发布、08 时起报」，站点 `data-time` 是 09:00，正文用图内那个。
- **f15 与分区序列在窗口末端对不上**（2026-11-23）：每日 `fetch_daily.py` 的分区序列尾部会留 `null`
  （黑海 p 只到 12/03），而 `fetch_f15.py` 的 16 天能到 12/07，于是「分区后段无雨」和「单点 12/03–05
  还有 12mm」同时成立。写正文别把两边混着说，要点明口径差。
- **`a2`（后七天距平）的分母会错位**：`build_data.py` 里温度序列有 `null` 而气候态没有，`mn()` 各算各的均值，
  后段 `a2` 会被气候态的天数拉大（北美 11/23 实测 a2=+6.1，逐日实际 +6.0/+7.6/+3.0）。正文尽量写逐日距平，
  别直接引 `a2`。
- **`a1`/`a2` 会因后段全空而崩**（2026-11-26）：北美/南美预报只到 12/02 时，`mn(T, q7)` 返回 `None`，
  `None - float` 直接把 `build_data.py` 打断，`data.js` 不更新（页面还挂着前一天的数）。已加 `dif()`：
  两边都有值才算差，否则写 `null`；打印也改成 `NA`。`g.a2` 为 `null` 时页面不能直接引，写 `r2`/`a2` 前先确认有值。
- **POWER 月度接口会超时**：`power.larc.nasa.gov/api/temporal/monthly/point` 一次拉 1991–2026 四十年，90s 常读不完（2026-11-22 实测 TimeoutError）；
  `fetch_drought.py` 又默认吃 `cacheP/` 缓存不发新请求，所以 `drought.json` 的 `last` 容易卡在两个月前。要刷得删缓存、放宽 timeout 单独跑，别指望 refresh.py。
- **逐日序列尾部有 `null`**：模式没覆盖到的那天会留空。`refresh.py` 的 `summary()` 求均值前要先剔掉非数值，否则
  TypeError —— 而且它抛在 `drop_lock()` 之前，会留下 `.refresh.lock`，下次运行要等 25 分钟才报超时（手动删掉即可）。
  已修：摘要计算跳过 `None`，并把 `drop_lock()` 放进 `finally`。
- **月度序列同样被「无日期缓存」锁死**（2026-11-30 发现并修）：`fetch_power2.py` 的 URL 只有 `start=1991&end=2026`，
  缓存 key 是 `cacheP/m_<lat>_<lon>.json`，一旦落盘就永久命中，所以 `monthly2.json` 的 `last` 一直停在 9 月，
  分品种季节循环那条「2026」线也跟着断在 9 月。**修法**：新增 `update_monthly_tail.py`——只按 `start=end=2026` 重抓
  （响应很小，不会像 40 年那样超时），把当年各月覆盖回 `last` 数组，1991–2020 的 clim/min/max 完全不动；
  先 `--dry` 看 `changed cells`，正常应等于「区域数 × 4 条序列 × 新增月数」（11/30 实测 440 = 110×4×1，说明只有 10 月变、其余月份无修订）。
  `build_data.py` 的 `meta.monthly_end` 已改为读 `monthly2.json` 的 `end` 字段（原先写死 '2026-09'，跟 `meta.built` 是同一个毛病）。
- **POWER 月度的实际可得性**（2026-11-30 实测）：10 月已出，11 月仍返回 `-999`，要等 12 月中旬。别按「今天 11/30 就该有 11 月」写页面。
- **`city.json` 的月度也被缓存锁住**：`cacheC/c_<lat>_<lon>.json` 同理，要拿新月份必须把这几个 `c_*.json` 移走再跑 `fetch_city.py`
  （先挪到 `archive/cacheC_<日期>/` 备查）。注意 `agri.html` 的 `CITY_NOTE` 是写死的 15 天叙述，**重跑城市数据后必须同步改写**，
  否则卡片换成了新窗口、文字还在讲上一窗口的事。
- **NMC 图「页面写了时次、文件却没换」**（2026-11-30 发现）：11/29 那次刷新在 `_nmc_new/` 里落了 11/29 06/07 时那组、
  正文与页脚也改了，但站点 `agrisky/assets/img/nmc_rain*.jpg` 的 mtime 仍是 11/26 09:26、体积与 `_nmc_new` 对不上——
  也就是说 11/29 六张图根本没拷进站点，页面挂的是 11/26 那批，正文却写着 11/29。**判据**：别信页脚文字，`ls --time-style`
  看站点文件时间，或直接裁图右下角读「X月X日X时发布」。换图后立刻比一次站点与 `_nmc_new` 的体积/时间。
- **`_smoke.js` 的 ROOT 曾写死旧会话目录**（2026-11-25 发现并修）：`ROOT` 原为
  `C:/Users/diana/WorkBuddy/2026-11-19-09-48-15/agrisky`，迁到 `Documents/云稼研判台` 后仍在跑那份 11/24 的陈旧副本，
  `refresh.py` 报「五页自检 OK」其实没验到线上页面（概览卡颜色打印的是旧数据：+5.5/-62 而非 +6.1/-58）。
  已改成 `path.join(__dirname,'..','agrisky')`，跟随脚本位置。
- **「14 天」其实只有 7–10 天**（2026-11-24 发现，2026-11-26 修）：Open-Meteo 日前预报只给到第 7–10 天
  （11/26 起报：北美/南美到 12/02，其余四区到 12/03），之后全是 `null`。原先 `rain14c`/`t14c` 按满 14 天算气候态，
  分母被拉大，`dep`/`ta` 系统性偏负（11/26 未修时北美 −60%、南美 −38%，按同天数的气候态应是 −32%、+26%）。
  已改：`build_data.py` 先取「有预报的日期索引」再对气候态求和/求均，页面卡片与正文现在同口径。标签仍写「14 天」，
  正文里要说明实际只覆盖 7–8 天。

## 页面里写死的数字

`ocean.html`、`outlook.html`、`agri.html`、`index.html` 的正文有部分手写数字（如「连续 82 个月为负」「r=0.83」「11/29–30 第二波冷空气」）。
刷新后要逐个核对是否与 `data.js` 一致，不一致就改；改不动就删掉具体数字，只留判断。

## 产区与积温口径（2026-11-25 调整）

- **季节循环产区**：110 个。美国按产量取前 8（玉米带/大豆带/小麦区/棉花带各 8），中国、巴西各前 5，
  其余国家不少于 2。配置在 `fetch_power2.py` 的 `REGIONS`，输出 `monthly2.json`。
- **玉米积温**：`fetch_gdd.py` 独立计算，输出 `gdd.json`；窗口 **4/1–10/15（198 天）**，
  日均温 =(Tmax+Tmin)/2，Tmax 截断 30℃、Tmin 下限 10℃，日均≥10℃ 才计入：
  活动积温 = Σ日均温，有效积温 = Σ(日均温−10)。中国 10 个产区（东北 8 + 黄淮海 2），
  另给按实际播期（春玉米 4/25、夏玉米 6/11）起算的对照值。
- `fetch_gdd_curve.py` 已废弃（旧的 NASA POWER T2M、4/1–10/31、未截断口径），不要再调用。
- `fetch_monthly.py` 不再算积温（避免两套口径打架），只出月度气象。

## 2026-12-04 补记：月度尾段的两个新坑

- **`update_monthly_tail.py` 的补丁会被 `fetch_power2.py` 冲掉**：11/30 补进去的 10 月，
  在 12/03 跑 agri 时被 fetch_power2 按缓存重写回 9 月（`monthly2.json` 里 10 月又变 null），
  页面上却还写着「截至 10 月」。已把 `update_monthly_tail.py` 挂进 `refresh.py agri` 的
  fetch_power2 之后，每次刷新自动补，不再依赖手工补。
- **POWER 月度比逐日落后一个月以上**：12/04 查 2026-11 月度仍是 `-999`，而**逐日已经有完整 30 天**。
  所以 `update_monthly_tail.py` 加了逐日兜底：月度没给的月份，用同一套 MERRA-2 逐日格点聚合
  （T2M 取月均、PRECTOTCORR 求和、GWETTOP/GWETROOT 取月均），门槛是有效日 ≥28 天才写，否则留空。
  12/04 实测 110/110 全部补齐，`monthly2.json` 记 `tail_src` 说明「11 月起为逐日聚合」。
  页面上（`agri.html` 的深度口径那段）要同步写清，别让读者以为 11 月也是月度产品。
- **缓存 tag 也踩了「无日期永久命中」**：原 tag 是 `y2026_<lat>_<lon>`，10/11 月的 -999 会被永久缓存，
  之后月度出来了也读不到。已改成 `y2026_<yyyymmdd>_<lat>_<lon>`（逐日那条同理 `d2026MM_<yyyymmdd>_...`）。
- **城市月度另立一个脚本**：`update_city_tail.py` 只补 `city.json` 的缺月（月度→逐日兜底），
  不碰 `cacheC/c_*.json`（挪走会触发 36 年月度重拉、常超时）。注意它顺带重算 `ytd_dev`/`hot`/`cold`——
  页面「今年前 N 个月均温偏高」用的是这个均值，分母变了必须重算，否则 11 月加进去还是 10 月的平均。
  降水取整要跟 `fetch_city.py` 一致（0 位小数），否则每月都会被判成「有变化」。
- **判据**：跑完看 `monthly2.json` 的 `end` 与各产区 `t.last` 末位非空月是否等于「上月」；
  城市看 `city.json` 的 `ytd_dev` 是否变过。

## 2026-12-03 补记：三张机构图改成脚本化

- **四区原图**（`cpc_nino4_regions.png`）以前是手工截的微信图，没源文件。现在 `fetch_nino4.py` 下载
  `enso_evolution-status-fcsts-web.pdf`（约 4.6 MB，周更，PDF 内日期是周一），用 pymupdf 把
  **第 5 页**（索引 4，标题 `Niño Region SST Departures (°C) Recent Evolution`）渲染成 2.2 倍 PNG。
  别按文字匹配页号——第 2 页目录里就有 “Relative”，会匹配错。
- **中央气象台六图**：`fetch_nmc.py` 一次抓完三张降水 + 三张最高气温，每张间隔 5 秒，
  最高气温当天 08 时前取不到会自动回退前一天；文件仍叫 `nmc_rain{1,2,3}.jpg`、`nmc_tmax{1,2,3}.jpg`。
- **USDM**：`fetch_usdm.py` 从本周二往回找，抓到后缩到 1300 宽并**回填 `build_data.py`** 的期次，
  不用再手工改。周四 8:30 前跑会用上一周的期次（USDM 周四发布）。
  **周一也会退多一周（2026-12-14 踩到）**：原判据是「weekday()<3 就减 7 天」，把周一一起算进去了，
  于是周一跑出来指向 12/01（本该是上周二 12/08 那期，上周四已发）、页面期次与图注整体回退两周。
  已改成只在**周二/周三**减 7 天。判据：跑完除了看 `ok USDM <日期>`，还要确认日期 ≥ 上个周四往前推的最近一个周二。
- **CPC 次表层 GIF** 仍是手工抓（`wkxzteq_anm.gif`，540×405/16 帧）。注意 PNG 截图只会截到**第一帧**
  （最老的那个候），页面上是动画在播；写图注时按**最后一帧**的日期写。
- **SOI 月值补滑动**（2026-12-14）：CPC 的 `soi.3m.txt` 停更滞后（2026 年停在 8 月），
  但月值文件 `data/indices/soi` 是及时的（已发到 11 月）。**该文件分两块：先 ANOMALY 后
  STANDARDIZED，跟 3m 口径一致的是第二块**（`read_fixed` 只取第一块，直接用会拿到错数据）。
  `parse.py` 里 `_read_soi_m()` 取第二块，居中三个月平均自己算（1990 年以来 440 个月与 3m 文件
  全部核对吻合），序列从 8 月推到 10 月。居中口径意味着 N 月的滑动值要等 N+1 月月值，
  所以 11 月滑动值永远差一个月出。抓取清单里新增 `soi_m.txt`（关键字 TAHIITI→TAHITI，
  校验 `latest_year` 会跳过 -999.9 占位行，没问题）。`soi3m.txt` 保留不删，作交叉校验用。
- **全数据源时效审计（2026-12-14）**：文本序列 11 源本地全部=远端；图片类只有次表层 GIF 落后
  （手工抓、漏了 12-11 新版）→ 新增 `fetch_gif.py` 进 ocean 段，字节比对后才覆盖，图注日期仍人工核对
  （PNG 截图只截第一帧，最后一帧用 PIL 抽帧读）。**cacheP/m_\* 月度缓存「落盘即永久命中」是真 bug**：
  fetch_drought 的 4 个点被锁死在 2026-09，加 `_stale()`（缓存最新有效月落后两个月即重抓）修掉，
  干旱序列推到 2026-10。fetch_power2 的 114 个 m_ 缓存同样全停在 09，但 `update_monthly_tail.py`
  用日期戳 tag 绕开了它（月度官方值+日值聚合），所以 seas 不受影响——月度缓存那边暂不动，
  避免和 tail 逻辑打架；update_city_tail 同理安全。

## 2026-12-14 补记：IOD 主源换 BoM 周值

- **PSL 的 `dmi.had.long.data` 死了**：2026-07-25 生成后停更，2026-06 起全是 -9999 占位，
  面板 IOD 被锁在 5 月（+0.15），整场正 IOD 事件漏报。
- **新主源**：`https://www.bom.gov.au/clim_data/IDCK000072/iod_1.txt`——BoM 官方周值
  （每周二随气候驱动简报），2008-07 起，格式 `起始日,结束日,值`。抓取清单新增
  `iod_bom.txt`（关键字 2008，BoM 需要 Mozilla UA，现有 fetch 已带）。
- **两套口径有系统差，不能拼接只能整条切**：BoM（业务 SST 分析）vs PSL（HadISST1.1 初步值），
  2025 年负位相段月值能差 1℃（BoM 谷底 −1.45 vs PSL −0.45）。`parse.py` 优先读 BoM，
  周值按月平均（**含当月不完整周**，与 Niño3.4 周值口径一致），文件缺失退回 PSL 兜底。
- 季节图常年窗口只剩 2008–2020，`legend()` 对 iod 特判显示「2008–2020 常年」。
- BoM 官方叙事（12 月中）：正 IOD 事件进行中、10 月中旬峰顶 +0.88、正在衰减、初夏转中性，
  与本台月均曲线（10 月 +0.76 见顶）一致。reports.html 抓取日历加了 BoM 周二条目。

## 2026-12-17 定时刷新上云（GitHub Actions）

- `.github/workflows/refresh.yml`：每天北京 09:30 + 周四 17:00（USDM 后）自动跑 `refresh.py all`
  → 换 ?v= 戳 → bot 提交 → 直接 deploy-pages。**电脑关机也能刷数据层**；正文解读仍是本地会话写。
- 冷缓存坑：`_raw/cache*` 与 `*.txt/*.json` 都不入库（.gitignore），CI 上用 `actions/cache`
  （key `refresh-<run_id>`，restore-keys 前缀接力）携带，`fetch_drought` 只读缓存的脚本不冷启动。
- **本地推送规矩变了**：远端 main 每天被 bot 推进，推送前必须
  `git fetch origin && git rebase origin/main`（未提交改动先 --autostash），data.js 冲突取本地。
  `_api_push.py` 前置 rebase 后照常可用。
- 本地 09:00 自动化照旧跑（它还写文案），09:30 云端接力刷数据，时序正好错开。

## 2026-12-18 补记：云端日刷首轮三连败三连修，第四轮全绿

- **首败（超时被杀）**：`timeout-minutes: 50` 不够冷缓存跑 110 产区（恰好 50 分 15 秒被杀，
  GitHub 把超时杀的任务标成 cancelled）。且 `actions/cache@v4` 只在任务正常结束的 post 阶段
  存缓存——被杀时抓了 50 分钟的数据全丢。改成 `actions/cache/restore` + 紧跟管线的
  `actions/cache/save`（`if: always()`），跑完就落袋。
- **二败（gdd 爆 30 分钟单脚本超时）**：`fetch_gdd.py` 把「昨天」编进整段 URL，缓存 key 每天
  全变，10 个点每天全量重拉 35 年序列（本地实测冷跑 23 分钟）；CI 上 archive API 限流直接
  30 分钟超时。改成**锚点式两级抓取**：大段 1991→上月末（key 月内稳定，月切换才重拉一次）
  + 当月小尾巴（逐日小请求），每天总流量从 10×35 年降到 10×半个月。
- **三处兜底**：`refresh.py` 单脚本超时不再炸整条管线（记失败沿用旧产出）；`build_data.py`
  容忍缺 `gdd.json`；工作流管线步骤退出码非零只发 `::warning`，数据照常提交部署——
  无人值守的日刷宁可部署「其余数据新鲜」，不能整站停更。
- **gdd.json 破例入仓**（`.gitignore` 加 `!_raw/gdd.json`，57KB）：CI 缓存被逐+抓取失败时的
  静态兜底，前端积温板块不至于空白。
- **并发组坑**：refresh.yml 与 pages.yml 原共用 `group: pages` + `cancel-in-progress`，
  刷新窗口期内任何本地推送触发的部署会把一小时的刷新整个取消。refresh 改独立组。
- 第四轮（12-18 00:41 bot 提交 a852596）：16 步全绿，历时 68 分钟（含 gdd 冷拉），
  线上实况推进到 12-16、预报 12-17→12-30、版本戳 121800。

## 2026-12-18 补记：云端「绿灯陷阱」——data.js 从未被更新过

- **症状**：两轮 CI 全绿、bot 有提交、Pages 部署成功，但 data.js 从没变过（obs 停在本地
  最后一次推送的值）。日历真相：bot 提交里只有图片+版本戳，没有 data.js。
- **根因一（数据链）**：`build_data.py` 硬依赖 `_raw/monthly.json`——本地遗留中间产物
  （`fetch_monthly.py` 产，refresh 清单早已不跑该脚本），CI 冷环境永远没有这个文件 →
  build 每轮必崩。修法：缺文件时跳过，`meta.monthly_src` 用 monthly2 的 src 兜底
  （九个输入里唯一无 CI 生产者的孤儿）。
- **根因二（观测链）**：我的容错改动把管线非零退出降级成 ::warning，步骤显示 success、
  整单绿灯——失败被掩盖。教训：**验证「数据层更新」不能看 run 结论，必须看 bot 提交
  是否包含 data.js**（已写进 DEPLOY.md）。
- **附带修复**：CI 推送回退 `git pull --rebase -X ours` 方向反了（rebase 语义里 ours=远端
  旧数据），改为 `-X theirs`；本地推送同理用 `-X theirs` 取本地。
- **cron 可靠性**：GitHub schedule 高峰会延迟甚至丢弃（实测日槽被丢、周四槽延迟 6.5h）。
  主槽改 09:33（避开整点半点）+ 备槽 11:47 + 周四 17:13，并发组去重。
- **联调终态**：12-18 10:30 bot 提交 71346ef 首次真正包含 data.js——built 12-18、
  obs 12-17、预报 12-18→12-31，线上已核。缓存复用后单轮 ~4 分钟。

## 2026-12-20 补记：并发刷新时先等锁再对稿

- 本地傍晚可能有多条刷新线并行（改六页版本戳 / 重建 data.js / `refresh.py all` 持 `.refresh.lock` 全量重抓）。
  本次 20:04:39 出现过一版异构 data.js（北美 20.0、南美 66.3），20:17:31 被 `refresh.py all` 重建回与 19:5x 抓取一致的数（17.2/36.2）。
  改正文、同步桌面之前先看 `_raw/.refresh.lock` 和 `data.js` 最终 mtime，等并发管线退出后以最终 data.js 核对，再跑 `node _smoke.js` 并比对桌面副本哈希。
- 版本戳由另一线统一成日期式 `122017`（六页各 3 处）；更新脚本的 bump 步骤要按现网值探测，找不到就跳过，别断言。

## 2026-12-22 补记：三处小坑（写文案前必看）

- **`daily.json` 的 `p/t/tc` 数组比 `days` 长 7**：数组是「前 7 天实况 + 14 天预报」共 21 个，`days` 只有 14 个；
  直接按 `days[i]` 下标取会整体错位 7 天（12/22 的数被读成 12/15 的，雨温全乱）。取预报请用 `off = len(p) - len(days)`，
  即 `p[off+i]`；`_raw/_pt.py` 已按此写，逐点打印用它对数最省事。
- **另一线用文本模式写 HTML 会留下整页 CRLF**（12/22 08:42 六页全是 `\r\n`）：改文案的脚本读入先 `.replace('\r\n','\n')`、
  写回用 `newline='\n'`；`data.js` 末尾 `build_data.py` 仍写 `\r\n`，改完按二进制替换回 `\n` 并重同步桌面副本。
- **NOAA 概率图可以与逐日序列「打架」，看图要如实写**：12/22 这期把艾奥瓦—伊利诺伊—堪萨斯画进 40–50% 偏少，
  可逐日预报 12/30–31 偏偏在玉米带下了一场透雨（艾奥瓦 11.1+7.8、堪萨斯 15.9）。不要为了顺图改叙述，写成
  「图说偏少更可能、逐日给的是偏少里的例外，留个心眼」；这类张力本身就是要上报给人看的东西。
- 图件时次一律以图内页脚为准：本期 NOAA 12/21 发布、有效 12/27–12/31；NMC 六图与气温同为 12/22 06 时发布。


## 2026-12-23 补记：NOAA 跨年有效期写法

- **NOAA/CPC `fxus06.html` 跨年窗口多一种格式**：12/22 发布那期为「Valid: Dec 28, 2026 - Jan 01, 2027」（第一个日期也带年份），
  原正则只认「Dec 01 - 05, 2026」和「Nov 30 - Dec 04, 2026」，直接 `FAIL 解析不到 Valid/Issued`。已给 `fetch_noaa.py` 加可选年份并统一输出 `MM/DD–MM/DD` 零填充（`12/28–01/01`）。
- 2026-12-23 起页面窗口 12/23–1/5（北美/南美 1/5 缺值、13 天；其余 14 天）；六区大改：黑海由 1.8mm/−91% 翻回 27.6mm/+44%（全在后段暖段，雪盖仍无望），
  南美 −58%→−67%，中国 +27%→1.1mm/−58%（只有长春 2.5 与石河子 0.9 的干雪）；北美 28.0/+63% 靠 12/23 爱荷华 36.5 重雪 + 1/1–4 13.7，1/4 冲到 +10.4℃。

## 2026-12-23 新链路：巴拉那河水位（INA，日更）

- **背景**：凯丰报告（刘传熙 2026-12-17）点出阿根廷出口物流风险——巴拉那河罗萨里奥段水位
  1998 年来 11 月最高，类比 2015/16、2023/24；厄→拉转换后转浅才是吃水限制的真正考验
  （2021、2025 低水位年曾 60 余船减载、损失 2.4 亿美元）。
- **接口**（均免鉴权，2026-12-23 验证）：
  - 站表 `geoserver/a5/wfs … typeNames=a5%3Aultimas_alturas_reporte`：21 站当前值 +
    警戒/撤离线 + 百分位，注意 **a5 工作区要写全**（`/geoserver/public2/wfs` 对 a5 图层报 400）。
  - 序列 `https://alerta.ina.gob.ar/pub/datos/datos&seriesId=<id>&timeStart=…&timeEnd=…`：
    日度点；**注意第一段是 `&` 不是 `?`**（服务端就这么定义的），回溯 500 天无限制。
- **链路**：`fetch_ina.py`（站表 21 站 + 5 站序列 → `ina.json`，校验三关同 fetch_indices）
  → `build_data.py` 的 `rivers` 块（ina.json 缺失时跳过，页面沿用旧值；只带末 92 天进 data.js）
  → `agri.html`「南美河运」板块（站切换折线 + 警戒/撤离虚线 + 当前读数行）。
- `ina.json` 加入 .gitignore 白名单（CI 冷启动兜底，同 gdd.json 先例）；refresh 清单挂
  `fetch_ina.py`；reports.html 抓取日历加 07（INA 日更）、08（印度 Rabi 播种，PIB 周五发稿，
  列表页 JS 动态加载自动抓取未通，改会话人工核对）。
- **侦察中排除的路**：CWC rsms.cwc.gov.in 全站 401（网关拦境外）；data.gov.in、news.google.com
  本机网络不通；Bing News RSS 国内版重定向首页。PIB 内容页（PressReleasePage.aspx?PRID=）本身可抓。
- **git 通道再断时**（12-23 schannel/CONNECT 502 双故障）：`_bridge_push.py`——diff 范围取共同祖先
  a17ca11→本地 HEAD，blob 逐个上传，base_tree/parent 挂远端 main 当前 SHA（bot 链保留），
  成功态 `d788754`。等 git fetch 恢复后 `git fetch && git reset --hard origin/main` 重同步
  （bridge 提交与本地 SHA 不同，内容已一致）。注意用前先核远端 compare 确认 bot 无新增文件名。

## 2026-12-23 下线「报告口径」页

- 用户决定整页删除：`agrisky/reports.html` 移除（五板块含抓取日历一并下线）。
- 导航 `common.js` PAGES 删行；`index.html` 首页卡片数组删 05 行（4 张卡偶数布局正常）；
  `knowledge.html` 阅读顺序 li 04「先去报告口径页核数」整条删；
  `ocean.html` 四数字对照句尾链接摘除（正文逻辑保留）。
- 此前 PIPELINE 里「reports.html 抓取日历加 07/08」的条目随之失效——INA 日更节奏已记录在
  fetch_ina 链路条目内；印度 Rabi 周五发稿的核对惯例保留在会话人工流程里。

## 2026-12-23 三道数据校准（verify_data.py，更新流程固定关卡）

用户要求「更新的时候做 3 次数据校准」。实现为 `_raw/verify_data.py`，挂在
refresh.py 的 build() 里（build_data 之后、_smoke 之前），本地与云端 CI 同一生效。

- **校准一 · 跨源一致性**：Niño3.4/ONI/RONI 三口径同号+极差≤1.5℃、两套分级差≤1 档、
  SOI 与强 Niño3.4 反相、Rosario 站表 valor vs 序列末点差≤0.3m（INA 双接口互证）、
  区域 obs_end 与汇总戳一致。
- **校准二 · 新鲜度**：built/obs_end/fcst_start/fcst_end/河水/USDM 按日判，月索引按月判
  （ONI/SOI 容忍 4 个月滞后；drought.last 是'YYYY-MM'月份口径别当日期解析）。
- **校准三 · 物理合理性**：stats 全套数值域（nino±6、soi±50…）+ 相邻期跳变（nino≤1.2、
  nao≤3.5…）+ 产区距平域 + 干旱百分位 [0,100] + 河站 0<valor<40。
- **定级**：PASS / WARN（超经验带宽，记观察）/ FAIL（exit 1 → refresh failed 列表 → CI ::warning，
  数据照常部署但 meta.audit 带 FAIL 标记上线，页面控制台 window.DATA.meta.audit 可查）。
- 阈值刻意从宽：宁可少报 FAIL 也不把正常波动标成事故（绿灯陷阱的反面教训）。
- 当前基线：3/3 道 PASS（唯一常驻 WARN 是清晨构建的 built=昨天）。

## 2026-12-23 柔佛降水事故：POWER 当年格点活动性损坏 → 当年降水切 ERA5

**现象**（用户指出）：agri 页柔佛 11 月降水 3717mm（常年 277，+3440）。排查发现
2026 年全年 12 个月全部异常（10 月 8803mm），110 产区中共 3 个确定坏
（柔佛 45 倍、阿根廷科尔多瓦 24 倍、印度古吉拉特 14 倍）+7 个可疑。

**根因**（三源对照定性）：NASA POWER 月度接口对进行中年份的 PRECTOTCORR
口径异常（136-284mm/日量级），且逐日接口同点同日两次抓取值差 12 倍
（柔佛 11-01：12-15 抓 4.96mm、12-23 抓 63.58mm）——**活动性损坏，随时间漂移**。
温度/湿度/历史年份（≤2025）均正常。ERA5（Open-Meteo archive）仲裁：
柔佛 11 月 392mm vs POWER 3717mm，量级正确，且卡纳塔克季风 -40%
与凯丰报告「2009 年来最干旱季风」互证，质量可信。

**修复**（三处，链路闭环）：
1. `update_monthly_tail.py`：当年降水不再信任 POWER（月度/逐日均不可用）——
   `era5_month_precip()` 走 Open-Meteo archive 求和；写回段**先清后填**
   （降水位一律先置 None 再由 ERA5 回填，失败留空，绝不保留坏值）；
   逐日缓存 key 去日期段（完整月数据不变，长期复用，避免每天 1210 次重抓）。
2. `fetch_power2.py`：当年（动态判断）降水置 None——冷启动路径同样不给坏值，
   由 update_tail 用 ERA5 补。
3. `verify_data.py` 校准三新增：110 产区月降水 vs 常年，**比值>6 且绝对差>50mm 判 FAIL**
   （柔佛事故下次不会再漏）；旱季小基数（6.5/0.9mm）不误报；月温 [-35,45] 域检。

**修后核对**：柔佛全年 [52.5,188.5,62.9,232.1,277.2,169.2,129,30.7,223.9,173.9,392,空]，
雨季旱季节奏清晰；科尔多瓦/古吉拉特/卡纳塔克全部回正常量级。
1210/1210 月·产区格点全部 ERA5 化（POWER 429 限流需分两轮补齐，缓存命中后秒级）。
`meta.monthly_src` 与 agri 页口径说明已更新两段式标注。

## 2026-12-24 校准与自检两处修正

- `_smoke.js` 页面清单去掉已下线的 `reports.html`（12/23 删页后残留，导致每轮 smoke 报 FAIL/ENOENT）。
- `verify_data.py` 产区降水距平上限 400% 对**小基数站点**误判：那空沙旺 30 天 41mm / 常年 8mm = +423%（绝对距平 33mm，完全合理）。
  已加豁免：pa>400 但 |p − p_clim| < 50mm 时放行；只有绝对量也异常才计越界。
- 本轮 verify：3/3 道 PASS 级（WARN 1：月度序列 4 处月降水达常年 4–6 倍，属 ERA5 当年降水口径下的极端/待观察项）。

## 2026-12-30 全面板更新 · 三件事

- **云端 12-29 audit=FAIL 为误报**：那空沙旺 30 天 41mm/常年 7mm = +478%，旧版校准三的 400% 硬上限
  误判（绝对差仅 34mm）。12-24 本地做过小基数豁免修正但**当时未推送**，云端一直跑旧版校准脚本。
  本次推送后云端拿到修正，误报自消。教训：**代码层修正必须同步推云端**，本地修完不推，
  CI 每天都在用旧逻辑重演同一误报。
- **本地 Python 环境更换**：WorkBuddy 更新到 3.13.14（envs/default），PIL/pymupdf 丢失，
  fetch_noaa/nmc/usdm/nino4 四个图片 PDF 类脚本集体 ModuleNotFoundError。
  `python -m pip install Pillow pymupdf` 装回（注意 pip 默认装的可能是另一个 env，必须 -m pip）。
- **fetch_usdm 误报提示修正**：build_data 已是当前期次时原提示「未匹配到，需手工确认」
  具有误导性；现在先判已是当前期次再报未匹配。
- 当日数据基线：实况 12-29、预报 → 2027-01-12、23 区零缺失、USDM 12-22 版、
  河水 12-29、柔佛 ERA5 修复存活（392mm）。
