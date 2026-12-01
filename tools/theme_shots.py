"""三主题截图：浅色 / 暖纸 / 深色，各出农场与鱼塘。

对照 INTEGRATION_CN.md §6：三主题共用美术，靠底色/边缘/阴影适配，不整体反色。

用法：python -X utf8 tools/theme_shots.py
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import tkinter as tk
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app_v2  # noqa: E402

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
PW_CLIENTONLY = 1
PW_RENDERFULLCONTENT = 2
DIB_RGB_COLORS = 0


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


class BI(ctypes.Structure):
    _fields_ = [("bmiHeader", BIH), ("bmiColors", wt.DWORD * 3)]


def find_window(title: str):
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        n = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        if buf.value == title:
            found.append((hwnd, cls.value))
        return True

    user32.EnumWindows(cb, 0)
    if not found:
        return None
    for hwnd, cls in found:
        if cls.startswith("Chrome_WidgetWin_1"):
            return hwnd
    return found[0][0]


def client_size(hwnd):
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    return r.right - r.left, r.bottom - r.top


def capture(hwnd, w, h, target: Path) -> bool:
    hdc = user32.GetWindowDC(hwnd)
    if not hdc:
        return False
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    user32.PrintWindow(hwnd, mdc, PW_CLIENTONLY | PW_RENDERFULLCONTENT)

    info = BI()
    info.bmiHeader.biSize = ctypes.sizeof(BIH)
    info.bmiHeader.biWidth = w
    info.bmiHeader.biHeight = -h
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(info), DIB_RGB_COLORS)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(hwnd, hdc)

    data = buf.raw
    if sum(1 for i in range(0, len(data), 4) if data[i] or data[i + 1] or data[i + 2]) < (w * h) // 10:
        return False

    root = tk.Tk()
    root.withdraw()
    try:
        rgb = bytearray(w * h * 3)
        rgb[0::3] = data[2::4]
        rgb[1::3] = data[1::4]
        rgb[2::3] = data[0::4]
        ppm = f"P6\n{w} {h}\n255\n".encode() + bytes(rgb)
        img = tk.PhotoImage(data=ppm, format="PPM")
        img.write(str(target), format="png")
        return target.exists()
    finally:
        root.destroy()


def seed(path: Path, theme: str):
    now = time.time()

    def ready(crop, total=1200):
        return {"crop": crop, "planted": now - total * 1.1, "ready": now - 60,
                "total": total, "watered": False}

    def growing(crop, frac, total=1200):
        return {"crop": crop, "planted": now - total * frac,
                "ready": now + total * (1 - frac), "total": total, "watered": False}

    data = {
        "schema": 3,
        "settings": {"theme": theme, "pet_visible": False},
        "notes": [{"id": "n1", "title": "周五复盘", "body": "把这周做好的事记下来。",
                   "color": "sage", "created": now, "updated": now}],
        "todos": [{"id": "t1", "text": "把周报写完，发给组长", "done": False, "priority": 1,
                   "due": time.strftime("%Y-%m-%d"), "created": now, "order": 0,
                   "remind_at": None, "reminded": False}],
        "farm": {"coins": 268, "exp": 3000,
                 "plots": [ready("pumpkin"), growing("pumpkin", 0.4), ready("carrot"),
                           growing("cactus", 0.75), None, ready("sunflower")],
                 "seeds": {"carrot": 3}, "inventory": {"carrot": 4},
                 "harvested": 12, "sold": 3, "planted": 20, "showcase": []},
        "fish": {"caught_today": 3, "last_day": time.strftime("%Y-%m-%d"),
                 "inventory": {"koi": 1, "angel": 1, "arowana": 1},
                 "tank": ["carp", "moon", "bass"], "bait": 1, "total_caught": 22},
        "pet": {"name": "团子", "skin": "cream"},
    }
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def run_one(theme: str) -> bool:
    out = ROOT / "docs" / "art" / "themes"
    out.mkdir(parents=True, exist_ok=True)
    if True:
        home = ROOT / f".probe_theme_{theme}"
        shutil.rmtree(home, ignore_errors=True)
        time.sleep(0.25)
        home.mkdir(parents=True, exist_ok=True)
        seed(home / "data.json", theme)
        os.environ["ZHUOJIAO_HOME"] = str(home)
        os.environ["ZHUOJIAO_NO_PET"] = "1"

        import importlib
        import webview

        importlib.reload(app_v2)
        runtime = app_v2.Runtime()
        runtime.start_server()
        title = f"桌角-{theme}"
        window = webview.create_window(title, runtime.page_url(),
                                       width=1200, height=780, x=60, y=40,
                                       background_color="#EEF4FB")
        done = threading.Event()

        def run():
            deadline = time.time() + 25
            while time.time() < deadline:
                try:
                    if window.evaluate_js("document.body.dataset.state || ''") in ("ready", "empty"):
                        break
                except Exception:
                    pass
                time.sleep(0.2)
            time.sleep(1.2)
            hwnd = find_window(title)
            if not hwnd:
                print(f"{theme}: 找不到窗口")
                try:
                    window.destroy()
                except Exception:
                    pass
                done.set()
                return
            w, h = client_size(hwnd)
            for page in ("farm", "fishing"):
                window.evaluate_js(
                    f"document.querySelector('[data-page=\"{page}\"]').click(); true")
                time.sleep(1.4)
                target = out / f"{theme}_{page}.png"
                good = capture(hwnd, w, h, target)
                print(f"{theme:6} {page:8} {'OK' if good else 'FAIL'}  {target.name}")
                if not good:
                    nonlocal_ok[0] = False
            try:
                window.destroy()      # 必须销毁，否则 webview.start() 不返回
            except Exception:
                pass
            done.set()

        nonlocal_ok = [True]
        threading.Thread(target=run, daemon=True).start()
        webview.start(debug=False, private_mode=False)
        runtime.request_quit()
        done.wait(timeout=5)
        return nonlocal_ok[0]


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", default="light", choices=("light", "warm", "dark"))
    args = parser.parse_args()
    ok = run_one(args.theme)
    print(f"{args.theme}: {'OK' if ok else 'FAIL'}")
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
