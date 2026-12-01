"""V2 build-aware single instance: never silently substitute an older build."""
import json
import os
import time
from pathlib import Path
from core.single import SingleInstance, _pid_alive

BUILD = 'V2-R11'


class V2Instance(SingleInstance):
    def __init__(self, folder, root):
        super().__init__(folder)
        self.root = str(Path(root).resolve())

    def _write(self):
        payload = {'pid': self._pid, 'time': time.time(), 'build': BUILD, 'root': self.root}
        self.lock_path.write_text(json.dumps(payload), encoding='utf-8')

    def previous_build_running(self):
        previous = self._read() or {}
        return bool(_pid_alive(int(previous.get('pid') or 0)) and
                    (previous.get('build') != BUILD or previous.get('root') != self.root))

    def prepare_upgrade(self):
        """An old build has no safe remote quit API. Ask it to show so it can save and exit."""
        while self.previous_build_running():
            self._request_show()
            import ctypes
            answer = ctypes.windll.user32.MessageBoxW(
                None,
                '旧版桌角仍在后台运行，新版还没有启动。\n\n'
                '请在已经打开的旧版窗口点：更多 → 退出桌角。\n'
                '如果它提示再次点击，请再点一次退出。\n'
                '注意：右上角 × 和“隐藏”只会收起窗口，不是退出。\n\n'
                '退出后点“重试”，即可打开新版 V2-R11。\n'
                '如果旧版退出后仍有此提示，请重启电脑后再打开新版。\n'
                '不会强制结束旧进程，便笺会按正常退出流程保存。',
                '桌角 V2-R11 · 等待旧版退出', 0x35)
            if answer != 4:  # IDRETRY; Cancel leaves the old app untouched.
                return False
        return True
