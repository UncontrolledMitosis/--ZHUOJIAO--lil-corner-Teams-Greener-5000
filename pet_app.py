"""桌角 V2 桌宠：独立进程里的透明窗口，显示真实 PNG 美术。

为什么不用 `-transparentcolor`：
    色键透明会把抗锯齿边缘和键色混在一起，出现一圈色晕（INTEGRATION_CN.md §7
    明确要求先解决，不能用奶油底截图掩盖）。
    所以这里用 Win32 **分层窗口 + UpdateLayeredWindow**，直接推送预乘 alpha 的
    BGRA 位图，边缘是真透明。

美术来源：
    assets/art/pets/{cat,dog}/{awake,sleep}.png（由 manifest 描述，见 backend/art.py）
    没有动画帧就保持静止，不交替清醒/睡眠伪装动画。

用法（由 app_v2.py 拉起）：
    python pet_app.py --origin http://127.0.0.1:PORT --token TOKEN
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import math
import os
import random
import sys
import time
import tkinter as tk
import traceback
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Use the same native alpha renderer on every work PC, regardless of installed packages.
Image = ImageDraw = ImageFont = None

ART = ROOT / "assets" / "art"
MANIFEST = ART / "manifests" / "art.json"

WIDTH, HEIGHT = 240, 250
BUBBLE_MS = 4200
IDLE_MIN_MS = 9 * 60 * 1000
IDLE_RANGE_MS = 14 * 60 * 1000

# ---------------------------------------------------------------- Win32
user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080
ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
GA_ROOT = 2
SW_HIDE = 0
SW_SHOW = 5
# SetWindowPos 的标志位：改完扩展样式必须让系统重建边框，否则分层不生效
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_FRAMECHANGED = 0x0020


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_byte), ("BlendFlags", ctypes.c_byte),
                ("SourceConstantAlpha", ctypes.c_byte), ("AlphaFormat", ctypes.c_byte)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


# --- 显式声明签名：64 位下不声明会把句柄截断成 32 位 ---
user32.GetDC.argtypes = [wt.HWND]
user32.GetDC.restype = wt.HDC
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.GetAncestor.restype = wt.HWND
user32.IsWindow.argtypes = [wt.HWND]
user32.IsWindow.restype = wt.BOOL
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowLongW.restype = ctypes.c_long
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wt.UINT]
user32.SetWindowPos.restype = wt.BOOL
user32.UpdateLayeredWindow.argtypes = [wt.HWND, wt.HDC, ctypes.POINTER(wt.POINT),
                                       ctypes.POINTER(wt.SIZE), wt.HDC,
                                       ctypes.POINTER(wt.POINT), wt.DWORD,
                                       ctypes.c_void_p, wt.DWORD]
user32.UpdateLayeredWindow.restype = wt.BOOL

gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.DeleteDC.argtypes = [wt.HDC]
gdi32.CreateDIBSection.argtypes = [wt.HDC, ctypes.c_void_p, wt.UINT,
                                   ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
gdi32.CreateDIBSection.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteObject.restype = wt.BOOL


def log(message: str):
    try:
        from core import config

        with open(config.log_file(), "a", encoding="utf-8") as handle:
            handle.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] pet: {message}\n")
    except Exception:
        pass


def enable_dpi():
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass


# ---------------------------------------------------------------- 客户端
class Client:
    def __init__(self, origin: str, token: str):
        self.origin = origin.rstrip("/")
        self.token = token
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _call(self, method, path, body=None):
        url = f"{self.origin}{path}"
        sep = "&" if "?" in path else "?"
        url = f"{url}{sep}token={urllib.parse.quote(self.token)}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"X-ZhuoJiao-Token": self.token}
        if data:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with self.opener.open(req, timeout=4) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def get(self, action):
        return self._call("GET", f"/api/{action}")

    def post(self, action, body=None):
        return self._call("POST", f"/api/{action}", body or {})


# ---------------------------------------------------------------- 素材
def load_manifest() -> dict:
    try:
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    except Exception as exc:
        log(f"manifest unreadable: {exc!r}")
        return {}


def pose_image(manifest: dict, species: str, pose: str):
    entry = ((manifest.get("pet") or {}).get(species) or {}).get(pose)
    if not entry:
        return None
    path = ART / entry.get("path", "")
    if not path.is_file():
        return None
    try:
        return Image.open(path).convert("RGBA")
    except Exception:
        return None


def resolve_font(size: int):
    if ImageFont is None:
        return None
    for name in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc",
                 r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\segoeui.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


class PetWindow:
    def __init__(self, client: Client, transparent: bool = True):
        self.client = client
        self.manifest = load_manifest()
        self.alive = True
        self.press = None
        self.bubble_text = ""
        self.bubble_until = 0.0
        self.sleeping = False
        self.happy_until = 0.0
        self.next_idle = self._schedule_idle()
        self.state = {"name": "团子", "quiet": {}, "bubbles": True, "stay_on_top": True}
        self.species = "cat"
        self.pose = "awake"
        self.stay_on_top = True
        self._cache: dict[str, Image.Image] = {}
        self.menu = None
        self.scale = 1.0
        self.font_bubble = resolve_font(15)

        self.root = tk.Tk()
        self.root.title("团子")
        self.root.overrideredirect(True)
        self.root.geometry(f"{WIDTH}x{HEIGHT}+{0}+{0}")
        self.root.configure(bg="#101010")
        try:
            self.root.attributes("-topmost", self.stay_on_top)
        except Exception:
            pass

        self.root.update_idletasks()
        self.root.update()
        self.hwnd = self._top_hwnd()
        self._make_layered()

        self._bind()
        self._load_state()
        self._place()
        self._render()
        self.root.update_idletasks()
        self.root.after(120, self._tick)
        self.root.after(2000, self._slow)

    # ------------------------------------------------------------ Win32
    def _top_hwnd(self) -> int:
        hwnd = int(self.root.winfo_id())
        try:
            top = user32.GetAncestor(wt.HWND(hwnd), GA_ROOT)
            if top:
                return int(top)
        except Exception:
            pass
        return hwnd

    def _make_layered(self):
        try:
            style = user32.GetWindowLongW(wt.HWND(self.hwnd), GWL_EXSTYLE)
            user32.SetWindowLongW(wt.HWND(self.hwnd), GWL_EXSTYLE,
                                  style | WS_EX_LAYERED | WS_EX_TOOLWINDOW)
            user32.SetWindowPos(wt.HWND(self.hwnd), None, 0, 0, 0, 0, SWP_FRAMECHANGED
                                | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER)
        except Exception as exc:
            log(f"layered style failed: {exc!r}")

    def _blit(self, img: Image.Image):
        """预乘 alpha 的 BGRA → UpdateLayeredWindow，得到逐像素真透明。"""
        if isinstance(img, bytes):
            width, height = WIDTH, HEIGHT
            data = img
        else:
            width, height = img.size
            rgba = img.convert("RGBA")
            src = rgba.tobytes()
            alpha = rgba.split()[3].tobytes()
            data = bytearray(width * height * 4)
            for i in range(width * height):
                av = alpha[i]
                base = i * 4
                if av == 0:
                    continue
                k = av / 255.0
                data[base] = int(src[base + 2] * k)      # B
                data[base + 1] = int(src[base + 1] * k)  # G
                data[base + 2] = int(src[base] * k)      # R
                data[base + 3] = av
    
        hdc_screen = user32.GetDC(None)
        hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
        hbmp = None
        previous_bitmap = None
        try:
            info = BITMAPINFO()
            info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            info.bmiHeader.biWidth = width
            info.bmiHeader.biHeight = -height
            info.bmiHeader.biPlanes = 1
            info.bmiHeader.biBitCount = 32
            bits = ctypes.c_void_p()
            hbmp = gdi32.CreateDIBSection(hdc_mem, ctypes.byref(info), 0,
                                          ctypes.byref(bits), None, 0)
            if not hbmp:
                raise RuntimeError("CreateDIBSection failed")
            ctypes.memmove(bits, bytes(data), len(data))
            previous_bitmap = gdi32.SelectObject(hdc_mem, hbmp)

            size = wt.SIZE(width, height)
            src_pt = wt.POINT(0, 0)
            dst_pt = wt.POINT(int(self.root.winfo_x()), int(self.root.winfo_y()))
            blend = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
            drawn = user32.UpdateLayeredWindow(wt.HWND(self.hwnd), hdc_screen,
                                       ctypes.byref(dst_pt), ctypes.byref(size),
                                       hdc_mem, ctypes.byref(src_pt), 0,
                                       ctypes.byref(blend), ULW_ALPHA)
            if not drawn:
                raise RuntimeError(f"UpdateLayeredWindow failed: {ctypes.windll.kernel32.GetLastError()}")
        except Exception as exc:
            log(f"blit failed: {exc!r}")
            raise
        finally:
            if previous_bitmap:
                gdi32.SelectObject(hdc_mem, previous_bitmap)
            if hbmp:
                gdi32.DeleteObject(hbmp)
            gdi32.DeleteDC(hdc_mem)
            user32.ReleaseDC(None, hdc_screen)

    # ------------------------------------------------------------ 绘制
    def _bubble_image(self, text: str) -> Image.Image:
        pad_x, pad_y = 12, 9
        per_line = 14
        lines = [text[i:i + per_line] for i in range(0, len(text), per_line)][:3]
        try:
            widths = [self.font_bubble.getbbox(line)[2] for line in lines]
        except Exception:
            widths = [len(line) * 12 for line in lines]
        width = min(WIDTH - 16, pad_x * 2 + (max(widths) if widths else 60))
        height = pad_y * 2 + len(lines) * 20
        box = Image.new("RGBA", (int(width), int(height)), (0, 0, 0, 0))
        draw = ImageDraw.Draw(box)
        draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=12,
                               fill=(253, 250, 244, 246),
                               outline=(214, 198, 178, 255), width=2)
        for index, line in enumerate(lines):
            draw.text((pad_x, pad_y + index * 20), line, font=self.font_bubble,
                      fill=(58, 44, 34, 255))
        return box

    def _sprite(self) -> Image.Image | None:
        key = f"{self.species}/{self.pose}"
        if key in self._cache:
            return self._cache[key]
        img = pose_image(self.manifest, self.species, self.pose)
        if img is None and self.pose != "awake":
            img = pose_image(self.manifest, self.species, "awake")
        if img is not None:
            target_w = 168
            ratio = target_w / img.width
            img = img.resize((target_w, max(1, int(img.height * ratio))), Image.LANCZOS)
        self._cache[key] = img
        return img

    def _render(self):
        if Image is None:
            from core.pet_native_art import render
            poses = (self.manifest.get("pet") or {}).get(self.species) or {}
            entry = poses.get(self.pose) or poses.get("awake") or {}
            path = ART / entry.get("path", "")
            if not path.is_file():
                raise RuntimeError(f"Pet sprite missing: {path}")
            message = self.bubble_text if time.time() < self.bubble_until else ""
            frame = render(path, WIDTH, HEIGHT, message, False,
                           tuple(entry["source_rect"]) if entry.get("source_rect") else None, entry.get("display_width", 168))
            if entry.get("animation") == "soft-tail-ears-v1" and not self.sleeping:
                from core.pet_motion import animate
                quiet = bool((self.state.get("quiet") or {}).get("active"))
                if not quiet:
                    frame = animate(frame, WIDTH, HEIGHT, time.monotonic())
            if self.species == "cat" and self.sleeping and not (self.state.get("quiet") or {}).get("active"):
                from core.pet_motion import animate_sleep
                frame = animate_sleep(frame, WIDTH, HEIGHT, time.monotonic())
            self._blit(frame)
            return
        canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        sprite = self._sprite()
        if sprite is not None:
            x = (WIDTH - sprite.width) // 2
            y = HEIGHT - sprite.height - 4
            if self.happy_until > time.time():
                y -= 4
            canvas.alpha_composite(sprite, (x, y))

        if self.bubble_text and time.time() < self.bubble_until:
            bubble = self._bubble_image(self.bubble_text)
            bx = (WIDTH - bubble.width) // 2
            canvas.alpha_composite(bubble, (max(4, bx), 4))
        elif self.bubble_text:
            self.bubble_text = ""

        self._blit(canvas)

    # ------------------------------------------------------------ 交互
    def _bind(self):
        for widget in (self.root,):
            widget.bind("<ButtonPress-1>", self._press)
            widget.bind("<B1-Motion>", self._drag)
            widget.bind("<ButtonRelease-1>", self._release)
            widget.bind("<Button-3>", self._menu)
            widget.bind("<Double-Button-1>", lambda e: self.open_main())

    def _press(self, event):
        self.press = (event.x_root, event.y_root,
                      self.root.winfo_x(), self.root.winfo_y())

    def _drag(self, event):
        if not self.press:
            return
        px, py, wx, wy = self.press
        nx = wx + (event.x_root - px)
        ny = wy + (event.y_root - py)
        self.root.geometry(f"{WIDTH}x{HEIGHT}+{int(nx)}+{int(ny)}")
        self._render()

    def _release(self, event):
        if not self.press:
            return
        px, py, wx, wy = self.press
        moved = abs(event.x_root - px) + abs(event.y_root - py)
        self.press = None
        if moved > 4:
            self._remember_position()
        else:
            self.pat()

    def _remember_position(self):
        x, y = self.root.winfo_x(), self.root.winfo_y()
        try:
            self.client.post("pet/move", {"x": x, "y": y})
        except Exception as exc:
            log(f"remember position failed: {exc!r}")

    def say(self, text: str):
        if not text:
            return
        quiet = (self.state.get("quiet") or {}).get("active")
        if quiet:
            return
        self.bubble_text = text
        self.bubble_until = time.time() + BUBBLE_MS / 1000.0
        self._render()

    def pat(self):
        try:
            result = self.client.post("pet/pat")
            self.say(result.get("line") or "这里很暖和。")
        except Exception as exc:
            log(f"pat failed: {exc!r}")
        self.happy_until = time.time() + 1.2
        self._render()

    def play(self):
        try:
            result = self.client.post("pet/play")
            self.say(result.get("line") or "跑了一圈。")
        except Exception as exc:
            log(f"play failed: {exc!r}")
        self.happy_until = time.time() + 1.2

    def feed(self):
        self.close_menu()
        from core.companion_menu import CompanionMenu
        try:
            state = self.client.get("state")
            treats = (state.get("pet") or {}).get("treats") or []
            rows = [(f"{item['name']}  ·  {item['count']} 份", lambda key=item['id']: self._feed_treat(key))
                    for item in treats if item.get("count", 0) > 0]
            if not rows:
                rows = [("暂时没有零食", None), ("打开桌角，去小卖部看看", self.open_main)]
        except Exception:
            rows = [("暂时没能读取零食", None), ("打开桌角", self.open_main)]
        self.menu = CompanionMenu(self.root, "给点零食", "不喂也会好好照顾自己", rows,
                                  self.state.get("theme", "light"), self.state.get("font", "yahei"))
        self.menu.show(*getattr(self, "_menu_position", (self.root.winfo_x(), self.root.winfo_y())))

    def _feed_treat(self, key):
        try:
            result = self.client.post("pet/feed", {"type": "treat", "id": key})
            if result.get("ok"):
                self._load_state()
                self.say(result.get("line") or "谢谢你。")
            else:
                self.say(result.get("error") or "这份零食暂时没拿到。")
        except Exception as exc:
            log(f"feed failed: {exc!r}")
            self.say("暂时没拿到零食，稍后再试吧。")

    def _pick_crop(self):
        try:
            state = self.client.get("state")
            inv = (state.get("farm") or {}).get("inventory") or []
            if inv:
                return inv[0]["id"]
        except Exception:
            pass
        return "carrot"

    def toggle_sleep(self):
        self.sleeping = not self.sleeping
        self.pose = "sleep" if self.sleeping else "awake"
        try:
            self.client.post("pet/sleep")
        except Exception:
            pass
        self._render()

    def open_main(self):
        try:
            self.client.post("open_main")
        except Exception:
            pass

    def release_top(self):
        self.stay_on_top = False
        try:
            self.root.attributes("-topmost", False)
            self.client.post("settings/set", {"key": "pet_stay_on_top", "value": False})
        except Exception:
            pass
        self.say("好，我不抢在最前面了。")

    def hide_self(self):
        try:
            self.client.post("pet/hide")
        except Exception:
            pass
        self.quit()

    def quit_all(self):
        try:
            self.client.post("quit")
        except Exception:
            pass
        self.quit()

    def _menu(self, event):
        self.close_menu()
        self._menu_position = (event.x_root, event.y_root)
        self._load_state()
        from core.companion_menu import CompanionMenu
        name = self.state.get("name") or "团子"
        rows = [
            ("摸摸" + name, self.pat),
            ("陪它玩一下", self.play),
            ("给点零食  ›", self.feed),
            ("轻轻叫醒" if self.sleeping else "睡一会儿", self.toggle_sleep),
            None,
            ("不挡住我的窗口", self.release_top),
            ("暂时收起", self.hide_self),
            None,
            ("打开桌角", self.open_main),
            ("退出桌角", self.quit_all),
        ]
        self.menu = CompanionMenu(self.root, name, "正在睡觉" if self.sleeping else "在这里陪你", rows,
                                  self.state.get("theme", "light"), self.state.get("font", "yahei"))
        self.menu.show(*self._menu_position)

    def close_menu(self):
        if self.menu is not None:
            try:
                self.menu.destroy()
            except tk.TclError:
                pass
            self.menu = None

    # ------------------------------------------------------------ 状态
    def _load_state(self):
        try:
            data = self.client.get("pet/state")
            if not data:
                return
            self.state.update(data)
            self.species = data.get("species") or "cat"
            self.sleeping = bool(data.get("sleeping"))
            self.pose = "sleep" if self.sleeping else "awake"
            self.stay_on_top = bool(data.get("stay_on_top", True))
            try:
                self.root.attributes("-topmost", self.stay_on_top)
            except Exception:
                pass
        except Exception as exc:
            log(f"load state failed: {exc!r}")

    def _place(self):
        pos = (self.state or {}).get("pos") or {}
        x, y = pos.get("x"), pos.get("y")
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        if x is None or y is None:
            x = sw - WIDTH - 60
            y = sh - HEIGHT - 90
        x = max(0, min(int(x), max(0, sw - WIDTH)))
        y = max(0, min(int(y), max(0, sh - HEIGHT - 48)))
        self.root.geometry(f"{WIDTH}x{HEIGHT}+{x}+{y}")

    def _schedule_idle(self):
        return time.time() + (IDLE_MIN_MS + random.randint(0, IDLE_RANGE_MS)) / 1000.0

    def _tick(self):
        if not self.alive:
            return
        now = time.time()
        if self.bubble_text and now >= self.bubble_until:
            self.bubble_text = ""
            self._render()
        if now >= self.next_idle:
            self.next_idle = self._schedule_idle()
            quiet = (self.state.get("quiet") or {}).get("active")
            if not quiet and self.state.get("bubbles", True) and not self.sleeping:
                try:
                    line = (self.client.get("pet/say") or {}).get("line")
                    if line:
                        self.say(line)
                except Exception:
                    pass
        if self.species == "cat":
            self._render()
        self.root.after(125 if self.species == "cat" and not (self.state.get("quiet") or {}).get("active") else 400, self._tick)

    def _slow(self):
        if not self.alive:
            return
        try:
            data = self.client.get("pet/state")
            if data:
                before_species = self.species
                before_pose = self.pose
                previous_gift = self.state.get("gift_day", "")
                previous_feed = self.state.get("last_feed_at", 0)
                self.state.update(data)
                self.species = data.get("species") or self.species
                self.sleeping = bool(data.get("sleeping"))
                self.pose = "sleep" if self.sleeping else "awake"
                quiet = bool((data.get("quiet") or {}).get("active"))
                if not quiet and data.get("bubbles", True) and not self.sleeping:
                    if data.get("gift_day") and data["gift_day"] != previous_gift:
                        self.say("送你一颗小种子。想休息就歇一会儿。")
                    elif data.get("last_feed_at", 0) > previous_feed:
                        self.say(data.get("last_feed_line") or "谢谢你。")
                stay = data.get("stay_on_top")
                if stay is not None and bool(stay) != self.stay_on_top:
                    self.stay_on_top = bool(stay)
                    self.root.attributes("-topmost", self.stay_on_top)
                if (before_species, before_pose) != (self.species, self.pose):
                    self._render()
        except Exception:
            pass
        self.root.after(5000, self._slow)

    def quit(self):
        self.alive = False
        try:
            self._remember_position()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self):
        self.root.mainloop()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="桌角桌宠")
    parser.add_argument("--origin", required=True)
    parser.add_argument("--token", required=True)
    parser.add_argument("--no-pet", action="store_true")
    parser.add_argument("--ready-file", default="")
    args = parser.parse_args(argv)

    enable_dpi()
    client = Client(args.origin, args.token)
    try:
        window = PetWindow(client)
        if args.ready_file:
            Path(args.ready_file).write_text(json.dumps({
                "pid": os.getpid(), "drawn": True, "renderer": "Windows GDI+",
                "x": window.root.winfo_x(), "y": window.root.winfo_y(),
            }), encoding="utf-8")
    except Exception:
        log("pet window failed:\n" + traceback.format_exc())
        return 1
    try:
        window.run()
    except Exception:
        log("pet loop crashed:\n" + traceback.format_exc())
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
