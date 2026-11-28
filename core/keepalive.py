"""Teams 防挂机 2.0：只在系统空闲时注入最小相对鼠标移动。

旧的 SetCursorPos 只是挪光标，不产生输入事件，Teams 不会重置 idle；这里改用
mouse_event(MOUSEEVENTF_MOVE) 注入一次真实的相对移动（+1px 再 -1px），不点击、
不按键。仅在 GetLastInputInfo 显示已空闲 >= 2 分钟时执行，避免干扰正在工作的人。
"""
from __future__ import annotations

import ctypes
import os

IDLE_THRESHOLD = 120  # 秒
MOUSEEVENTF_MOVE = 0x0001


class _LastInputInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def idle_seconds() -> float:
    if os.name != "nt":
        return 0.0
    try:
        user32 = ctypes.windll.user32
        info = _LastInputInfo()
        info.cbSize = ctypes.sizeof(info)
        if not user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        tick = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
        return max(0.0, ((tick - info.dwTime) & 0xFFFFFFFF) / 1000.0)
    except Exception:
        return 0.0


def nudge_mouse() -> bool:
    """相对移动 +1px 再 -1px，产生输入事件但不点击。"""
    if os.name != "nt":
        return False
    try:
        user32 = ctypes.windll.user32
        user32.mouse_event(MOUSEEVENTF_MOVE, 1, 0, 0, 0)
        user32.mouse_event(MOUSEEVENTF_MOVE, -1, 0, 0, 0)
        return True
    except Exception:
        return False
