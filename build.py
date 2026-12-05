#!/usr/bin/env python3
"""Build mcxiaoyang-dev.github.io.

Zero dependencies: Markdown in, static HTML out, using only the standard
library. Run `python3 sync_github.py` first to refresh data/github.json.
"""

from __future__ import annotations

import html
import json
import math
import re
import shutil
from datetime import date, datetime, time as dtime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parent
POSTS_DIR = ROOT / "posts"
PAGES_DIR = ROOT / "pages"
ASSETS_DIR = ROOT / "assets"
TEMPLATES_DIR = ROOT / "templates"
DATA_FILE = ROOT / "data" / "github.json"
OUT_DIR = ROOT / "docs"
TZ = timezone(timedelta(hours=8))
CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")

SITE = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
BASE_URL = SITE["url"].rstrip("/")

if not DATA_FILE.exists():
    raise SystemExit("data/github.json is missing — run `python3 sync_github.py` first.")

GITHUB = json.loads(DATA_FILE.read_text(encoding="utf-8"))
USER = GITHUB.get("user", {})
REPOS = GITHUB.get("repos", [])
AVATAR = GITHUB.get("avatar", "/assets/avatar.png")
SYNCED_AT = GITHUB.get("synced_at", "")
REPO_NOTES = SITE.get("repo_notes", {})
REPO_COUNT = len(REPOS)
STAR_COUNT = sum(repo.get("stargazers_count") or 0 for repo in REPOS)
FOLLOWER_COUNT = USER.get("followers") or 0
USER_LOGIN = USER.get("login") or "mcxiaoyang-dev"

LANG_COLORS = {
    "Python": "#3572A5", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "HTML": "#e34c26", "CSS": "#563d7c", "Shell": "#89e051", "C": "#555555",
    "C++": "#f34b7d", "Go": "#00ADD8", "Rust": "#dea584", "Java": "#b07219",
    "Vue": "#41b883", "Jupyter Notebook": "#DA5B0B", "Dockerfile": "#384d54",
    "Ruby": "#701516", "PHP": "#4F5D95", "Swift": "#F05138", "Kotlin": "#A97BFF",
    "C#": "#178600", "Lua": "#000080", "TeX": "#3D6117", "SCSS": "#c6538c",
    "Makefile": "#427819", "Objective-C": "#438eff", "Dart": "#00B4AB",
}

MONTHS = ["一月", "二月", "三月", "四月", "五月", "六月",
          "七月", "八月", "九月", "十月", "十一月", "十二月"]


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def abs_url(path: str) -> str:
    return BASE_URL + path


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def human_date(d: date) -> str:
    return f"{d.year} 年 {d.month} 月 {d.day} 日"


def fill_tokens(text: str, tokens: dict) -> str:
    for key, value in tokens.items():
        text = text.replace("{{" + key + "}}", str(value))
    return text


def relative_date(value: str | None) -> str:
    if not value:
        return "—"
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return "—"
    days = (datetime.now(timezone.utc) - moment).days
    if days <= 0:
        return "今天"
    if days == 1:
        return "昨天"
    if days < 30:
        return f"{days} 天前"
    if days < 365:
        return f"{max(1, days // 30)} 个月前"
    return f"{max(1, days // 365)} 年前"


def synced_label() -> str:
    try:
        moment = datetime.fromisoformat(SYNCED_AT)
        return moment.strftime("%Y.%m.%d")
    except ValueError:
        return "—"


# --------------------------------------------------------------------------
# Markdown: a deliberately small subset, enough for blog posts
# --------------------------------------------------------------------------

def _stash_code(text: str) -> tuple[str, list[str]]:
    codes: list[str] = []

    def repl(match: re.Match[str]) -> str:
        codes.append(match.group(1))
        return f"\x00{len(codes) - 1}\x00"

    return re.sub(r"`([^`\n]+)`", repl, text), codes


def inline(text: str) -> str:
    text, codes = _stash_code(text)
    text = html.escape(text, quote=False)

    def image(match: re.Match[str]) -> str:
        alt, src = match.group(1), match.group(2)
        title = match.group(3)
        extra = f' title="{title}"' if title else ""
        return f'<img src="{src}" alt="{alt}"{extra}>'

    def link(match: re.Match[str]) -> str:
        label, href = match.group(1), match.group(2)
        title = match.group(3)
        extra = f' title="{title}"' if title else ""
        external = href.startswith("http")
        attrs = ' target="_blank" rel="noopener"' if external else ""
        return f'<a href="{href}"{extra}{attrs}>{label}</a>'

    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"([^\"]*)\")?\)", image, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"([^\"]*)\")?\)", link, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"~~(.+?)~~", r"<del>\1</del>", text)

    def restore(match: re.Match[str]) -> str:
        body = html.escape(codes[int(match.group(1))], quote=False)
        return f"<code>{body}</code>"

    return re.sub(r"\x00(\d+)\x00", restore, text)


def _is_block_start(line: str) -> bool:
    s = line.lstrip()
    return bool(
        re.match(r"^(#{1,6})\s+", s)
        or re.match(r"^(```|~~~)", s)
        or re.match(r"^([-*+]|\d+[.)])\s+", s)
        or s.startswith(">")
        or re.match(r"^<[a-zA-Z/!]", s)
        or re.match(r"^(\*\s*){3,}$", s)
        or re.match(r"^(-\s*){3,}$", s)
        or re.match(r"^(_\s*){3,}$", s)
    )


def _join_lines(lines: list[str]) -> str:
    out = lines[0]
    for nxt in lines[1:]:
        sep = "" if (CJK.match(out[-1:]) or CJK.match(nxt[:1])) else " "
        out += sep + nxt
    return out


def markdown(text: str) -> str:
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i, n = 0, len(lines)

    while i < n:
        line = lines[i]

        if not line.strip():
            i += 1
            continue

        fence = re.match(r"^(```|~~~)\s*([\w+#-]*)\s*$", line)
        if fence:
            marker, lang = fence.group(1), fence.group(2)
            i += 1
            buf = []
            while i < n and not re.match(r"^" + re.escape(marker) + r"\s*$", lines[i]):
                buf.append(lines[i])
                i += 1
            i += 1
            code = html.escape("\n".join(buf))
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{cls}>{code}</code></pre>")
            continue

        if re.match(r"^\s*((\*\s*){3,}|(-\s*){3,}|(_\s*){3,})$", line):
            out.append("<hr>")
            i += 1
            continue

        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            out.append(f"<h{level}>{inline(heading.group(2).strip())}</h{level}>")
            i += 1
            continue

        if line.lstrip().startswith(">"):
            buf = []
            while i < n and lines[i].lstrip().startswith(">"):
                content = lines[i].lstrip()[1:]
                buf.append(content[1:] if content.startswith(" ") else content)
                i += 1
            out.append("<blockquote>\n" + markdown("\n".join(buf)) + "\n</blockquote>")
            continue

        if re.match(r"^\s*[-*+]\s+", line):
            items = []
            while i < n and re.match(r"^\s*[-*+]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*+]\s+", "", lines[i]).strip())
                i += 1
            out.append("<ul>\n" + "\n".join(f"<li>{inline(x)}</li>" for x in items) + "\n</ul>")
            continue

        if re.match(r"^\s*\d+[.)]\s+", line):
            items = []
            while i < n and re.match(r"^\s*\d+[.)]\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+[.)]\s+", "", lines[i]).strip())
                i += 1
            out.append("<ol>\n" + "\n".join(f"<li>{inline(x)}</li>" for x in items) + "\n</ol>")
            continue

        if re.match(r"^\s*<[a-zA-Z/!]", line):
            buf = []
            while i < n and lines[i].strip():
                buf.append(lines[i])
                i += 1
            out.append("\n".join(buf))
            continue

        buf = []
        while i < n and lines[i].strip() and not _is_block_start(lines[i]):
            buf.append(lines[i].strip())
            i += 1
        out.append(f"<p>{inline(_join_lines(buf))}</p>")

    return "\n".join(out)


def plain_text(text: str, limit: int = 160) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[#>*`~]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[:limit].rstrip() + "……"


def reading_minutes(text: str) -> int:
    cjk = len(CJK.findall(text))
    words = len(re.findall(r"[A-Za-z0-9]+", text))
    return max(1, math.ceil(cjk / 350 + words / 180))


# --------------------------------------------------------------------------
# content loading
# --------------------------------------------------------------------------

def parse_front_matter(text: str) -> tuple[dict, str]:
    meta: dict = {}
    body = text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            raw, body = parts[1], parts[2]
            for line in raw.splitlines():
                if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
                    continue
                key, value = line.split(":", 1)
                key, value = key.strip(), value.strip()
                if value.startswith("[") and value.endswith("]"):
                    value = [v.strip().strip("'\"") for v in value[1:-1].split(",") if v.strip()]
                elif key == "tags":
                    value = [v.strip() for v in value.split(",") if v.strip()]
                else:
                    value = value.strip().strip("'\"")
                meta[key] = value
    return meta, body.lstrip("\n")


def load_posts() -> list[dict]:
    posts = []
    for path in sorted(POSTS_DIR.glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        if str(meta.get("draft", "")).lower() in {"1", "true", "yes"}:
            continue
        try:
            published = datetime.strptime(str(meta.get("date", "")), "%Y-%m-%d").date()
        except ValueError:
            published = date.today()
        tags = meta.get("tags") or []
        if isinstance(tags, str):
            tags = [tags]
        slug = str(meta.get("slug") or path.stem)
        summary = str(meta.get("summary") or plain_text(body))
        posts.append({
            "title": str(meta.get("title") or path.stem),
            "date": published,
            "tags": tags,
            "summary": summary,
            "slug": slug,
            "url": f"/posts/{slug}/",
            "body": body,
            "html": markdown(body),
            "minutes": reading_minutes(body),
        })
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)
    return posts


# --------------------------------------------------------------------------
# GitHub project cards
# --------------------------------------------------------------------------

def repo_description(repo: dict) -> str:
    note = REPO_NOTES.get(repo.get("name") or "")
    if note:
        return note
    if repo.get("description"):
        return str(repo["description"]).strip()
    return "还没有写描述。"


def repo_card(repo: dict, show_topics: bool = False) -> str:
    meta = []
    language = repo.get("language")
    if language:
        color = LANG_COLORS.get(str(language), "#8a8175")
        meta.append(
            f'<span class="repo-meta-item"><span class="lang-dot" style="background:{color}"></span>{esc(language)}</span>'
        )
    stars = repo.get("stargazers_count") or 0
    if stars:
        meta.append(f'<span class="repo-meta-item">★ {stars}</span>')
    if repo.get("name") == f"{USER_LOGIN}.github.io":
        meta.append('<span class="repo-meta-item">本站源码</span>')
    else:
        meta.append(f'<span class="repo-meta-item">更新于 {relative_date(repo.get("pushed_at"))}</span>')
    if repo.get("fork"):
        meta.append('<span class="repo-meta-item">fork</span>')

    meta_html = "".join(meta)
    topics_html = ""
    topics = repo.get("topics") or []
    if show_topics and topics:
        chips = "".join(f'<span class="repo-topic">#{esc(topic)}</span>' for topic in topics[:4])
        topics_html = f'\n  <span class="repo-topics">{chips}</span>'

    return f"""<a class="repo-card" href="{esc(repo.get('html_url') or '#')}" target="_blank" rel="noopener">
  <span class="repo-head">
    <span class="repo-name">{esc(repo.get('name'))}</span>
    <span class="repo-arrow" aria-hidden="true">↗</span>
  </span>
  <span class="repo-desc">{esc(repo_description(repo))}</span>{topics_html}
  <span class="repo-meta">{meta_html}</span>
</a>"""


# --------------------------------------------------------------------------
# page rendering
# --------------------------------------------------------------------------

BASE = (TEMPLATES_DIR / "base.html").read_text(encoding="utf-8")


def render_page(*, title: str, description: str, content: str, path: str,
                body_class: str = "", og_type: str = "website",
                current: str = "", robots: str = "index,follow",
                jsonld: str = "") -> str:
    replacements = {
        "page_title": esc(title),
        "description": esc(description),
        "canonical": esc(abs_url(path)),
        "og_type": esc(og_type),
        "og_image": esc(abs_url("/assets/og.png")),
        "site_title": esc(SITE["title"]),
        "site_tagline": esc(SITE["tagline"]),
        "site_url": esc(BASE_URL),
        "author": esc(SITE["author"]),
        "github": esc(SITE["github"]),
        "avatar": esc(AVATAR),
        "body_class": esc(body_class),
        "content": content,
        "year": str(datetime.now(TZ).year),
        "robots": robots,
        "jsonld": jsonld,
        "current_home": 'aria-current="page"' if current == "home" else "",
        "current_archive": 'aria-current="page"' if current == "archive" else "",
        "current_projects": 'aria-current="page"' if current == "projects" else "",
        "current_about": 'aria-current="page"' if current == "about" else "",
    }
    page = BASE
    for key, value in replacements.items():
        page = page.replace("{{" + key + "}}", str(value))

    leftovers = re.findall(r"\{\{[a-zA-Z_]+\}\}", page)
    if leftovers:
        raise SystemExit(f"Unresolved template placeholders: {', '.join(sorted(set(leftovers)))}")
    return page


def post_rows(posts: list[dict]) -> str:
    rows = []
    for index, post in enumerate(posts, 1):
        tags = " · ".join(f"#{tag}" for tag in post["tags"])
        rows.append(f"""        <li class="post-item">
          <a href="{post['url']}">
            <span class="post-index" aria-hidden="true">{index:02d}</span>
            <span class="post-body">
              <span class="post-title">{esc(post['title'])}</span>
              <span class="post-summary">{esc(post['summary'])}</span>
              <span class="post-tags">{esc(tags)}</span>
            </span>
            <time class="post-date" datetime="{post['date'].isoformat()}">{post['date'].strftime('%Y.%m.%d')}</time>
            <span class="post-arrow" aria-hidden="true">↗</span>
          </a>
        </li>""")
    return "\n".join(rows)


def build_home(posts: list[dict]) -> None:
    rows = post_rows(posts[:5])
    repo_cards = "\n".join(repo_card(repo) for repo in REPOS[:4])
    bio = USER.get("bio") or "用 Python 写工具，也写一点排版和颜色。"

    content = f"""
<section class="hero">
  <div class="hero-copy">
    <p class="kicker">笔记 · Notes</p>
    <h1>写代码，<br>也写点别的。</h1>
    <p class="lede">关于 Python、网络、工具和设计的一些记录。更新不快，但尽量写清楚。</p>
    <p class="hero-meta">
      <span>{len(posts)} 篇文章</span>
      <span class="dot">·</span>
      <a href="/feed.xml">RSS 订阅</a>
      <span class="dot">·</span>
      <a href="{esc(SITE['github'])}" target="_blank" rel="noopener">GitHub</a>
    </p>
  </div>
  <aside class="hero-card" aria-label="关于我">
    <img class="hero-avatar" src="{AVATAR}" alt="mcxiaoyang 的头像" width="88" height="88">
    <p class="hero-card-name">mcxiaoyang</p>
    <p class="hero-card-bio">{esc(bio)}</p>
    <div class="hero-stats">
      <div><strong>{REPO_COUNT:02d}</strong><span>公开仓库</span></div>
      <div><strong>{STAR_COUNT}</strong><span>Stars</span></div>
      <div><strong>{FOLLOWER_COUNT}</strong><span>关注者</span></div>
    </div>
    <div class="hero-links">
      <a href="/projects/">全部仓库 <span aria-hidden="true">→</span></a>
      <a href="{esc(SITE['github'])}" target="_blank" rel="noopener">GitHub</a>
    </div>
  </aside>
</section>

<section class="latest" aria-labelledby="latest-title">
  <div class="section-head">
    <h2 id="latest-title">最近写了什么</h2>
    <a class="more" href="/archive/">全部文章 <span aria-hidden="true">→</span></a>
  </div>
  <ol class="post-list">
{rows}
  </ol>
</section>

<section class="latest" aria-labelledby="projects-title">
  <div class="section-head">
    <h2 id="projects-title">开源项目</h2>
    <a class="more" href="/projects/">全部 {REPO_COUNT} 个仓库 <span aria-hidden="true">→</span></a>
  </div>
  <div class="repo-grid">
{repo_cards}
  </div>
</section>

<section class="home-about">
  <h2>一个慢一点的角落</h2>
  <div>
    <p>我是 mcxiaoyang，喜欢把东西做完整，也喜欢在细节上较劲。这里放着我的技术笔记、造物过程和一点审美执念。</p>
    <p>仓库列表和头像通过 GitHub API 同步，构建时更新，不加载任何第三方脚本。</p>
    <p><a class="text-link" href="/about/">关于我 <span aria-hidden="true">→</span></a></p>
  </div>
</section>
"""
    page = render_page(
        title=f"{SITE['title']} · {SITE['tagline']}",
        description=SITE["description"],
        content=content,
        path="/",
        body_class="home",
        current="home",
    )
    write(OUT_DIR / "index.html", page)


def build_archive(posts: list[dict]) -> None:
    groups: dict[int, list[dict]] = {}
    for post in posts:
        groups.setdefault(post["date"].year, []).append(post)

    blocks = []
    for year in sorted(groups, reverse=True):
        items = []
        for post in groups[year]:
            tags = " · ".join(f"#{tag}" for tag in post["tags"])
            items.append(f"""            <li>
              <a href="{post['url']}">
                <time datetime="{post['date'].isoformat()}">{post['date'].strftime('%m.%d')}</time>
                <span class="archive-title">{esc(post['title'])}</span>
                <span class="archive-tags">{esc(tags)}</span>
              </a>
            </li>""")
        blocks.append(f"""        <section class="archive-group" aria-labelledby="year-{year}">
          <h2 class="archive-year" id="year-{year}">{year}<span class="archive-count">{len(groups[year])} 篇</span></h2>
          <ol class="archive-list">
{chr(10).join(items)}
          </ol>
        </section>""")

    content = f"""
<section class="page-head">
  <p class="kicker">Archive</p>
  <h1>全部文章</h1>
  <p class="page-lede">一共 {len(posts)} 篇。按时间倒序，慢慢看。</p>
</section>

<div class="archive">
{chr(10).join(blocks)}
</div>
"""
    page = render_page(
        title=f"归档 · {SITE['title']}",
        description="mcxiaoyang 的全部文章归档。",
        content=content,
        path="/archive/",
        body_class="page archive-page",
        current="archive",
    )
    write(OUT_DIR / "archive" / "index.html", page)


def build_projects() -> None:
    cards = "\n".join(repo_card(repo, show_topics=True) for repo in REPOS)
    content = f"""
<section class="page-head projects-head">
  <p class="kicker">Open source</p>
  <h1>我的仓库</h1>
  <p class="page-lede">通过 GitHub API 同步的公开仓库，共 {REPO_COUNT} 个，按最近推送排序。</p>
  <div class="repo-summary">
    <span><strong>{REPO_COUNT}</strong> 个仓库</span>
    <span class="dot">·</span>
    <span><strong>{STAR_COUNT}</strong> 颗星</span>
    <span class="dot">·</span>
    <span>同步于 {synced_label()}</span>
  </div>
</section>

<div class="projects-page">
  <div class="repo-grid repo-grid-wide">
{cards}
  </div>
  <p class="sync-note">
    数据来自 <a href="https://api.github.com/users/{esc(USER_LOGIN)}/repos" target="_blank" rel="noopener">GitHub REST API</a>，
    构建与定时任务时同步。也可以直接在
    <a href="{esc(SITE['github'])}?tab=repositories" target="_blank" rel="noopener">GitHub</a> 上查看完整列表。
  </p>
</div>
"""
    page = render_page(
        title=f"仓库 · {SITE['title']}",
        description=f"mcxiaoyang 的 {REPO_COUNT} 个公开仓库，数据来自 GitHub API。",
        content=content,
        path="/projects/",
        body_class="page projects-page-body",
        current="projects",
    )
    write(OUT_DIR / "projects" / "index.html", page)


def build_post(post: dict, posts: list[dict], index: int) -> None:
    newer = posts[index - 1] if index > 0 else None
    older = posts[index + 1] if index + 1 < len(posts) else None

    nav_items = []
    if older:
        nav_items.append(f"""      <a class="post-nav-item" href="{older['url']}">
        <span class="post-nav-label">← 上一篇</span>
        <span class="post-nav-title">{esc(older['title'])}</span>
      </a>""")
    else:
        nav_items.append('      <span class="post-nav-item is-empty"></span>')
    if newer:
        nav_items.append(f"""      <a class="post-nav-item post-nav-next" href="{newer['url']}">
        <span class="post-nav-label">下一篇 →</span>
        <span class="post-nav-title">{esc(newer['title'])}</span>
      </a>""")
    else:
        nav_items.append('      <span class="post-nav-item is-empty"></span>')

    tags = " · ".join(f"#{tag}" for tag in post["tags"])
    description = post["summary"]

    jsonld = json.dumps({
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title"],
        "datePublished": post["date"].isoformat(),
        "dateModified": post["date"].isoformat(),
        "description": description,
        "author": {"@type": "Person", "name": SITE["author"], "url": BASE_URL},
        "mainEntityOfPage": abs_url(post["url"]),
        "image": abs_url("/assets/og.png"),
        "inLanguage": "zh-CN",
    }, ensure_ascii=False, indent=2)
    jsonld = f'<script type="application/ld+json">\n{jsonld}\n</script>'

    content = f"""
<article class="post">
  <header class="post-header">
    <a class="back" href="/">← 文章列表</a>
    <p class="kicker">{esc(tags)}</p>
    <h1>{esc(post['title'])}</h1>
    <p class="post-meta">
      <time datetime="{post['date'].isoformat()}">{human_date(post['date'])}</time>
      <span class="dot">·</span><span>约 {post['minutes']} 分钟</span>
      <span class="dot">·</span><span>mcxiaoyang</span>
    </p>
  </header>

  <div class="prose">
{post['html']}
  </div>

  <footer class="post-footer">
    <nav class="post-nav" aria-label="文章翻页">
{chr(10).join(nav_items)}
    </nav>
  </footer>
</article>
"""
    page = render_page(
        title=f"{post['title']} · {SITE['title']}",
        description=description,
        content=content,
        path=post["url"],
        body_class="post",
        og_type="article",
        jsonld=jsonld,
    )
    write(OUT_DIR / "posts" / post["slug"] / "index.html", page)


def build_static_page(*, source: str, title: str, description: str, path: str,
                      body_class: str, current: str = "") -> None:
    content = (PAGES_DIR / source).read_text(encoding="utf-8")
    content = fill_tokens(content, {
        "avatar": AVATAR,
        "repo_count": REPO_COUNT,
        "star_count": STAR_COUNT,
        "follower_count": FOLLOWER_COUNT,
        "synced_date": synced_label(),
        "user_login": USER_LOGIN,
        "github_url": SITE["github"],
    })
    page = render_page(
        title=title,
        description=description,
        content=content,
        path=path,
        body_class=body_class,
        current=current,
    )
    if path == "/404.html":
        write(OUT_DIR / "404.html", page)
    else:
        write(OUT_DIR / path.strip("/") / "index.html", page)


def build_feed(posts: list[dict]) -> None:
    items = []
    for post in posts[:20]:
        link = abs_url(post["url"])
        published = format_datetime(datetime.combine(post["date"], dtime(8, 0), TZ))
        items.append(f"""    <item>
      <title>{xml_escape(post['title'])}</title>
      <link>{xml_escape(link)}</link>
      <guid isPermaLink="true">{xml_escape(link)}</guid>
      <pubDate>{published}</pubDate>
      <description>{xml_escape(post['summary'])}</description>
    </item>""")

    newest = datetime.combine(posts[0]["date"], dtime(8, 0), TZ)
    feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{xml_escape(SITE['title'])}</title>
    <link>{xml_escape(BASE_URL)}/</link>
    <description>{xml_escape(SITE['description'])}</description>
    <language>zh-CN</language>
    <lastBuildDate>{format_datetime(newest)}</lastBuildDate>
    <atom:link href="{xml_escape(abs_url('/feed.xml'))}" rel="self" type="application/rss+xml"/>
{chr(10).join(items)}
  </channel>
</rss>
"""
    write(OUT_DIR / "feed.xml", feed)


def build_sitemap(posts: list[dict]) -> None:
    newest = posts[0]["date"]
    entries = [
        ("/", newest, "1.0"),
        ("/archive/", newest, "0.6"),
        ("/projects/", newest, "0.7"),
        ("/about/", newest, "0.5"),
    ]
    entries += [(post["url"], post["date"], "0.8") for post in posts]
    lines = []
    for path, lastmod, priority in entries:
        lines.append(f"""  <url>
    <loc>{xml_escape(abs_url(path))}</loc>
    <lastmod>{lastmod.isoformat()}</lastmod>
    <priority>{priority}</priority>
  </url>""")
    sitemap = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{chr(10).join(lines)}
</urlset>
"""
    write(OUT_DIR / "sitemap.xml", sitemap)
    write(OUT_DIR / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {abs_url('/sitemap.xml')}\n")


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main() -> None:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)

    posts = load_posts()
    if not posts:
        raise SystemExit("No posts found in posts/*.md")

    build_home(posts)
    build_archive(posts)
    build_projects()
    for index, post in enumerate(posts):
        build_post(post, posts, index)

    build_static_page(
        source="about.html",
        title=f"关于 · {SITE['title']}",
        description="关于 mcxiaoyang：一个写 Python 的开发者，以及这个博客是怎么做的。",
        path="/about/",
        body_class="page about-page",
        current="about",
    )
    build_static_page(
        source="404.html",
        title=f"页面走丢了 · {SITE['title']}",
        description="404，这个页面不存在。",
        path="/404.html",
        body_class="page notfound-page",
    )

    build_feed(posts)
    build_sitemap(posts)

    shutil.copytree(ASSETS_DIR, OUT_DIR / "assets")
    write(OUT_DIR / ".nojekyll", "")

    print(f"Built {len(posts)} posts and {REPO_COUNT} repos into {OUT_DIR.relative_to(ROOT)}/")
    for post in posts:
        print(f"  {post['date']}  {post['url']}")


if __name__ == "__main__":
    main()
