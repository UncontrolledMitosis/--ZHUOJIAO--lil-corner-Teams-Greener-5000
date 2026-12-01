"""鱼塘页：抛竿、咬钩、收竿的小游戏，以及鱼篓、卖鱼、鱼饵和鱼缸。"""
from __future__ import annotations

import random
import time
from pathlib import Path

import tkinter as tk

from core import fishing, theme, widgets


class FishingTab(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=theme.BG)
        self.app = app
        self.store = app.store
        self._waiting = False
        self._biting = False
        self._deadline = 0.0
        self._bite_job = None
        self._miss_job = None
        self._anim_job = None
        self._pond_fish = []
        self._fish_phase = 0.0
        self._scatter_until = 0.0
        self._crab_items = []
        self._crab_x = 0.0
        self._crab_active = False
        self._crab_next = time.time() + random.randint(180, 300)
        self._build()
        self.refresh()

    # ------------------------------------------------------------ 结构
    def _build(self):
        top = widgets.Card(self, padding=14)
        top.pack(fill="x")
        head = tk.Frame(top.body, bg=theme.CARD)
        head.pack(fill="x")
        self._fish_icon = None
        try:
            suffix = "_light" if sum(int(theme.TEXT[i:i + 2], 16) for i in (1, 3, 5)) > 400 else ""
            self._fish_icon = tk.PhotoImage(file=str(Path(__file__).resolve().parent.parent / "assets" / f"fish_icon{suffix}_24.png"))
            tk.Label(head, image=self._fish_icon, bg=theme.CARD).pack(side="left", padx=(0, 8))
        except Exception:
            pass
        tk.Label(head, text="鱼塘", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.f(13, "bold")).pack(side="left")
        tk.Label(head, text="抛竿后等浮漂下沉，点「收竿」把鱼拉上来",
                 bg=theme.CARD, fg=theme.MUTED, font=theme.f(8)).pack(side="left", padx=(10, 0))
        self.coin_label = tk.Label(head, text="", bg=theme.CARD, fg=theme.AMBER,
                                   font=theme.f(9, "bold"))
        self.coin_label.pack(side="right")

        stats = tk.Frame(top.body, bg=theme.CARD)
        stats.pack(fill="x", pady=(10, 0))
        self.today_label = tk.Label(stats, text="", bg=theme.CARD, fg=theme.TEXT_SUB,
                                    font=theme.f(8))
        self.today_label.pack(side="left")
        self.bait_label = tk.Label(stats, text="", bg=theme.CARD, fg=theme.TEXT_SUB,
                                   font=theme.f(8))
        self.bait_label.pack(side="left", padx=(14, 0))
        widgets.FlatButton(stats, f"买鱼饵 · {fishing.BAIT_PRICE}", kind="ghost", size=8,
                           padx=8, pady=3, command=self.buy_bait).pack(side="left", padx=(10, 0))
        self.cast_btn = widgets.FlatButton(stats, "抛竿", kind="primary", size=10,
                                           padx=18, pady=5, command=self.cast)
        self.cast_btn.pack(side="right")

        mid = tk.Frame(self, bg=theme.BG)
        mid.pack(fill="both", expand=True, pady=(12, 0))
        left = widgets.Card(mid, padding=10)
        left.pack(side="left", fill="both", expand=True)
        self.pond = tk.Canvas(left.body, width=theme.px(500), height=theme.px(300),
                              bg=theme.CARD, highlightthickness=0)
        self.pond.pack(fill="both", expand=True)
        self.status = tk.Label(left.body, text="", bg=theme.CARD, fg=theme.TEXT_SUB,
                               font=theme.f(9), anchor="w")
        self.status.pack(fill="x", pady=(8, 0))

        self.right = widgets.ScrollFrame(mid, bg=theme.BG)
        self.right.configure(width=theme.px(296))
        self.right.pack(side="right", fill="y", padx=(12, 0))
        self.right.pack_propagate(False)
        self.body = self.right.inner

    # ------------------------------------------------------------ 刷新
    def on_show(self):
        self.refresh()

    def on_hide(self):
        if self._anim_job is not None:
            try:
                self.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None

    def refresh(self):
        fish = self.store.fish
        self.coin_label.configure(text=f"金币 {self.store.farm.get('coins', 0)}")
        left = fishing.remaining(fish)
        self.today_label.configure(text=f"今日 {fishing.DAILY_LIMIT - left}/{fishing.DAILY_LIMIT} 条 · 还能钓 {left} 条")
        self.bait_label.configure(text=f"鱼饵 ×{fish.get('bait', 0)}（有饵自动用）")
        self.cast_btn.set_enabled(left > 0)
        self._draw_pond()
        if not self._waiting and not self._biting:
            self.status.configure(
                text="水面很安静。点「抛竿」开始。" if left else "今天钓够了，明天再来吧。",
                fg=theme.TEXT_SUB,
            )
            self.cast_btn.set_text("抛竿")
        self._build_inventory()
        self._build_tank()

    def _build_inventory(self):
        for child in self.body.winfo_children():
            child.destroy()
        card = widgets.Card(self.body, padding=12)
        card.pack(fill="x")
        head = tk.Frame(card.body, bg=theme.CARD)
        head.pack(fill="x")
        widgets.heading(head, "鱼篓", "卖掉换金币", bg=theme.CARD).pack(side="left")
        widgets.FlatButton(head, "全部卖出", kind="ghost", size=8, padx=6, pady=2,
                           command=self.sell_all).pack(side="right")
        inventory = self.store.fish.get("inventory") or {}
        if not inventory:
            widgets.empty_hint(card.body, "还没有鱼，去塘边试试手气。", bg=theme.CARD).pack(
                anchor="w", pady=(8, 2))
            return
        for fish_id in fishing.FISH_ORDER:
            count = inventory.get(fish_id, 0)
            if count <= 0:
                continue
            fish = fishing.FISH[fish_id]
            row = tk.Frame(card.body, bg=theme.CARD_SOFT)
            row.pack(fill="x", pady=(6, 0))
            info = tk.Frame(row, bg=theme.CARD_SOFT)
            info.pack(side="left", fill="x", expand=True, padx=(8, 4), pady=5)
            tk.Label(info, text=f"{fish.name} ×{count}", bg=theme.CARD_SOFT, fg=theme.TEXT,
                     font=theme.f(9, "bold"), anchor="w").pack(fill="x")
            label, fg, bg = fishing.rarity_info(fish.rarity)
            tk.Label(info, text=f"{label} · {fish.price} 金币/条", bg=theme.CARD_SOFT, fg=fg,
                     font=theme.f(7), anchor="w").pack(fill="x")
            widgets.FlatButton(row, "放生", kind="ghost", size=8, padx=6, pady=3,
                               bg=theme.CARD_SOFT,
                               command=lambda fid=fish_id: self.release(fid)).pack(
                side="right", padx=(0, 4))
            widgets.FlatButton(row, "卖", kind="soft", size=8, padx=8, pady=3,
                               bg=theme.CARD_SOFT,
                               command=lambda fid=fish_id: self.sell(fid)).pack(
                side="right", padx=(0, 8))
        tk.Frame(card.body, bg=theme.BORDER_SOFT, height=1).pack(fill="x", pady=(8, 0))

    def _build_tank(self):
        card = widgets.Card(self.body, padding=12)
        card.pack(fill="x", pady=(10, 0))
        tank = self.store.fish.get("tank") or []
        head = tk.Frame(card.body, bg=theme.CARD)
        head.pack(fill="x")
        widgets.heading(head, "鱼缸", f"养 {len(tank)}/{fishing.TANK_SLOTS} 条喜欢的鱼",
                        bg=theme.CARD).pack(side="left")
        tank_canvas = tk.Canvas(card.body, width=theme.px(268), height=theme.px(64),
                                bg=theme.CARD, highlightthickness=0)
        tank_canvas.pack(fill="x", pady=(8, 2))
        self._draw_tank_fish(tank_canvas, tank)
        slots = tk.Frame(card.body, bg=theme.CARD)
        slots.pack(fill="x", pady=(8, 0))
        for index in range(fishing.TANK_SLOTS):
            slot = tk.Frame(slots, bg=theme.CARD_SOFT, highlightthickness=1,
                            highlightbackground=theme.BORDER_SOFT)
            slot.pack(side="left", fill="both", expand=True, padx=(0, 4))
            if index < len(tank):
                fish = fishing.FISH.get(tank[index])
                if fish:
                    label, fg, bg = fishing.rarity_info(fish.rarity)
                    tk.Label(slot, text="●", bg=theme.CARD_SOFT, fg=fish.color,
                             font=theme.f(10)).pack(pady=(8, 0))
                    tk.Label(slot, text=fish.name, bg=theme.CARD_SOFT, fg=theme.TEXT,
                             font=theme.f(8, "bold")).pack()
                    tk.Label(slot, text=label, bg=theme.CARD_SOFT, fg=fg,
                             font=theme.f(7)).pack()
                    widgets.FlatButton(slot, "取出", kind="ghost", size=7, padx=4, pady=1,
                                       bg=theme.CARD_SOFT,
                                       command=lambda i=index: self.remove_tank(i)).pack(pady=(2, 6))
            else:
                tk.Label(slot, text="＋\n空位", bg=theme.CARD_SOFT, fg=theme.MUTED,
                         font=theme.f(8), justify="center").pack(pady=18)
        if len(tank) < fishing.TANK_SLOTS:
            widgets.FlatButton(card.body, "放入一条鱼", kind="soft", size=8, padx=8, pady=3,
                               command=self._add_menu).pack(anchor="w", pady=(8, 0))

    # ------------------------------------------------------------ 画面
    def _draw_tank_fish(self, canvas, tank):
        theme.rounded_rect(canvas, 1, 1, 267, 63, 10, fill="#EAF7FB", outline="#CFE8F0")
        for x, y, r in ((228, 18, 3), (238, 30, 2), (218, 38, 2)):
            canvas.create_oval(x, y, x + r * 2, y + r * 2, outline="#9FD2E2")
        colors = [fishing.FISH[mid].color for mid in tank if mid in fishing.FISH]
        if colors:
            canvas.create_oval(46, 26, 98, 48, fill=colors[0], outline="")
            canvas.create_polygon(94, 37, 108, 28, 108, 46, fill=colors[0], outline="")
            canvas.create_oval(56, 32, 61, 37, fill=theme.WHITE, outline="")
            canvas.create_oval(57, 33, 59, 35, fill=theme.TEXT, outline="")
            if len(colors) > 1:
                canvas.create_oval(160, 30, 194, 44, fill=colors[1], outline="")
                canvas.create_polygon(191, 37, 202, 31, 202, 43, fill=colors[1], outline="")
                canvas.create_oval(166, 34, 169, 37, fill=theme.WHITE, outline="")
        else:
            canvas.create_text(134, 28, text="鱼缸空着，钓一条放进来吧", fill=theme.MUTED,
                               font=theme.f(7))
        if theme.SCALE != 1.0:
            canvas.scale("all", 0, 0, theme.SCALE, theme.SCALE)

    def _draw_pond(self):
        canvas = self.pond
        if self._anim_job is not None:
            try:
                self.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None
        canvas.delete("all")
        bands = ["#D8EFF5", "#C3E6F0", "#A9DAEA", "#8FCDE2", "#78C1D8"]
        for index, color in enumerate(bands):
            y1 = 12 + index * 52
            canvas.create_rectangle(8, y1, 492, y1 + 52, fill=color, outline="")
        canvas.create_rectangle(8, 268, 492, 292, fill="#7FAE5A", outline="")
        canvas.create_rectangle(8, 284, 492, 292, fill="#6A9A4A", outline="")
        for x, height in ((22, 36), (48, 62), (76, 28), (112, 48), (330, 40), (388, 68), (438, 32), (470, 52)):
            canvas.create_line(x, 290, x + 3, 290 - height, x + 9, 290,
                               fill="#3F7A45", width=3, smooth=True)
            canvas.create_line(x + 5, 290, x + 11, 290 - height + 8, x + 17, 290,
                               fill="#6AAE5E", width=2, smooth=True)
        for x, y, w in ((70, 60, 46), (210, 110, 58), (360, 46, 50), (140, 210, 64), (330, 200, 54)):
            canvas.create_oval(x, y, x + w, y + 14, outline="#FFFFFF", width=1)
            canvas.create_oval(x + w // 3, y + 3, x + w // 3 + 16, y + 9, outline="#FFFFFF")
        for x, y in ((60, 150), (410, 130), (230, 250)):
            canvas.create_oval(x, y, x + 34, y + 16, fill="#5E9C58", outline="")
            canvas.create_polygon(x + 30, y + 8, x + 44, y + 2, x + 40, y + 16,
                                  fill="#5E9C58", outline="")
        self._pond_fish = []
        for index, (x, y, color) in enumerate((
            (420, 96, "#E07A5F"), (300, 154, "#8C7BD8"), (180, 224, "#E0B84C")
        )):
            body = canvas.create_oval(x, y, x + 22, y + 10, fill=color, outline="")
            tail = canvas.create_polygon(x + 20, y + 5, x + 30, y, x + 30, y + 10,
                                         fill=color, outline="")
            self._pond_fish.append({"body": body, "tail": tail, "x": x,
                                    "speed": 0.9 + index * 0.55})
        self._crab_items = []
        self._crab_active = False
        if self._biting:
            canvas.create_oval(246, 118, 256, 138, fill="#E05A4F", outline="#FFFFFF", width=2)
            canvas.create_line(251, 138, 251, 162, fill="#FFFFFF", width=2)
            canvas.create_text(251, 96, text="！", fill=theme.RED, font=theme.f(18, "bold"))
        elif self._waiting:
            canvas.create_oval(246, 128, 256, 148, fill="#E05A4F", outline="#FFFFFF", width=2)
            canvas.create_line(251, 148, 251, 168, fill="#FFFFFF", width=2)
        if theme.SCALE != 1.0:
            canvas.scale("all", 0, 0, theme.SCALE, theme.SCALE)
            for fish in self._pond_fish:
                fish["x"] *= theme.SCALE
        self._animate_pond()

    def _animate_pond(self):
        if not self.winfo_exists():
            return
        scatter = time.time() < self._scatter_until
        for fish in self._pond_fish:
            step = fish["speed"] * (4.0 if scatter else 1.0) * theme.SCALE
            try:
                self.pond.move(fish["body"], -step, 0)
                self.pond.move(fish["tail"], -step, 0)
            except Exception:
                continue
            fish["x"] -= step
            if fish["x"] < 8 * theme.SCALE:
                back = 540 * theme.SCALE
                self.pond.move(fish["body"], back, 0)
                self.pond.move(fish["tail"], back, 0)
                fish["x"] += back
        if not self._crab_active and time.time() >= self._crab_next:
            self._spawn_crab()
        if self._crab_active:
            step = 1.1 * theme.SCALE
            for item in self._crab_items:
                try:
                    self.pond.move(item, step, 0)
                except Exception:
                    pass
            self._crab_x += step
            if self._crab_x > 480 * theme.SCALE:
                for item in self._crab_items:
                    try:
                        self.pond.delete(item)
                    except Exception:
                        pass
                self._crab_items = []
                self._crab_active = False
                self._crab_next = time.time() + random.randint(180, 300)
        self._fish_phase += 1
        self._anim_job = self.after(110, self._animate_pond)

    def _spawn_crab(self):
        x, y = 10 * theme.SCALE, 276 * theme.SCALE
        self._crab_x = x
        self._crab_active = True
        self._crab_items = [
            self.pond.create_oval(x, y, x + 20 * theme.SCALE, y + 11 * theme.SCALE,
                                  fill="#E05A4F", outline=""),
            self.pond.create_oval(x - 5 * theme.SCALE, y + 1 * theme.SCALE,
                                  x + 5 * theme.SCALE, y + 10 * theme.SCALE,
                                  fill="#E05A4F", outline=""),
            self.pond.create_oval(x + 15 * theme.SCALE, y + 1 * theme.SCALE,
                                  x + 25 * theme.SCALE, y + 10 * theme.SCALE,
                                  fill="#E05A4F", outline=""),
            self.pond.create_oval(x + 6 * theme.SCALE, y - 3 * theme.SCALE,
                                  x + 9 * theme.SCALE, y, fill=theme.TEXT, outline=""),
            self.pond.create_oval(x + 12 * theme.SCALE, y - 3 * theme.SCALE,
                                  x + 15 * theme.SCALE, y, fill=theme.TEXT, outline=""),
        ]

    # ------------------------------------------------------------ 钓鱼
    def cast(self):
        if self._biting:
            self.reel()
            return
        if self._waiting:
            self.app.toast("再等等，浮漂还没动", "info", 1600)
            return
        if fishing.remaining(self.store.fish) <= 0:
            self.app.toast("今天已经钓满 10 条了，明天再来", "warn", 3000)
            return
        self._waiting = True
        self.cast_btn.set_text("等鱼上钩…")
        self.status.configure(text="浮漂落进水里，安静等一会儿…", fg=theme.TEXT_SUB)
        self._draw_pond()
        self._bite_job = self.after(random.randint(900, 2000), self._bite)

    def _bite(self):
        if not self.winfo_exists() or not self._waiting:
            return
        self._waiting = False
        self._biting = True
        self._deadline = time.time() + 1.5
        self.cast_btn.set_text("收竿！")
        self.status.configure(text="咬钩了！快点「收竿」！", fg=theme.AMBER)
        self._draw_pond()
        self._miss_job = self.after(1500, self._miss)

    def reel(self):
        if not self._biting:
            if self._waiting:
                self.app.toast("还没咬钩，再等等", "info", 1500)
            return
        self._biting = False
        if time.time() > self._deadline:
            self._miss()
            return
        ok, fish_id, used_bait, msg = fishing.catch(self.store.fish)
        if not ok:
            self.status.configure(text=msg, fg=theme.RED)
            self.cast_btn.set_text("抛竿")
            self._draw_pond()
            return
        fish = fishing.FISH[fish_id]
        self.app.remember("first_fish", "第一次钓到鱼")
        label, fg, _bg = fishing.rarity_info(fish.rarity)
        self._scatter_until = time.time() + 0.7
        self.app.toast(msg, "ok", 3000)
        self.app.mark_dirty(300)
        self.refresh()
        self.status.configure(text=f"{msg}  {label} · 卖 {fish.price} 金币", fg=fg)
        self._draw_pond()

    def _miss(self):
        if not self._biting or not self.winfo_exists():
            return
        self._biting = False
        self.status.configure(text="鱼跑了…下次早点收竿。", fg=theme.RED)
        self.cast_btn.set_text("抛竿")
        self._draw_pond()

    # ------------------------------------------------------------ 买卖 / 鱼缸
    def buy_bait(self):
        ok, msg = fishing.buy_bait(self.store.farm, self.store.fish)
        self.app.toast(msg, "ok" if ok else "warn", 2500)
        if ok:
            self.app.mark_dirty(300)
            self.refresh()

    def sell(self, fish_id):
        ok, income, msg = fishing.sell_fish(self.store.farm, self.store.fish, fish_id)
        self.app.toast(msg, "ok" if ok else "warn", 2500)
        if ok:
            self.app.mark_dirty(300)
            self.refresh()

    def release(self, fish_id):
        ok, msg = fishing.release_fish(self.store.fish, fish_id)
        self.app.toast(msg, "ok" if ok else "warn", 3000)
        if ok:
            pet = self.store.pet
            pet["mood"] = min(100.0, float(pet.get("mood", 80)) + 4)
            self.app.remember("first_release", "第一次把鱼放回水里")
            self.app.mark_dirty(300)
            self.refresh()

    def sell_all(self):
        coins, items = fishing.sell_all(self.store.farm, self.store.fish)
        if not items:
            self.app.toast("鱼篓是空的", "info", 1800)
            return
        self.app.toast(f"卖掉 {items} 种鱼，+{coins} 金币", "ok", 3000)
        self.app.mark_dirty(300)
        self.refresh()

    def _add_menu(self):
        inventory = self.store.fish.get("inventory") or {}
        rows = [{"type": "header", "dot": "#5FB7C8", "title": "放进鱼缸",
                 "meta": f"{len(self.store.fish.get('tank') or [])}/{fishing.TANK_SLOTS}"}]
        for fish_id in fishing.FISH_ORDER:
            count = inventory.get(fish_id, 0)
            if count <= 0:
                continue
            fish = fishing.FISH[fish_id]
            label, _fg, _bg = fishing.rarity_info(fish.rarity)
            rows.append({"type": "item", "dot": fish.color, "text": f"{fish.name} ×{count}",
                         "hint": label,
                         "command": lambda fid=fish_id: self.add_tank(fid)})
        if len(rows) == 1:
            rows.append({"type": "note", "text": "鱼篓里还没有鱼。"})
        menu = widgets.ContextMenu(self, width=220)
        menu.set_rows(rows)
        menu.show(self.winfo_rootx() + theme.px(220), self.winfo_rooty() + theme.px(220))

    def add_tank(self, fish_id):
        ok, msg = fishing.add_to_tank(self.store.fish, fish_id)
        self.app.toast(msg, "ok" if ok else "warn", 2500)
        if ok:
            self.app.mark_dirty(300)
            self.refresh()

    def remove_tank(self, index):
        ok, msg = fishing.remove_from_tank(self.store.fish, index)
        self.app.toast(msg, "ok" if ok else "warn", 2000)
        if ok:
            self.app.mark_dirty(300)
            self.refresh()
