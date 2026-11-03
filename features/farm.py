"""农场页：种地、浇水、收菜、卖钱、喂团子。"""
from __future__ import annotations

import time

import tkinter as tk

from core import countdown, farm as farm_core, pet as pet_core, theme, widgets


class FarmTab(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=theme.BG)
        self.app = app
        self.store = app.store
        self._plots = []
        self._build()
        self.refresh()
        self.after(1000, self._tick)

    # ------------------------------------------------------------ 结构
    def _build(self):
        self.top = widgets.Card(self, padding=14)
        self.top.pack(fill="x")
        self._build_top(self.top.body)

        mid = tk.Frame(self, bg=theme.BG)
        mid.pack(fill="both", expand=True, pady=(12, 0))

        left = widgets.Card(mid, padding=12)
        left.pack(side="left", fill="both", expand=True)
        head = tk.Frame(left.body, bg=theme.CARD)
        head.pack(fill="x")
        widgets.heading(head, "田地", "点空地播种 · 生长中点击浇水 · 成熟后点击收获",
                        bg=theme.CARD).pack(side="left")
        self.field_hint = tk.Label(head, text="", bg=theme.CARD, fg=theme.MUTED, font=theme.f(8))
        self.field_hint.pack(side="right")

        self.grid_frame = tk.Frame(left.body, bg=theme.CARD)
        self.grid_frame.pack(fill="both", expand=True, pady=(10, 0))

        self.side_scroll = widgets.ScrollFrame(mid, bg=theme.BG)
        self.side_scroll.configure(width=theme.px(292))
        self.side_scroll.pack(side="right", fill="y", padx=(12, 0))
        self.side_scroll.pack_propagate(False)
        self.side = self.side_scroll.inner

    def _build_top(self, parent):
        buttons = tk.Frame(parent, bg=theme.CARD)
        buttons.pack(side="right", anchor="n", padx=(12, 0))
        self.harvest_btn = widgets.FlatButton(buttons, "一键收获", kind="primary", size=9,
                                              padx=12, pady=5, command=self.harvest_all)
        self.harvest_btn.pack(side="left")
        widgets.FlatButton(buttons, "小卖部", kind="soft", size=9, padx=12, pady=5,
                           command=lambda: self.open_shop("seeds")).pack(side="left", padx=(8, 0))
        self.plot_btn = widgets.FlatButton(buttons, "开垦新地", kind="ghost", size=9,
                                           padx=10, pady=5, command=self.buy_plot)
        self.plot_btn.pack(side="left", padx=(8, 0))

        coin_box = tk.Frame(parent, bg=theme.CARD)
        coin_box.pack(side="left", padx=(0, 26))
        tk.Label(coin_box, text="金币", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.f(8)).pack(anchor="w")
        self.coin_label = tk.Label(coin_box, text="0", bg=theme.CARD, fg=theme.AMBER,
                                   font=theme.digits(22), anchor="w")
        self.coin_label.pack(anchor="w")

        level_box = tk.Frame(parent, bg=theme.CARD)
        level_box.pack(side="left", fill="y")
        line = tk.Frame(level_box, bg=theme.CARD)
        line.pack(anchor="w")
        self.level_label = tk.Label(line, text="Lv.1", bg=theme.CARD, fg=theme.TEXT,
                                    font=theme.f(10, "bold"))
        self.level_label.pack(side="left")
        self.exp_label = tk.Label(line, text="", bg=theme.CARD, fg=theme.MUTED, font=theme.f(8))
        self.exp_label.pack(side="left", padx=(8, 0))
        self.exp_bar = widgets.ProgressBar(level_box, height=6, color=theme.GREEN, bg=theme.CARD)
        self.exp_bar.configure(width=theme.px(196))
        self.exp_bar.pack(anchor="w", pady=(4, 0))

        counts = tk.Frame(level_box, bg=theme.CARD)
        counts.pack(anchor="w", pady=(4, 0))
        self.ready_label = tk.Label(counts, text="", bg=theme.CARD, fg=theme.GREEN,
                                    font=theme.f(8, "bold"))
        self.ready_label.pack(side="left")
        self.growing_label = tk.Label(counts, text="", bg=theme.CARD, fg=theme.MUTED,
                                      font=theme.f(8))
        self.growing_label.pack(side="left", padx=(10, 0))

    # ------------------------------------------------------------ 刷新
    def on_show(self):
        self.refresh()

    def refresh(self):
        farm = self.store.farm
        now = time.time()
        level, cur, need = farm_core.level_progress(farm.get("exp", 0))
        self.coin_label.configure(text=str(farm.get("coins", 0)))
        self.level_label.configure(text=f"Lv.{level}")
        self.exp_label.configure(text=f"{int(cur)} / {int(need)} 经验")
        self.exp_bar.set(cur / need if need else 1.0, theme.GREEN)
        ready = farm_core.ready_count(farm, now)
        growing = farm_core.growing_count(farm, now)
        self.ready_label.configure(text=f"{ready} 份可以收了" if ready else "暂时没有可收的")
        self.growing_label.configure(text=f"{growing} 块地正在长 · 共 {len(farm['plots'])} 块")
        self.harvest_btn.set_enabled(ready > 0)
        cost = farm_core.plot_cost(farm)
        if cost is None:
            self.plot_btn.set_text("地已开满")
            self.plot_btn.set_enabled(False)
        else:
            self.plot_btn.set_text(f"开垦新地 · {cost}")
            self.plot_btn.set_enabled(farm.get("coins", 0) >= cost)
        self._build_plots()
        self._build_side()

    def _build_plots(self):
        for child in self.grid_frame.winfo_children():
            child.destroy()
        self._plots = []
        farm = self.store.farm
        plots = farm.get("plots") or []
        columns = 4
        for index in range(len(plots)):
            canvas = tk.Canvas(self.grid_frame, width=theme.px(118), height=theme.px(116),
                               bg=theme.CARD, highlightthickness=0, cursor="hand2")
            canvas.grid(row=index // columns, column=index % columns, padx=3, pady=3)
            canvas.bind("<Button-1>", lambda e, i=index: self._on_plot(i, e.x_root, e.y_root))
            widgets.Tooltip(canvas, "点击操作")
            self._plots.append(canvas)
            self._draw_plot(index)

    # ------------------------------------------------------------ 画一块地
    def _draw_plot(self, index):
        if index >= len(self._plots):
            return
        canvas = self._plots[index]
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        farm = self.store.farm
        status = farm_core.plot_status(farm, index, time.time())
        cx = 59

        theme.rounded_rect(canvas, 4, 4, 114, 112, 8, fill=theme.CARD_SOFT,
                           outline=theme.BORDER_SOFT)
        soil_top, soil_bottom = 82, 102
        canvas.create_rectangle(8, soil_top, 110, soil_bottom, fill="#C69A6E", outline="")
        canvas.create_rectangle(8, soil_top, 110, soil_top + 5, fill="#8FBF6A", outline="")
        for offset in (0, 16, 32, 48, 64):
            canvas.create_line(14 + offset, soil_top + 12, 24 + offset, soil_top + 12,
                               fill="#B0855C")

        if status["state"] == "empty":
            canvas.create_text(cx, 40, text="＋", fill="#BFC9D9", font=theme.f(16))
            canvas.create_text(cx, 60, text="空地", fill=theme.MUTED, font=theme.f(8))
            if theme.SCALE != 1.0:
                canvas.scale("all", 0, 0, theme.SCALE, theme.SCALE)
            return

        crop = status["crop"]
        frac = status["frac"]
        ready = status["state"] == "ready"
        self._draw_plant(canvas, crop, 1.0 if ready else frac, cx, soil_top, ready=ready)

        canvas.create_text(10, 12, text=crop.name, fill=theme.TEXT,
                           font=theme.f(7, "bold"), anchor="w")
        if status.get("watered"):
            canvas.create_text(10, 25, text="已浇水", fill=theme.ACCENT,
                               font=theme.f(6), anchor="w")
        if ready:
            theme.rounded_rect(canvas, 78, 5, 110, 19, 7, fill=theme.GREEN, outline="")
            canvas.create_text(94, 12, text="可收", fill=theme.WHITE, font=theme.f(7, "bold"))

        canvas.create_text(cx, 92, text="点击收获" if ready else countdown.human(status["remain"]),
                           fill="#FFF8EC", font=theme.f(7, "bold"))

        bar_y = 107
        theme.rounded_rect(canvas, 10, bar_y - 2, 108, bar_y + 2, 2,
                           fill="#E7D8C7", outline="")
        if frac > 0.01:
            theme.rounded_rect(canvas, 10, bar_y - 2, 10 + max(4, 98 * frac), bar_y + 2, 2,
                               fill=theme.GREEN if ready else theme.AMBER, outline="")
        if theme.SCALE != 1.0:
            canvas.scale("all", 0, 0, theme.SCALE, theme.SCALE)

    def _draw_plant(self, canvas, crop, frac, cx, ground_y, ready=False):
        height = 10 + 30 * frac
        top = ground_y - height
        canvas.create_line(cx, ground_y, cx, top, fill="#4B7A3C", width=2)
        leaf_y = ground_y - height * 0.6
        canvas.create_oval(cx - 15, leaf_y - 5, cx - 1, leaf_y + 5, fill=crop.leaf, outline="")
        canvas.create_oval(cx + 1, leaf_y - 9, cx + 15, leaf_y + 1, fill=crop.leaf, outline="")
        if frac > 0.65:
            canvas.create_oval(cx - 20, leaf_y - 20, cx - 6, leaf_y - 6, fill=crop.leaf, outline="")
        if ready:
            if crop.id == "sunflower":
                canvas.create_oval(cx - 13, top - 22, cx + 13, top + 2, fill="#F2C94C", outline="")
                canvas.create_oval(cx - 6, top - 15, cx + 6, top - 5, fill="#8A5A2B", outline="")
            elif crop.id == "pumpkin":
                canvas.create_oval(cx - 16, top - 10, cx + 16, top + 14, fill=crop.fruit, outline="")
                canvas.create_line(cx - 8, top - 6, cx - 8, top + 10, fill="#C4711F")
                canvas.create_line(cx + 8, top - 6, cx + 8, top + 10, fill="#C4711F")
            elif crop.id == "wheat":
                for offset in (-10, 0, 10):
                    canvas.create_line(cx + offset, top + 2, cx + offset, top - 14,
                                       fill="#D9A93F", width=2)
                    canvas.create_oval(cx + offset - 4, top - 22, cx + offset + 4, top - 11,
                                       fill="#E7C25C", outline="")
            elif crop.id == "berry":
                canvas.create_oval(cx - 10, top - 6, cx + 2, top + 6, fill=crop.fruit, outline="")
                canvas.create_oval(cx - 1, top - 14, cx + 11, top - 2, fill=crop.fruit, outline="")
                canvas.create_oval(cx - 6, top + 2, cx + 6, top + 14, fill=crop.fruit, outline="")
            else:
                canvas.create_polygon(cx, top + 8, cx - 8, top + 22, cx + 8, top + 22,
                                      fill=crop.fruit, outline="")
                canvas.create_line(cx - 4, top - 4, cx + 2, top + 4, fill=crop.leaf, width=2)
        elif frac > 0.3:
            canvas.create_oval(cx - 4, top - 4, cx + 4, top + 4, fill=crop.fruit, outline="")

    # ------------------------------------------------------------ 交互
    def _on_plot(self, index, x_root=None, y_root=None):
        now = time.time()
        status = farm_core.plot_status(self.store.farm, index, now)
        if status["state"] == "empty":
            self._seed_menu(index, x_root, y_root)
            return
        if status["state"] == "ready":
            ok, msg = farm_core.harvest(self.store.farm, index, now)
            if ok:
                self.store.bump("harvest")
                self.app.toast(msg, "ok", 4000)
                self.app.mark_dirty(300)
                self.refresh()
            else:
                self.app.toast(msg, "warn", 3000)
            return
        if not status.get("watered"):
            ok, msg = farm_core.water(self.store.farm, index, now)
            self.app.toast(msg, "ok" if ok else "info", 3000)
            if ok:
                self.app.mark_dirty(300)
                self.refresh()
        else:
            self.app.toast(f"还有 {countdown.human(status['remain'])} 就熟了", "info", 2500)

    def _seed_menu(self, index, x_root=None, y_root=None):
        farm = self.store.farm
        level = farm_core.level_from_exp(farm.get("exp", 0))
        seeds = farm.get("seeds") or {}
        rows = [
            {"type": "header", "dot": theme.GREEN, "title": "种点什么",
             "meta": f"金币 {farm.get('coins', 0)}"},
        ]
        for crop_id in farm_core.CROP_ORDER:
            crop = farm_core.CROPS[crop_id]
            if level < crop.unlock:
                rows.append({
                    "type": "item", "text": crop.name, "dot": crop.fruit,
                    "hint": f"农场 {crop.unlock} 级解锁", "enabled": False,
                })
                continue
            count = seeds.get(crop_id, 0)
            rows.append({
                "type": "item", "text": f"{crop.name} ×{count}", "dot": crop.fruit,
                "hint": countdown.human(crop.grow),
                "enabled": count > 0,
                "command": lambda c=crop_id, i=index: self._plant(i, c),
            })
        rows.append({"type": "separator"})
        rows.append({"type": "item", "text": "去买种子…", "command": lambda: self.open_shop("seeds")})
        menu = widgets.ContextMenu(self, width=232)
        menu.set_rows(rows)
        menu.show(x_root or (self.winfo_rootx() + theme.px(200)),
                  y_root or (self.winfo_rooty() + theme.px(200)))

    def _plant(self, index, crop_id):
        ok, msg = farm_core.plant(self.store.farm, index, crop_id)
        self.app.toast(msg, "ok" if ok else "warn", 3500)
        if ok:
            self.store.bump("planted")
            self.app.mark_dirty(300)
            self.refresh()

    def harvest_all(self):
        count, msg = farm_core.collect_ready(self.store.farm)
        self.app.toast(msg, "ok" if count else "info", 3500)
        if count:
            self.store.bump("harvest", count)
            self.app.mark_dirty(300)
            self.refresh()

    def buy_plot(self):
        ok, msg = farm_core.buy_plot(self.store.farm)
        self.app.toast(msg, "ok" if ok else "warn", 3500)
        if ok:
            self.app.mark_dirty(300)
            self.refresh()

    # ------------------------------------------------------------ 侧栏
    def _build_side(self):
        for child in self.side.winfo_children():
            child.destroy()
        self._build_pet_card()
        tk.Frame(self.side, bg=theme.BG, height=10).pack(fill="x")
        self._build_inventory_card()

    def _build_pet_card(self):
        pet = self.store.pet
        card = widgets.Card(self.side, padding=14)
        card.pack(fill="x")
        body = card.body
        head = tk.Frame(body, bg=theme.CARD)
        head.pack(fill="x")
        level = pet_core.level_from_exp(pet.get("exp", 0))
        tk.Label(head, text=pet.get("name", "团子"), bg=theme.CARD, fg=theme.TEXT,
                 font=theme.f(11, "bold")).pack(side="left")
        tk.Label(head, text=f"Lv.{level}", bg=theme.ACCENT_SOFT, fg=theme.ACCENT,
                 font=theme.f(7, "bold"), padx=6, pady=1).pack(side="left", padx=(6, 0))
        visible = self.app.pet_window is not None and self.app.pet_window.visible
        widgets.FlatButton(head, "藏起来" if visible else "叫出来", kind="ghost", size=8,
                           padx=6, pady=2, command=self.app.toggle_pet_window).pack(side="right")

        tk.Label(body, text=pet_core.mood_text(pet), bg=theme.CARD, fg=theme.PINK,
                 font=theme.f(9), anchor="w").pack(fill="x", pady=(4, 8))

        for label, key, color in (("饱食", "hunger", theme.AMBER), ("心情", "mood", theme.PINK),
                                  ("精力", "energy", theme.GREEN)):
            row = tk.Frame(body, bg=theme.CARD)
            row.pack(fill="x", pady=(0, 6))
            tk.Label(row, text=label, bg=theme.CARD, fg=theme.MUTED, font=theme.f(8),
                     width=3, anchor="w").pack(side="left")
            bar = widgets.ProgressBar(row, height=5, color=color, bg=theme.CARD)
            bar.pack(side="left", fill="x", expand=True, padx=(4, 6))
            bar.set(float(pet.get(key, 0)) / 100.0, color)
            tk.Label(row, text=f"{int(pet.get(key, 0))}", bg=theme.CARD, fg=theme.MUTED,
                     font=theme.f(8), width=3, anchor="e").pack(side="right")

        actions = tk.Frame(body, bg=theme.CARD)
        actions.pack(fill="x", pady=(6, 0))
        widgets.FlatButton(actions, "摸摸", kind="soft", size=8, padx=9, pady=4,
                           command=self.pat_pet).pack(side="left")
        widgets.FlatButton(actions, "陪玩", kind="ghost", size=8, padx=9, pady=4,
                           command=self.play_pet).pack(side="left", padx=(6, 0))
        widgets.FlatButton(actions, "睡觉", kind="ghost", size=8, padx=9, pady=4,
                           command=self.sleep_pet).pack(side="left", padx=(6, 0))

        feed = tk.Frame(body, bg=theme.CARD)
        feed.pack(fill="x", pady=(8, 0))
        self.feed_btn = tk.Label(feed, text="投喂作物 ▾", bg=theme.ACCENT_SOFT, fg=theme.ACCENT,
                                 font=theme.f(8, "bold"), padx=10, pady=4, cursor="hand2")
        self.feed_btn.pack(side="left")
        self.feed_btn.bind("<Button-1>", self._open_feed_menu)
        widgets.FlatButton(feed, "零食铺", kind="ghost", size=8, padx=9, pady=4,
                           command=lambda: self.open_shop("treats")).pack(side="left", padx=(6, 0))

    def _build_inventory_card(self):
        card = widgets.Card(self.side, padding=14)
        card.pack(fill="x")
        body = card.body
        head = tk.Frame(body, bg=theme.CARD)
        head.pack(fill="x")
        widgets.heading(head, "仓库", "卖钱或喂团子", bg=theme.CARD).pack(side="left")
        inventory = self.store.farm.get("inventory") or {}
        if not inventory:
            widgets.empty_hint(body, "收获的作物会放在这里", bg=theme.CARD).pack(anchor="w", pady=(8, 0))
            return
        for crop_id in farm_core.CROP_ORDER:
            count = inventory.get(crop_id, 0)
            if count <= 0:
                continue
            crop = farm_core.CROPS[crop_id]
            row = tk.Frame(body, bg=theme.CARD)
            row.pack(fill="x", pady=(8, 0))
            tk.Label(row, text=f"{crop.name} ×{count}", bg=theme.CARD, fg=theme.TEXT,
                     font=theme.f(9), anchor="w").pack(side="left")
            widgets.FlatButton(row, f"卖 {crop.sell}", kind="ghost", size=7, padx=5, pady=2,
                               command=lambda c=crop_id: self.sell(c)).pack(side="right")
            widgets.FlatButton(row, "喂", kind="soft", size=7, padx=6, pady=2,
                               command=lambda c=crop_id: self.feed(c)).pack(side="right", padx=(0, 4))

        foot = tk.Frame(body, bg=theme.CARD)
        foot.pack(fill="x", pady=(10, 0))
        widgets.FlatButton(foot, "全部卖出", kind="ghost", size=8, padx=8, pady=3,
                           command=self.sell_all).pack(side="left")

    # ------------------------------------------------------------ 团子互动
    def _open_feed_menu(self, event):
        inventory = self.store.farm.get("inventory") or {}
        rows = [
            {"type": "header", "dot": theme.PINK, "title": "喂团子",
             "meta": f"饱食 {int(self.store.pet.get('hunger', 0))}"},
        ]
        for crop_id in farm_core.CROP_ORDER:
            count = inventory.get(crop_id, 0)
            if count <= 0:
                continue
            crop = farm_core.CROPS[crop_id]
            rows.append({
                "type": "item", "text": f"{crop.name} ×{count}", "dot": crop.fruit,
                "hint": f"饱食 +{crop.hunger}",
                "command": lambda c=crop_id: self.feed(c),
            })
        if len(rows) == 1:
            rows.append({"type": "note", "text": "仓库里还没有作物，去农场收一点。"})
        rows.append({"type": "separator"})
        rows.append({"type": "item", "text": "零食铺…", "command": lambda: self.open_shop("treats")})
        menu = widgets.ContextMenu(self, width=220)
        menu.set_rows(rows)
        menu.show(event.x_root, event.y_root)

    def feed(self, crop_id):
        ok, msg = pet_core.feed_crop(self.store.farm, self.store.pet, crop_id)
        self.app.toast(msg, "ok" if ok else "warn", 3500)
        if ok:
            self.store.bump("feeds")
            self.app.pet_say("好吃！", 4000)
            self.app.mark_dirty(300)
            self.refresh()

    def pat_pet(self):
        ok, msg = pet_core.pat(self.store.pet)
        self.app.toast(msg, "ok" if ok else "info", 3000)
        if ok:
            self.store.bump("pats")
            self.app.pet_say(pet_core.speech(self.store.pet, "pat"), 3500)
            self.app.mark_dirty(300)
            self.refresh()

    def play_pet(self):
        ok, msg = pet_core.play(self.store.pet)
        self.app.toast(msg, "ok" if ok else "info", 3000)
        if ok:
            self.app.pet_say(pet_core.speech(self.store.pet, "play"), 3500)
            self.app.mark_dirty(300)
            self.refresh()

    def sleep_pet(self):
        msg = pet_core.toggle_sleep(self.store.pet)
        self.app.toast(msg, "info", 2500)
        self.app.mark_dirty(300)
        self.refresh()

    def sell(self, crop_id):
        ok, income, msg = farm_core.sell_crop(self.store.farm, crop_id)
        self.app.toast(msg, "ok" if ok else "warn", 3000)
        if ok:
            self.app.mark_dirty(300)
            self.refresh()

    def sell_all(self):
        coins, items = farm_core.sell_all(self.store.farm)
        if not items:
            self.app.toast("仓库是空的", "info", 2500)
            return
        self.app.toast(f"卖掉了所有作物，+{coins} 金币", "ok", 3500)
        self.app.mark_dirty(300)
        self.refresh()

    # ------------------------------------------------------------ 商店
    def open_shop(self, tab="seeds"):
        self.app.show_shop(tab)

    # ------------------------------------------------------------ 每秒
    def _tick(self):
        if not self.winfo_exists():
            return
        try:
            if self.winfo_ismapped():
                for index in range(len(self._plots)):
                    self._draw_plot(index)
                farm = self.store.farm
                ready = farm_core.ready_count(farm)
                growing = farm_core.growing_count(farm)
                self.ready_label.configure(text=f"{ready} 份可以收了" if ready else "暂时没有可收的")
                self.growing_label.configure(text=f"{growing} 块地正在长 · 共 {len(farm['plots'])} 块")
                self.harvest_btn.set_enabled(ready > 0)
        except Exception:
            pass
        self.after(1000, self._tick)
