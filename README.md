# mcxiaoyang-dev.github.io

mcxiaoyang 的个人博客。手写 HTML 与 CSS，Markdown 写文章，一个零依赖的 Python 脚本生成静态站点；头像和仓库列表通过 GitHub API 同步。

线上地址：<https://mcxiaoyang-dev.github.io>

## 结构

```
blog/
├── build.py                # 生成器，只用标准库
├── sync_github.py          # 拉取头像 + 全部公开仓库，写入 data/github.json
├── make_og.py              # 生成分享卡片 assets/og.png（仅开发时用，需 Pillow）
├── site.json               # 站点标题、域名、仓库描述补充
├── templates/base.html     # 页面骨架
├── posts/*.md              # 文章
├── pages/*.html            # 关于、404
├── data/github.json        # GitHub API 快照（提交到仓库）
├── assets/                 # CSS、JS、头像、图标、分享图
├── docs/                   # 构建产物（GitHub Pages 发布目录）
└── .github/workflows/      # 每天自动同步 GitHub 数据
```

## 写一篇新文章

在 `posts/` 下新建 `.md` 文件，文件名就是 URL 的 slug：

```markdown
---
title: 文章的标题
date: 2026-12-06
tags: Python, 工具
summary: 一句话摘要，会出现在列表和搜索结果里。
---

正文从这里开始。
```

设置 `draft: true` 可以暂时不发布。

## 构建与预览

```bash
python3 sync_github.py    # 可选：刷新头像与仓库数据
python3 build.py
python3 -m http.server 8000 -d docs
```

打开 <http://127.0.0.1:8000>。

`sync_github.py` 会优先走本机的 `127.0.0.1:38457` 代理（FastGithub），失败时自动直连。也可以显式设置：

```bash
GITHUB_TOKEN=... GITHUB_API_PROXY= python3 sync_github.py
```

没有 token 时使用 GitHub 公开接口，每小时 60 次，够用。

## 发布

`docs/` 就是最终站点：

```bash
python3 build.py
git add -A
git commit -m "post: 文章标题"
git push
```

GitHub Pages 设置：`Settings → Pages → Source: Deploy from a branch → main / docs`。

`.github/workflows/sync.yml` 每天自动运行一次 `sync_github.py && build.py`，仓库、Star 数或头像有变化时会自动提交。需要仓库的 Actions 具有写权限（默认已开启）。

## 设计说明

- 字体：Iowan Old Style / Noto Serif CJK SC 负责标题与正文，Inter / Noto Sans CJK 负责界面，等宽字体负责元信息
- 配色：暖纸 `#f6f1e7`、墨 `#1c1916`、砖红 `#b85328`，另有深色模式
- 动效：淡入、悬停位移、文章阅读进度，尊重 `prefers-reduced-motion`
- 无外部请求：没有字体 CDN、统计脚本、评论插件；GitHub 数据在构建时写入

## 分享图

`assets/og.png`（1200 × 630）由 `make_og.py` 生成，需要 Pillow：

```bash
python3 make_og.py
```
