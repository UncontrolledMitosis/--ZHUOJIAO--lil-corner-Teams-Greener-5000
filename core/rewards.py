"""待办奖励、加班盲盒（纯逻辑）。"""
from __future__ import annotations

import random
from datetime import date
from typing import Dict, Optional, Tuple

from .farm import CROPS

COMMON_SEEDS = ["carrot", "wheat"]


def todo_reward(todo: Dict, today: Optional[date] = None,
                rng: Optional[random.Random] = None) -> Dict:
    today = today or date.today()
    due = todo.get("due")
    overdue = bool(due) and str(due) < today.isoformat()
    if overdue:
        coins = 5
    elif int(todo.get("priority") or 2) == 3:
        coins = 50
    else:
        coins = 20
    generator = rng or random
    seed = generator.choice(COMMON_SEEDS) if generator.random() < 0.20 else None
    bait = 1 if generator.random() < 0.10 else 0
    return {"coins": coins, "seed": seed, "bait": bait, "overdue": overdue}


def apply_todo_reward(store, todo: Dict, today: Optional[date] = None,
                      rng: Optional[random.Random] = None) -> Tuple[Dict, str]:
    reward = todo_reward(todo, today, rng)
    farm = store.farm
    farm["coins"] = farm.get("coins", 0) + reward["coins"]
    extras = []
    if reward["seed"]:
        seeds = farm.setdefault("seeds", {})
        seeds[reward["seed"]] = seeds.get(reward["seed"], 0) + 1
        extras.append(f"{CROPS[reward['seed']].name}种子 +1")
    if reward["bait"]:
        fish = store.fish
        fish["bait"] = int(fish.get("bait", 0)) + reward["bait"]
        extras.append("鱼饵 +1")
    msg = f"+{reward['coins']} 金币"
    if extras:
        msg += " · " + " · ".join(extras)
    if reward["overdue"]:
        msg += "（逾期完成）"
    return reward, msg


def open_overtime_box(store, rng: Optional[random.Random] = None) -> str:
    """加班盲盒：金币 / 高级鱼饵 / 高级作物。"""
    generator = rng or random
    roll = generator.random()
    farm = store.farm
    if roll < 0.50:
        coins = generator.randint(50, 200)
        farm["coins"] = farm.get("coins", 0) + coins
        return f"盲盒开出 {coins} 金币！"
    if roll < 0.75:
        fish = store.fish
        fish["bait"] = int(fish.get("bait", 0)) + 3
        return "盲盒开出高级鱼饵 ×3！"
    inventory = farm.setdefault("inventory", {})
    inventory["pumpkin"] = inventory.get("pumpkin", 0) + 1
    return "盲盒开出南瓜 ×1，明天加个餐吧！"
