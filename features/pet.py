"""桌宠窗口：一只透明背景的小家伙，会呼吸、眨眼、被摸、被喂。"""
from __future__ import annotations

import math
import random
import time

import tkinter as tk

from core import farm as farm_core, pet as pet_core, theme, widgets

TRANSPARENT = "#FE01FE"
FALLBACK_BG = "#F7F9FD"

WIDTH, HEIGHT = 224, 252


class PetWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.store = app.store
        self.visible = False
        self._boss_hidden = False
        self._drag = None
        self._dragged = False
        self._speech = ""
        self._speech_until = 0.0
        self._t = 0.0
        self._next_blink = time.time() + random.uniform(2.5, 5.0)
        self._blink_until = 0.0
        self._hearts = []
        self._last_frame = time.time()
        self._context_menu = None

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=TRANSPARENT)
        self.canvas = tk.Canvas(self, width=theme.px(WIDTH), height=theme.px(HEIGHT),
                                bg=TRANSPARENT, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self._transparent = True
        try:
            self.wm_attributes("-transparentcolor", TRANSPARENT)
        except Exception:
            self._transparent = False
            self.configure(bg=FALLBACK_BG)
            self.canvas.configure(bg=FALLBACK_BG)

        self.canvas.bind("<Button-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._motion)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Double-Button-1>", lambda _e: self._play())
        self.canvas.bind("<Button-3>", self._menu)

        pos = self.store.pet.get("pos") or {}
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        width, height = theme.px(WIDTH), theme.px(HEIGHT)
        x = int(pos.get("x", sw - width - theme.px(40)))
        y = int(pos.get("y", sh - height - theme.px(80)))
        x = max(-theme.px(20), min(x, sw - width + theme.px(20)))
        y = max(0, min(y, sh - theme.px(80)))
        self.geometry(f"{width}x{height}+{x}+{y}")
        self._animate()

    # ------------------------------------------------------------ 显示 / 隐藏
    def show(self):
        self.store.pet["hidden"] = False
        self.deiconify()
        self.attributes("-topmost", True)
        self.lift()
        self.visible = True
        self._boss_hidden = False
        self._say(pet_core.speech(self.store.pet), 3500)
        self.app._refresh_pet_button()

    def hide(self):
        self.close_menu()
        self.store.pet["hidden"] = True
        self.withdraw()
        self.visible = False
        self.app.settings["pet_visible"] = False
        self.app.mark_dirty(200)
        self.app._refresh_pet_button()

    def boss_hide(self):
        if self.visible:
            self._boss_hidden = True
            self.withdraw()

    def boss_show(self):
        if self._boss_hidden and not self.store.pet.get("hidden"):
            self.deiconify()
            self.attributes("-topmost", True)
            self._boss_hidden = False
            self.visible = True

    # ------------------------------------------------------------ 交互
    def _press(self, event):
        self._drag = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())
        self._dragged = False

    def _motion(self, event):
        if not self._drag:
            return
        dx = event.x_root - self._drag[0] - self.winfo_x()
        dy = event.y_root - self._drag[1] - self.winfo_y()
        if abs(dx) > 3 or abs(dy) > 3:
            self._dragged = True
        self.geometry(f"+{event.x_root - self._drag[0]}+{event.y_root - self._drag[1]}")

    def _release(self, _event=None):
        if self._drag and self._dragged:
            self.store.pet["pos"] = {"x": self.winfo_x(), "y": self.winfo_y()}
            self.app.mark_dirty(400)
        elif self._drag and not self._dragged:
            self._pat()
        self._drag = None

    def _pat(self):
        ok, msg = pet_core.pat(self.store.pet)
        if not ok:
            self._say(msg, 2500)
            return
        self.store.bump("pats")
        self._say(pet_core.speech(self.store.pet, "pat"), 3200)
        for _ in range(3):
            self._hearts.append({
                "x": random.uniform(70, 155),
                "y": random.uniform(150, 180),
                "life": 1.0,
            })
        self.app.mark_dirty(400)

    def _play(self):
        ok, msg = pet_core.play(self.store.pet)
        self._say(msg if not ok else pet_core.speech(self.store.pet, "play"), 3500)
        if ok:
            self.app.mark_dirty(400)

    def _say(self, text: str, ms: int = 4000):
        self._speech = text or ""
        self._speech_until = time.time() + ms / 1000.0

    def say(self, text: str, ms: int = 4000):
        self._say(text, ms)

    # ------------------------------------------------------------ 右键菜单
    def _menu(self, event):
        self.close_menu()
        self._context_menu = widgets.ContextMenu(self, width=224)
        self._context_menu.set_rows(self._main_rows())
        self._context_menu.show(event.x_root, event.y_root)

    def close_menu(self):
        if self._context_menu is not None:
            try:
                self._context_menu.close()
            except Exception:
                pass
            self._context_menu = None

    def _main_rows(self):
        pet = self.store.pet
        level = pet_core.level_from_exp(pet.get("exp", 0))
        sleeping = bool(pet.get("sleeping"))
        return [
            {"type": "header", "dot": theme.PINK, "title": pet.get("name", "团子"),
             "meta": f"Lv.{level} · {pet_core.mood_text(pet)}"},
            {"type": "item", "text": "摸摸", "hint": "心情 +3", "command": self._pat},
            {"type": "item", "text": "陪它玩", "hint": "心情 +8", "command": self._play},
            {"type": "item", "text": "叫醒它" if sleeping else "哄它睡觉",
             "hint": "" if sleeping else "回精力", "command": self._sleep},
            {"type": "item", "text": "喂点东西", "arrow": True, "command": self._show_food},
            {"type": "separator"},
            {"type": "item", "text": "打开桌角", "command": self.app.show_all},
            {"type": "item", "text": "藏起来", "command": self.hide},
        ]

    def _show_main(self):
        if self._context_menu is not None:
            self._context_menu.set_rows(self._main_rows())
        return "keep"

    def _show_food(self):
        if self._context_menu is not None:
            self._context_menu.set_rows(self._food_rows())
        return "keep"

    def _food_rows(self):
        pet = self.store.pet
        rows = [
            {"type": "item", "text": "‹ 返回", "command": self._show_main},
            {"type": "header", "dot": theme.AMBER, "title": "喂点东西",
             "meta": f"饱食 {int(pet.get('hunger', 0))}"},
        ]
        inventory = self.store.farm.get("inventory") or {}
        crops = []
        for crop_id in farm_core.CROP_ORDER:
            count = inventory.get(crop_id, 0)
            if count <= 0:
                continue
            crop = farm_core.CROPS[crop_id]
            crops.append({
                "type": "item", "text": f"{crop.name} ×{count}",
                "hint": f"饱食 +{crop.hunger}",
                "command": lambda c=crop_id: self._feed_crop_keep(c),
            })
        if crops:
            rows.extend(crops)
        else:
            rows.append({"type": "note", "text": "仓库里还没有作物，去农场收一点。"})
        rows.append({"type": "separator"})
        for treat_id in pet_core.TREAT_ORDER:
            treat = pet_core.TREATS[treat_id]
            rows.append({
                "type": "item", "text": treat["name"],
                "hint": f"{treat['price']} 金币",
                "command": lambda t=treat_id: self._buy_treat_keep(t),
            })
        rows.append({"type": "separator"})
        rows.append({"type": "item", "text": "去小卖部…", "command": self._open_shop})
        return rows

    def _feed_crop_keep(self, crop_id):
        self._feed_crop(crop_id)
        if self._context_menu is not None:
            self._context_menu.set_rows(self._food_rows())
        return "keep"

    def _buy_treat_keep(self, treat_id):
        self._buy_treat(treat_id)
        if self._context_menu is not None:
            self._context_menu.set_rows(self._food_rows())
        return "keep"

    def _open_shop(self):
        self.app.show_shop("treats")

    def _feed_crop(self, crop_id):
        ok, msg = pet_core.feed_crop(self.store.farm, self.store.pet, crop_id)
        self._say(msg if not ok else pet_core.speech(self.store.pet, "feed"), 3500)
        if ok:
            self.store.bump("feeds")
            self.app.mark_dirty(400)

    def _buy_treat(self, treat_id):
        ok, msg = pet_core.buy_treat(self.store.farm, self.store.pet, treat_id)
        self._say(msg if not ok else pet_core.speech(self.store.pet, "feed"), 3500)
        if ok:
            self.store.bump("feeds")
            self.app.mark_dirty(400)

    def _sleep(self):
        msg = pet_core.toggle_sleep(self.store.pet)
        self._say(msg, 3000)
        self.app.mark_dirty(400)

    # ------------------------------------------------------------ 动画
    def _animate(self):
        if not self.winfo_exists():
            return
        now = time.time()
        dt = min(0.4, max(0.0, now - self._last_frame))
        self._last_frame = now
        self._t += dt
        if self.visible and not self._boss_hidden:
            try:
                self._draw(now, dt)
            except Exception:
                pass
        self.after(110, self._animate)

    def _draw(self, now, dt):
        pet = self.store.pet
        skin = pet_core.skin_colors(pet.get("skin", "cream"))
        canvas = self.canvas
        canvas.delete("all")

        if not self._transparent:
            theme.rounded_rect(canvas, 4, 4, WIDTH - 4, HEIGHT - 4, 16,
                               fill=FALLBACK_BG, outline=theme.BORDER)

        sleeping = bool(pet.get("sleeping"))
        speed = 0.7 if sleeping else 1.6
        bob = math.sin(self._t * speed) * (1.2 if sleeping else 2.6)
        base_y = 6 + bob
        if sleeping:
            base_y = 10 + math.sin(self._t * 0.8) * 1.2

        blinking = now < self._blink_until
        if now > self._next_blink:
            self._blink_until = now + 0.16
            self._next_blink = now + random.uniform(2.4, 6.0)
            blinking = True

        # 影子
        canvas.create_oval(68, 236, 156, 248, fill="#E4E8F1", outline="")

        # 尾巴
        sway = math.sin(self._t * 1.7) * 5
        canvas.create_oval(144 + sway, 186 + base_y, 178 + sway, 214 + base_y,
                           fill=skin["body"], outline="")

        # 耳朵
        canvas.create_polygon(70, 165 + base_y, 76, 126 + base_y, 102, 152 + base_y,
                              fill=skin["body"], outline="")
        canvas.create_polygon(154, 165 + base_y, 148, 126 + base_y, 122, 152 + base_y,
                              fill=skin["body"], outline="")
        canvas.create_polygon(78, 158 + base_y, 81, 137 + base_y, 94, 151 + base_y,
                              fill=skin["cheek"], outline="")
        canvas.create_polygon(146, 158 + base_y, 143, 137 + base_y, 130, 151 + base_y,
                              fill=skin["cheek"], outline="")

        # 身体
        canvas.create_oval(62, 148 + base_y, 162, 228 + base_y, fill=skin["body"], outline="")
        canvas.create_oval(82, 178 + base_y, 142, 222 + base_y, fill=skin["belly"], outline="")

        # 脚
        foot = theme.darken(skin["body"], 0.07)
        canvas.create_oval(68, 220 + base_y, 100, 242 + base_y, fill=foot, outline="")
        canvas.create_oval(124, 220 + base_y, 156, 242 + base_y, fill=foot, outline="")

        # 眼睛
        eye_y = 182 + base_y
        if sleeping:
            canvas.create_arc(80, eye_y - 6, 96, eye_y + 6, start=200, extent=140,
                              style="arc", outline=theme.TEXT, width=2)
            canvas.create_arc(128, eye_y - 6, 144, eye_y + 6, start=200, extent=140,
                              style="arc", outline=theme.TEXT, width=2)
        elif blinking:
            canvas.create_line(82, eye_y, 94, eye_y, fill=theme.TEXT, width=2)
            canvas.create_line(130, eye_y, 142, eye_y, fill=theme.TEXT, width=2)
        else:
            canvas.create_oval(82, eye_y - 8, 94, eye_y + 6, fill=theme.TEXT, outline="")
            canvas.create_oval(130, eye_y - 8, 142, eye_y + 6, fill=theme.TEXT, outline="")
            canvas.create_oval(84, eye_y - 6, 89, eye_y - 1, fill=theme.WHITE, outline="")
            canvas.create_oval(132, eye_y - 6, 137, eye_y - 1, fill=theme.WHITE, outline="")

        # 腮红
        canvas.create_oval(72, eye_y + 6, 88, eye_y + 14, fill=skin["cheek"], outline="")
        canvas.create_oval(136, eye_y + 6, 152, eye_y + 14, fill=skin["cheek"], outline="")

        # 嘴巴
        mouth_y = eye_y + 14
        if pet_core.mood_key(self.store.pet) in ("sad", "hungry"):
            canvas.create_arc(103, mouth_y + 2, 121, mouth_y + 16, start=20, extent=140,
                              style="arc", outline=theme.TEXT, width=2)
        else:
            canvas.create_arc(103, mouth_y - 4, 111, mouth_y + 6, start=200, extent=140,
                              style="arc", outline=theme.TEXT, width=2)
            canvas.create_arc(113, mouth_y - 4, 121, mouth_y + 6, start=200, extent=140,
                              style="arc", outline=theme.TEXT, width=2)

        if sleeping:
            canvas.create_text(160, 130 + base_y, text="z", fill=theme.MUTED, font=theme.f(9, "bold"))
            canvas.create_text(172, 118 + base_y, text="Z", fill=theme.MUTED, font=theme.f(11, "bold"))

        # 爱心
        for heart in self._hearts:
            heart["life"] -= dt * 0.8
            heart["y"] -= dt * 22
            if heart["life"] > 0:
                canvas.create_text(heart["x"], heart["y"], text="♥", fill=theme.PINK,
                                   font=theme.f(10, "bold"))
        self._hearts = [h for h in self._hearts if h["life"] > 0]

        # 对话气泡
        if self._speech and time.time() < self._speech_until:
            self._draw_bubble(canvas, self._speech)
        canvas.scale("all", 0, 0, theme.SCALE, theme.SCALE)

    def _draw_bubble(self, canvas, text):
        x1, y1, x2, y2 = 16, 6, WIDTH - 16, 62
        theme.rounded_rect(canvas, x1, y1, x2, y2, 12, fill=theme.WHITE,
                           outline=theme.BORDER)
        canvas.create_polygon(100, y2 - 1, 124, y2 - 1, 112, y2 + 10, fill=theme.WHITE,
                              outline=theme.BORDER)
        canvas.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=text, fill=theme.TEXT,
                           font=theme.f(9), width=theme.px(x2 - x1 - 20), justify="center")
