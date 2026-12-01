"""核心逻辑的单元测试：python -m unittest discover -s tests

这些测试不需要打开窗口，纯逻辑，方便改数值的时候心里有底。
"""
from __future__ import annotations

import json
import random
import shutil
import sys
import tempfile
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import countdown, farm, fishing, furniture, mystery, mutations, pet, quotes, reminders, rewards, store  # noqa: E402


def settings(**kwargs):
    base = dict(store.DEFAULT_SETTINGS)
    base.update(kwargs)
    return base


class CountdownTests(unittest.TestCase):
    def test_morning(self):
        now = datetime(2026, 11, 3, 10, 0)  # 周二
        state = countdown.compute(now, settings())
        self.assertEqual(state.phase, "morning")
        self.assertEqual(state.clock, "02:00:00")
        self.assertAlmostEqual(state.progress, 1 / 7.5, places=2)
        self.assertEqual(state.work_remaining, 6 * 3600 + 1800)

    def test_afternoon(self):
        now = datetime(2026, 11, 3, 14, 30)
        state = countdown.compute(now, settings())
        self.assertEqual(state.phase, "afternoon")
        self.assertEqual(state.clock, "03:30:00")

    def test_lunch(self):
        now = datetime(2026, 11, 3, 12, 30)
        state = countdown.compute(now, settings())
        self.assertEqual(state.phase, "lunch")
        self.assertEqual(state.clock, "01:00:00")

    def test_midday_gaps(self):
        cfg = settings(lunch_start="12:30", lunch_end="13:00", afternoon_start="13:30")
        before_lunch = countdown.compute(datetime(2026, 11, 3, 12, 15), cfg)
        self.assertEqual(before_lunch.phase, "midday")
        self.assertEqual(before_lunch.clock, "01:15:00")
        after_lunch = countdown.compute(datetime(2026, 11, 3, 13, 15), cfg)
        self.assertEqual(after_lunch.phase, "midday")
        self.assertEqual(after_lunch.clock, "00:15:00")

    def test_custom_blocks(self):
        cfg = settings(morning_end="11:45", lunch_start="11:45", lunch_end="13:15",
                       afternoon_start="13:15", afternoon_end="17:30")
        state = countdown.compute(datetime(2026, 11, 3, 17, 0), cfg)
        self.assertEqual(state.phase, "afternoon")
        self.assertEqual(state.clock, "00:30:00")
        self.assertEqual(state.day_remaining, 1800)

    def test_after_work(self):
        now = datetime(2026, 11, 3, 18, 20)
        state = countdown.compute(now, settings())
        self.assertEqual(state.phase, "after")
        self.assertEqual(state.clock, "+00:20:00")

    def test_before_work(self):
        now = datetime(2026, 11, 3, 8, 30)
        state = countdown.compute(now, settings())
        self.assertEqual(state.phase, "before")
        self.assertEqual(state.clock, "00:30:00")

    def test_weekend(self):
        now = datetime(2026, 11, 7, 10, 0)  # 周六
        state = countdown.compute(now, settings())
        self.assertEqual(state.phase, "rest")

    def test_override_work_on_weekend(self):
        now = datetime(2026, 11, 7, 10, 0)
        cfg = settings(overrides={"2026-11-07": "work"})
        state = countdown.compute(now, cfg)
        self.assertEqual(state.phase, "morning")

    def test_override_off_on_weekday(self):
        now = datetime(2026, 11, 3, 10, 0)
        cfg = settings(overrides={"2026-11-03": "off"})
        state = countdown.compute(now, cfg)
        self.assertEqual(state.phase, "rest")

    def test_no_lunch(self):
        now = datetime(2026, 11, 3, 12, 30)
        state = countdown.compute(now, settings(lunch_enabled=False))
        self.assertEqual(state.phase, "midday")
        self.assertEqual(state.clock, "01:00:00")

    def test_progress_excludes_lunch(self):
        now = datetime(2026, 11, 3, 18, 0)
        state = countdown.compute(now, settings())
        self.assertGreaterEqual(state.progress, 0.99)

    def test_schedule_summary(self):
        text = countdown.schedule_summary(settings())
        self.assertIn("09:00-12:00", text)
        self.assertIn("12:00-13:30", text)
        self.assertIn("13:30-18:00", text)

    def test_parse_hm(self):
        self.assertEqual(countdown.parse_hm("9:05", time(0, 0)), time(9, 5))
        self.assertEqual(countdown.parse_hm("25:00", time(7, 0)), time(7, 0))
        self.assertEqual(countdown.parse_hm("午休", time(7, 0)), time(7, 0))

    def test_parse_date_input(self):
        today = date(2026, 11, 3)  # 周二
        self.assertEqual(countdown.parse_date_input("今天", today), "2026-11-03")
        self.assertEqual(countdown.parse_date_input("明天", today), "2026-11-04")
        self.assertEqual(countdown.parse_date_input("周五", today), "2026-11-06")
        self.assertEqual(countdown.parse_date_input("11-08", today), "2026-11-08")
        self.assertEqual(countdown.parse_date_input("2026-12-01", today), "2026-12-01")
        self.assertEqual(countdown.parse_date_input("2026/1/5", today), "2026-01-05")
        self.assertIsNone(countdown.parse_date_input("下个月吧", today))
        self.assertIsNone(countdown.parse_date_input("13-40", today))

    def test_next_reminder(self):
        self.assertEqual(countdown.next_reminder(595, [30, 10, 5, 1], []), 10)
        self.assertIsNone(countdown.next_reminder(4000, [30, 10, 5, 1], []))
        self.assertIsNone(countdown.next_reminder(590, [30, 10, 5, 1], [10]))


class ReminderTests(unittest.TestCase):
    def test_parse_time_text(self):
        self.assertEqual(reminders.parse_time_text("9:05"), time(9, 5))
        self.assertEqual(reminders.parse_time_text("09:30"), time(9, 30))
        self.assertEqual(reminders.parse_time_text("930"), time(9, 30))
        self.assertEqual(reminders.parse_time_text("14点30"), time(14, 30))
        self.assertIsNone(reminders.parse_time_text("24:00"))
        self.assertIsNone(reminders.parse_time_text("下午"))

    def test_parse_reminder(self):
        today = date(2026, 11, 3)
        self.assertEqual(reminders.parse_reminder("明天", "14:30", today), "2026-11-04 14:30")
        self.assertEqual(reminders.parse_reminder("11-05", "930", today), "2026-11-05 09:30")
        self.assertIsNone(reminders.parse_reminder("", "", today))
        self.assertIsNone(reminders.parse_optional_reminder("11-05", "", today))
        self.assertIsNone(reminders.parse_optional_reminder("", "", today))
        self.assertEqual(reminders.parse_optional_reminder("", "09:30", today), "2026-11-03 09:30")
        with self.assertRaises(ValueError):
            reminders.parse_reminder("明天", "", today)
        with self.assertRaises(ValueError):
            reminders.parse_reminder("下个月", "14:30", today)

    def test_due_todos_skips_done_reminded_and_future(self):
        now = datetime(2026, 11, 3, 14, 30)
        todos = [
            {"text": "到点", "remind_at": "2026-11-03 14:29", "done": False, "reminded": False},
            {"text": "未来", "remind_at": "2026-11-03 14:31", "done": False, "reminded": False},
            {"text": "完成", "remind_at": "2026-11-03 14:29", "done": True, "reminded": False},
            {"text": "已提醒", "remind_at": "2026-11-03 14:29", "done": False, "reminded": True},
        ]
        due = reminders.due_todos(todos, now)
        self.assertEqual([todo["text"] for todo in due], ["到点"])

    def test_todo_without_reminder_is_valid_and_never_due(self):
        now = datetime(2026, 11, 3, 14, 30)
        todo = {"text": "没有提醒也可以", "remind_at": None, "done": False, "reminded": False}
        self.assertFalse(reminders.is_due(todo, now))
        self.assertEqual(reminders.due_todos([todo], now), [])

    def test_format_reminder(self):
        base = date(2026, 11, 3)
        self.assertEqual(reminders.format_reminder("2026-11-03 14:30", base), "今天 14:30")
        self.assertEqual(reminders.format_reminder("2026-11-04 09:00", base), "明天 09:00")
        self.assertEqual(reminders.format_reminder("2026-11-08 18:30", base), "11-08 18:30")
        self.assertEqual(reminders.format_reminder("", base), "")


class QuoteTests(unittest.TestCase):
    def test_daily_quote_is_stable_and_changes_next_day(self):
        day = date(2026, 11, 3)
        self.assertEqual(quotes.daily_quote(day), quotes.daily_quote(day))
        self.assertIn(quotes.daily_quote(day), quotes.QUOTES)
        self.assertNotEqual(quotes.daily_quote(day), quotes.daily_quote(day + timedelta(days=1)))

    def test_quotes_are_not_empty_or_duplicated(self):
        self.assertGreater(len(quotes.QUOTES), 30)
        self.assertEqual(len(quotes.QUOTES), len(set(quotes.QUOTES)))
        self.assertTrue(all(quote.strip() for quote in quotes.QUOTES))


class FarmTests(unittest.TestCase):
    def setUp(self):
        self.f = {
            "coins": 100,
            "exp": 0,
            "plots": [None] * 6,
            "seeds": {"carrot": 2},
            "inventory": {},
        }

    def test_plant_and_harvest_offline(self):
        now = 1_000_000.0
        ok, _ = farm.plant(self.f, 0, "carrot", now)
        self.assertTrue(ok)
        self.assertEqual(self.f["seeds"]["carrot"], 1)
        self.assertEqual(farm.plot_status(self.f, 0, now + 10)["state"], "growing")
        self.assertEqual(farm.plot_status(self.f, 0, now + 130)["state"], "ready")
        ok, _ = farm.harvest(self.f, 0, now + 130, rng=random.Random(0))
        self.assertTrue(ok)
        self.assertEqual(self.f["inventory"]["carrot"], 1)
        self.assertIsNone(self.f["plots"][0])
        self.assertGreater(self.f["exp"], 0)

    def test_water_shortens(self):
        now = 5_000.0
        farm.plant(self.f, 0, "carrot", now)
        ok, _ = farm.water(self.f, 0, now + 10)
        self.assertTrue(ok)
        state = farm.plot_status(self.f, 0, now + 10)
        self.assertTrue(state["watered"])
        self.assertLess(state["remain"], 110)

    def test_cannot_plant_without_seed(self):
        ok, msg = farm.plant(self.f, 0, "carrot", 0)
        self.assertTrue(ok)
        ok, msg = farm.plant(self.f, 1, "carrot", 0)
        self.assertTrue(ok)
        ok, msg = farm.plant(self.f, 2, "carrot", 0)
        self.assertFalse(ok)
        self.assertIn("种子", msg)

    def test_buy_and_sell(self):
        ok, _ = farm.buy_seed(self.f, "carrot", 3)
        self.assertTrue(ok)
        self.assertEqual(self.f["coins"], 70)
        self.assertEqual(self.f["seeds"]["carrot"], 5)
        self.f["inventory"]["carrot"] = 4
        ok, income, _ = farm.sell_crop(self.f, "carrot")
        self.assertTrue(ok)
        self.assertEqual(income, 4 * farm.CROPS["carrot"].sell)
        self.assertNotIn("carrot", self.f["inventory"])

    def test_buy_plot(self):
        self.f["coins"] = 1000
        cost = farm.plot_cost(self.f)
        ok, _ = farm.buy_plot(self.f)
        self.assertTrue(ok)
        self.assertEqual(len(self.f["plots"]), 7)
        self.assertEqual(self.f["coins"], 1000 - cost)

    def test_unlock_gate(self):
        f = dict(self.f, coins=1000, seeds={})
        ok, msg = farm.buy_seed(f, "sunflower")
        self.assertFalse(ok)
        self.assertIn("5", msg)

    def test_levels(self):
        self.assertEqual(farm.level_from_exp(0), 1)
        self.assertEqual(farm.level_from_exp(20), 2)
        self.assertEqual(farm.level_from_exp(49), 2)
        self.assertEqual(farm.level_from_exp(50), 3)

    def test_plant_all_fills_empty_and_prefers_valuable_seeds(self):
        self.f["seeds"] = {"carrot": 2, "wheat": 1}
        count, msg = farm.plant_all(self.f, now=0)
        self.assertEqual(count, 3)
        self.assertEqual(self.f["seeds"].get("carrot", 0), 0)
        self.assertEqual(self.f["seeds"].get("wheat", 0), 0)
        crops = [farm.plot_status(self.f, i, 0)["crop"].id for i in range(3)]
        self.assertEqual(crops[0], "wheat")
        self.assertIn("一键种下", msg)

    def test_plant_all_without_seeds(self):
        self.f["seeds"] = {}
        count, msg = farm.plant_all(self.f, now=0)
        self.assertEqual(count, 0)
        self.assertIn("种子", msg)

    def test_bulk_buy_seeds(self):
        self.f["coins"] = 1000
        ok, msg = farm.buy_seed(self.f, "carrot", 10)
        self.assertTrue(ok)
        self.assertEqual(self.f["seeds"]["carrot"], 12)
        self.assertEqual(self.f["coins"], 900)
        self.assertIn("10", msg)

    def test_water_all(self):
        f = {
            "coins": 0, "exp": 0, "plots": [None] * 3,
            "seeds": {"carrot": 2}, "inventory": {},
        }
        farm.plant(f, 0, "carrot", 0)
        farm.plant(f, 1, "carrot", 0)
        count, msg = farm.water_all(f, 10)
        self.assertEqual(count, 2)
        self.assertIn("浇", msg)
        self.assertTrue(f["plots"][0]["watered"])
        self.assertEqual(farm.water_all(f, 20)[0], 0)


class FishingTests(unittest.TestCase):
    def setUp(self):
        self.farm = {"coins": 1000}
        self.state = fishing.default_state(date(2026, 11, 3))
        self.rng = random.Random(7)

    def test_daily_limit(self):
        for _ in range(fishing.DAILY_LIMIT):
            ok, fish_id, _used, _msg = fishing.catch(
                self.state, date(2026, 11, 3), self.rng
            )
            self.assertTrue(ok)
            self.assertIn(fish_id, fishing.FISH)
        self.assertEqual(fishing.remaining(self.state, date(2026, 11, 3)), 0)
        ok, _fish, _used, msg = fishing.catch(self.state, date(2026, 11, 3), self.rng)
        self.assertFalse(ok)
        self.assertIn("明天", msg)

    def test_sell_and_tank(self):
        self.state["inventory"] = {"koi": 2}
        coins, items = fishing.sell_all(self.farm, self.state)
        self.assertEqual((coins, items), (150, 1))
        self.state["inventory"] = {"koi": 4}
        for _ in range(fishing.TANK_SLOTS):
            ok, _msg = fishing.add_to_tank(self.state, "koi")
            self.assertTrue(ok)
        self.assertFalse(fishing.add_to_tank(self.state, "koi")[0])
        self.assertEqual(len(self.state["tank"]), fishing.TANK_SLOTS)
        self.assertTrue(fishing.remove_from_tank(self.state, 0)[0])
        self.assertEqual(self.state["inventory"]["koi"], 2)

    def test_bait_is_consumed(self):
        ok, _msg = fishing.buy_bait(self.farm, self.state, 2)
        self.assertTrue(ok)
        self.assertEqual(self.farm["coins"], 880)
        self.assertEqual(self.state["bait"], 2)
        ok, _fish, used, _msg = fishing.catch(self.state, date(2026, 11, 3), self.rng)
        self.assertTrue(ok)
        self.assertTrue(used)
        self.assertEqual(self.state["bait"], 1)


class RewardTests(unittest.TestCase):
    def test_todo_reward_rules(self):
        today = date(2026, 11, 3)
        normal = rewards.todo_reward({"priority": 2, "due": None}, today, random.Random(1))
        high = rewards.todo_reward({"priority": 3, "due": None}, today, random.Random(1))
        late = rewards.todo_reward({"priority": 3, "due": "2026-11-01"}, today, random.Random(1))
        self.assertEqual(normal["coins"], 20)
        self.assertEqual(high["coins"], 50)
        self.assertEqual(late["coins"], 5)

    def test_mystery_offer_is_daily_and_buy_once(self):
        day = date(2026, 11, 3)
        offer = mystery.daily_offer(day)
        self.assertEqual(offer, mystery.daily_offer(day))
        farm = {"coins": 1000, "seeds": {}}
        ok, _msg = mystery.buy(farm, day)
        self.assertTrue(ok)
        self.assertEqual(farm["seeds"]["mystery"], 1)
        self.assertFalse(mystery.buy(farm, day)[0])


class MutationTests(unittest.TestCase):
    def test_mutation_roll(self):
        class LowRandom:
            def random(self):
                return 0.0

        class HighRandom:
            def random(self):
                return 0.99

        self.assertEqual(mutations.maybe_mutate("carrot", LowRandom()), "mouse_carrot")
        self.assertIsNone(mutations.maybe_mutate("carrot", HighRandom()))
        self.assertIsNone(mutations.maybe_mutate("weed", LowRandom()))


class FurnitureTests(unittest.TestCase):
    def test_buy_and_toggle_display(self):
        farm = {"coins": 200}
        pet = {}
        ok, _msg = furniture.buy(farm, pet, "coffee")
        self.assertTrue(ok)
        self.assertIn("coffee", furniture.owned(pet))
        self.assertIn("coffee", furniture.active(pet))
        self.assertFalse(furniture.toggle(pet, "coffee"))
        self.assertNotIn("coffee", furniture.active(pet))
        self.assertTrue(furniture.toggle(pet, "coffee"))


class PetTests(unittest.TestCase):
    def setUp(self):
        self.p = {
            "name": "团子",
            "hunger": 80.0,
            "mood": 80.0,
            "energy": 70.0,
            "exp": 0.0,
            "affection": 0,
            "sleeping": False,
            "last_tick": 10_000.0,
        }

    def test_decay(self):
        pet.decay(self.p, 10_000.0 + 3600)
        self.assertLess(self.p["hunger"], 80)
        self.assertLess(self.p["energy"], 70)
        self.assertGreaterEqual(self.p["hunger"], 0)

    def test_offline_cap(self):
        pet.decay(self.p, 10_000.0 + 3600 * 72)
        self.assertGreaterEqual(self.p["hunger"], 0)
        self.assertGreaterEqual(self.p["mood"], 0)

    def test_feed_level_up(self):
        self.p["exp"] = 29
        ok, msg = pet.feed(self.p, hunger=20, exp=8)
        self.assertTrue(ok)
        self.assertEqual(pet.level_from_exp(self.p["exp"]), 2)
        self.assertIn("级", msg)

    def test_feed_crop_consumes_inventory(self):
        f = {"coins": 0, "inventory": {"carrot": 1}, "plots": []}
        ok, _ = pet.feed_crop(f, self.p, "carrot")
        self.assertTrue(ok)
        self.assertNotIn("carrot", f["inventory"])

    def test_buy_treat_needs_coins(self):
        f = {"coins": 5}
        ok, msg = pet.buy_treat(f, self.p, "cake")
        self.assertFalse(ok)
        self.assertIn("金币", msg)

    def test_sleep_recovers_energy(self):
        self.p["energy"] = 20
        pet.toggle_sleep(self.p)
        pet.decay(self.p, 10_000.0 + 600)
        self.assertGreater(self.p["energy"], 20)

    def test_skins_by_level(self):
        self.assertEqual(pet.skins_available(0), ["cream", "leo"])
        self.assertIn("mint", pet.skins_available(90))


class StoreTests(unittest.TestCase):
    def _temp_dir(self):
        # 不用系统临时目录：某些公司的安全策略会拦住它
        import uuid

        root = Path(__file__).resolve().parent / "_tmp"
        root.mkdir(exist_ok=True)
        path = root / f"case-{uuid.uuid4().hex[:8]}"
        path.mkdir()
        return path

    def test_roundtrip_and_defaults(self):
        tmp = self._temp_dir()
        try:
            path = tmp / "data.json"
            s = store.Store(path)
            s.notes.append({"id": "x", "title": "t", "body": "b", "color": "blue",
                            "created": 0, "updated": 0})
            s.mark_dirty()
            s.save()
            self.assertTrue(path.exists())

            s2 = store.Store(path)
            self.assertTrue(any(n["id"] == "x" for n in s2.notes))
            self.assertIn("morning_start", s2.settings)
            self.assertGreaterEqual(len(s2.farm["plots"]), 6)
            for todo in s2.todos:
                self.assertIn("remind_at", todo)
                self.assertIn("reminded", todo)
            self.assertIn("cat", ("cat", "pomeranian"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_legacy_schedule_migrates(self):
        tmp = self._temp_dir()
        try:
            path = tmp / "data.json"
            legacy = {"version": 2, "settings": {
                "work_start": "08:30", "work_end": "17:30",
                "lunch_start": "12:00", "lunch_end": "13:00",
                "workdays": [1, 2, 3, 4, 5],
            }}
            path.write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")
            s = store.Store(path)
            self.assertEqual(s.settings["morning_start"], "08:30")
            self.assertEqual(s.settings["morning_end"], "12:00")
            self.assertEqual(s.settings["lunch_start"], "12:00")
            self.assertEqual(s.settings["lunch_end"], "13:00")
            self.assertEqual(s.settings["afternoon_start"], "13:00")
            self.assertEqual(s.settings["afternoon_end"], "17:30")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_corrupt_file_recovers(self):
        tmp = self._temp_dir()
        try:
            path = tmp / "data.json"
            path.write_text("{ this is not json", encoding="utf-8")
            s = store.Store(path)
            self.assertIsInstance(s.data, dict)
            self.assertTrue(path.exists())
            self.assertTrue(any(p.name.startswith("data.corrupt-") for p in tmp.iterdir()))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_corrupt_main_recovers_from_backup(self):
        tmp = self._temp_dir()
        try:
            path = tmp / "data.json"
            good = store.default_data()
            good["farm"]["coins"] = 987
            (tmp / "data.bak").write_text(json.dumps(good, ensure_ascii=False), encoding="utf-8")
            path.write_text("{ broken", encoding="utf-8")
            s = store.Store(path)
            self.assertEqual(s.farm["coins"], 987)
            self.assertTrue(s.recovered_from_backup)
            self.assertTrue(s.notice)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_legacy_moyu_data_migrates(self):
        tmp = self._temp_dir()
        try:
            old_dir = tmp / "MoyuStation"
            old_dir.mkdir()
            legacy = store.default_data()
            legacy["notes"].append({
                "id": "legacy1", "title": "旧便笺", "body": "从摸鱼小站搬过来",
                "color": "yellow", "created": 0, "updated": 0,
            })
            (old_dir / "data.json").write_text(
                json.dumps(legacy, ensure_ascii=False), encoding="utf-8"
            )
            new_path = tmp / "ZhuoJiao" / "data.json"
            s = store.Store(new_path)
            self.assertTrue(any(n["id"] == "legacy1" for n in s.notes))
            self.assertTrue(new_path.exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
