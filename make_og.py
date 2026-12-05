#!/usr/bin/env python3
"""Generate assets/og.png (1200x630) for link previews.

Development-only helper: requires Pillow. The generated PNG is committed, so
`build.py` itself stays dependency-free.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
SITE = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
GITHUB = json.loads((ROOT / "data" / "github.json").read_text(encoding="utf-8"))
AVATAR = ROOT / GITHUB.get("avatar", "/assets/avatar.png").lstrip("/")
OUT = ROOT / "assets" / "og.png"

W, H = 1200, 630
PAPER = "#f6f1e7"
INK = "#1c1916"
MUTED = "#6f665a"
LINE = "#ded3c0"
ACCENT = "#b85328"

SERIF_BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
SANS_MED = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def text_at(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str,
            typeface: ImageFont.FreeTypeFont, fill: str) -> None:
    """Draw text with its visible top-left corner at xy."""
    box = draw.textbbox((0, 0), text, font=typeface)
    draw.text((xy[0] - box[0], xy[1] - box[1]), text, font=typeface, fill=fill)


def main() -> None:
    base = Image.new("RGBA", (W, H), PAPER)
    draw = ImageDraw.Draw(base)

    # soft warm light, a hint of sea
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((700, -300, 1500, 380), fill=(184, 83, 40, 26))
    gd.ellipse((-280, 360, 340, 820), fill=(31, 94, 90, 14))
    gd.text((960, 250), "m", font=font(SERIF_BOLD, 400), fill=(184, 83, 40, 18))
    base = Image.alpha_composite(base, glow)

    draw = ImageDraw.Draw(base)

    # avatar
    avatar = Image.open(AVATAR).convert("RGB").resize((96, 96), Image.LANCZOS)
    mask = Image.new("L", (96, 96), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 95, 95), fill=255)
    base.paste(avatar, (84, 74), mask)
    draw.ellipse((82, 72, 182, 172), outline=PAPER, width=4)
    draw.ellipse((79, 69, 185, 175), outline=LINE, width=2)

    text_at(draw, (208, 92), "mcxiaoyang", font(SERIF_BOLD, 36), INK)
    text_at(draw, (210, 140), f"@{GITHUB.get('user', {}).get('login', 'mcxiaoyang-dev')}",
            font(SANS, 17), MUTED)

    # kicker
    draw.rectangle((84, 240, 112, 242), fill=ACCENT)
    text_at(draw, (126, 229), "笔记 · NOTES", font(SANS_MED, 17), ACCENT)

    # headline
    text_at(draw, (84, 272), "写代码，", font(SERIF_BOLD, 104), INK)
    text_at(draw, (84, 396), "也写点别的。", font(SERIF_BOLD, 104), INK)

    # footer
    draw.rectangle((84, 548, 140, 550), fill=ACCENT)
    text_at(draw, (156, 536), "mcxiaoyang-dev.github.io", font(SANS, 19), MUTED)
    right = "Python / 网络 / 设计"
    box = draw.textbbox((0, 0), right, font=font(SANS, 19))
    text_at(draw, (1116 - (box[2] - box[0]), 536), right, font(SANS, 19), MUTED)

    # print-like frame
    draw.rounded_rectangle((26, 26, W - 26, H - 26), radius=18, outline=LINE, width=2)

    base.convert("RGB").save(OUT, optimize=True)
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
