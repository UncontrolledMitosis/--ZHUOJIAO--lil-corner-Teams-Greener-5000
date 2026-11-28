"""概览页：大倒计时 + 今天的小结。"""
from __future__ import annotations

import time
from datetime import date

import tkinter as tk

from core import countdown, farm as farm_core, pet as pet_core, quotes, theme, widgets


def _undone_sorted(todos):
    items = [t for t in todos if not t.get("done")]
    items.sort(key=lambda t: (-int(t.get("priority") or 2), t.get("due") or "9999", t.get("created") or 0))
    return items


class OverviewTab(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=theme.BG)
        self.app = app
        self.store = app.store
        self._clock = None
        self._sub = None
        self._pill = None
        self._bar = None
        self._hero_sub = None
        self.scroll = widgets.ScrollFrame(self, bg=theme.BG)
        self.scroll.pack(fill="both", expand=True)
        self.body = tk.Frame(self.scroll.inner, bg=theme.BG)
        self.body.pack(fill="both", expand=True, padx=(0, 8), pady=(0, 8))
        self.refresh()

    # ------------------------------------------------------------ 刷新
    def on_show(self):
        self.refresh()

    def refresh(self):
        for child in self.body.winfo_children():
            child.destroy()
        self._build_hero()
        tk.Frame(self.body, bg=theme.BG, height=theme.px(12)).pack(fill="x")
        row = tk.Frame(self.body, bg=theme.BG)
        row.pack(fill="x")
        self._build_todos_card(row)
        self._build_world_card(row)
        self.tick(self.app.state)

    # ------------------------------------------------------------ 大倒计时
    def _build_hero(self):
        state = self.app.state
        card = widgets.Card(self.body, padding=18)
        card.pack(fill="x")
        holder = card.body
        holder.grid_columnconfigure(0, weight=1)
        holder.grid_columnconfigure(1, minsize=theme.px(300))
        holder.grid_rowconfigure(0, weight=1)

        right = tk.Frame(holder, bg=theme.CARD)
        right.grid(row=0, column=1, sticky="nsew", padx=(24, 0))
        left = tk.Frame(holder, bg=theme.CARD)
        left.grid(row=0, column=0, sticky="nsew")

        top = tk.Frame(left, bg=theme.CARD)
        top.pack(fill="x")
        self._pill = tk.Label(
            top, text="工作中", bg=theme.ACCENT_SOFT, fg=theme.ACCENT,
            font=theme.f(8, "bold"), padx=9, pady=2,
        )
        self._pill.pack(side="left")
        tk.Label(
            top, text=countdown.day_label(date.today()), bg=theme.CARD, fg=theme.MUTED,
            font=theme.f(9),
        ).pack(side="left", padx=(10, 0), pady=(2, 0))

        self._clock = tk.Label(left, text=state.clock, bg=theme.CARD, fg=state.accent,
                               font=theme.digits(38), anchor="w")
        self._clock.pack(fill="x", pady=(6, 0))
        self._sub = tk.Label(left, text=state.sub, bg=theme.CARD, fg=theme.TEXT_SUB,
                             font=theme.f(9), anchor="w")
        self._sub.pack(fill="x")

        self._bar = widgets.ProgressBar(left, height=7, bg=theme.CARD)
        self._bar.pack(fill="x", pady=(12, 6))
        self._bar.set(state.progress, state.accent)

        settings = self.app.settings
        schedule = countdown.schedule_summary(settings)
        sched_row = tk.Frame(left, bg=theme.CARD)
        sched_row.pack(fill="x")
        tk.Label(sched_row, text=schedule, bg=theme.CARD, fg=theme.MUTED,
                 font=theme.f(8), anchor="w").pack(side="left")
        widgets.FlatButton(sched_row, "今日小结", kind="ghost", size=8, padx=7, pady=2,
                           command=self.app.show_summary).pack(side="right")

        tk.Frame(left, bg=theme.BORDER_SOFT, height=1).pack(fill="x", pady=(12, 8))
        quote_head = tk.Frame(left, bg=theme.CARD)
        quote_head.pack(fill="x")
        tk.Label(quote_head, text="每日一句", bg=theme.CARD, fg=theme.ACCENT,
                 font=theme.f(8, "bold")).pack(side="left")
        tk.Label(quote_head, text="本地语录 · 每天换一句", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.f(7)).pack(side="left", padx=(8, 0))
        self._quote_day = date.today()
        self._quote_label = tk.Label(
            left,
            text=quotes.daily_quote(self._quote_day),
            bg=theme.CARD, fg=theme.TEXT_SUB, font=theme.f(9),
            anchor="w", justify="left", wraplength=theme.px(430),
        )
        self._quote_label.pack(fill="x", pady=(4, 0))

        # 右侧三行小统计
        undone = len(_undone_sorted(self.store.todos))
        done = sum(1 for t in self.store.todos if t.get("done"))
        self._stat(right, "待办", f"{undone} 项未完成", f"已完成 {done}", "去处理",
                   lambda: self.app.show_tab("todos"), first=True)

        farm = self.store.farm
        ready = farm_core.ready_count(farm)
        self._stat(right, "农场", f"{farm.get('coins', 0)} 金币",
                   f"{ready} 份可收 · 田地 {len(farm.get('plots') or [])} 块", "去种地",
                   lambda: self.app.show_tab("farm"))

        pet = self.store.pet
        level = pet_core.level_from_exp(pet.get("exp", 0))
        self._stat(right, "团子", f"Lv.{level} · {pet_core.mood_text(pet)}",
                   f"饱食 {int(pet.get('hunger', 0))} · 心情 {int(pet.get('mood', 0))}", "叫出来",
                   self.app.toggle_pet_window)

    def _stat(self, parent, name, value, extra, action_text, command, first=False):
        if not first:
            tk.Frame(parent, bg=theme.BORDER_SOFT, height=1).pack(fill="x", pady=8)
        row = tk.Frame(parent, bg=theme.CARD)
        row.pack(fill="x")
        head = tk.Frame(row, bg=theme.CARD)
        head.pack(fill="x")
        tk.Label(head, text=name, bg=theme.CARD, fg=theme.MUTED,
                 font=theme.f(9)).pack(side="left")
        link = tk.Label(head, text=action_text + " →", bg=theme.CARD, fg=theme.ACCENT,
                        font=theme.f(8, "bold"), cursor="hand2")
        link.pack(side="right")
        link.bind("<Button-1>", lambda _e: command())
        tk.Label(row, text=value, bg=theme.CARD, fg=theme.TEXT,
                 font=theme.f(11, "bold"), anchor="w").pack(fill="x", pady=(2, 0))
        tk.Label(row, text=extra, bg=theme.CARD, fg=theme.MUTED,
                 font=theme.f(8), anchor="w").pack(fill="x")

    # ------------------------------------------------------------ 待办卡片
    def _build_todos_card(self, parent):
        card = widgets.Card(parent, padding=16)
        card.pack(side="left", fill="both", expand=True, padx=(0, 6))
        body = card.body
        head = tk.Frame(body, bg=theme.CARD)
        head.pack(fill="x")
        widgets.heading(head, "接下来要做", "点圆圈就能划掉", bg=theme.CARD).pack(side="left")
        widgets.FlatButton(head, "全部待办", kind="ghost", size=8, padx=6, pady=2,
                           command=lambda: self.app.show_tab("todos")).pack(side="right")

        items = _undone_sorted(self.store.todos)[:4]
        if not items:
            widgets.empty_hint(body, "待办都清空了，厉害。", bg=theme.CARD).pack(anchor="w", pady=(12, 4))
            return
        for todo in items:
            row = tk.Frame(body, bg=theme.CARD)
            row.pack(fill="x", pady=(8, 0))
            mark = tk.Label(row, text="○", bg=theme.CARD, fg=theme.MUTED,
                            font=theme.f(11), cursor="hand2")
            mark.pack(side="left", padx=(0, 8))
            mark.bind("<Button-1>", lambda _e, t=todo: self._complete(t))

            text = tk.Label(row, text=todo.get("text", ""), bg=theme.CARD, fg=theme.TEXT,
                            font=theme.f(9), anchor="w", justify="left",
                            wraplength=theme.px(320))
            text.pack(side="left", fill="x", expand=True)
            due_text, due_kind = countdown.due_label(todo.get("due"), date.today())
            if due_text:
                color = {"overdue": theme.RED, "today": theme.AMBER}.get(due_kind, theme.MUTED)
                tk.Label(row, text=due_text, bg=theme.CARD, fg=color,
                         font=theme.f(8)).pack(side="right")

    def _complete(self, todo):
        msg = self.app.set_todo_done(todo, True)
        if msg:
            self.app.toast(msg, "ok", 4200)
        self.refresh()

    # ------------------------------------------------------------ 小世界
    def _build_world_card(self, parent):
        card = widgets.Card(parent, padding=16)
        card.pack(side="left", fill="both", expand=True, padx=(6, 0))
        body = card.body
        head = tk.Frame(body, bg=theme.CARD)
        head.pack(fill="x")
        widgets.heading(head, "小世界", "农场和团子", bg=theme.CARD).pack(side="left")
        widgets.FlatButton(head, "去农场", kind="soft", size=8, padx=8, pady=2,
                           command=lambda: self.app.show_tab("farm")).pack(side="right")

        farm = self.store.farm
        ready = farm_core.ready_count(farm)
        level, cur, need = farm_core.level_progress(farm.get("exp", 0))
        line = tk.Frame(body, bg=theme.CARD)
        line.pack(fill="x", pady=(10, 0))
        tk.Label(line, text="农场", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.f(8)).pack(side="left")
        tk.Label(line, text=f"{farm.get('coins', 0)} 金币 · {ready} 份可收",
                 bg=theme.CARD, fg=theme.TEXT, font=theme.f(9, "bold")).pack(side="left", padx=(8, 0))
        tk.Label(line, text=f"Lv.{level}", bg=theme.CARD, fg=theme.AMBER,
                 font=theme.f(8, "bold")).pack(side="right")

        pet = self.store.pet
        pet_line = tk.Frame(body, bg=theme.CARD)
        pet_line.pack(fill="x", pady=(10, 0))
        tk.Label(pet_line, text="团子", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.f(8)).pack(side="left")
        tk.Label(pet_line, text=pet_core.mood_text(pet), bg=theme.CARD, fg=theme.TEXT,
                 font=theme.f(9, "bold")).pack(side="left", padx=(8, 0))
        level_pet, _cur, _need = pet_core.level_progress(pet.get("exp", 0))
        tk.Label(pet_line, text=f"Lv.{level_pet}", bg=theme.CARD, fg=theme.ACCENT,
                 font=theme.f(8, "bold")).pack(side="right")

        for label, key, color in (("饱食", "hunger", theme.AMBER), ("心情", "mood", theme.PINK),
                                  ("精力", "energy", theme.GREEN)):
            row = tk.Frame(body, bg=theme.CARD)
            row.pack(fill="x", pady=(5, 0))
            tk.Label(row, text=label, bg=theme.CARD, fg=theme.MUTED,
                     font=theme.f(8), width=3, anchor="w").pack(side="left")
            bar = widgets.ProgressBar(row, height=5, color=color, bg=theme.CARD)
            bar.pack(side="left", fill="x", expand=True, padx=(4, 6))
            bar.set(float(pet.get(key, 0)) / 100.0, color)
            tk.Label(row, text=f"{int(pet.get(key, 0))}", bg=theme.CARD, fg=theme.MUTED,
                     font=theme.f(8), width=3, anchor="e").pack(side="right")

        stats = self.store.stats()
        tk.Frame(body, bg=theme.BORDER_SOFT, height=1).pack(fill="x", pady=(10, 6))
        widgets.empty_hint(
            body,
            f"今日 · 在线 {self.app.online_label()} · 收获 {stats.get('harvest', 0)} 份 · "
            f"摸头 {stats.get('pats', 0)} 次 · 完成待办 "
            f"{sum(1 for t in self.store.todos if t.get('done'))} 项",
            bg=theme.CARD,
        ).pack(anchor="w")

    # ------------------------------------------------------------ 每秒更新
    def tick(self, state):
        if not self.winfo_exists():
            return
        try:
            if self._quote_day != date.today() and self._quote_label is not None:
                self._quote_day = date.today()
                self._quote_label.configure(text=quotes.daily_quote(self._quote_day))
            if self._clock is not None and self._clock.winfo_exists():
                color = getattr(self.app, "signal_color", state.accent)
                self._clock.configure(text=state.clock, fg=color)
                self._sub.configure(text=state.sub)
                self._bar.set(state.progress, color)
                phase_text = {
                    "morning": "上午工作中", "afternoon": "工作中", "lunch": "午休中",
                    "midday": "中午休息", "before": "还没上班",
                    "after": "已下班", "rest": "休息日",
                }.get(state.phase, "工作中")
                if state.phase in ("morning", "afternoon"):
                    bg, fg = theme.ACCENT_SOFT, theme.ACCENT
                elif state.phase in ("lunch", "midday"):
                    bg, fg = theme.AMBER_SOFT, theme.AMBER
                else:
                    bg, fg = theme.GREEN_SOFT, theme.GREEN
                self._pill.configure(text=phase_text, bg=bg, fg=fg)
        except Exception:
            pass
