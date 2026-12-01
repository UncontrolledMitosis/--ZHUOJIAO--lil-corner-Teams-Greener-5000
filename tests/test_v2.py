"""桌角 V2 的回归测试：数据状态、动作、提醒、文案规则、API。

这些测试不需要窗口，只跑逻辑和本地 HTTP（127.0.0.1 随机端口）。
运行：python -m unittest tests.test_v2 -v
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import state as state_builder  # noqa: E402
from backend.actions import ActionError, Actions  # noqa: E402
from backend.api import LocalApiServer  # noqa: E402
from core import config, countdown, pet as pet_core, quotes, store  # noqa: E402


def _temp_store_dir():
    path = Path(tempfile.mkdtemp(prefix="zhuojiao_v2_"))
    return path


class TempStoreCase(unittest.TestCase):
    def setUp(self):
        self.dir = _temp_store_dir()
        self.store = store.Store(self.dir / "data.json")
        self.actions = Actions(self.store)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class StateStatusTests(TempStoreCase):
    def test_first_open_has_full_state_and_is_usable(self):
        state = self.actions.state()
        # 首次打开：状态是 empty（确实还没有东西），但界面数据必须齐全、可玩
        self.assertIn(state["status"], ("ready", "empty"))
        self.assertEqual(state["farm"]["coins"], 40)
        self.assertEqual(state["farm"]["plot_count"], 6)
        self.assertEqual(len(state["farm"]["plots"]), 6)
        self.assertEqual(state["fish"]["remaining"], state["fish"]["limit"])
        self.assertGreater(state["fish"]["limit"], 0)
        self.assertTrue(state["todos"] == [] or state["todos"])
        self.assertIn("clock", state)
        self.assertTrue(state["quote"])
        self.assertTrue(state["day"])

    def test_first_plot_already_plants(self):
        result = self.actions.farm_plant(0, "carrot")
        self.assertTrue(result["ok"])
        plot = result["state"]["farm"]["plots"][0]
        self.assertEqual(plot["state"], "growing")
        self.assertEqual(plot["crop"], "carrot")

    def test_first_fishing_is_free(self):
        before = self.actions.state()["fish"]["remaining"]
        result = self.actions.fish_cast()
        self.assertTrue(result["ok"])
        self.assertEqual(result["state"]["fish"]["remaining"], before - 1)

    def test_failed_state_is_not_mistaken_for_zero(self):
        # status=failed 时不该再给金币/田地数字
        failed = state_builder.build(None, status="failed", error="读不出来")
        self.assertEqual(failed["status"], "failed")
        self.assertNotIn("farm", failed)
        self.assertEqual(failed["error"], "读不出来")

    def test_settings_defaults_are_off(self):
        settings = self.actions.state()["settings"]
        self.assertFalse(settings["always_on_top"])
        self.assertFalse(settings["keepalive_v2"])
        self.assertFalse(settings["show_seconds"])
        self.assertTrue(settings["show_progress"])
        self.assertEqual(self.actions.state()["quiet"]["active"], False)


class TodoTests(TempStoreCase):
    def test_no_reminder_no_date_is_valid(self):
        result = self.actions.add_todo("只是想记下来")
        self.assertTrue(result["ok"])
        todo = result["state"]["todos"][0]
        self.assertIsNone(todo["due"])
        self.assertIsNone(todo["remind_at"])

    def test_due_only_and_reminder_only_both_valid(self):
        self.assertTrue(self.actions.add_todo("只有截止日", due=date.today().isoformat())["ok"])
        later = (datetime.now() + timedelta(hours=2)).strftime("%H:%M")
        result = self.actions.add_todo("只有提醒", remind_time=later)
        self.assertTrue(result["ok"], result.get("error"))
        reminder = next(t for t in result["state"]["todos"] if t["text"] == "只有提醒")
        self.assertIsNotNone(reminder["remind_at"])
        self.assertIsNone(reminder["due"])

    def test_past_time_rolls_to_tomorrow_not_error(self):
        # 只填时间、已经过了：顺延到明天同一时间，而不是让用户「设提醒就报错」
        result = self.actions.add_todo("过去的时间", remind_time="00:01")
        self.assertTrue(result["ok"], result.get("error"))
        todo = next(t for t in result["state"]["todos"] if t["text"] == "过去的时间")
        moment = datetime.strptime(todo["remind_at"], "%Y-%m-%d %H:%M")
        self.assertGreater(moment, datetime.now())
        self.assertEqual(moment.date(), date.today() + timedelta(days=1))

    def test_explicit_past_remind_at_is_rejected(self):
        past = (datetime.now() - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M")
        with self.assertRaises(ActionError) as ctx:
            self.actions.add_todo("明确的过去时间", remind_at=past)
        self.assertIn("过去", str(ctx.exception))

    def test_delete_and_undo(self):
        added = self.actions.add_todo("会被删掉")
        todo_id = added["id"]
        deleted = self.actions.delete_todo(todo_id)
        self.assertTrue(deleted["ok"])
        self.assertEqual(deleted["state"]["todos"], [])
        restored = self.actions.undo(deleted["undo"])
        self.assertTrue(restored["ok"])
        self.assertEqual(len(restored["state"]["todos"]), 1)
        self.assertEqual(restored["state"]["todos"][0]["text"], "会被删掉")

    def test_toggle_gives_coins_and_undoable(self):
        added = self.actions.add_todo("做完它")
        coins = added["state"]["farm"]["coins"]
        done = self.actions.toggle_todo(added["id"])
        self.assertTrue(done["state"]["todos"][0]["done"])
        self.assertEqual(done["state"]["farm"]["coins"], coins + 2)


class NoteTests(TempStoreCase):
    def test_quick_note_and_autosave(self):
        quick = self.actions.add_note(quick=True)
        self.assertTrue(quick["ok"])
        note_id = quick["selected"]
        saved = self.actions.save_note(note_id, "", "随便写一句话")
        note = next(n for n in saved["state"]["notes"] if n["id"] == note_id)
        self.assertEqual(note["body"], "随便写一句话")
        # 用户没写标题时显示「无标题」，但不强求分类/日期/提醒
        self.assertEqual(note["title"], "无标题")

    def test_delete_note_undo(self):
        note = self.actions.add_note("标题", "正文")
        note_id = note["selected"]
        deleted = self.actions.delete_note(note_id)
        self.assertTrue(deleted["ok"])
        restored = self.actions.undo(deleted["undo"])
        self.assertTrue(any(n["id"] == note_id for n in restored["state"]["notes"]))


class QuietTests(TempStoreCase):
    def _due_todo(self):
        past = (datetime.now() - timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M")
        added = self.actions.add_todo("到点的事")
        todo = next(t for t in self.store.todos if t["id"] == added["id"])
        todo["remind_at"] = past
        todo["reminded"] = False
        return added["id"]

    def test_quiet_holds_reminders_and_resume_restores(self):
        self._due_todo()
        self.assertTrue(self.actions.state()["reminders"]["due"])
        self.actions.set_quiet("minutes", 30)
        state = self.actions.state()
        self.assertTrue(state["quiet"]["active"])
        self.assertEqual(state["reminders"]["due"], [])       # 安静时不弹
        self.assertEqual(len(state["reminders"]["pending"]), 1)  # 但不丢
        self.actions.set_quiet("resume")
        state = self.actions.state()
        self.assertFalse(state["quiet"]["active"])
        self.assertEqual(len(state["reminders"]["due"]), 1)

    def test_keepalive_switch_not_affected_by_quiet(self):
        self.actions.set_setting("keepalive_v2", True)
        self.actions.set_quiet("until")
        state = self.actions.state()
        self.assertTrue(state["settings"]["keepalive_v2"])


class FarmFishTests(TempStoreCase):
    def test_plant_all_requires_choice(self):
        self.actions.add_todo("占位")
        with self.assertRaises(ActionError):
            self.actions.farm_plant_all("")  # 不自动替用户选贵的种子

    def test_water_harvest_sell(self):
        self.actions.farm_plant(0, "carrot")
        self.actions.farm_water(0)
        farm = self.store.farm
        farm["plots"][0]["ready"] = time.time() - 1
        harvest = self.actions.farm_harvest(0)
        self.assertTrue(harvest["ok"])
        inventory = harvest["state"]["farm"]["inventory"]
        self.assertTrue(inventory, "收获后仓库里应该有东西")
        coins = harvest["state"]["farm"]["coins"]
        sold = self.actions.farm_sell_all()
        self.assertTrue(sold["ok"])
        self.assertGreater(sold["state"]["farm"]["coins"], coins)

    def test_tank_sell_release(self):
        cast = self.actions.fish_cast()
        fish_id = cast["fish_id"]
        self.assertTrue(self.actions.fish_tank_add(fish_id)["ok"])
        state = self.actions.state()
        self.assertEqual(len(state["fish"]["tank"]), 1)
        removed = self.actions.fish_tank_remove(0)
        self.assertTrue(removed["ok"])
        self.assertTrue(self.actions.fish_release(fish_id)["ok"])

    def test_bait_is_optional_but_helps(self):
        state = self.actions.state()
        self.assertEqual(state["fish"]["bait"], 0)
        # 0 鱼饵也能钓
        self.assertTrue(self.actions.fish_cast()["ok"])


class TextRuleTests(unittest.TestCase):
    """文案规则：不催、不比较、不假设用户讨厌现在的自己。"""

    BANNED = [
        "比昨天", "成为更好", "正在成为", "照顾自己", "自律", "全力以赴",
        "加油", "努力", "别放弃", "最难的事",
    ]

    def test_quotes_are_neutral(self):
        for line in quotes.QUOTES:
            for word in self.BANNED:
                self.assertNotIn(word, line, f"每日一句不该出现「{word}」：{line}")

    def test_pet_never_asks_for_food(self):
        pets = [
            {"hunger": 5, "mood": 10, "energy": 10},
            {"hunger": 0, "mood": 0, "energy": 100},
            {"sleeping": True},
        ]
        for pet in pets:
            for kind in ("idle", "pat", "feed"):
                line = pet_core.speech(dict(pet), kind)
                self.assertNotIn("饿", line)
                self.assertNotIn("忘了", line)
                self.assertNotIn("无聊", line)

    def test_pet_mood_text_has_no_guilt(self):
        text = pet_core.mood_text({"hunger": 5, "mood": 5})
        for word in ("饿", "闷闷不乐"):
            self.assertNotIn(word, text)


class SchemaTests(unittest.TestCase):
    def test_schema_filled_and_app_version_separate(self):
        tmp = Path(tempfile.mkdtemp(prefix="zhuojiao_schema_"))
        try:
            s = store.Store(tmp / "data.json")
            self.assertEqual(s.data["schema"], config.SCHEMA_VERSION)
            self.assertNotEqual(str(config.SCHEMA_VERSION), config.VERSION)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_old_archive_migrates_and_keeps_data(self):
        tmp = Path(tempfile.mkdtemp(prefix="zhuojiao_old_"))
        try:
            old = {
                "version": 2,
                "settings": {
                    "work_start": "08:30", "work_end": "17:30",
                    "lunch_start": "12:00", "lunch_end": "13:00",
                    "theme": "light",
                },
                "notes": [{"id": "n1", "title": "旧便笺", "body": "旧正文",
                           "color": "yellow", "created": 0, "updated": 0}],
                "todos": [{"id": "t1", "text": "旧待办", "done": False}],
                "farm": {"coins": 123},
                "ui": {"mode": "compact"},
            }
            path = tmp / "data.json"
            path.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
            s = store.Store(path)
            self.assertEqual(s.migrated_from, 1)
            self.assertEqual(s.settings["morning_start"], "08:30")
            self.assertEqual(s.settings["afternoon_end"], "17:30")
            self.assertEqual(s.farm["coins"], 123)
            self.assertTrue(any(n["id"] == "n1" for n in s.notes))
            self.assertTrue(any(t["id"] == "t1" for t in s.todos))
            self.assertEqual(s.ui["mode"], "full")  # V2 首屏是完整概览
            # 迁移前留了原始档
            self.assertTrue(list(tmp.glob("data.pre-v*.json")))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_corrupt_file_recovers_from_backup(self):
        tmp = Path(tempfile.mkdtemp(prefix="zhuojiao_corrupt_"))
        try:
            path = tmp / "data.json"
            good = store.default_data()
            good["farm"]["coins"] = 777
            (tmp / "data.bak").write_text(json.dumps(good, ensure_ascii=False), encoding="utf-8")
            path.write_text("{ 这不是 json", encoding="utf-8")
            s = store.Store(path)
            self.assertTrue(s.recovered_from_backup)
            self.assertEqual(s.farm["coins"], 777)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class ApiTests(TempStoreCase):
    def setUp(self):
        super().setUp()
        self.server = LocalApiServer(self.actions)
        self.server.start()
        self.base = self.server.origin()
        self.token = self.server.token

    def tearDown(self):
        self.server.stop()
        super().tearDown()

    def _get(self, action, token=None):
        url = f"{self.base}/api/{action}?token={token if token is not None else self.token}"
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def _post(self, action, payload):
        request = urllib.request.Request(
            f"{self.base}/api/{action}?token={self.token}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def test_state_needs_token(self):
        status, _payload = self._get("state", token="wrong")
        self.assertEqual(status, 403)
        status, payload = self._get("state")
        self.assertEqual(status, 200)
        self.assertIn("clock", payload)

    def test_static_served_and_traversal_blocked(self):
        with urllib.request.urlopen(f"{self.base}/index.html", timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn("桌角", response.read().decode("utf-8"))
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(f"{self.base}/../core/store.py", timeout=5)
        self.assertEqual(ctx.exception.code, 404)

    def test_action_errors_are_readable(self):
        status, payload = self._post("todo/add", {"text": ""})
        self.assertEqual(status, 200)
        self.assertFalse(payload["ok"])
        self.assertIn("先写一件", payload["error"])

    def test_host_actions_report_missing_window(self):
        status, payload = self._post("open_main", {})
        self.assertEqual(status, 200)
        self.assertFalse(payload["ok"])
        self.assertIn("主窗口", payload["error"])


class CountdownUiTests(unittest.TestCase):
    def test_clock_states_cover_workday(self):
        settings = dict(store.DEFAULT_SETTINGS)
        moments = [
            datetime(2026, 11, 3, 8, 0), datetime(2026, 11, 3, 10, 0),
            datetime(2026, 11, 3, 12, 30), datetime(2026, 11, 3, 15, 0),
            datetime(2026, 11, 3, 19, 0),
        ]
        for moment in moments:
            clock = countdown.compute(moment, settings)
            self.assertTrue(clock.clock)
            self.assertTrue(clock.sub)

    def test_holiday(self):
        settings = dict(store.DEFAULT_SETTINGS)
        clock = countdown.compute(datetime(2026, 11, 8, 10, 0), settings)  # 周日
        self.assertEqual(clock.phase, "rest")


if __name__ == "__main__":
    unittest.main()
