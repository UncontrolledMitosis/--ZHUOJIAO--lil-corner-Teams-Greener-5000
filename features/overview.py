"""概览页：按 1200×780 mockup 的绝对布局重画。"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import tkinter as tk

from core import countdown, farm as farm_core, fishing as fishing_core, quotes, theme, widgets


def _undone_sorted(todos):
    items = [t for t in todos if not t.get("done")]
    items.sort(key=lambda t: (-int(t.get("priority") or 2), t.get("due") or "9999", t.get("created") or 0))
    return items


def _mix(a: str, b: str, t: float) -> str:
    ar, ag, ab = int(a[1:3], 16), int(a[3:5], 16), int(a[5:7], 16)
    br, bg, bb = int(b[1:3], 16), int(b[3:5], 16), int(b[5:7], 16)
    return "#{:02X}{:02X}{:02X}".format(
        round(ar + (br - ar) * t), round(ag + (bg - ag) * t), round(ab + (bb - ab) * t)
    )


class OverviewTab(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=theme.BG)
        self.app = app
        self.store = app.store
        self._quote_day = date.today()
        self._quote_label = tk.Label(self, text=quotes.daily_quote(self._quote_day),
                                     bg=theme.BG, fg=theme.TEXT_SUB)
        self.canvas = tk.Canvas(self, bg=theme.BG, bd=0, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=(theme.px(24), 0))
        self._clock_id = None
        self._sub_id = None
        self._bar_bg_id = None
        self._bar_fill_id = None
        self._pill_bg_id = None
        self._pill_text_id = None
        self._quote_id = None
        self._fish_icon = None
        self._farm_icon = None
        try:
            suffix = "_light" if sum(int(theme.TEXT[i:i + 2], 16) for i in (1, 3, 5)) > 400 else ""
            base = Path(__file__).resolve().parent.parent / "assets"
            self._fish_icon = tk.PhotoImage(file=str(base / f"fish_icon{suffix}_24.png"))
            self._farm_icon = tk.PhotoImage(file=str(base / f"farm_icon{suffix}_24.png"))
        except Exception:
            pass
        self.canvas.bind("<Configure>", lambda _e: self.refresh())
        self.after_idle(self.refresh)

    # ------------------------------------------------------------ 基础绘制
    @staticmethod
    def _p(v):
        return theme.px(v)

    def _text(self, x, y, text, size=10, fill=None, weight="normal", anchor="nw", width=None, tags=None):
        kw = dict(text=text, fill=fill or theme.TEXT, font=theme.f(size, weight), anchor=anchor)
        if width:
            kw["width"] = theme.px(width)
            kw["justify"] = "left"
        if tags:
            kw["tags"] = tags
        return self.canvas.create_text(theme.px(x), theme.px(y), **kw)

    def _card(self, x1, y1, x2, y2, r=18):
        theme.rounded_rect(self.canvas, theme.px(x1), theme.px(y1), theme.px(x2), theme.px(y2),
                           theme.px(r), fill=theme.CARD, outline=theme.BORDER)

    def _link(self, x, y, text, command, size=9, fill=None, anchor="nw"):
        tag = f"link{id(command)}"
        tid = self._text(x, y, text, size=size, fill=fill or theme.ACCENT, weight="bold",
                         anchor=anchor, tags=(tag,))
        self.canvas.tag_bind(tag, "<Button-1>", lambda _e: command())
        return tid

    def _draw_background(self, w, h):
        self.canvas.delete("all")
        top = _mix(theme.BG, theme.CARD_SOFT, 0.45)
        bottom = _mix(theme.BG, "#000000" if theme.BG.startswith("#0") or theme.BG.startswith("#1") else "#FFFFFF", 0.02)
        bands = 80
        for i in range(bands):
            t = i / max(1, bands - 1)
            color = _mix(top, bottom, t)
            y1 = round(h * i / bands)
            y2 = round(h * (i + 1) / bands) + 1
            self.canvas.create_rectangle(0, y1, w, y2, fill=color, outline="")

    # ------------------------------------------------------------ 刷新
    def on_show(self):
        self.refresh()

    def refresh(self):
        w = max(1, self.canvas.winfo_width())
        h = max(1, self.canvas.winfo_height())
        if w < 100 or h < 100:
            return
        self._draw_background(w, h)
        state = self.app.state
        self._draw_hero(state)
        self._draw_cards()
        self._quote_label.configure(text=quotes.daily_quote(self._quote_day))
        self.tick(state)

    def _draw_hero(self, state):
        settings = self.app.settings
        self._text(22, 18, countdown.day_label(date.today()), 10, theme.MUTED)
        self._clock_id = self._text(22, 40, state.clock, 64, state.accent, "bold")
        phase = {
            "morning": "上午工作中", "afternoon": "工作中", "lunch": "午休中",
            "midday": "中午休息", "before": "还没上班", "after": "已下班", "rest": "休息日",
        }.get(state.phase, "工作中")
        accent = getattr(self.app, "signal_color", state.accent)
        self._pill_bg_id = theme.rounded_rect(
            self.canvas, self._p(24), self._p(150), self._p(116), self._p(174),
            self._p(12), fill=theme.ACCENT_SOFT, outline="",
        )
        self._pill_text_id = self._text(36, 154, phase, 9, accent, "bold")
        self._sub_id = self._text(128, 154, state.sub, 9, theme.TEXT_SUB)
        self._bar_bg_id = theme.rounded_rect(
            self.canvas, self._p(24), self._p(190), self._p(590), self._p(198),
            self._p(4), fill=theme.BORDER_SOFT, outline="",
        )
        self._bar_fill_id = theme.rounded_rect(
            self.canvas, self._p(24), self._p(190),
            self._p(24 + max(1, 566 * state.progress)), self._p(198),
            self._p(4), fill=accent, outline="",
        )
        self._link(24, 212, "写张便笺 →", lambda: self.app.show_tab("notes"))
        self._link(120, 212, "今日小结 →", self.app.show_summary, fill=theme.TEXT_SUB)
        self._text(24, 250, "每日一句", 9, theme.ACCENT, "bold")
        self._quote_id = self._text(92, 250, quotes.daily_quote(self._quote_day), 10, theme.TEXT_SUB)
        self._text(24, 276, countdown.schedule_summary(settings), 8, theme.MUTED)

        # right stats
        x = 650
        self._text(x, 20, "今天", 9, theme.MUTED, "bold")
        undone = len(_undone_sorted(self.store.todos))
        done = sum(1 for t in self.store.todos if t.get("done"))
        rows = [
            ("待办", f"{undone} 项未完成", f"已完成 {done}", "去处理 →", lambda: self.app.show_tab("todos")),
            ("农场", f"{self.store.farm.get('coins', 0)} 金币",
             f"{farm_core.ready_count(self.store.farm)} 份可收 · 田地 {len(self.store.farm.get('plots') or [])} 块",
             "去种地 →", lambda: self.app.show_tab("farm")),
            ("鱼塘", f"今天还能钓 {fishing_core.remaining(self.store.fish)} 条",
             f"鱼缸 {len(self.store.fish.get('tank') or [])} 条 · 鱼饵 {self.store.fish.get('bait', 0)} 个",
             "去钓鱼 →", lambda: self.app.show_tab("fishing")),
        ]
        y = 48
        for name, value, extra, action, command in rows:
            self._text(x, y, name, 9, theme.MUTED)
            self._link(900, y - 1, action, command, size=8)
            self._text(x, y + 20, value, 13, theme.TEXT, "bold")
            self._text(x, y + 43, extra, 8, theme.MUTED)
            self.canvas.create_line(self._p(x), self._p(y + 60), self._p(946), self._p(y + 60),
                                    fill=theme.BORDER_SOFT)
            y += 78

    def _draw_cards(self):
        h = max(1, self.canvas.winfo_height())
        top = 328
        bottom = min(646, h - 18)
        # left card
        self._card(22, top, 580, bottom)
        self._text(44, top + 22, "接下来", 12, theme.TEXT, "bold")
        self._link(500, top + 24, "全部待办 →", lambda: self.app.show_tab("todos"), size=8)
        items = _undone_sorted(self.store.todos)[:3]
        y = top + 70
        if not items:
            self._text(44, y, "待办都清空了，厉害。", 9, theme.MUTED)
        for todo in items:
            tag = f"todo{id(todo)}"
            self.canvas.create_oval(self._p(44), self._p(y + 3), self._p(58), self._p(y + 17),
                                    outline=theme.MUTED, width=1, tags=(tag,))
            self.canvas.tag_bind(tag, "<Button-1>", lambda _e, t=todo: self._complete(t))
            self._text(70, y, todo.get("text", ""), 9, theme.TEXT_SUB, width=360)
            due_text, due_kind = countdown.due_label(todo.get("due"), date.today())
            if due_text:
                color = {"overdue": theme.RED, "today": theme.AMBER}.get(due_kind, theme.MUTED)
                self._text(505, y, due_text, 8, color)
            y += 56
        self.canvas.create_line(self._p(44), self._p(bottom - 42), self._p(558), self._p(bottom - 42),
                                fill=theme.BORDER_SOFT)
        self._text(44, bottom - 30, "不用全部做完，今天先做一件就好。", 8, theme.MUTED)

        # right card
        self._card(598, top, 934, bottom)
        level, _cur, _need = farm_core.level_progress(self.store.farm.get("exp", 0))
        self._text(620, top + 22, "小世界", 12, theme.TEXT, "bold")
        self._text(674, top + 25, f"农场和鱼塘 · Lv.{level}", 8, theme.TEXT_SUB)
        self._link(880, top + 24, "去看看 →", lambda: self.app.show_tab("farm"), size=8)

        y = top + 70
        if self._farm_icon is not None:
            self.canvas.create_image(self._p(620), self._p(y), anchor="nw", image=self._farm_icon)
        self._text(654, y + 1, "农场", 10, theme.TEXT)
        self._text(654, y + 22, f"{self.store.farm.get('coins', 0)} 金币 · {farm_core.ready_count(self.store.farm)} 份可收", 8, theme.MUTED)
        self._link(880, y - 1, "去农场 →", lambda: self.app.show_tab("farm"), size=8)
        y += 62
        if self._fish_icon is not None:
            self.canvas.create_image(self._p(620), self._p(y), anchor="nw", image=self._fish_icon)
        self._text(654, y + 1, "鱼塘", 10, theme.TEXT)
        self._text(654, y + 22, f"还能钓 {fishing_core.remaining(self.store.fish)} 条", 8, theme.MUTED)
        self._link(880, y - 1, "去钓鱼 →", lambda: self.app.show_tab("fishing"), size=8)
        self.canvas.create_line(self._p(620), self._p(top + 205), self._p(912), self._p(top + 205),
                                fill=theme.BORDER_SOFT)
        self._text(620, top + 222, "桌宠在桌面上，自己待着。", 8, theme.TEXT_SUB)
        self._text(620, top + 242, "这里只放小世界和一点点安静。", 8, theme.MUTED)
        self._link(620, top + 266, "今日小结 →", self.app.show_summary, size=8)

    def _complete(self, todo):
        msg = self.app.set_todo_done(todo, True)
        if msg:
            self.app.toast(msg, "ok", 4200)
        self.refresh()

    # ------------------------------------------------------------ 每秒更新
    def tick(self, state):
        if not self.winfo_exists() or self._clock_id is None:
            return
        try:
            if self._quote_day != date.today():
                self._quote_day = date.today()
                self._quote_label.configure(text=quotes.daily_quote(self._quote_day))
                self.canvas.itemconfigure(self._quote_id, text=quotes.daily_quote(self._quote_day))
            color = getattr(self.app, "signal_color", state.accent)
            self.canvas.itemconfigure(self._clock_id, text=state.clock, fill=color)
            self.canvas.itemconfigure(self._sub_id, text=state.sub)
            w = 566 * max(0.0, min(1.0, state.progress))
            self.canvas.coords(self._bar_fill_id, self._p(24), self._p(190),
                               self._p(24 + max(1, w)), self._p(198))
            self.canvas.itemconfigure(self._bar_fill_id, fill=color)
            phase = {
                "morning": "上午工作中", "afternoon": "工作中", "lunch": "午休中",
                "midday": "中午休息", "before": "还没上班", "after": "已下班", "rest": "休息日",
            }.get(state.phase, "工作中")
            if state.phase in ("morning", "afternoon"):
                bg, fg = theme.ACCENT_SOFT, theme.ACCENT
            elif state.phase in ("lunch", "midday"):
                bg, fg = theme.AMBER_SOFT, theme.AMBER
            else:
                bg, fg = theme.GREEN_SOFT, theme.GREEN
            self.canvas.itemconfigure(self._pill_bg_id, fill=bg)
            self.canvas.itemconfigure(self._pill_text_id, text=phase, fill=fg)
        except Exception:
            pass
