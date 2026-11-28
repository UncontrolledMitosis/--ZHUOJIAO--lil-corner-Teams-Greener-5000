"""界面冒烟测试：真的把窗口建起来，点一遍主要流程。

运行：python -m unittest tests.test_ui_smoke -v
会短暂弹出小窗口，属于正常现象。
"""
from __future__ import annotations

import os
import shutil
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import farm as farm_core  # noqa: E402
from core import pet as pet_core  # noqa: E402
from core import single  # noqa: E402

import app as app_module  # noqa: E402


class UiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = ROOT / "tests" / "_tmp_ui"
        shutil.rmtree(cls.tmp, ignore_errors=True)
        cls.tmp.mkdir(parents=True)
        cls.old_home = os.environ.get("ZHUOJIAO_HOME")
        os.environ["ZHUOJIAO_HOME"] = str(cls.tmp)
        cls.guard = single.SingleInstance(cls.tmp / "instance")
        if not cls.guard.acquire():
            raise RuntimeError("测试用的单实例锁没有拿到")
        cls.app = app_module.App(cls.guard, mode="compact")
        cls.app.update()
        cls.app.set_mode("full")
        cls.app.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.app.on_close()
        except Exception:
            pass
        if cls.old_home is None:
            os.environ.pop("ZHUOJIAO_HOME", None)
        else:
            os.environ["ZHUOJIAO_HOME"] = cls.old_home
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_tabs_open(self):
        for key in ("overview", "notes", "todos", "farm", "fishing", "settings"):
            self.app.show_tab(key)
            self.app.update()
            self.assertIn(key, self.app._tabs)
            self.assertTrue(self.app._tabs[key].winfo_exists())
        overview = self.app._tabs["overview"]
        self.assertTrue(overview._quote_label.cget("text"))
        fishing = self.app._tabs["fishing"]
        self.assertIn("今日", fishing.today_label.cget("text"))

    def test_02_todo_flow(self):
        tab = self.app._tabs["todos"]
        before = len(self.app.store.todos)
        tab.entry.set_value("写周报")
        tab.due.set_value("周五")
        tab.remind_date.set_value("明天")
        tab.remind_time.set_value("14:30")
        tab.add_todo()
        self.app.update()
        self.assertEqual(len(self.app.store.todos), before + 1)
        todo = self.app.store.todos[-1]
        self.assertEqual(todo["text"], "写周报")
        self.assertIsNotNone(todo["due"])
        self.assertTrue(todo["remind_at"].endswith("14:30"))
        self.assertFalse(todo["reminded"])
        coins_before = self.app.store.farm["coins"]
        tab.toggle(todo)
        self.app.update()
        self.assertTrue(todo["done"])
        self.assertGreater(self.app.store.farm["coins"], coins_before)
        tab.delete(todo)
        self.app.update()
        self.assertEqual(len(self.app.store.todos), before)

    def test_03_note_flow(self):
        tab = self.app._tabs["notes"]
        tab.new_note()
        self.app.update()
        tab.title_var.set("测试标题")
        tab.text.configure(state="normal")
        tab.text.insert("1.0", "今天的正文")
        self.app.update()
        tab.save_current(immediate=True)
        note = [n for n in self.app.store.notes if n["id"] == tab.current_id][0]
        self.assertEqual(note["title"], "测试标题")
        self.assertIn("正文", note["body"])
        tab.set_color("blue")
        self.app.update()
        self.assertEqual(note["color"], "blue")
        tab.set_color("purple")
        self.app.update()
        self.assertEqual(note["color"], "purple")

    def test_04_farm_and_shop(self):
        tab = self.app._tabs["farm"]
        farm = self.app.store.farm
        farm["coins"] = 500
        farm["seeds"]["carrot"] = 3
        tab.refresh()
        self.app.update()

        tab._plant(0, "carrot")
        self.app.update()
        self.assertEqual(farm["plots"][0]["crop"], "carrot")
        self.assertEqual(farm["seeds"]["carrot"], 2)

        farm["plots"][0]["ready"] = time.time() - 1
        tab._on_plot(0)
        self.app.update()
        if farm.get("showcase"):
            farm["showcase"].clear()
        farm["inventory"]["carrot"] = 1
        self.assertIsNone(farm["plots"][0])

        coins_before = farm["coins"]
        tab.sell("carrot")
        self.app.update()
        self.assertGreater(farm["coins"], coins_before)
        self.assertNotIn("carrot", farm["inventory"])

        farm["seeds"] = {"carrot": 2}
        tab.plant_all()
        self.app.update()
        self.assertEqual(farm["plots"][0]["crop"], "carrot")
        self.assertEqual(farm["seeds"].get("carrot", 0), 0)

        seeds_before = farm["seeds"].get("carrot", 0)
        tab.open_shop("seeds")
        self.app.update()
        panel = self.app._shop_panel
        self.assertIsNotNone(panel)
        panel.qty_segment.select(1, notify=True)
        self.app.update()
        panel._buy_seed("carrot")
        self.app.update()
        self.assertEqual(farm["seeds"].get("carrot", 0), seeds_before + 5)

        panel.segment.select(1, notify=True)
        self.app.update()
        self.assertFalse(panel.qty_bar.winfo_ismapped())
        panel.segment.select(0, notify=True)
        self.app.update()
        self.assertTrue(panel.qty_bar.winfo_ismapped())

        panel.close()
        self.app.update()
        self.assertIsNone(self.app._shop_panel)

    def test_05_pet(self):
        self.app.show_pet()
        self.app.update()
        pet = self.app.store.pet
        pet["mood"] = 40
        window = self.app.pet_window
        self.assertIsNotNone(window)
        window._draw(time.time(), 0.12)
        window._pat()
        self.app.update()
        self.assertGreater(pet["mood"], 40)
        self.app.store.farm["inventory"]["carrot"] = 2
        window._feed_crop("carrot")
        self.app.update()
        self.assertEqual(self.app.store.farm["inventory"].get("carrot"), 1)
        window.hide()
        self.app.update()
        self.assertFalse(window.visible)

    def test_06_settings(self):
        tab = self.app._tabs["settings"]
        tab.entry_morning_start.set_value("08:30")
        tab.entry_morning_end.set_value("11:50")
        tab.entry_lunch_start.set_value("11:50")
        tab.entry_lunch_end.set_value("13:10")
        tab.entry_afternoon_start.set_value("13:10")
        tab.entry_afternoon_end.set_value("17:30")
        tab._apply_times()
        self.app.update()
        self.assertEqual(self.app.settings["morning_start"], "08:30")
        self.assertEqual(self.app.settings["morning_end"], "11:50")
        self.assertEqual(self.app.settings["lunch_start"], "11:50")
        self.assertEqual(self.app.settings["afternoon_start"], "13:10")
        self.assertEqual(self.app.settings["afternoon_end"], "17:30")

        workdays = list(self.app.settings["workdays"])
        tab._toggle_day(6)
        self.assertNotEqual(workdays, self.app.settings["workdays"])
        tab._toggle_day(6)

        tab.entry_morning_start.set_value("09:00")
        tab.entry_morning_end.set_value("12:00")
        tab.entry_lunch_start.set_value("12:00")
        tab.entry_lunch_end.set_value("13:30")
        tab.entry_afternoon_start.set_value("13:30")
        tab.entry_afternoon_end.set_value("18:00")
        tab._apply_times()
        self.app.update()

    def test_07_modes_and_hide(self):
        self.app.set_mode("compact")
        self.app.update()
        self.assertEqual(self.app._mode, "compact")
        self.app.set_mode("full")
        self.app.update()
        self.assertEqual(self.app._mode, "full")

        farm = self.app._tabs["farm"]
        farm.open_shop("seeds")
        self.app.update()
        self.assertIsNotNone(self.app._shop_panel)
        self.app.show_tab("notes")
        self.app.update()
        self.assertIsNone(self.app._shop_panel)

        self.app.hide_all()
        self.app.update()
        self.assertTrue(self.app._hidden)

        self.app.show_all()
        self.app.update()
        self.assertFalse(self.app._hidden)

    def test_08_pet_menu(self):
        self.app.show_pet()
        self.app.update()
        window = self.app.pet_window
        self.app.store.farm["inventory"]["carrot"] = 2
        window._menu(SimpleNamespace(x_root=window.winfo_rootx() + 20,
                                     y_root=window.winfo_rooty() + 80))
        self.app.update()
        menu = window._context_menu
        self.assertIsNotNone(menu)
        self.assertTrue(menu.winfo_exists())
        self.assertIsNone(menu.grab_current())
        self.assertGreater(len(menu._card.winfo_children()), 3)

        window._show_food()
        self.app.update()
        menu = window._context_menu
        self.assertIsNotNone(menu)
        self.assertTrue(menu.winfo_exists())
        window._show_main()
        self.app.update()
        menu = window._context_menu
        self.assertIsNotNone(menu)
        self.assertTrue(menu.winfo_exists())
        menu.close()
        self.app.update()
        self.assertFalse(menu.winfo_exists())
        window.hide()
        self.app.update()

    def test_09_persistence(self):
        self.app.save_now()
        from core import store as store_mod

        reloaded = store_mod.Store(self.app.store.path)
        self.assertEqual(reloaded.settings["morning_start"], "09:00")
        self.assertGreaterEqual(len(reloaded.data["notes"]), 2)

        log = self.app.store.path.parent / "error.log"
        if log.exists():
            content = log.read_text(encoding="utf-8", errors="replace")
            self.assertEqual(content.strip(), "", f"运行过程中有异常：\n{content}")


if __name__ == "__main__":
    unittest.main()
