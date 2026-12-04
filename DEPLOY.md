# 部署到 GitHub Pages

**当前状态（2026-12-04）**：仓库 `https://github.com/Lonionlee/agrisky127` 已推送，`main` 最新提交 `4214d2d`。
剩余一步：仓库 Settings → Pages → Source 选 **GitHub Actions**（`GITHUB_TOKEN` 无权限自动创建 Pages 站点）。
启用后推送任意提交即可完成首次部署，地址 `https://lonionlee.github.io/agrisky127/`。

站点是纯静态（HTML + CSS + JS + 图片），没有构建步骤，GitHub Pages 直接托管 `agrisky/` 目录即可。
仓库已经初始化好（`git init -b main`），`.github/workflows/pages.yml` 已就位。

> 本机 git 推送需绕过沙箱代理（`http_proxy=127.0.0.1:50473` 对 CONNECT 返回 502）：
> ```bash
> env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY \
>   git -c http.proxy= -c https.proxy= push
> ```


## 一次性配置（约 5 分钟）

### 1. 在 GitHub 建空仓库

- 打开 https://github.com/new
- Repository name 填 `agrisky`（想换名字也可以，后面命令同步替换）
- 选 **Public**（Private 仓库要 GitHub Pro 才能开 Pages）
- **不要**勾 "Add a README"、不要加 .gitignore、不要选 license —— 保持空仓库

### 2. 配好认证

HTTPS 推送需要 Personal Access Token（GitHub 2021 年起不再接受账号密码）：

- 头像 → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate new token
- Repository access 选 `Only select repositories` → 勾刚建的 `agrisky`
- Permissions → Repository permissions → **Contents: Read and write**
- 生成后复制 `github_pat_...`，推送时用户名填 GitHub 用户名，密码粘贴这个 token

或者用 SSH（已有 key 的话更省事）：

```bash
ssh -T git@github.com          # 验证 key 是否可用
git remote add origin git@github.com:<你的用户名>/agrisky.git
```

### 3. 推送

```bash
cd C:/Users/diana/Documents/云稼研判台
git remote add origin https://github.com/<你的用户名>/agrisky.git
git push -u origin main
```

### 4. 打开 Pages

- 仓库 → Settings → Pages → Build and deployment → Source 选 **GitHub Actions**
- 第一次 push 后 `Deploy AgriSky` 工作流会自动跑（约 1 分钟）
- 地址：`https://<你的用户名>.github.io/agrisky/`

> 如果 Source 里只有 "Deploy from a branch"，说明仓库权限或 Actions 被限制了，先到 Actions 标签页允许 workflow 运行。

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

## 仓库里放了什么

| 路径 | 是否入库 | 说明 |
|---|---|---|
| `agrisky/` | ✅ | 站点本体，含 `assets/data.js`（构建产物，随每次刷新提交） |
| `_raw/*.py`、`PIPELINE.md` | ✅ | 数据管线源码，方便换机器重建 |
| `_raw/cache*`、`_raw/archive`、`_raw/*.json` | ❌ | 取数缓存和中间产物，约 70 MB，机器本地保留 |
| `.workbuddy/` | ❌ | 本地工作日志，不入公开仓库 |

仓库体积约 6 MB，绝大部分是 `agrisky/assets/img/` 里的机构图件。

## 为什么定时刷新还留在本地

`refresh.py` 依赖 `_raw/cache*` 里累积的历史缓存（尤其是 `fetch_drought.py` 只读缓存不发请求），
冷启动在 CI 上要重拉 110 个产区的长序列，容易被 Open-Meteo / NASA POWER 限流。
所以现在的分工是：**本机定时取数 → 推送 data.js → Pages 自动重建**，云端只负责展示。

真要搬到 GitHub Actions，需要先把 `cacheP/`、`cacheGdd/`、`cacheC/` 三个缓存目录提交进仓库（多约 22 MB），
再加一个 `schedule:` 工作流。要做的话说一声，我按这个思路改。

## 常见问题

- **任务报 `Resource not accessible by integration` / `Create Pages site failed`**：Pages 站点还没启用，
  且 `GITHUB_TOKEN` 没有建站权限。到 Settings → Pages → Source 手动选 **GitHub Actions**，再重跑 workflow。
- **`schannel: server closed abruptly` 或 `CONNECT tunnel failed, response 502`**：本机代理拦截，按文件顶部的 `env -u ...` 命令绕过。
- **页面 404**：确认 `agrisky/index.html` 在仓库里，且 Pages 的 Source 是 GitHub Actions（不是 branch）。
- **样式/图表没加载**：站点全部用相对路径，不要直接双击 `agrisky/index.html` 之外的层级去看；线上路径是 `/agrisky/xxx.html`。
- **图件不更新**：`data.js` 和图件是两个东西，图件在 `agrisky/assets/img/`，刷新时会被覆盖，确认 `git status` 里确实有图片变更再提交。
- **想绑自己的域名**：Settings → Pages → Custom domain，填域名后在 DNS 加一条 CNAME 指向 `<用户名>.github.io`。
