"""把 Store 组装成前端要用的 state。

重点：状态必须能区分 loading / ready / empty / failed。
- failed：读不了数据 —— 前端显示重试，而不是「0 金币 / 0 块田」。
- empty：数据读到了，但里面确实没东西 —— 用空态文案，不用失败文案。
"""
from __future__ import annotations
from core import mystery

import time
from datetime import date, datetime
from typing import Dict, List, Optional

from core import config, countdown, farm as farm_core, fishing as fishing_core, pet as pet_core, quotes, reminders
from core.store import NOTE_COLORS, NOTE_COLOR_ORDER

from .art import ArtLibrary

# 旧存档的便笺颜色名 → 新粉彩（与 backend/actions.py 保持一致）
LEGACY_NOTE_COLORS = {
    "yellow": "butter",
    "blue": "sky",
    "green": "sage",
    "pink": "blush",
    "purple": "lilac",
}


def normalize_note_color(value) -> str:
    if value in NOTE_COLORS:
        return value
    return LEGACY_NOTE_COLORS.get(value or "", NOTE_COLOR_ORDER[0])

PHASE_LABEL = {
    "morning": "上午",
    "lunch": "午休",
    "midday": "中午",
    "afternoon": "下午",
    "before": "还没上班",
    "after": "下班了",
    "rest": "休息日",
}

# 桌宠可用状态，不再有「饿了 / 困了」这种索取感标签
PET_MOOD_TEXT = {
    "happy": "心情很好",
    "ok": "还不错",
    "sad": "有点安静",
    "hungry": "在打盹",
    "sleepy": "在打盹",
    "sleeping": "睡着了",
}


def iso(value) -> Optional[str]:
    return value.isoformat() if hasattr(value, "isoformat") else value


def _quick_note_text(note: Dict) -> str:
    body = (note.get("body") or "").strip()
    head = body.splitlines()[0] if body else ""
    return head[:28]


def todo_row(todo: Dict, today: date) -> Dict:
    """一条待办在界面上的样子（列表 / 概览 / 提醒卡共用）。"""
    due_text, due_kind = countdown.due_label(todo.get("due"), today)
    moment = reminders.to_datetime(todo.get("remind_at"))
    return {
        "id": todo.get("id"),
        "text": todo.get("text", ""),
        "done": bool(todo.get("done")),
        "priority": int(todo.get("priority") or 2),
        "due": iso(todo.get("due")),
        "due_text": due_text,
        "due_kind": due_kind,
        "remind_at": todo.get("remind_at"),
        "remind_text": reminders.format_reminder(todo.get("remind_at"), today) if moment else "",
    }


def reminder_card(todo: Dict, now: datetime) -> Dict:
    """右下角提醒卡的数据。文案温和：到点了也只是「这有一件事」。"""
    moment = reminders.to_datetime(todo.get("remind_at"))
    minutes = round((now - moment).total_seconds() / 60) if moment else 0
    if minutes <= 0:
        sub = "到时间了。想做就先做，不想做也可以改个时间。"
    elif minutes < 60:
        sub = f"这是 {minutes} 分钟前的提醒。不着急，按你的节奏来。"
    else:
        sub = f"这是 {minutes // 60} 小时前的提醒。可以稍后，也可以直接关掉。"
    return {
        "id": todo.get("id"),
        "text": todo.get("text", ""),
        "remind_at": todo.get("remind_at"),
        "remind_text": reminders.format_reminder(todo.get("remind_at"), now.date()),
        "late": minutes > 10,
        "sub": sub,
    }


def farm_plots(farm: Dict, now: Optional[float] = None, art: Optional["ArtLibrary"] = None) -> List[Dict]:
    now = now if now is not None else time.time()
    level = farm_core.level_from_exp(farm.get("exp", 0))
    rows = []
    for index in range(len(farm.get("plots") or [])):
        status = farm_core.plot_status(farm, index, now)
        state = status["state"]
        row = {"index": index, "state": state, "remain": int(status.get("remain") or 0),
               "frac": round(float(status.get("frac") or 0), 3), "watered": status.get("watered", False),
               "mystery": status.get("mystery", False), "crop": None, "crop_name": "", "leaf": "", "fruit": "",
               "ready_text": "", "grow_text": "", "can_plant": state == "empty",
               "art_url": None, "art_stage": None, "plot_bg_url": None, "art_review": "ok"}
        crop = status.get("crop")
        # 地块底图：干净的土（第二批成品，表面没有种子坑）。
        # 浇过水换深色版，两张轮廓逐像素一致，已浇水/没浇水只是换图。
        if art is not None:
            row["plot_bg_url"] = art.plot("watered" if status.get("watered") else "empty")
        if crop is not None:
            row["crop"] = crop.id
            row["crop_name"] = crop.name
            row["leaf"] = crop.leaf
            row["fruit"] = crop.fruit
            if art is not None:
                # 生长进度 → 4 个逻辑阶段（0 刚播种 / 1 幼苗 / 2 生长 / 3 成熟）
                if state == "ready":
                    stage = 3
                else:
                    frac = float(status.get("frac") or 0)
                    stage = 0 if frac < 0.15 else (1 if frac < 0.5 else 2)
                row["art_stage"] = stage
                asset = art.crop(crop.id, stage)
                if asset:
                    row["art_url"] = asset["url"]
                    row["art_review"] = asset.get("review", "ok")
            if state == "ready":
                row["ready_text"] = "可以收了"
            else:
                row["grow_text"] = f"{max(0, row['remain']) // 60} 分钟后" if row["remain"] >= 60 else "快好了"
        rows.append(row)
    # 能在当前等级种下的种子
    seeds = []
    for crop_id in farm_core.PLANTABLE_ORDER:
        crop = farm_core.CROPS.get(crop_id)
        if not crop:
            continue
        count = int((farm.get("seeds") or {}).get(crop_id, 0))
        unlocked = level >= crop.unlock
        if count <= 0 and not unlocked:
            continue
        seeds.append({"id": crop_id, "name": crop.name, "count": count, "unlock": crop.unlock,
                      "sell": crop.sell, "seed_cost": crop.seed_cost, "unlocked": unlocked,
                      "tagline": crop.tagline})
    inventory = []
    for crop_id, count in (farm.get("inventory") or {}).items():
        crop = farm_core.CROPS.get(crop_id)
        if crop and count:
            inventory.append({"id": crop_id, "name": crop.name, "count": int(count),
                              "sell": crop.sell, "fruit": crop.fruit})
    return rows, seeds, inventory


_ART_CACHE: Dict[str, "ArtLibrary"] = {}


def get_art() -> "ArtLibrary":
    """美术清单只读一次；出错也只读一次，不要每个请求都去碰磁盘。"""
    if "lib" not in _ART_CACHE:
        try:
            _ART_CACHE["lib"] = ArtLibrary()
        except Exception as exc:  # 清单坏了也不能让界面挂掉
            lib = ArtLibrary.__new__(ArtLibrary)
            lib.art_root = config.app_root() / "assets" / "art"
            lib.manifest_path = lib.art_root / "manifests" / "art.json"
            lib.status = "invalid"
            lib.error = str(exc)
            lib.data = {}
            _ART_CACHE["lib"] = lib
    return _ART_CACHE["lib"]


def build(store, status: Optional[str] = None, error: str = "", now: Optional[datetime] = None) -> Dict:
    """组装完整 state。status 只能是 ready / empty / failed；不给就按数据自己判断。"""
    now = now or datetime.now()
    today = now.date()
    art = get_art()
    base: Dict = {
        "status": status,
        "error": error,
        "version": config.VERSION,
        "schema": config.SCHEMA_VERSION,
        "now": now.strftime("%Y-%m-%d %H:%M:%S"),
        "today": today.isoformat(),
        "notice": "",
        "art": art.summary() if art is not None else {"status": "missing"},
    }
    if store is None:
        return base

    settings = store.settings
    st = countdown.compute(now, settings)
    weekday = countdown.WEEKDAY_NAMES[today.weekday()]

    todos = sorted(
        store.todos,
        key=lambda t: (bool(t.get("done")), t.get("due") or "9999", float(t.get("order") or 0)),
    )
    todo_rows = [todo_row(t, today) for t in todos]
    open_rows = [r for r in todo_rows if not r["done"]]

    notes = sorted(store.notes, key=lambda n: float(n.get("updated") or 0), reverse=True)
    note_rows = [
        {
            "id": n.get("id"),
            "title": (n.get("title") or "无标题").strip() or "无标题",
            "body": n.get("body") or "",
            "preview": _quick_note_text(n),
            "color": normalize_note_color(n.get("color")),
            "updated": float(n.get("updated") or 0),
            "updated_text": time.strftime("%m-%d %H:%M", time.localtime(float(n.get("updated") or 0))),
            "chars": len((n.get("body") or "").strip()),
        }
        for n in notes
    ]

    farm = store.farm
    plots, seeds, inventory = farm_plots(farm, art=art)
    level, exp_in, exp_need = farm_core.level_progress(farm.get("exp", 0))
    fish = store.fish
    fishing_core.remaining(fish, today)  # 跨天时把每日次数归零

    def _fish_art(fish_id: str) -> Optional[str]:
        asset = art.fish(fish_id) if art is not None else None
        return asset["url"] if asset else None

    crab_url = art.crab() if art is not None else None
    plant_urls = {
        kind: (art.plant(kind) if art is not None else None)
        for kind in ("ribbon", "broad", "tall")
    }
    plot_urls = {
        kind: (art.plot(kind) if art is not None else None)
        for kind in ("empty", "watered", "sprout_small", "sprout_mid")
    }
    prop_urls = {
        kind: (art.prop(kind) if art is not None else None)
        for kind in ("wateringcan", "fence")
    }

    fish_inventory = []
    for fish_id, count in (fish.get("inventory") or {}).items():
        info = fishing_core.FISH.get(fish_id)
        if info and count:
            rarity_label = fishing_core.rarity_info(info.rarity)[0]
            fish_inventory.append({"id": fish_id, "name": info.name, "count": int(count),
                                   "price": info.price, "color": info.color, "rarity": info.rarity,
                                   "rarity_text": rarity_label, "desc": info.desc,
                                   "thumb_url": _fish_art(fish_id)})
    tank = []
    for index, fish_id in enumerate(fish.get("tank") or []):
        info = fishing_core.FISH.get(fish_id)
        if info:
            tank.append({"index": index, "id": fish_id, "name": info.name, "color": info.color,
                         "rarity": info.rarity, "desc": info.desc,
                         "thumb_url": _fish_art(fish_id)})

    pet = store.pet
    pet_level, pet_exp, pet_need = pet_core.level_progress(pet.get("exp", 0))
    stats = store.stats(today)
    quiet = quiet_state(settings, now)

    if status is None:
        onboarding = store.data.get("onboarding") is True
        has_own_note = any((n.get("title") or "") != "使用小抄" for n in store.notes)
        status = "empty" if (onboarding and not open_rows and not has_own_note) else "ready"

    # 安静模式：桌宠主动说话和提醒卡都停，但只暂停、不丢
    due_reminders = [] if quiet["active"] else [reminder_card(t, now) for t in reminders.due_todos(store.todos, now)]
    pending = pending_reminder_cards(store.todos, now)

    base.update({
        # 数据读到了就是 ready。只有「一条待办、一张自己的便笺都没有」才算空态；
        # 农场/鱼塘是常驻小世界，数据在就一定可玩，不能算空。
        "status": status if status in ("ready", "empty") else "ready",
        "clock": {
            "phase": st.phase,
            "label": PHASE_LABEL.get(st.phase, ""),
            "title": st.title,
            "clock": st.clock,
            "sub": st.sub,
            "detail": st.detail,
            "progress": round(float(st.progress), 4),
            "work_remaining": int(st.work_remaining),
            "day_remaining": int(st.day_remaining),
            "human_day_remaining": countdown.human(st.day_remaining) if st.day_remaining else "",
            "is_workday": bool(st.is_workday),
        },
        "day": f"{weekday} · {today.month:02d}-{today.day:02d}",
        "quote": quotes.daily_quote(today),
        "schedule": countdown.schedule_summary(settings),
        "has_schedule": bool(settings.get("morning_start") and settings.get("afternoon_end")),
        "todos": todo_rows,
        "todos_open": open_rows,
        "notes": note_rows,
        "note_colors": [{"id": key, "hex": value} for key, value in NOTE_COLORS.items()],
        "note_color_order": list(NOTE_COLOR_ORDER),
        "farm": {
            "coins": int(farm.get("coins", 0)),
            "exp": int(farm.get("exp", 0)),
            "level": level,
            "exp_in": exp_in,
            "exp_need": exp_need,
            "plots": plots,
            "plot_count": len(plots),
            "empty": sum(1 for p in plots if p["state"] == "empty"),
            "growing": sum(1 for p in plots if p["state"] == "growing"),
            "ready": sum(1 for p in plots if p["state"] == "ready"),
            "waterable": farm_core.waterable_count(farm),
            "seeds": seeds,
            "inventory": inventory,
            "harvested": int(farm.get("harvested", 0)),
            "showcase": farm.get("showcase") or [],
            # 初始必须能种：新手种子免费送，0 金币也能玩
            "free_seed": "carrot" if not any(s["count"] > 0 for s in seeds) else "",
            "plot_art": plot_urls,
            "props": prop_urls,
            "mystery_offer": {
                "price": mystery.daily_offer(today)["price"],
                "bought": farm.get("mystery_day") == today.isoformat() and bool(farm.get("mystery_bought")),
            },
            "gift_today": farm.get("overtime_seed_gift_day") == today.isoformat(),
        },
        "fish": {
            "remaining": fishing_core.remaining(fish, today),
            "limit": fishing_core.DAILY_LIMIT,
            "bait": int(fish.get("bait", 0)),
            "bait_price": fishing_core.BAIT_PRICE,
            "tank": tank,
            "tank_slots": fishing_core.TANK_SLOTS,
            "inventory": fish_inventory,
            "total_caught": int(fish.get("total_caught", 0)),
            "crab": bool(store.data.get("crab_seen")),
            "fish_list": [
                {"id": fid, "name": fishing_core.FISH[fid].name, "rarity": fishing_core.FISH[fid].rarity,
                 "rarity_text": fishing_core.rarity_info(fishing_core.FISH[fid].rarity)[0],
                 "price": fishing_core.FISH[fid].price, "color": fishing_core.FISH[fid].color,
                 "thumb_url": _fish_art(fid)}
                for fid in fishing_core.FISH_ORDER
            ],
            # 池塘里放哪些鱼、放在哪：只取玩家鱼篓 / 鱼缸里真实拥有的，
            # 不用「背景鱼」冒充可钓的鱼（brief §10）
            "pond_fish": [
                {"id": item["id"], "name": item["name"], "url": item["thumb_url"]}
                for item in (fish_inventory or tank)[:6] if item.get("thumb_url")
            ],
            "crab_url": crab_url,
            "plant_urls": plant_urls,
        },
        "pet": {
            "treats": [{"id": key, "name": pet_core.TREATS[key]["name"],
                        "price": pet_core.TREATS[key]["price"], "desc": pet_core.TREATS[key]["desc"],
                        "count": int((pet.get("treats") or {}).get(key, 0))} for key in pet_core.TREAT_ORDER],
            "name": pet.get("name", "团子"),
            "mood": pet_core.mood_text(pet),
            "mood_text": PET_MOOD_TEXT.get(pet_core.mood_key(pet), "还不错"),
            "level": pet_level,
            "exp": pet_exp,
            "need": pet_need,
            "visible": bool(settings.get("pet_visible", True)) and not pet.get("hidden"),
            "pos": settings.get("pet_pos"),
            "skin": pet.get("skin", "cream"),
        },
        "summary": {
            "done": sum(1 for t in store.todos if t.get("done")),
            "harvest": int(stats.get("harvest", 0)),
            "pats": int(stats.get("pats", 0)),
            "feeds": int(stats.get("feeds", 0)),
            "note": "今天先到这里，也可以。",
            "opened_before": settings.get("last_summary_day") == today.isoformat(),
        },
        "quiet": quiet,
        "reminders": {
            # due：现在就弹的卡片（安静模式下为空，但不会丢——见 pending）
            "due": due_reminders,
            # pending：已经到点、今天还没处理过的提醒（含安静模式期间攒下的）
            "pending": pending,
            "max_cards": settings.get("reminder_max_cards", 2),
            "quiet_held": len(pending) if quiet["active"] else 0,
        },
        "settings": {
            "daily_mood": settings.get("daily_mood", {}) if (settings.get("daily_mood") or {}).get("day") == today.isoformat() else {},
            "theme": settings.get("theme", "system"),
            "font": settings.get("font", "yahei"),
            "always_on_top": bool(settings.get("always_on_top")),
            "start_compact": bool(settings.get("start_compact")),
            "keepalive_v2": bool(settings.get("keepalive_v2")),
            "show_seconds": bool(settings.get("show_seconds")),
            "show_progress": bool(settings.get("show_progress")),
            "pet_bubbles": bool(settings.get("pet_bubbles", True)),
            "pet_stay_on_top": bool(settings.get("pet_stay_on_top", True)),
            "workdays": list(settings.get("workdays") or [1, 2, 3, 4, 5]),
            **{key: settings.get(key) for key in (
                "morning_start", "morning_end", "lunch_enabled", "lunch_start",
                "lunch_end", "afternoon_start", "afternoon_end")},
        },
        "data": {
            "path": str(store.path),
            "notice": store.notice,
            "recovered": bool(store.recovered_from_backup),
            "migrated_from": store.migrated_from,
            "save_error": store.last_error,
        },
    })
    return base


def quiet_state(settings: Dict, now: Optional[datetime] = None) -> Dict:
    """安静一会儿：暂停桌宠主动说话 + 提醒卡（在线陪伴不受影响）。"""
    now = now or datetime.now()
    mode = settings.get("quiet_mode", "off") or "off"
    until = float(settings.get("quiet_until") or 0)
    active = mode != "off" and until > now.timestamp()
    if mode != "off" and not active:
        mode = "off"  # 时间到了就自动恢复，不需要用户再点
    minutes = int((until - now.timestamp()) // 60) + (1 if (until - now.timestamp()) % 60 else 0) if active else 0
    if active and mode == "until":
        text = "安静中 · 直到你说恢复"
    elif active:
        text = f"安静中 · 还剩 {max(1, minutes)} 分钟"
    else:
        text = ""
    return {
        "mode": mode,
        "active": active,
        "until": until if active else 0,
        "minutes": max(0, minutes),
        "text": text,
    }


def pending_reminder_cards(todos: List[Dict], now: Optional[datetime] = None) -> List[Dict]:
    """已经到点、还没处理完的提醒。

    安静模式期间前端不弹卡片，但这里一直把它们列出来：
    恢复以后能一次补齐（多条会合并成「有 N 件事到点了」，不逐条爆）。
    """
    now = now or datetime.now()
    rows = []
    for todo in todos:
        if todo.get("done"):
            continue
        moment = reminders.to_datetime(todo.get("remind_at"))
        if not moment or moment > now:
            continue
        rows.append(reminder_card(todo, now))
    rows.sort(key=lambda row: row.get("remind_at") or "")
    return rows
