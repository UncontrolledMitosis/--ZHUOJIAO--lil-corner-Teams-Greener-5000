"""全局热键：Ctrl + Shift + H 一键隐身。

在独立线程里 RegisterHotKey + GetMessage，主线程只轮询一个计数器，
这样不会和 Tk 的消息循环打架，也不需要额外的窗口句柄。
"""
from __future__ import annotations

import ctypes
import os
import sys
import threading
from typing import Optional

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008

_MODS = {"ctrl": MOD_CONTROL, "control": MOD_CONTROL, "shift": MOD_SHIFT,
         "alt": MOD_ALT, "win": MOD_WIN}


def _parse(combo: str):
    mods = 0
    key = ""
    for token in combo.lower().replace(" ", "").split("+"):
        if token in _MODS:
            mods |= _MODS[token]
        elif token:
            key = token
    vk = 0
    if len(key) == 1:
        vk = ord(key.upper())
    elif key.startswith("f") and key[1:].isdigit():
        vk = 0x6F + int(key[1:])          # F1 = 0x70
    return mods, vk


class HotkeyManager:
    """注册一个系统级热键；不支持的系统上 ok 会一直是 False。"""

    def __init__(self, combo: str = "ctrl+shift+h", hotkey_id: int = 1):
        self.combo = combo
        self.hotkey_id = int(hotkey_id)
        self.ok = False
        self.error = ""
        self._count = 0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._tid: Optional[int] = None
        self._thread: Optional[threading.Thread] = None
        if os.name != "nt":
            self.error = "当前系统不支持全局热键"
            return
        self._thread = threading.Thread(target=self._run, name="moyu-hotkey", daemon=True)
        self._thread.start()

    # ------------------------------------------------------------ 线程
    def _run(self):
        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
        except Exception as exc:                      # pragma: no cover
            self.error = str(exc)
            return
        self._tid = kernel32.GetCurrentThreadId()
        mods, vk = _parse(self.combo)
        if not vk:
            self.error = "热键格式不对"
            return
        if not user32.RegisterHotKey(None, self.hotkey_id, mods, vk):
            self.error = "热键被其他程序占用了"
            return
        self.ok = True
        try:
            from ctypes import wintypes

            msg = wintypes.MSG()
            while not self._stop.is_set():
                ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if ret == 0 or ret == -1:
                    break
                if msg.message == WM_HOTKEY:
                    with self._lock:
                        self._count += 1
        except Exception as exc:                      # pragma: no cover
            self.error = str(exc)
        finally:
            try:
                user32.UnregisterHotKey(None, self.hotkey_id)
            except Exception:
                pass
            self.ok = False

    # ------------------------------------------------------------ 主线程
    def poll(self) -> bool:
        with self._lock:
            if self._count:
                self._count -= 1
                return True
        return False

    def stop(self):
        self._stop.set()
        if os.name != "nt":
            return
        try:
            if self._tid:
                ctypes.windll.user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
        except Exception:
            pass

    def describe(self) -> str:
        if self.ok:
            return self.combo.replace("ctrl", "Ctrl").replace("shift", "Shift").replace("+h", "+H")
        return self.error or "热键未启用"
