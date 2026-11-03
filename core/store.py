"""数据存储：所有便笺、待办、农场、桌宠、设置都存在一个 JSON 里。

写入用临时文件 + 原子替换，并保留一份 .bak，避免写着写着断电把数据弄坏。
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import time
import uuid
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

from .config import data_file

WELCOME_NOTE = """欢迎来到桌角。

· 拖住窗口顶部可以挪动位置，右上角图钉可以钉在最前面
· Ctrl + Shift + H 一键隐身，再按一次回来
· 便笺会自己保存，不用点保存按钮
· 待办的截止日可以直接写「今天」「明天」「周五」「11-08」
· 下班前 30 / 10 / 5 / 1 分钟会轻轻提醒你一下

然后，去「农场」种一颗胡萝卜吧。
"""


def _now_iso() -> str:
    return time.strftime("%Y-%m-%d %H:%M")


def new_id() -> str:
    return uuid.uuid4().hex[:8]


DEFAULT_SETTINGS = {
    "morning_start": "09:00",
    "morning_end": "12:00",
    "lunch_enabled": True,
    "lunch_start": "12:00",
    "lunch_end": "13:30",
    "afternoon_start": "13:30",
    "afternoon_end": "18:00",
    "workdays": [1, 2, 3, 4, 5],
    "overrides": {},
    "always_on_top": True,
    "remind_minutes": [30, 10, 5, 1],
    "start_compact": True,
    "pet_visible": True,
    "pet_pos": None,
    "silent": False,
}


def default_data() -> Dict:
    now = time.time()
    return {
        "version": 2,
        "created_at": now,
        "settings": copy.deepcopy(DEFAULT_SETTINGS),
        "notes": [
            {
                "id": new_id(),
                "title": "使用小抄",
                "body": WELCOME_NOTE,
                "color": "yellow",
                "created": now,
                "updated": now,
            }
        ],
        "todos": [
            {
                "id": new_id(),
                "text": "点开「农场」种下第一颗胡萝卜",
                "done": False,
                "priority": 2,
                "due": date.today().isoformat(),
                "created": now,
                "done_at": None,
                "order": 0,
            }
        ],
        "farm": {
            "coins": 60,
            "exp": 0,
            "plots": [None] * 6,
            "seeds": {"carrot": 2},
            "inventory": {},
            "harvested": 0,
            "sold": 0,
            "planted": 0,
        },
        "pet": {
            "name": "团子",
            "skin": "cream",
            "hunger": 78.0,
            "mood": 76.0,
            "energy": 70.0,
            "exp": 0,
            "affection": 0,
            "sleeping": False,
            "hidden": False,
            "last_tick": now,
            "born": now,
            "pos": None,
        },
        "stats": {},
        "ui": {"mode": "compact", "tab": "overview", "full_pos": None, "compact_pos": None},
    }


def _deep_fill(target, template):
    """用模板把缺失的键补齐，但保留用户已有的值。"""
    if isinstance(template, dict):
        if not isinstance(target, dict):
            return copy.deepcopy(template)
        for key, value in template.items():
            if key not in target:
                target[key] = copy.deepcopy(value)
            else:
                target[key] = _deep_fill(target[key], value)
        return target
    if isinstance(template, list):
        if not isinstance(target, list):
            return copy.deepcopy(template)
        return target
    return target


class Store:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else data_file()
        self.dirty = False
        self.last_saved = 0.0
        self.data = self._load()
        self._normalize()

    # ------------------------------------------------------------ 读写
    def _legacy_path(self):
        """从旧名字升级过来时，自动把旧数据搬到新目录。"""
        if self.path.parent.name != "ZhuoJiao":
            return None
        legacy = self.path.parent.parent / "MoyuStation" / "data.json"
        return legacy if legacy.exists() else None

    def _migrate(self, raw: Dict) -> Dict:
        """把旧版「上班 / 下班 / 午休」四个时间迁成上下午分开的六个时间。"""
        settings = raw.get("settings")
        if not isinstance(settings, dict):
            return raw
        if "morning_start" in settings:
            return raw
        if "work_start" not in settings and "work_end" not in settings:
            return raw
        start = settings.get("work_start", "09:00")
        end = settings.get("work_end", "18:00")
        lunch_start = settings.get("lunch_start", "12:00")
        lunch_end = settings.get("lunch_end", "13:30")
        settings.setdefault("morning_start", start)
        settings.setdefault("morning_end", lunch_start)
        settings.setdefault("lunch_start", lunch_start)
        settings.setdefault("lunch_end", lunch_end)
        settings.setdefault("afternoon_start", lunch_end)
        settings.setdefault("afternoon_end", end)
        return raw

    def _load(self) -> Dict:
        if not self.path.exists():
            legacy = self._legacy_path()
            if legacy is not None:
                try:
                    raw = json.loads(legacy.read_text(encoding="utf-8"))
                    if isinstance(raw, dict):
                        data = _deep_fill(self._migrate(raw), default_data())
                        self.data = data
                        self._write(data)
                        return data
                except Exception:
                    pass
            data = default_data()
            self.data = data
            self._write(data)
            return data
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("根节点不是对象")
        except Exception:
            stamp = time.strftime("%Y%m%d-%H%M%S")
            try:
                shutil.move(str(self.path), str(self.path.with_name(f"data.corrupt-{stamp}.json")))
            except Exception:
                pass
            data = default_data()
            self.data = data
            self._write(data)
            return data

        template = default_data()
        return _deep_fill(self._migrate(raw), template)

    def _normalize(self):
        farm = self.data.setdefault("farm", {})
        plots = farm.get("plots")
        if not isinstance(plots, list):
            plots = [None] * 6
        while len(plots) < 6:
            plots.append(None)
        farm["plots"] = plots
        if not isinstance(farm.get("seeds"), dict):
            farm["seeds"] = {}
        if not isinstance(farm.get("inventory"), dict):
            farm["inventory"] = {}
        pet = self.data.setdefault("pet", {})
        pet.setdefault("name", "团子")
        pet.pop("species", None)
        if not self.data.get("todos"):
            self.data["todos"] = []

    def _write(self, data: Dict):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        payload = json.dumps(data, ensure_ascii=False, indent=1)
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if self.path.exists():
            try:
                shutil.copy2(str(self.path), str(self.path.with_suffix(".bak")))
            except Exception:
                pass
        os.replace(str(tmp), str(self.path))

    def save(self, force: bool = False):
        if not force and not self.dirty:
            return
        try:
            self._write(self.data)
            self.dirty = False
            self.last_saved = time.time()
        except Exception:
            # 保存失败时不要清掉 dirty，下次还会重试
            pass

    def mark_dirty(self):
        self.dirty = True

    # ------------------------------------------------------------ 便捷属性
    @property
    def settings(self) -> Dict:
        return self.data["settings"]

    @property
    def notes(self) -> List[Dict]:
        return self.data["notes"]

    @property
    def todos(self) -> List[Dict]:
        return self.data["todos"]

    @property
    def farm(self) -> Dict:
        return self.data["farm"]

    @property
    def pet(self) -> Dict:
        return self.data["pet"]

    @property
    def ui(self) -> Dict:
        return self.data["ui"]

    def stats(self, day: Optional[date] = None) -> Dict:
        key = (day or date.today()).isoformat()
        return self.data.setdefault("stats", {}).setdefault(
            key, {"farm_seconds": 0, "harvest": 0, "pats": 0, "feeds": 0, "planted": 0}
        )

    def bump(self, key: str, amount: int = 1):
        self.stats()[key] = self.stats().get(key, 0) + amount
        self.mark_dirty()

    def cleanup_stats(self, keep_days: int = 60):
        stats = self.data.get("stats") or {}
        if len(stats) <= keep_days:
            return
        keys = sorted(stats.keys())
        for key in keys[:-keep_days]:
            stats.pop(key, None)
