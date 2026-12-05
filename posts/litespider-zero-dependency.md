---
title: 为什么 LiteSpider 坚持零依赖
date: 2026-12-04
tags: Python, 爬虫, 设计
summary: 一个爬虫框架可以装一百个依赖，也可以一个都不装。说说我为什么选了后者，以及代价是什么。
---

写爬虫的人大概都背过这套依赖：`requests`、`lxml`、`parsel`、`cssselect`、`urllib3`……每个都很优秀，但叠在一起，安装体积、版本冲突、平台差异也跟着来了。

LiteSpider 想试一条更难走的路：**只用 Python 标准库**。

## 标准库其实够用

- HTTP：`http.client` / `urllib.request`
- HTML 解析：`html.parser`
- 并发：`threading` + `queue`
- 数据落盘：`csv`、`json`、`sqlite3`
- 测试：`unittest`

真正缺的是 CSS 选择器。于是自己实现了一个够用的子集：标签、`.class`、`#id`、属性选择器、后代与子代组合，再做一点 `::text` / `::attr()` 的取值语法。复杂页面会不够用，但大多数结构化页面刚好够。

```python
from litespider import CrawlerProcess, Spider


class Quotes(Spider):
    name = "quotes"
    start_urls = ["https://quotes.toscrape.com/"]

    def parse(self, response):
        for quote in response.css("div.quote"):
            yield {
                "text": quote.css("span.text::text").get(),
                "author": quote.css("small.author::text").get(),
            }
```

## 那 JS 渲染怎么办

不把 Node 塞进核心。`litespider.contrib.nodejs_bridge` 是一个可选模块：只有需要处理 JS 挑战时，才需要本机有 Node。核心依旧是纯标准库，装不装 Node 都能跑。

## 代价

零依赖不是免费的：

1. 边界情况要自己处理，比如 gzip、字符集、重定向、Cookie
2. 没有 `lxml` 的速度，大页面解析会慢一些
3. 选择器语法只覆盖常用子集，遇到怪页面要退化到正则或自定义解析

我接受这些代价，因为它换来的是：`git clone` 之后，任何一台装了 Python 3 的机器都能直接跑，不必先跟虚拟环境搏斗。

项目在 [mxy-litespider](https://github.com/mcxiaoyang-dev/mxy-litespider)，86 个单元测试，仍然只用 `unittest`。
