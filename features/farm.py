"""农场页：种地、浇水、收菜、卖钱、喂团子。"""
from __future__ import annotations

import time

import tkinter as tk

from core import countdown, farm as farm_core, mutations, pet as pet_core, theme, widgets


class FarmTab(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=theme.BG)
        self.app = app
        self.store = app.store
        self._plots = []
        self._selected_mutation = None
        self._seed_menu_obj = None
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
        self.plant_btn = widgets.FlatButton(buttons, "一键种地", kind="soft", size=9,
                                            padx=12, pady=5, command=self.plant_all)
        self.plant_btn.pack(side="left", padx=(8, 0))
        widgets.Tooltip(self.plant_btn, "按仓库里的种子自动种满空地，优先种贵的")
        self.water_btn = widgets.FlatButton(buttons, "一键浇水", kind="soft", size=9,
                                            padx=12, pady=5, command=self.water_all)
        self.water_btn.pack(side="left", padx=(8, 0))
        widgets.Tooltip(self.water_btn, "给所有生长中的作物浇水，成熟快 20%")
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
        seeds = farm.get("seeds") or {}
        plantable = any(
            seeds.get(cid, 0) > 0 and level >= farm_core.CROPS[cid].unlock
            for cid in farm_core.PLANTABLE_ORDER
        )
        self.plant_btn.set_enabled(plantable and farm_core.empty_count(farm) > 0)
        self.water_btn.set_enabled(farm_core.waterable_count(farm, now) > 0)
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

        # 木框 + 松软的土地
        theme.rounded_rect(canvas, 3, 3, 115, 113, 10, fill="#FBF5E6", outline="#E3D2B2")
        theme.rounded_rect(canvas, 8, 58, 110, 110, 8, fill="#8A5A36", outline="#6B4327")
        theme.rounded_rect(canvas, 8, 58, 110, 71, 8, fill="#A97147", outline="")
        canvas.create_rectangle(8, 69, 110, 71, fill="#7FAE5A", outline="")
        for y in (84, 96):
            canvas.create_line(14, y, 104, y, fill="#6F472B", width=2)
        for x, y in ((20, 100), (42, 88), (78, 101), (98, 90)):
            canvas.create_oval(x, y, x + 5, y + 3, fill="#B9855B", outline="")

        if status["state"] == "empty":
            canvas.create_oval(cx - 18, 70, cx + 18, 82, fill="#7D5333", outline="")
            canvas.create_oval(cx - 9, 28, cx + 9, 46, fill=theme.CARD_SOFT,
                               outline="#D8C8AE", width=2)
            canvas.create_text(cx, 37, text="＋", fill="#B8A98F", font=theme.f(13))
            canvas.create_text(cx, 50, text="空地", fill="#A08F76", font=theme.f(8))
            if theme.SCALE != 1.0:
                canvas.scale("all", 0, 0, theme.SCALE, theme.SCALE)
            return

        crop = status["crop"]
        frac = status["frac"]
        ready = status["state"] == "ready"
        self._draw_plant(canvas, crop, 1.0 if ready else frac, cx, 72, ready=ready)

        canvas.create_text(9, 10, text=crop.name, fill="#6B4A2F",
                           font=theme.f(7, "bold"), anchor="w")
        if status.get("watered"):
            canvas.create_text(9, 22, text="● 已浇水", fill="#4C8FB8",
                               font=theme.f(6), anchor="w")
        if ready:
            theme.rounded_rect(canvas, 78, 5, 111, 19, 7, fill="#4E9C58", outline="")
            canvas.create_text(94, 12, text="可收", fill=theme.WHITE, font=theme.f(7, "bold"))

        canvas.create_text(cx, 101, text="点击收获" if ready else countdown.human(status["remain"]),
                           fill="#FFF8EC", font=theme.f(7, "bold"))

        bar_y = 107
        theme.rounded_rect(canvas, 10, bar_y - 2, 108, bar_y + 2, 2,
                           fill="#6F4A2E", outline="")
        if frac > 0.01:
            theme.rounded_rect(canvas, 10, bar_y - 2, 10 + max(4, 98 * frac), bar_y + 2, 2,
                               fill="#8FD07A" if ready else "#E7B62E", outline="")
        if theme.SCALE != 1.0:
            canvas.scale("all", 0, 0, theme.SCALE, theme.SCALE)

    def _draw_plant(self, canvas, crop, frac, cx, ground_y, ready=False):
        if crop.id == "mystery":
            theme.rounded_rect(canvas, cx - 14, ground_y - 28, cx + 14, ground_y - 2, 6,
                               fill="#F2C94C", outline="#B58A12")
            canvas.create_text(cx, ground_y - 15, text="?", fill="#8A5A2B",
                               font=theme.f(13, "bold"))
            canvas.create_text(cx, ground_y - 34, text="神秘种子", fill="#8A5A2B",
                               font=theme.f(6))
            return
        height = 10 + 24 * frac
        top = ground_y - height
        canvas.create_oval(cx - 15, ground_y - 3, cx + 15, ground_y + 4,
                           fill="#6F472B", outline="")
        canvas.create_oval(cx - 10, ground_y - 2, cx + 10, ground_y + 2,
                           fill="#7D5333", outline="")
        canvas.create_line(cx, ground_y, cx, top, fill="#3F6B35", width=3)
        canvas.create_line(cx + 1, ground_y - 2, cx + 1, top, fill="#7FB86A", width=1)

        leaf = crop.leaf
        light = theme.lighten(leaf, 0.18)
        dark = theme.darken(leaf, 0.18)
        for level, side, size in ((0.32, -1, 15), (0.48, 1, 14),
                                  (0.64, -1, 12), (0.78, 1, 10)):
            y = ground_y - height * level
            if y < top + 3:
                continue
            tip = cx + side * size
            canvas.create_polygon(cx, y, cx + side * 5, y - 5, tip, y - 2,
                                  cx + side * 6, y + 4, fill=light, outline=dark)

        if ready:
            if crop.id == "sunflower":
                for dx, dy in ((0, -13), (-13, 0), (13, 0), (0, 13),
                               (-9, -9), (9, -9), (-9, 9), (9, 9)):
                    canvas.create_oval(cx + dx - 6, top + dy - 6, cx + dx + 6, top + dy + 6,
                                       fill="#F2C94C", outline="")
                canvas.create_oval(cx - 8, top - 8, cx + 8, top + 8,
                                   fill="#8A5A2B", outline="#6B4327")
            elif crop.id == "pumpkin":
                canvas.create_oval(cx - 18, ground_y - 18, cx + 18, ground_y + 2,
                                   fill=crop.fruit, outline="#B86423")
                for dx in (-8, 0, 8):
                    canvas.create_line(cx + dx, ground_y - 15, cx + dx, ground_y - 1,
                                       fill="#C4711F")
            elif crop.id == "wheat":
                for offset in (-10, 0, 10):
                    canvas.create_line(cx + offset, ground_y, cx + offset, top - 8,
                                       fill="#D9A93F", width=2)
                    for dy in (0, 7, 14):
                        canvas.create_oval(cx + offset - 4, top - 12 + dy,
                                           cx + offset + 4, top - 3 + dy,
                                           fill="#E7C25C", outline="")
            elif crop.id == "berry":
                for dx, dy in ((-8, 0), (7, -5), (0, 6)):
                    canvas.create_oval(cx + dx - 6, top + dy - 6, cx + dx + 6, top + dy + 6,
                                       fill=crop.fruit, outline="#A83A50")
            elif crop.id == "weed":
                for dx in (-13, -5, 4, 12):
                    canvas.create_line(cx + dx, ground_y, cx + dx * 1.5, top + 2,
                                       fill=dark, width=2)
            elif crop.id == "succulent":
                for dx, dy in ((0, -7), (-9, 0), (9, 0), (-6, 7), (6, 7)):
                    canvas.create_oval(cx + dx - 7, top + dy - 5, cx + dx + 7, top + dy + 5,
                                       fill=crop.leaf, outline=dark)
                canvas.create_oval(cx - 4, top - 5, cx + 4, top + 3,
                                   fill=crop.fruit, outline=dark)
            elif crop.id == "cactus":
                canvas.create_rectangle(cx - 9, ground_y - 34, cx + 9, ground_y - 2,
                                        fill=crop.leaf, outline=dark)
                canvas.create_rectangle(cx - 18, ground_y - 24, cx - 8, ground_y - 14,
                                        fill=crop.leaf, outline=dark)
                canvas.create_rectangle(cx + 8, ground_y - 28, cx + 18, ground_y - 18,
                                        fill=crop.leaf, outline=dark)
                for yy in range(ground_y - 30, ground_y - 4, 7):
                    canvas.create_line(cx - 4, yy, cx + 4, yy, fill="#DDE8B8")
                canvas.create_text(cx, ground_y - 38, text="✿", fill=crop.fruit,
                                   font=theme.f(8, "bold"))
            elif crop.id == "pothos":
                for dx, dy in ((-12, 0), (0, -6), (12, 2), (-6, 10), (7, 12)):
                    canvas.create_oval(cx + dx - 7, top + dy - 6, cx + dx + 7, top + dy + 6,
                                       fill=crop.leaf, outline=dark)
            else:
                canvas.create_polygon(cx - 7, ground_y - 8, cx + 7, ground_y - 8,
                                      cx, ground_y + 9, fill="#E8823C", outline="#B86423")
                canvas.create_line(cx - 4, ground_y - 6, cx - 6, top + 2,
                                   fill=light, width=2)
            canvas.create_text(cx + 18, top - 8, text="✦", fill="#F3D36B",
                               font=theme.f(8, "bold"))
        elif frac > 0.5:
            canvas.create_oval(cx - 5, top - 5, cx + 5, top + 5,
                               fill=crop.fruit, outline=dark)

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
                self.app.remember("first_harvest", "第一次收获")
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
        if self._seed_menu_obj is not None:
            try:
                self._seed_menu_obj.close()
            except Exception:
                pass
        farm = self.store.farm
        level = farm_core.level_from_exp(farm.get("exp", 0))
        seeds = farm.get("seeds") or {}
        rows = [
            {"type": "header", "dot": theme.GREEN, "title": "种点什么",
             "meta": f"金币 {farm.get('coins', 0)}"},
        ]
        for crop_id in farm_core.PLANTABLE_ORDER:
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
        rows.append({"type": "item", "text": "关闭", "command": lambda: None})
        menu = widgets.ContextMenu(self, width=232)
        menu.set_rows(rows)
        self._seed_menu_obj = menu
        menu.show(x_root or (self.winfo_rootx() + theme.px(200)),
                  y_root or (self.winfo_rooty() + theme.px(200)))

    def _plant(self, index, crop_id):
        ok, msg = farm_core.plant(self.store.farm, index, crop_id)
        self.app.toast(msg, "ok" if ok else "warn", 3500)
        if ok:
            self.store.bump("planted")
            self.app.mark_dirty(300)
            self.refresh()

    def plant_all(self):
        count, msg = farm_core.plant_all(self.store.farm)
        self.app.toast(msg, "ok" if count else "info", 4200)
        if count:
            self.store.bump("planted", count)
            self.app.mark_dirty(300)
            self.refresh()

    def water_all(self):
        count, msg = farm_core.water_all(self.store.farm)
        self.app.toast(msg, "ok" if count else "info", 3000)
        if count:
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
        self._build_showcase_card()
        tk.Frame(self.side, bg=theme.BG, height=10).pack(fill="x")
        self._build_inventory_card()

    def _build_showcase_card(self):
        farm = self.store.farm
        items = [mid for mid in (farm.get("showcase") or []) if mid in mutations.MUTATIONS]
        card = widgets.Card(self.side, padding=12)
        card.pack(fill="x")
        head = tk.Frame(card.body, bg=theme.CARD)
        head.pack(fill="x")
        widgets.heading(head, "荣誉展柜", "收获时 5% 概率变异", bg=theme.CARD).pack(side="left")
        if not items:
            widgets.empty_hint(card.body, "还没有变异作物，去收一茬试试。", bg=theme.CARD).pack(
                anchor="w", pady=(8, 2))
            return
        grid = tk.Frame(card.body, bg=theme.CARD)
        grid.pack(fill="x", pady=(8, 0))
        for index, mid in enumerate(items):
            item = mutations.MUTATIONS[mid]
            box = tk.Frame(grid, bg=theme.CARD)
            box.grid(row=index // 3, column=index % 3, padx=2, pady=2)
            canvas = tk.Canvas(box, width=theme.px(76), height=theme.px(68),
                               bg=theme.CARD, highlightthickness=0, cursor="hand2")
            canvas.pack()
            selected = mid == self._selected_mutation
            theme.rounded_rect(canvas, 1, 1, 75, 67, 8,
                               fill=theme.ACCENT_SOFT if selected else theme.CARD_SOFT,
                               outline=theme.ACCENT if selected else theme.BORDER_SOFT)
            canvas.create_text(38, 23, text=item["emoji"], font=("Segoe UI Emoji", 14))
            canvas.create_text(38, 50, text=item["name"], fill=theme.TEXT,
                               font=theme.f(6), width=70)
            canvas.bind("<Button-1>", lambda _e, m=mid: self._select_mutation(m))
            if theme.SCALE != 1.0:
                canvas.scale("all", 0, 0, theme.SCALE, theme.SCALE)
        btn = widgets.FlatButton(card.body, "送给团子 💖", kind="soft", size=8,
                                 padx=8, pady=3, command=self._send_mutation)
        btn.pack(anchor="w", pady=(8, 0))
        btn.set_enabled(self._selected_mutation in items)

    def _select_mutation(self, mid):
        self._selected_mutation = mid
        self.refresh()

    def _send_mutation(self):
        mid = self._selected_mutation
        showcase = self.store.farm.get("showcase") or []
        if mid not in showcase:
            return
        showcase.remove(mid)
        self._selected_mutation = None
        pet = self.store.pet
        pet["mood"] = min(100.0, float(pet.get("mood", 80)) + 5)
        pet["exp"] = float(pet.get("exp", 0)) + 5
        reply = mutations.MUTATIONS[mid]["reply"]
        self.app.pet_say(reply, 9000)
        self.app.toast(reply, "ok", 6000)
        self.app.mark_dirty(300)
        self.refresh()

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
        for crop_id in farm_core.PLANTABLE_ORDER:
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
        for crop_id in farm_core.PLANTABLE_ORDER:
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
