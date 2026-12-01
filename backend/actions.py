"""业务动作：前端能做的每一件事都在这里，最终都落到同一个 Store。

约定：
- 动作返回 {"ok": bool, "message": str, "error": str, ...}，需要刷新界面的返回 "state"
- 不做「保存失败还假装成功」：写盘失败要如实返回 error
- 删除、完成都留一步撤销（前端用 /api/undo）
"""
from __future__ import annotations

import time
import uuid
from datetime import date, datetime, timedelta
from typing import Dict, Optional, Tuple

from core import config, countdown, farm as farm_core, fishing as fishing_core
from core import pet as pet_core, reminders, mystery
from core.store import NOTE_COLOR_ORDER

from . import state as state_builder

# 便笺纸的柔和粉彩（过去的高饱和黄/蓝/绿/粉/紫已弃用，旧值会自动映射）
VALID_NOTE_COLORS = tuple(NOTE_COLOR_ORDER)
LEGACY_NOTE_COLORS = {
    "yellow": "butter",
    "blue": "sky",
    "green": "sage",
    "pink": "blush",
    "purple": "lilac",
}


def normalize_note_color(value: Optional[str]) -> str:
    """旧存档里的颜色名映射到新粉彩；认不出来就用默认。"""
    if value in VALID_NOTE_COLORS:
        return value
    return LEGACY_NOTE_COLORS.get(value or "", VALID_NOTE_COLORS[0])
PRIORITY_VALUES = (1, 2, 3)


class ActionError(Exception):
    """可以直接展示给用户的错误。"""


def _new_id() -> str:
    return uuid.uuid4().hex[:8]


class Actions:
    def __init__(self, store):
        self.store = store

    # ------------------------------------------------------------ 内部
    def _state(self, now: Optional[datetime] = None) -> Dict:
        return state_builder.build(self.store, now=now)

    def _commit(self, now: Optional[datetime] = None) -> Dict:
        saved = self.store.save(force=True)
        result = {"ok": True, "state": self._state(now)}
        if not saved:
            result["ok"] = False
            result["error"] = "数据没能写入本地文件，刚才的改动还在内存里，稍后会再试。"
        return result

    # ------------------------------------------------------------ 待办
    def add_todo(self, text: str = "", due: str = "", remind_date: str = "",
                 remind_time: str = "", priority=2, remind_at: str = "") -> Dict:
        text = (text or "").strip()
        if not text:
            raise ActionError("先写一件要做什么，再点添加。")
        if len(text) > 200:
            text = text[:200]
        today = date.today()

        due_iso = None
        if (due or "").strip():
            parsed = countdown.parse_date_input(due, today)
            if not parsed:
                raise ActionError("截止日期没看懂，可以选今天 / 明天，或者用日期选择器。")
            due_iso = parsed

        remind_value = None
        if (remind_at or "").strip():
            moment = reminders.to_datetime(remind_at.strip())
            if moment is None:
                raise ActionError("提醒时间格式不对。")
            remind_value = moment.strftime(reminders.REMIND_FMT)
        elif (remind_time or "").strip():
            # 只填时间、不填日期：今天这个点已经过了，就顺延到明天的同一时间，
            # 而不是直接报错（「不设置就必须合法」的另一面：设置也要尽量能成）。
            try:
                moment = reminders.parse_time_text(remind_time)
            except Exception:
                moment = None
            if moment is None:
                raise ActionError("时间看不懂，可以写 14:30。")
            target = datetime.combine(today, moment)
            if target <= datetime.now():
                target += timedelta(days=1)
            remind_value = target.strftime(reminders.REMIND_FMT)
        # 只设日期、只设时间、都不设，全都合法；只有「设了但已经过去」才提示
        if remind_value and reminders.to_datetime(remind_value) <= datetime.now():
            raise ActionError("这个提醒时间已经过去了，换个晚一点的吧。")

        try:
            priority_value = int(priority)
        except (TypeError, ValueError):
            priority_value = 2
        if priority_value not in PRIORITY_VALUES:
            priority_value = 2

        orders = [float(t.get("order") or 0) for t in self.store.todos]
        todo = {
            "id": _new_id(),
            "text": text,
            "done": False,
            "priority": priority_value,
            "due": due_iso,
            "created": time.time(),
            "done_at": None,
            "order": (min(orders) - 1) if orders else 0,
            "remind_at": remind_value,
            "reminded": False,
            "rewarded": False,
        }
        self.store.todos.append(todo)
        self.store.data["onboarding"] = False
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "写下来了。" if not remind_value else "写下来了，到点再提醒你。"
        result["id"] = todo["id"]
        return result

    def _find_todo(self, todo_id: str) -> Dict:
        for todo in self.store.todos:
            if todo.get("id") == todo_id:
                return todo
        raise ActionError("这条待办已经不在了。")

    def toggle_todo(self, todo_id: str) -> Dict:
        todo = self._find_todo(todo_id)
        todo["done"] = not bool(todo.get("done"))
        todo["done_at"] = time.time() if todo["done"] else None
        if todo["done"]:
            todo["reminded"] = True
            self.store.farm["coins"] = int(self.store.farm.get("coins", 0)) + 2
            self.store.bump("todos_done")
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "完成了。" if todo["done"] else "又放回未完成。"
        result["undo"] = {"kind": "toggle_todo", "id": todo_id}
        return result

    def delete_todo(self, todo_id: str) -> Dict:
        todo = self._find_todo(todo_id)
        snapshot = dict(todo)
        self.store.todos[:] = [t for t in self.store.todos if t.get("id") != todo_id]
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "删掉了，需要的话可以撤销。"
        result["undo"] = {"kind": "restore_todo", "todo": snapshot}
        return result

    def snooze_reminder(self, todo_id: str, minutes: int = 10) -> Dict:
        todo = self._find_todo(todo_id)
        moment = reminders.to_datetime(todo.get("remind_at"))
        base = moment if moment and moment > datetime.now() else datetime.now()
        todo["remind_at"] = (base + timedelta(minutes=max(1, int(minutes)))).strftime(reminders.REMIND_FMT)
        todo["reminded"] = False
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = f"好，{max(1, int(minutes))} 分钟后再提一次。"
        return result

    def dismiss_reminder(self, todo_id: str) -> Dict:
        """关掉提醒卡：只标记已提醒，不改待办本身。"""
        todo = self._find_todo(todo_id)
        todo["reminded"] = True
        self.store.mark_dirty()
        return self._commit()

    def clear_reminder(self, todo_id: str) -> Dict:
        todo = self._find_todo(todo_id)
        todo["remind_at"] = None
        todo["reminded"] = False
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "这条不再提醒了。"
        return result

    # ------------------------------------------------------------ 便笺
    def add_note(self, title: str = "", body: str = "", color: str = "",
                 quick: bool = False) -> Dict:
        now = time.time()
        note = {
            "id": _new_id(),
            "title": (title or ("随手记" if quick else "新便笺")).strip()[:60] or "新便笺",
            "body": body or "",
            "color": normalize_note_color(color),
            "created": now,
            "updated": now,
            "quick": bool(quick),
        }
        self.store.notes.insert(0, note)
        self.store.data["onboarding"] = False
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "放在这里了。"
        result["selected"] = note["id"]
        return result

    def save_note(self, note_id: str, title: str = "", body: str = "",
                  color: Optional[str] = None) -> Dict:
        for note in self.store.notes:
            if note.get("id") == note_id:
                note["title"] = (title or "").strip()[:60] or "无标题"
                note["body"] = body or ""
                if color:
                    note["color"] = normalize_note_color(color)
                note["updated"] = time.time()
                self.store.mark_dirty()
                result = self._commit()
                result["message"] = "已保存。"
                return result
        raise ActionError("这张便笺已经不在了。")

    def delete_note(self, note_id: str) -> Dict:
        note = next((n for n in self.store.notes if n.get("id") == note_id), None)
        if note is None:
            raise ActionError("这张便笺已经不在了。")
        snapshot = dict(note)
        self.store.notes[:] = [n for n in self.store.notes if n.get("id") != note_id]
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "删掉了，需要的话可以撤销。"
        result["undo"] = {"kind": "restore_note", "note": snapshot}
        return result

    # ------------------------------------------------------------ 农场
    def farm_plant(self, index: int, crop_id: str) -> Dict:
        farm = self.store.farm
        if crop_id == "free" or (crop_id == farm.get("free_seed") and not (farm.get("seeds") or {}).get(crop_id)):
            crop_id = "carrot"
            seeds = farm.setdefault("seeds", {})
            if int(seeds.get(crop_id, 0)) <= 0 and not any(int(v) > 0 for v in seeds.values()):
                seeds[crop_id] = int(seeds.get(crop_id, 0)) + 1
        ok, message = farm_core.plant(farm, int(index), crop_id)
        if not ok:
            raise ActionError(message)
        self.store.bump("planted")
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def farm_plant_all(self, crop_id: str = "") -> Dict:
        farm = self.store.farm
        if not crop_id:
            raise ActionError("先选一种种子，再一键种下。")  # 不自动替用户选「贵的那颗」
        count, message = farm_core.plant_all(farm, crop_id)
        if count <= 0:
            raise ActionError(message)
        self.store.bump("planted", count)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def farm_water(self, index: int) -> Dict:
        ok, message = farm_core.water(self.store.farm, int(index))
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def farm_water_all(self) -> Dict:
        count, message = farm_core.water_all(self.store.farm)
        if count <= 0:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def farm_harvest(self, index: Optional[int] = None) -> Dict:
        farm = self.store.farm
        if index is None:
            count, message = farm_core.collect_ready(farm)
            if count <= 0:
                raise ActionError("还没有成熟的作物，再等等。")
            self.store.bump("harvest", count)
        else:
            ok, message = farm_core.harvest(farm, int(index))
            if not ok:
                raise ActionError(message)
            self.store.bump("harvest")
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def farm_buy_seed(self, crop_id: str, count: int = 1) -> Dict:
        if crop_id == "mystery":
            if int(count) != 1:
                raise ActionError("神秘种子每天可买一颗。")
            ok, message = mystery.buy(self.store.farm)
        elif crop_id == "weed":
            raise ActionError("小卖部不出售杂草种子。")
        else:
            ok, message = farm_core.buy_seed(self.store.farm, crop_id, max(1, int(count)))
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def farm_sell(self, crop_id: str, count: Optional[int] = None) -> Dict:
        ok, income, message = farm_core.sell_crop(self.store.farm, crop_id, count)
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def farm_sell_all(self) -> Dict:
        total, items = farm_core.sell_all(self.store.farm)
        if total <= 0:
            raise ActionError("仓库里还没有可以卖的东西。")
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = f"卖出 {items} 种作物，+{total} 金币"
        return result

    def farm_buy_plot(self) -> Dict:
        ok, message = farm_core.buy_plot(self.store.farm)
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    # ------------------------------------------------------------ 鱼塘
    def fish_cast(self) -> Dict:
        ok, fish_id, used_bait, message = fishing_core.catch(self.store.fish)
        if not ok:
            raise ActionError(message)
        # 螃蟹彩蛋：很偶尔地，钓上来的是螃蟹（不占鱼缸，只当一次小惊喜）
        if fish_id and __import__("random").random() < 0.04:
            self.store.data["crab_seen"] = True
            message = "钓上来一只螃蟹，横着走了两步又回水里了。"
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        result["fish_id"] = fish_id
        result["used_bait"] = used_bait
        return result

    def fish_buy_bait(self, count: int = 1) -> Dict:
        ok, message = fishing_core.buy_bait(self.store.farm, self.store.fish, max(1, int(count)))
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def fish_sell(self, fish_id: str, count: Optional[int] = None) -> Dict:
        ok, income, message = fishing_core.sell_fish(self.store.farm, self.store.fish, fish_id, count)
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def fish_sell_all(self) -> Dict:
        total, items = fishing_core.sell_all(self.store.farm, self.store.fish)
        if total <= 0:
            raise ActionError("鱼篓里还没有可以卖的鱼。")
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = f"卖出 {items} 种鱼，+{total} 金币"
        return result

    def fish_release(self, fish_id: str) -> Dict:
        ok, message = fishing_core.release_fish(self.store.fish, fish_id)
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def fish_tank_add(self, fish_id: str) -> Dict:
        ok, message = fishing_core.add_to_tank(self.store.fish, fish_id)
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def fish_tank_remove(self, index: int) -> Dict:
        ok, message = fishing_core.remove_from_tank(self.store.fish, int(index))
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    # ------------------------------------------------------------ 桌宠
    def pet_pat(self) -> Dict:
        ok, message = pet_core.pat(self.store.pet)
        if ok:
            self.store.bump("pats")
            self.store.mark_dirty()
            result = self._commit()
            result["message"] = message
        else:
            result = {"ok": False, "error": message, "state": self._state()}
        result["line"] = state_builder_pet_line(self.store.pet)
        result["visible"] = bool(self.store.settings.get("pet_visible", True)) and not self.store.pet.get("hidden")
        return result

    def pet_buy_treat(self, treat_id: str) -> Dict:
        ok, message = pet_core.buy_treat(self.store.farm, self.store.pet, treat_id)
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def overtime_seed(self, now=None, active=False, rng=None) -> Dict:
        """One optional gift roll per local workday, not a reward for staying longer."""
        import random
        now = now or datetime.now()
        settings, pet, farm = self.store.settings, self.store.pet, self.store.farm
        day = now.date().isoformat()
        if not active or not countdown.is_workday(now.date(), settings):
            return {"changed": False}
        if now.time() < countdown.settings_times(settings)["afternoon_end"]:
            return {"changed": False}
        if pet.get("hidden") or pet.get("sleeping") or not settings.get("pet_visible", True):
            return {"changed": False}
        if farm.get("overtime_seed_checked") == day:
            return {"changed": False}
        farm["overtime_seed_checked"] = day
        gifted = (rng or random).random() < 0.35
        if gifted:
            seeds = farm.setdefault("seeds", {})
            seeds["mystery"] = int(seeds.get("mystery", 0)) + 1
            farm["overtime_seed_gift_day"] = day
        self.store.mark_dirty()
        saved = self.store.save(force=True)
        return {"changed": True, "gifted": gifted, "saved": saved}

    def pet_feed(self, item_type: str = "crop", item_id: str = "") -> Dict:
        if item_type == "treat":
            ok, message = pet_core.feed_treat(self.store.pet, item_id)
        else:
            ok, message = pet_core.feed_crop(self.store.farm, self.store.pet, item_id)
        if not ok:
            raise ActionError(message)
        self.store.pet["last_feed_at"] = time.time()
        self.store.pet["last_feed_line"] = "谢谢你，慢慢陪你待一会儿。"
        self.store.bump("feeds")
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        result["line"] = pet_core.speech(self.store.pet, "feed")
        return result

    def pet_play(self) -> Dict:
        """陪玩：只是增加反应，不消耗任何「维持生命」的资源。"""
        ok, message = pet_core.play(self.store.pet)
        if not ok:
            raise ActionError(message)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        result["line"] = pet_core.speech(self.store.pet, "play")
        return result

    def pet_sleep(self) -> Dict:
        message = pet_core.toggle_sleep(self.store.pet)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    def pet_hide(self) -> Dict:
        self.store.settings["pet_visible"] = False
        self.store.pet["hidden"] = True
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "团子先收起来了，需要时再叫它出来。"
        return result

    def pet_recover(self) -> Dict:
        self.store.settings["pet_pos"] = None
        self.store.pet["pos"] = None
        self.store.settings["pet_stay_on_top"] = True
        return self.pet_show()

    def set_daily_mood(self, value: str) -> Dict:
        if value not in ("low", "tired", "calm", "relaxed", "happy", ""):
            raise ActionError("没有这个心情选项。")
        from datetime import date
        self.store.settings["daily_mood"] = {"day": date.today().isoformat(), "value": value}
        self.store.mark_dirty()
        return self._commit()

    def pet_show(self) -> Dict:
        self.store.settings["pet_visible"] = True
        self.store.pet["hidden"] = False
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "已请求叫出团子。"
        return result

    def pet_move(self, x: int, y: int) -> Dict:
        """记住桌宠位置；屏幕变化后由桌宠窗口自己夹回可见区域。"""
        try:
            pos = {"x": int(x), "y": int(y)}
        except (TypeError, ValueError):
            raise ActionError("位置不对。")
        self.store.settings["pet_pos"] = pos
        self.store.pet["pos"] = pos
        self.store.mark_dirty()
        return {"ok": self.store.save(force=True), "pos": pos}

    def pet_say(self, kind: str = "idle") -> Dict:
        quiet = state_builder.quiet_state(self.store.settings)
        if quiet["active"]:
            return {"ok": True, "line": "", "quiet": True}
        return {"ok": True, "line": state_builder_pet_line(self.store.pet)}

    def pet_state(self) -> Dict:
        pet = self.store.pet
        companion = pet_core.normalize_companion(self.store.settings.get("companion"))
        quiet = state_builder.quiet_state(self.store.settings)
        return {
            "ok": True,
            "name": pet.get("name", "团子"),
            "species": companion["species"],
            "look": companion["looks"].get(companion["species"], ""),
            "size": companion["size"],
            "hidden": bool(pet.get("hidden")) or not self.store.settings.get("pet_visible", True),
            "sleeping": bool(pet.get("sleeping")),
            "mood": state_builder.PET_MOOD_TEXT.get(pet_core.mood_key(pet), "还不错"),
            "skin": pet.get("skin", "cream"),
            "pos": self.store.settings.get("pet_pos") or pet.get("pos"),
            "quiet": quiet,
            "bubbles": bool(self.store.settings.get("pet_bubbles", True)),
            "stay_on_top": bool(self.store.settings.get("pet_stay_on_top", True)),
            "theme": self.store.settings.get("theme", "light"),
            "font": self.store.settings.get("font", "yahei"),
            "gift_day": self.store.farm.get("overtime_seed_gift_day", ""),
            "last_feed_at": pet.get("last_feed_at", 0),
            "last_feed_line": pet.get("last_feed_line", ""),
            "line": state_builder_pet_line(pet),
        }

    # ------------------------------------------------------------ 设置
    TIME_KEYS = ("morning_start", "morning_end", "lunch_start", "lunch_end",
                 "afternoon_start", "afternoon_end")
    BOOL_KEYS = ("always_on_top", "start_compact", "keepalive_v2", "pet_visible",
                 "show_seconds", "show_progress", "pet_bubbles", "lunch_enabled",
                 "pet_stay_on_top")

    def set_setting(self, key: str, value) -> Dict:
        settings = self.store.settings
        if key in self.TIME_KEYS:
            raw = str(value or "").strip().replace("：", ":")
            try:
                hour, minute = (int(part) for part in raw.split(":"))
                if not (0 <= hour <= 23 and 0 <= minute <= 59):
                    raise ValueError
            except (TypeError, ValueError):
                raise ActionError("时间要用 09:30 这样的格式。")
            settings[key] = f"{hour:02d}:{minute:02d}"
            self._fix_schedule_order()
        elif key in self.BOOL_KEYS:
            settings[key] = bool(value)
        elif key == "theme":
            if value not in ("system", "light", "dark", "warm", "orange"):
                raise ActionError("没有这套主题。")
            settings[key] = value
        elif key == "font":
            if value in ("lxgw", "xiaolai"):
                value = "kaiti"
            if value not in ("kaiti", "yahei"):
                raise ActionError("没有这个字体。")
            settings[key] = value
        elif key == "workdays":
            days = sorted({int(d) for d in (value or []) if str(d).isdigit() and 1 <= int(d) <= 7})
            if not days:
                raise ActionError("至少留一个工作日。")
            settings[key] = days
        elif key in ("quiet_mode", "quiet"):
            return self.set_quiet(value)
        else:
            raise ActionError(f"不认识的设置项：{key}")
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "已保存。"
        return result

    def _fix_schedule_order(self):
        """上下午时间顺序被改乱时，按用户最后改的那段平滑修正，而不是默默丢弃。"""
        settings = self.store.settings
        times = countdown.settings_times(settings)
        order = ["morning_start", "morning_end", "lunch_start", "lunch_end",
                 "afternoon_start", "afternoon_end"]
        for left, right in zip(order, order[1:]):
            if times[right] < times[left]:
                settings[right] = countdown.fmt_hm(times[left])
        # 重新读取，避免上面刚修正的值没生效
        times = countdown.settings_times(settings)
        if not settings.get("lunch_enabled", True):
            settings["lunch_end"] = settings.get("afternoon_start", settings["lunch_end"])

    def set_workdays(self, day: int, active: bool) -> Dict:
        settings = self.store.settings
        days = set(int(d) for d in (settings.get("workdays") or []))
        day = int(day)
        if active:
            days.add(day)
        else:
            days.discard(day)
        if not days:
            raise ActionError("至少要留一个工作日。")
        settings["workdays"] = sorted(days)
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "已保存。"
        return result

    # ------------------------------------------------------------ 安静一会儿
    def set_quiet(self, mode: str, minutes: int = 0) -> Dict:
        settings = self.store.settings
        now = datetime.now().timestamp()
        if mode in ("off", "resume", False):
            settings["quiet_mode"] = "off"
            settings["quiet_until"] = 0
            message = "好了，恢复提醒。"
        elif mode in ("until", True):
            settings["quiet_mode"] = "until"
            settings["quiet_until"] = 253402300799  # 9999-12-31，等人手动恢复
            message = "安静中，直到你说恢复。"
        else:
            try:
                minutes = int(minutes)
            except (TypeError, ValueError):
                minutes = 30
            minutes = max(5, min(600, minutes))
            settings["quiet_mode"] = f"{minutes}m"
            settings["quiet_until"] = now + minutes * 60
            message = f"好，安静 {minutes} 分钟。"
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = message
        return result

    # ------------------------------------------------------------ 今日小结
    def mark_summary_opened(self) -> Dict:
        self.store.settings["last_summary_day"] = date.today().isoformat()
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = ""
        return result

    # ------------------------------------------------------------ 撤销
    def undo(self, payload: Dict) -> Dict:
        kind = (payload or {}).get("kind")
        if kind == "restore_todo":
            todo = payload.get("todo") or {}
            if not todo.get("id"):
                raise ActionError("没找到要恢复的待办。")
            if any(t.get("id") == todo["id"] for t in self.store.todos):
                return {"ok": True, "message": "已经在了。", "state": self._state()}
            self.store.todos.append(todo)
        elif kind == "restore_note":
            note = payload.get("note") or {}
            if not note.get("id"):
                raise ActionError("没找到要恢复的便笺。")
            if any(n.get("id") == note["id"] for n in self.store.notes):
                return {"ok": True, "message": "已经在了。", "state": self._state()}
            self.store.notes.insert(0, note)
        elif kind == "toggle_todo":
            todo = self._find_todo(payload.get("id"))
            todo["done"] = not bool(todo.get("done"))
            todo["done_at"] = None if not todo["done"] else todo.get("done_at")
        else:
            raise ActionError("这一步没法撤销。")
        self.store.mark_dirty()
        result = self._commit()
        result["message"] = "已撤销。"
        return result

    # ------------------------------------------------------------ 只读
    def state(self) -> Dict:
        return self._state()

    def info(self) -> Dict:
        return {
            "ok": True,
            "version": config.VERSION,
            "schema": config.SCHEMA_VERSION,
            "data_path": str(self.store.path),
            "data_dir": str(self.store.path.parent),
            "asset_root": str(config.app_root()),
        }

    def open_data_folder(self) -> Dict:
        if __import__("os").name == "nt":
            try:
                __import__("os").startfile(str(self.store.path.parent))
                return {"ok": True}
            except Exception as exc:
                raise ActionError(f"打不开文件夹：{exc}")
        return {"ok": False, "error": "只有 Windows 支持这一项。"}


def state_builder_pet_line(pet: Dict) -> str:
    """桌宠主动说的话：自给自足，不喊饿、不制造内疚。"""
    return pet_core.speech(pet, "idle")
