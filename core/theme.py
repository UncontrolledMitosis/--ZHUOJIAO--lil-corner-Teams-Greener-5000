"""配色、字体和一点点绘图小工具。

整体走浅色办公风：放在工位上，远看像一个正经的倒计时 / 待办小工具。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont

# ---------------------------------------------------------------- 颜色
BG = "#F4F6FB"
CARD = "#FFFFFF"
CARD_SOFT = "#F8FAFD"
BORDER = "#E2E8F2"
BORDER_SOFT = "#EEF2F8"

TEXT = "#1F2A3A"
TEXT_SUB = "#5A6880"
MUTED = "#8B98AC"

ACCENT = "#3F6FE0"
ACCENT_DARK = "#2F57B8"
ACCENT_SOFT = "#E9F0FE"

GREEN = "#2C9C68"
GREEN_SOFT = "#E7F6EE"
AMBER = "#C0801C"
AMBER_SOFT = "#FCF1DE"
RED = "#CC5A57"
RED_SOFT = "#FBEBEA"
PINK = "#D9679A"
PINK_SOFT = "#FCEDF3"
PURPLE = "#7661C9"
PURPLE_SOFT = "#EFECFB"

WHITE = "#FFFFFF"

# 倒计时不同阶段的主色
PHASE_COLOR = {
    "work": ACCENT,
    "lunch": AMBER,
    "before": PURPLE,
    "after": GREEN,
    "rest": GREEN,
}

# 便笺可选颜色
NOTE_COLORS = [
    ("yellow", "#FFF6D8", "#B58A12"),
    ("blue", "#E8F1FE", "#2F63C9"),
    ("green", "#E8F6EC", "#2C8A57"),
    ("pink", "#FDEDF4", "#B94F7F"),
]
NOTE_TINT = {key: (bg, fg) for key, bg, fg in NOTE_COLORS}

_FAMILY = "Segoe UI"
_MONO = "Consolas"

# 屏幕缩放倍数（125% 缩放 = 1.25）。init() 里按真实 DPI 算出来。
SCALE = 1.0


def px(value: float) -> int:
    """把设计稿上的像素换算成当前屏幕像素。"""
    return int(round(value * SCALE))


def init(root: tk.Misc) -> None:
    """在 Tk 创建之后调用一次：挑选字体，并按系统 DPI 设定缩放。"""
    global _FAMILY, _MONO, SCALE
    try:
        families = set(tkfont.families(root))
    except Exception:
        families = set()
    for name in (
        "Microsoft YaHei UI",
        "Microsoft YaHei",
        "PingFang SC",
        "Noto Sans CJK SC",
        "Source Han Sans SC",
        "WenQuanYi Micro Hei",
        "Segoe UI",
    ):
        if name in families:
            _FAMILY = name
            break
    for name in ("Consolas", "Cascadia Mono", "DejaVu Sans Mono", "Courier New"):
        if name in families:
            _MONO = name
            break

    try:
        dpi = float(root.winfo_fpixels("1i"))
    except Exception:
        dpi = 96.0
    SCALE = max(1.0, min(2.0, round(dpi / 96.0, 2)))
    try:
        root.tk.call("tk", "scaling", max(1.0, dpi / 72.0))
    except Exception:
        pass


def family() -> str:
    return _FAMILY


def f(size: int = 10, weight: str = "normal", slant: str = "roman"):
    """正文字体。字号用像素表示，这样不会受 Tk 的二次缩放影响。"""
    return (_FAMILY, -max(9, px(size * 4 / 3)), weight, slant)


def digits(size: int = 34):
    """倒计时数字字体。"""
    return (_MONO, -max(12, px(size * 4 / 3)), "bold")


def rounded_rect(canvas: tk.Canvas, x1, y1, x2, y2, r, **kwargs):
    """在 canvas 上画圆角矩形（用平滑多边形模拟）。"""
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


def lighten(hex_color: str, amount: float = 0.12) -> str:
    """把颜色往白色方向提亮，amount 0~1。"""
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    r = int(r + (255 - r) * amount)
    g = int(g + (255 - g) * amount)
    b = int(b + (255 - b) * amount)
    return f"#{r:02X}{g:02X}{b:02X}"


def darken(hex_color: str, amount: float = 0.12) -> str:
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    return f"#{int(r * (1 - amount)):02X}{int(g * (1 - amount)):02X}{int(b * (1 - amount)):02X}"
