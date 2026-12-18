# 部署到 GitHub Pages

**当前状态（2026-12-06 20:50）**：已上线 → **https://lonionlee.github.io/agrisky127/**
仓库 `https://github.com/Lonionlee/agrisky127`，`main` 最新提交 `67ad55d`（12-06 天气展望刷新），`Deploy AgriSky` 运行成功，
线上 `outlook.html` / `data.js` / `nmc_*` 均为本次版本。

> **2026-12-06 起，本机 `git push` 走不通了**：代理（`127.0.0.1:57404`）对 `github.com:443` 的 CONNECT 返回 502，
> 而 `github.com` 的普通 GET 和 `api.github.com` 都正常，绕开代理直连则 21 s 超时。也就是说 git 协议被单独挡住了。
> 改走 **Git Data API 直推**（结果与本地提交逐字节一致，sha 相同）：
> 1. `git credential fill` 取缓存的 PAT（host=github.com）；
> 2. `POST /git/blobs`（**内容取 `git cat-file blob <sha>:<path>`，不要取工作区文件**——工作区是 CRLF，仓库里是 LF，
>    取错会导致 blob、tree、commit 全对不上）；
> 3. `POST /git/trees`（`base_tree` = 父提交的 tree）、`POST /git/commits`；
> 4. `PATCH /git/refs/heads/main` 指向新 sha。
>
> 两个坑：`/git/commits/<sha>` 只认 **40 位全 sha**（短 sha 返回 404，`/commits/<sha>` 反而认短 sha）；
> 提交信息必须**带结尾换行**（`message = subject + "\n"`），否则 GitHub 生成的 commit sha 和本地不一致。
> 第三个坑（2026-12-08 补）：`base_tree` 必须是**父提交**的 tree，写成待推提交自己的 tree 会报
> `422 base_tree is not a valid tree oid`。现成脚本：`python _raw/_api_push.py`（自动取 GCM token、
> 按 `git diff --name-status HEAD^ HEAD` 逐个建 blob、复用本地 author/committer 与提交信息，推完 sha 与本地一致）。

> Pages 站点是用 API 建的（`POST /repos/{owner}/{repo}/pages`，`{"build_type":"workflow"}`），
> 因为 `GITHUB_TOKEN` 无权创建站点。若要重建（例如删库重来），用有 `repo` 权限的 token 调同一条接口即可。

站点是纯静态（HTML + CSS + JS + 图片），没有构建步骤，GitHub Pages 直接托管 `agrisky/` 目录。
仓库已初始化（`git init -b main`），`.github/workflows/pages.yml` 用 artifact 方式发布。


## 配置记录（2026-12-04 已完成，留档备查）

| 项 | 值 |
|---|---|
| 仓库 | `Lonionlee/agrisky127`（Public） |
| 默认分支 | `main` |
| Pages 源 | GitHub Actions（`build_type: workflow`） |
| 发布目录 | `agrisky/`（artifact 方式上传，非分支直出） |
| 工作流 | `.github/workflows/pages.yml`，仅 `agrisky/**` 或自身变更时触发 |
| HTTPS | 强制开启 |
| 地址 | https://lonionlee.github.io/agrisky127/ |

**为什么叫 `agrisky127`**：`Lonionlee/agrisky` 这个干净名字被 2026-07 的 v4 旧站占着
（`AgriSky_蓝白面板_v9.html` + `briefings/` + `images/`，legacy 分支发布，仍在
https://lonionlee.github.io/agrisky/ 提供服务）。2026-12-04 决定**不重命名、不合并**，
新面板沿用 `agrisky127`，两站各占一个地址互不影响。以后若想换干净地址，把旧仓改名
（`agrisky` → `agrisky-v9`）后再把本仓改名即可，Pages 会跟着走。

认证方式：本机 Git Credential Manager 已缓存 GitHub 凭据（classic PAT，scopes: `repo, workflow, gist`），
推送不再需要手输 token。若换机器，需重新生成 PAT 或配 SSH：

```bash
ssh -T git@github.com
git remote set-url origin git@github.com:Lonionlee/agrisky127.git
```

### 首次部署踩的两个坑（已解决）

1. **`GITHUB_TOKEN` 不能创建 Pages 站点** —— 工作流里 `configure-pages` 的 `enablement: true` 会报
   `Resource not accessible by integration`。站点必须由有 `repo` 权限的凭据创建：
   ```bash
   curl -X POST -H "Authorization: Bearer $TOKEN" -H "Accept: application/vnd.github+json" \
        -d '{"build_type":"workflow"}' \
        https://api.github.com/repos/Lonionlee/agrisky127/pages
   ```
   或者手工：Settings → Pages → Source 选 **GitHub Actions**。
2. **本机代理拦 git** —— 见文件顶部 `env -u http_proxy ...` 的绕行命令。

## 日常更新（数据刷新后发布）

本地跑完取数，只推站点目录：

```bash
cd C:/Users/diana/Documents/云稼研判台/_raw
python refresh.py all

cd ..
git add agrisky
git commit -m "data: 2026-12-05 全面板更新"
git push
```

`pages.yml` 只监听 `agrisky/**` 的改动，所以脚本改动不会触发无谓的重新部署。

> `git push` 现在会被网络挡住（见顶部），走 Git Data API：把 `git add`+`commit` 换成正常的本地提交，
> 然后用脚本按 blob→tree→commit→ref 四步推上去，四步都能用同一个 PAT 的 curl/python 完成。

## 仓库里放了什么

| 路径 | 是否入库 | 说明 |
|---|---|---|
| `agrisky/` | ✅ | 站点本体，含 `assets/data.js`（构建产物，随每次刷新提交） |
| `_raw/*.py`、`PIPELINE.md` | ✅ | 数据管线源码，方便换机器重建 |
| `_raw/cache*`、`_raw/archive`、`_raw/*.json` | ❌ | 取数缓存和中间产物，约 70 MB，机器本地保留 |
| `.workbuddy/` | ❌ | 本地工作日志，不入公开仓库 |

仓库体积约 6 MB，绝大部分是 `agrisky/assets/img/` 里的机构图件。

## 定时刷新已上云（2026-12-17 起，12-18 联调通过）

`.github/workflows/refresh.yml`：**每天北京 09:33（主槽）+ 11:47（备槽）+ 周四 17:13**（USDM 后），
GitHub Actions 服务器上跑 `python _raw/refresh.py all` → 逐日换 `?v=` 缓存戳 →
提交推送（`github-actions[bot]`）→ 直接部署 Pages。**电脑关机也能更新数据层。**

- **cron 可靠性**：GitHub 高峰负载会延迟甚至整单丢弃 schedule（实测 09:30 槽被丢、
  周四槽延迟 6.5h），所以主槽避开整点/半点、另加当日备槽；并发组 `refresh` +
  `cancel-in-progress` 自动去重，两个槽都触发也只跑一次。真被全丢时手动补跑：
  Actions 页面 `Daily Refresh` → Run workflow，或
  `POST /repos/…/actions/workflows/refresh.yml/dispatches {"ref":"main"}`。
- 缓存接力：`_raw/cache*`、`_raw/*.txt`、`_raw/*.json` 走 `actions/cache/restore+save`
  （save 紧跟管线 + `if: always()`，任务被杀也能保住已抓数据；key 前缀 `refresh-`）。
- 管线韧性：单个抓取脚本挂死/超时不炸整单（refresh.run 兜住、沿用旧产出），
  工作流把非零退出降级为 `::warning` 照常提交部署——无人值守宁可部署「其余数据新鲜」。
  **看「成功」别只看绿灯，要看 bot 提交里有没有 `agrisky/assets/data.js`**（12-18 之前
  两轮绿灯其实都没刷成数据，根因是 build_data 依赖本地遗留的 monthly.json）。
- 云端刷不了**正文解读**（口语化文案是本地会话写的），只会刷 data.js、图片与卡片动态判读；
  本地会话补完文案推送后，`pages.yml` 照常自动重建。

**本地推送的新规矩**：远端 `main` 每天会被云端日刷推进，本地会话推送前先
`git fetch origin && git rebase origin/main -X theirs --autostash`（工作区有未提交改动）。
rebase 语义里 **`-X theirs` = 冲突取本地**（正在重放的是本地提交）；云端工作流里的
推送回退同样用 `-X theirs`（重放的是 bot 刚构建的新数据）。多个未推提交要**逐个顺序推**
（`python _raw/_push_all.py`，base_tree 依赖父提交已在远端）。不 rebase 直接推会被拒
（non-fast-forward）。本地早上 09:00 的自动化跑完就轮到 09:33 云端接力，各写各的。

## 常见问题

- **任务报 `Resource not accessible by integration` / `Create Pages site failed`**：Pages 站点还没启用，
  且 `GITHUB_TOKEN` 没有建站权限。到 Settings → Pages → Source 手动选 **GitHub Actions**，再重跑 workflow。
- **`schannel: server closed abruptly` 或 `CONNECT tunnel failed, response 502`**：本机代理拦截，按文件顶部的 `env -u ...` 命令绕过。
- **页面 404**：确认 `agrisky/index.html` 在仓库里，且 Pages 的 Source 是 GitHub Actions（不是 branch）。
- **样式/图表没加载**：站点全部用相对路径，不要直接双击 `agrisky/index.html` 之外的层级去看；线上路径是 `/agrisky/xxx.html`。
- **图件不更新**：`data.js` 和图件是两个东西，图件在 `agrisky/assets/img/`，刷新时会被覆盖，确认 `git status` 里确实有图片变更再提交。
- **想绑自己的域名**：Settings → Pages → Custom domain，填域名后在 DNS 加一条 CNAME 指向 `<用户名>.github.io`。
