"""小卖部：种子和团子的零食。

它不另开窗口，直接铺在面板里——这样永远不会跑到主窗口后面去。
"""
from __future__ import annotations

import tkinter as tk

from core import countdown, farm as farm_core, pet as pet_core, theme, widgets


class ShopPanel(tk.Frame):
    def __init__(self, master, app, on_close, tab="seeds"):
        super().__init__(master, bg=theme.BG)
        self.app = app
        self.store = app.store
        self.on_close = on_close
        self._tab = "seeds" if tab != "treats" else "treats"
        self._build()
        self._refresh()

    # ------------------------------------------------------------ 结构
    def _build(self):
        head = tk.Frame(self, bg=theme.BG)
        head.pack(fill="x")
        widgets.FlatButton(head, "← 返回农场", kind="ghost", bg=theme.BG, size=9,
                           padx=10, pady=4, command=self.close).pack(side="left")
        tk.Label(head, text="小卖部", bg=theme.BG, fg=theme.TEXT,
                 font=theme.f(13, "bold")).pack(side="left", padx=(10, 0))
        self.coin_label = tk.Label(head, text="", bg=theme.BG, fg=theme.AMBER,
                                   font=theme.f(9, "bold"))
        self.coin_label.pack(side="right")

        sub = tk.Frame(self, bg=theme.BG)
        sub.pack(fill="x", pady=(4, 8))
        tk.Label(sub, text="金币来自卖菜：买种子种下去，或者换零食喂团子。",
                 bg=theme.BG, fg=theme.MUTED, font=theme.f(8)).pack(side="left")

        self.segment = widgets.Segmented(
            self, ["种子", "零食"], active=0 if self._tab == "seeds" else 1,
            bg=theme.BG, command=self._switch,
        )
        self.segment.pack(anchor="w", pady=(0, 8))

        card = widgets.Card(self, padding=10)
        card.pack(fill="both", expand=True)
        self.scroll = widgets.ScrollFrame(card.body, bg=theme.CARD)
        self.scroll.pack(fill="both", expand=True)
        self.inner = self.scroll.inner

    def _switch(self, index):
        self._tab = "seeds" if index == 0 else "treats"
        self._refresh()

    def close(self):
        if self.on_close:
            self.on_close()

    # ------------------------------------------------------------ 列表
    def _refresh(self):
        self.coin_label.configure(text=f"金币 {self.store.farm.get('coins', 0)}")
        for child in self.inner.winfo_children():
            child.destroy()
        if self._tab == "seeds":
            self._seeds()
        else:
            self._treats()

    def _row(self):
        card = tk.Frame(self.inner, bg=theme.CARD_SOFT, highlightthickness=1,
                        highlightbackground=theme.BORDER_SOFT)
        card.pack(fill="x", padx=4, pady=3)
        body = tk.Frame(card, bg=theme.CARD_SOFT)
        body.pack(fill="x", padx=theme.px(12), pady=theme.px(9))
        return body

    def _seeds(self):
        level = farm_core.level_from_exp(self.store.farm.get("exp", 0))
        seeds = self.store.farm.get("seeds") or {}
        for crop_id in farm_core.CROP_ORDER:
            crop = farm_core.CROPS[crop_id]
            locked = level < crop.unlock
            body = self._row()
            left = tk.Frame(body, bg=theme.CARD_SOFT)
            left.pack(side="left", fill="x", expand=True)
            title = tk.Frame(left, bg=theme.CARD_SOFT)
            title.pack(fill="x")
            tk.Label(title, text=crop.name, bg=theme.CARD_SOFT, fg=theme.TEXT,
                     font=theme.f(10, "bold")).pack(side="left")
            tk.Label(title, text=f"持有 {seeds.get(crop_id, 0)}", bg=theme.CARD_SOFT,
                     fg=theme.MUTED, font=theme.f(8)).pack(side="left", padx=(8, 0))
            if locked:
                tk.Label(title, text=f"农场 {crop.unlock} 级解锁", bg=theme.AMBER_SOFT,
                         fg=theme.AMBER, font=theme.f(7, "bold"), padx=6).pack(side="left", padx=(8, 0))
            tk.Label(left, text=f"{crop.tagline} · 生长 {countdown.human(crop.grow)} · 卖 {crop.sell} 金币",
                     bg=theme.CARD_SOFT, fg=theme.MUTED, font=theme.f(8), anchor="w").pack(fill="x")

            tk.Label(body, text=f"{crop.seed_cost} 金币", bg=theme.CARD_SOFT, fg=theme.AMBER,
                     font=theme.f(9, "bold")).pack(side="right", padx=(8, 10))
            btn = widgets.FlatButton(body, "购买", kind="primary", size=8, padx=10, pady=4,
                                     bg=theme.CARD_SOFT,
                                     command=lambda c=crop_id: self._buy_seed(c))
            btn.pack(side="right")
            if locked:
                btn.set_enabled(False)

    def _treats(self):
        for treat_id in pet_core.TREAT_ORDER:
            treat = pet_core.TREATS[treat_id]
            body = self._row()
            left = tk.Frame(body, bg=theme.CARD_SOFT)
            left.pack(side="left", fill="x", expand=True)
            tk.Label(left, text=treat["name"], bg=theme.CARD_SOFT, fg=theme.TEXT,
                     font=theme.f(10, "bold"), anchor="w").pack(fill="x")
            effects = []
            if treat.get("hunger"):
                effects.append(f"饱食 +{treat['hunger']}")
            if treat.get("mood"):
                effects.append(f"心情 +{treat['mood']}")
            if treat.get("energy"):
                effects.append(f"精力 +{treat['energy']}")
            effects.append(f"经验 +{treat['exp']}")
            tk.Label(left, text=treat["desc"] + " · " + " · ".join(effects),
                     bg=theme.CARD_SOFT, fg=theme.MUTED, font=theme.f(8), anchor="w").pack(fill="x")
            tk.Label(body, text=f"{treat['price']} 金币", bg=theme.CARD_SOFT, fg=theme.AMBER,
                     font=theme.f(9, "bold")).pack(side="right", padx=(8, 10))
            widgets.FlatButton(body, "买下喂它", kind="soft", size=8, padx=9, pady=4,
                               bg=theme.CARD_SOFT,
                               command=lambda t=treat_id: self._buy_treat(t)).pack(side="right")

    # ------------------------------------------------------------ 购买
    def _buy_seed(self, crop_id):
        ok, msg = farm_core.buy_seed(self.store.farm, crop_id)
        self.app.toast(msg, "ok" if ok else "warn", 3000)
        if ok:
            self.app.mark_dirty(300)
            self._refresh()

    def _buy_treat(self, treat_id):
        ok, msg = pet_core.buy_treat(self.store.farm, self.store.pet, treat_id)
        self.app.toast(msg, "ok" if ok else "warn", 3500)
        if ok:
            self.store.bump("feeds")
            self.app.pet_say("谢谢！", 3500)
            self.app.mark_dirty(300)
            self._refresh()
