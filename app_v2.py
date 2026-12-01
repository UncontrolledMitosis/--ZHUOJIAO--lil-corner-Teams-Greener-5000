"""桌角 V2：pywebview（WebView2）主界面 + 本地 HTTP API + 独立桌宠进程。

启动顺序（对应 05_ARCHITECTURE.md「启动流程」）：
    1. 先出窗口（pywebview + 本地 HTML 骨架），不等数据
    2. 后台起动本地 HTTP API，页面自己带 token 去拿 state
    3. 数据拿不到时页面显示「重试」，不会被 0 金币 / 0 田地糊弄

宿主：只支持 pywebview / WebView2，不用浏览器壳。
    没有 WebView2 时给出明确的本地提示，而不是偷偷换一个浏览器。

窗口语义（09_REVIEW_DECISIONS.md）：
    关窗口 / 点「隐藏」= 收起主界面，程序、提醒、桌宠继续跑；
    再点一次启动（或桌宠菜单「打开桌角」）= 唤起；
    「退出桌角」才真的退出。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import config, single  # noqa: E402
from core.store import Store  # noqa: E402
from backend.actions import Actions  # noqa: E402
from backend.api import LocalApiServer  # noqa: E402

MAIN_SIZE = (1200, 780)

# 浏览器内核默认拦掉一批「危险端口」，6000 就在其中。
# 本地服务如果落到这些端口，WebView2 会报 ERR_UNSAFE_PORT 直接白屏，所以要主动避开。
UNSAFE_PORTS = {
    1, 7, 9, 11, 13, 15, 17, 19, 20, 21, 22, 23, 25, 37, 42, 43, 53, 69, 77, 79, 87, 95,
    101, 102, 103, 104, 109, 110, 111, 113, 115, 117, 119, 123, 135, 137, 138, 139, 143,
    161, 179, 389, 427, 465, 512, 513, 514, 515, 526, 530, 531, 532, 540, 548, 554, 556,
    563, 587, 601, 636, 989, 990, 993, 995, 1719, 1720, 1723, 2049, 3659, 4045, 4190,
    5060, 5061, 6000, 6566, 6665, 6666, 6667, 6668, 6669, 6679, 6697, 10080,
}


def log(message: str):
    """只往数据目录的 error.log 写，不打扰用户。"""
    try:
        with open(config.log_file(), "a", encoding="utf-8") as handle:
            handle.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")
    except Exception:
        pass


def debug_server_file() -> Path:
    """调试用：把端口和 token 写到数据目录，方便自动截图 / 排查。只在 --debug 时写。"""
    return config.data_dir() / "server.debug.json"


def write_json_atomic(path: Path, payload) -> None:
    """调试文件一律原子写：别人读到的永远是完整文件，不会读到「刚建好、还没写完」的半截内容。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp), str(path))
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass


def webview2_available() -> bool:
    """WebView2 运行时：注册表里的 pv 值，或者 webview 打包目录。"""
    if os.name != "nt":
        return False
    try:
        import winreg

        keys = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
        ]
        for hive, sub in keys:
            try:
                with winreg.OpenKey(hive, sub) as key:
                    value, _ = winreg.QueryValueEx(key, "pv")
                    if value and str(value) not in ("0.0.0.0", ""):
                        return True
            except OSError:
                continue
    except Exception:
        pass
    try:
        import importlib.util

        spec = importlib.util.find_spec("webview")
        if spec and spec.origin:
            runtime = Path(spec.origin).parent / "lib" / "Microsoft.Web.WebView2.Core.dll"
            return runtime.exists()
    except Exception:
        pass
    return False


class Runtime:
    """把 Store / Actions / HTTP 串起来，并管主窗口和桌宠进程。"""

    def __init__(self, store_path=None):
        self.store = Store(store_path)
        self.actions = Actions(self.store)
        self.server = LocalApiServer(self.actions, host_api=self)
        self.url = ""
        self.window = None
        self.pet_process = None
        self.hidden = False
        self.quit_requested = False
        self.started_at = time.time()
        self._keepalive_last = 0.0
        self._ticker = None
        self._hide_check = None

    # 供 HTTP 层（桌宠 / 提醒窗）调用的宿主能力
    def quit(self):
        self.request_quit()
        return {"ok": True}

    # ------------------------------------------------------------ 起动
    def start_server(self) -> str:
        for _ in range(12):
            self.url = self.server.start()
            if self.server.port not in UNSAFE_PORTS:
                return self.url
            log(f"port {self.server.port} is blocked by WebView2; retrying")
            self.server.stop()
            self.server = LocalApiServer(self.actions, host_api=self)
        return self.url

    def page_url(self) -> str:
        return f"{self.url}/index.html?build=V2-R11#token={self.server.token}"

    def origin(self) -> str:
        return self.server.origin()

    def token(self) -> str:
        return self.server.token

    # ------------------------------------------------------------ 后台任务
    def ticker(self):
        """轻量后台任务：Teams 轻推 + 定时落盘。"""
        while not self.quit_requested:
            time.sleep(5)
            try:
                if self.store.settings.get("keepalive_v2"):
                    from core import keepalive

                    if keepalive.idle_seconds() >= keepalive.IDLE_THRESHOLD:
                        now = time.time()
                        if now - self._keepalive_last >= 60:
                            self._keepalive_last = now
                            keepalive.nudge_mouse()
                with self.server.lock:
                    # The independent companion may notice activity with the main window hidden.
                    # Exclude recent synthetic Teams nudges from activity eligibility.
                    from core import keepalive
                    self.actions.overtime_seed(active=self.pet_alive() and keepalive.idle_seconds() < 120
                                               and time.time() - self._keepalive_last > 90)
                    if self.store.dirty:
                        self.store.save()
            except Exception as exc:  # 后台任务不能把主程序带崩
                log(f"ticker error: {exc!r}")

    def start_ticker(self):
        if self._ticker is None:
            self._ticker = threading.Thread(target=self.ticker, name="zhuojiao-ticker", daemon=True)
            self._ticker.start()

    # ------------------------------------------------------------ 主窗口
    def show_main(self):
        self.hidden = False
        if self.window is None:
            return
        try:
            self.window.show()
            self.window.restore()
            self.window.on_top = bool(self.store.settings.get("always_on_top"))
        except Exception as exc:
            log(f"show_main failed: {exc!r}")

    def hide_main(self):
        self.hidden = True
        if self.window is None:
            return
        try:
            self.window.hide()
        except Exception as exc:
            log(f"hide_main failed: {exc!r}")

    def set_topmost(self, on: bool):
        if self.window is None:
            return
        try:
            self.window.on_top = bool(on)
        except Exception as exc:
            log(f"set_topmost failed: {exc!r}")

    def start_hide_watcher(self, guard):
        """再点一次「启动桌角」= 唤起已有窗口（而不是开第二个）。"""
        if guard is None or self._hide_check is not None:
            return

        def watch():
            while not self.quit_requested:
                time.sleep(1.2)
                try:
                    guard.heartbeat()
                    if guard.show_requested():
                        self.show_main()
                except Exception:
                    pass

        self._hide_check = threading.Thread(target=watch, name="zhuojiao-revive", daemon=True)
        self._hide_check.start()

    def request_quit(self):
        self.quit_requested = True
        try:
            self.store.save(force=True)
        except Exception:
            pass
        self.stop_pet()
        self.server.stop()
        if self.window is not None:
            try:
                self.window.destroy()
            except Exception:
                pass

    # ------------------------------------------------------------ 桌宠
    def pet_command(self):
        return [sys.executable, str(ROOT / "pet_app.py"),
                "--origin", self.origin(), "--token", self.token(),
                "--ready-file", str(self.store.path.parent / "pet-runtime.json")]

    def start_pet(self):
        if os.environ.get("ZHUOJIAO_NO_PET"):
            return
        if not self.store.settings.get("pet_visible", True) or self.store.pet.get("hidden"):
            return
        if self.pet_alive():
            return
        try:
            creation = 0x00000008 if os.name == "nt" else 0  # DETACHED_PROCESS
            (self.store.path.parent / "pet-runtime.json").unlink(missing_ok=True)
            error_path = self.store.path.parent / "pet-startup.log"
            with open(error_path, "a", encoding="utf-8") as errors:
                self.pet_process = subprocess.Popen(
                    self.pet_command(), cwd=str(ROOT), close_fds=True,
                    stdout=errors, stderr=errors,
                    creationflags=creation if os.name == "nt" else 0,
                )
            child = self.pet_process
            def watch_start():
                try:
                    code = child.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    return
                if code and self.pet_process is child and not self.quit_requested:
                    log(f"Pet exited during startup ({code}); see {error_path}")
                    if self.window:
                        log("Pet startup failed; status shown in sidebar. No modal browser alert.")
            threading.Thread(target=watch_start, daemon=True).start()
        except Exception as exc:
            log(f"pet start failed: {exc!r}")

    def stop_pet(self):
        if self.pet_process is None:
            return
        try:
            self.pet_process.terminate()
        except Exception:
            pass
        try:
            self.pet_process.wait(timeout=2)
        except Exception:
            pass
        self.pet_process = None

    def pet_status(self):
        wanted = bool(self.store.settings.get("pet_visible", True)) and not self.store.pet.get("hidden")
        alive = self.pet_alive()
        drawn = False
        try:
            ready = json.loads((self.store.path.parent / "pet-runtime.json").read_text(encoding="utf-8"))
            drawn = alive and ready.get("pid") == self.pet_process.pid and bool(ready.get("drawn"))
        except Exception:
            pass
        return {"ok": True, "wanted": wanted, "running": alive, "drawn": drawn}

    def pet_alive(self) -> bool:
        return self.pet_process is not None and self.pet_process.poll() is None

    def sync_pet(self):
        """设置里改了可见性，桌宠进程跟着起停。"""
        want = bool(self.store.settings.get("pet_visible", True)) and not self.store.pet.get("hidden")
        if want and not self.pet_alive():
            self.start_pet()
        elif not want and self.pet_alive():
            self.stop_pet()


# ----------------------------------------------------------------- 窗口
def run_webview(runtime: Runtime, guard=None) -> bool:
    try:
        import webview
    except Exception as exc:
        log(f"pywebview import failed: {exc!r}")
        return False

    # 起动计时：05_ARCHITECTURE.md 要求「窗口 <1s、可点击 <2s」
    marks = {"start": runtime.started_at}

    def mark(name):
        marks[name] = round(time.time() - runtime.started_at, 3)
        log(f"t+{marks[name]:.3f}s {name}")

    mark("server")
    if os.environ.get("ZHUOJIAO_PERF"):
        try:
            write_json_atomic(config.data_dir() / "perf.json", marks)
        except Exception:
            pass

    window = webview.create_window(
        "桌角",
        runtime.page_url(),
        width=MAIN_SIZE[0],
        height=MAIN_SIZE[1],
        resizable=True,
        min_size=(720, 520),
        frameless=False,
        easy_drag=False,
        background_color="#EEF4FB",
    )
    mark("window_created")
    class Bridge:
        """给页面用的宿主能力（窗口控制）；业务数据永远走本地 HTTP。"""

        def minimize(self):
            runtime.hide_main()
            return {"ok": True}

        def hide(self):
            runtime.hide_main()
            return {"ok": True, "message": "桌角收起来了，再点一次启动就能回来。"}

        def show(self):
            runtime.show_main()
            return {"ok": True}

        def topmost(self, on):
            runtime.set_topmost(on)
            return {"ok": True}

        def quit(self):
            runtime.request_quit()
            return {"ok": True}

        def pet_recover(self):
            runtime.stop_pet()
            with runtime.server.lock:
                result = runtime.actions.pet_recover()
            runtime.start_pet()
            return result

        def pet_status(self):
            return runtime.pet_status()

        def pet_toggle(self):
            runtime.sync_pet()
            return {"ok": True, "visible": runtime.pet_alive()}

        def bridge_state(self):
            return {"ok": True, "host": "webview2", "minimize": True, "topmost": True}

    bridge = Bridge()
    window.expose(bridge.minimize, bridge.hide, bridge.show, bridge.topmost,
                  bridge.quit, bridge.pet_toggle, bridge.pet_recover, bridge.pet_status, bridge.bridge_state)
    runtime.window = window
    from core.hang_diagnostics import start as start_hang_diagnostics
    start_hang_diagnostics(runtime)

    def on_closing():
        if runtime.quit_requested:
            return True
        # 关窗口 = 收起，不退出：提醒和桌宠还在跑
        # Return from the native close event before invoking window operations.
        threading.Thread(target=runtime.hide_main, daemon=True, name="hide-after-close").start()
        return False

    window.events.closing += on_closing
    runtime.start_ticker()
    runtime.start_hide_watcher(guard)
    runtime.set_topmost(bool(runtime.store.settings.get("always_on_top")))
    runtime.start_pet()
    profile = config.data_dir() / "webview-R11"
    profile.mkdir(parents=True, exist_ok=True)
    webview.start(debug=bool(os.environ.get("ZHUOJIAO_DEBUG")), private_mode=False,
                  storage_path=str(profile))
    return True


def prime_thread_pool() -> None:
    """预热托管线程池（不阻塞启动）。

    WebView2 的 .NET 侧创建窗口、加载页面都要走 CLR 线程池；刚开机第一次点击时
    线程要现场创建，冷启动会多出一秒左右。提前放几个空任务上去把线程拉起来，
    用户第一次打开就快一些。失败不影响主流程。
    """
    if os.name != "nt":
        return

    def worker():
        try:
            import clr  # noqa: F401  pythonnet 由 pywebview 带进来
            import System.Threading

            for _ in range(4):
                System.Threading.ThreadPool.QueueUserWorkItem(
                    System.Threading.WaitCallback(lambda _state: None)
                )
        except Exception as exc:
            log(f"thread pool prime skipped: {exc!r}")

    threading.Thread(target=worker, name="zhuojiao-prime", daemon=True).start()


def _tidy_streams():
    """用 pythonw 启动时 stdout/stderr 是 None，任何 print 都会抛 AttributeError
    把主循环带崩（表现为「窗口一闪就没了」）。这里先兜一层。"""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass


def main(argv=None) -> int:
    _tidy_streams()
    try:
        return _main(argv)
    except Exception:
        log("fatal:\n" + traceback.format_exc())
        raise


def _main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="桌角 V2")
    parser.add_argument("--no-pet", action="store_true")
    parser.add_argument("--store", default="", help="自定义数据文件（测试用）")
    parser.add_argument("--smoke", action="store_true", help="起服务、跑一次 state、打印结果后退出")
    parser.add_argument("--serve", action="store_true",
                        help="只跑本地服务，不打开窗口（调试 / 自动测试用）")
    parser.add_argument("--screenshot", default="",
                        help="启动后用 WebView2 自己截一张图再退出（自检用）")
    parser.add_argument("--click", default="",
                        help="截图前先在页面里执行一段 JS（自检用）")
    args = parser.parse_args(argv)

    if args.no_pet:
        os.environ["ZHUOJIAO_NO_PET"] = "1"
    if os.name == "nt":
        config.enable_dpi_awareness()

    guard = None
    if not (args.smoke or args.serve):
        from core.v2_instance import V2Instance
        guard = V2Instance(config.data_dir() / "v2_instance", ROOT)
        if not guard.prepare_upgrade():
            return 0
        if not guard.acquire():
            log("Current build already running; requested show")
            return 0
    store_path = Path(args.store) if args.store else None
    try:
        runtime = Runtime(store_path)
    except Exception as exc:
        log(f"store init failed: {exc!r}")
        traceback.print_exc()
        return 2

    runtime.start_server()
    log(f"server ready on {runtime.origin()} host=webview2")
    if os.environ.get("ZHUOJIAO_DEBUG"):
        try:
            write_json_atomic(debug_server_file(), {
                "origin": runtime.origin(),
                "token": runtime.token(),
                "page": runtime.page_url(),
                "pid": os.getpid(),
                "host": "webview2",
            })
        except Exception:
            pass

    if args.smoke:
        state = runtime.actions.state()
        print("state status:", state.get("status"))
        print("version:", state.get("version"), "schema:", state.get("schema"))
        print("clock:", state.get("clock", {}).get("title"), state.get("clock", {}).get("clock"))
        runtime.server.stop()
        return 0

    if args.serve:
        runtime.start_ticker()
        if not args.no_pet:
            runtime.start_pet()
        print("page:", runtime.page_url(), flush=True)
        try:
            while not runtime.quit_requested:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        runtime.request_quit()
        return 0

    if not webview2_available():
        log("WebView2 runtime not found")
        _explain_missing_webview2()
        runtime.server.stop()
        return 3


    if args.screenshot:
        os.environ["ZHUOJIAO_SCREENSHOT"] = args.screenshot
        os.environ["ZHUOJIAO_CLICK"] = args.click

    try:
        ok = run_webview(runtime, guard)
    finally:
        guard.release()
    if not ok:
        log("webview failed to start")
        _explain_windows_error()
        runtime.server.stop()
        return 4
    runtime.request_quit()
    return 0


def _explain_missing_webview2():
    message = (
        "桌角需要 Windows 自带的 WebView2 运行库。\n\n"
        "大多数 Windows 10/11 已经自带；如果没有，请让 IT 或管理员安装一次\n"
        "「Microsoft Edge WebView2 Runtime」，装好后再打开桌角即可。\n"
        "（装好之前，桌角的数据不会被改动。）"
    )
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "桌角 · 缺少 WebView2", 0x10)
    except Exception:
        print(message, file=sys.stderr)


def _explain_windows_error():
    message = (
        "桌角的主界面没能启动。\n\n"
        "数据没有被改动，可以再看一眼括号里提示的错误信息：\n"
        + traceback.format_exc()[-600:]
    )
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "桌角 · 启动失败", 0x10)
    except Exception:
        print(message, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
