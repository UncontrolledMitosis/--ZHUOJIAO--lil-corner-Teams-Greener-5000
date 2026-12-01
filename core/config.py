"""应用信息与数据目录。

数据默认保存在 %APPDATA%\\ZhuoJiao\\data.json。
想做成 U 盘便携版：在程序目录放一个空的 portable.txt，数据就会写到程序目录下的 data\\。

两个版本号是分开的：
    VERSION        应用版本（用户看到的）
    SCHEMA_VERSION 数据结构版本（迁移用，见 core/store.py）
"""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "桌角"
APP_ID = "ZhuoJiao"
VERSION = "2.0.0-R11"
SCHEMA_VERSION = 3
TAGLINE = "今天按自己的节奏来"
LEO_EDITION = (Path(__file__).resolve().parent.parent / "LEO_EDITION").exists()


def app_root() -> Path:
    """程序所在目录（zhuojiao/）。"""
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    env = os.environ.get("ZHUOJIAO_HOME")
    if env:
        path = Path(env).expanduser()
    elif (app_root() / "portable.txt").exists():
        path = app_root() / "data"
    else:
        base = (
            os.environ.get("APPDATA")
            or os.environ.get("XDG_CONFIG_HOME")
            or str(Path.home() / ".config")
        )
        path = Path(base) / APP_ID
    path.mkdir(parents=True, exist_ok=True)
    return path


def data_file() -> Path:
    return data_dir() / "data.json"


def log_file() -> Path:
    return data_dir() / "error.log"


def enable_dpi_awareness() -> None:
    """让 Windows 按真实像素渲染，避免高分屏整体被拉伸变糊。"""
    if os.name != "nt":
        return
    import ctypes

    try:
        # Per-Monitor V2（Win10 1703+）
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
