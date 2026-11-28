"""单实例：重复打开时，把已经在运行的那个窗口叫出来，而不是开第二个。

不依赖 socket / 命名管道：用一个 heartbeat 文件 + 一个 show.request 文件。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Optional

import hashlib


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            kernel32 = ctypes.windll.kernel32
            kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            kernel32.OpenProcess.restype = wintypes.HANDLE
            kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE,
                                                    ctypes.POINTER(wintypes.DWORD)]
            kernel32.GetExitCodeProcess.restype = wintypes.BOOL
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not handle:
                return False
            code = wintypes.DWORD()
            ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            kernel32.CloseHandle(handle)
            return bool(ok) and code.value == STILL_ACTIVE
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class SingleInstance:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.lock_path = self.folder / "instance.lock"
        self.request_path = self.folder / "show.request"
        self.owned = False
        self._pid = os.getpid()
        self._mutex = None
        digest = hashlib.md5(str(self.folder.resolve()).encode("utf-8")).hexdigest()[:16]
        self._mutex_name = f"Local\\ZhuoJiao_{digest}"

    def _acquire_mutex(self) -> bool:
        """Windows 命名互斥体：比文件锁更可靠地保证只有一个实例。"""
        if os.name != "nt":
            return True
        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.windll.kernel32
            kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL,
                                              wintypes.LPCWSTR]
            kernel32.CreateMutexW.restype = wintypes.HANDLE
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            handle = kernel32.CreateMutexW(None, False, self._mutex_name)
            if not handle:
                return True
            if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
                kernel32.CloseHandle(handle)
                return False
            self._mutex = handle
        except Exception:
            pass
        return True

    def _close_mutex(self):
        if self._mutex is None:
            return
        try:
            import ctypes

            ctypes.windll.kernel32.CloseHandle(self._mutex)
        except Exception:
            pass
        self._mutex = None

    def acquire(self) -> bool:
        """返回 True 表示自己是唯一实例；False 表示已有一个在跑。"""
        if not self._acquire_mutex():
            self._request_show()
            return False
        data = self._read()
        if data and data.get("pid") and _pid_alive(int(data["pid"])):
            self._close_mutex()
            self._request_show()
            return False
        self._write()
        self.owned = True
        return True

    def heartbeat(self):
        if self.owned:
            self._write()

    def _read(self) -> Optional[dict]:
        try:
            return json.loads(self.lock_path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _write(self):
        try:
            payload = {"pid": self._pid, "time": time.time()}
            self.lock_path.write_text(json.dumps(payload), encoding="utf-8")
        except Exception:
            pass

    def _request_show(self):
        try:
            self.request_path.write_text(str(time.time()), encoding="utf-8")
        except Exception:
            pass

    def show_requested(self) -> bool:
        if not self.request_path.exists():
            return False
        try:
            self.request_path.unlink()
        except Exception:
            return False
        return True

    def release(self):
        self._close_mutex()
        if not self.owned:
            return
        data = self._read()
        if data and int(data.get("pid") or 0) == self._pid:
            try:
                self.lock_path.unlink()
            except Exception:
                pass
        self.owned = False
