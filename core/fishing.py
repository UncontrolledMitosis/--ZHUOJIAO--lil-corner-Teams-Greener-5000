"""鱼塘：鱼种、稀有度、每日上限、鱼饵、鱼缸与卖出（纯逻辑）。

金币和农场共用 ``farm["coins"]``；鱼的状态存在 ``data["fish"]``。
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional, Tuple

DAILY_LIMIT = 10
TANK_SLOTS = 3
BAIT_PRICE = 60

RARITY = {
    "common": ("普通", "#8B98AC", "#EEF2F8"),
    "uncommon": ("少见", "#2C9C68", "#E7F6EE"),
    "rare": ("稀有", "#3F6FE0", "#E9F0FE"),
    "epic": ("史诗", "#7661C9", "#EFECFB"),
    "legendary": ("传说", "#C0801C", "#FCF1DE"),
}


@dataclass(frozen=True)
class Fish:
    id: str
    name: str
    rarity: str
    price: int
    color: str
    weight: float
    desc: str


FISH: Dict[str, Fish] = {
    "crucian": Fish("crucian", "鲫鱼", "common", 8, "#8FA6B8", 42, "池塘里最常见的小家伙"),
    "carp": Fish("carp", "鲤鱼", "common", 12, "#D9A05B", 34, "金色的鳞片，运气不错"),
    "grass": Fish("grass", "草鱼", "uncommon", 22, "#6E9E6A", 18, "力气很大，拉了半天"),
    "bass": Fish("bass", "鲈鱼", "uncommon", 32, "#7C9FB8", 13, "清清冷冷，像月光"),
    "koi": Fish("koi", "锦鲤", "rare", 75, "#E07A5F", 7, "红白相间，据说会带来好运"),
    "moon": Fish("moon", "月光鱼", "rare", 95, "#8C7BD8", 5, "夜里会发出淡淡的光"),
    "arowana": Fish("arowana", "金龙鱼", "epic", 200, "#E0B84C", 2.5, "一竿难求的大家伙"),
    "angel": Fish("angel", "神仙鱼", "legendary", 450, "#5FB7C8", 0.8, "传说中才会出现的鱼"),
}

FISH_ORDER = ["crucian", "carp", "grass", "bass", "koi", "moon", "arowana", "angel"]


def default_state(day: Optional[date] = None) -> Dict:
    return {
        "caught_today": 0,
        "last_day": (day or date.today()).isoformat(),
        "inventory": {},
        "tank": [],
        "bait": 0,
        "total_caught": 0,
    }


def _roll_day(state: Dict, day: Optional[date] = None) -> str:
    key = (day or date.today()).isoformat()
    if state.get("last_day") != key:
        state["last_day"] = key
        state["caught_today"] = 0
    return key


def remaining(state: Dict, day: Optional[date] = None) -> int:
    _roll_day(state, day)
    return max(0, DAILY_LIMIT - int(state.get("caught_today", 0)))


def bait_bonus(state: Dict) -> float:
    return 2.6 if int(state.get("bait", 0)) > 0 else 1.0


def catch(state: Dict, day: Optional[date] = None,
          rng: Optional[random.Random] = None) -> Tuple[bool, Optional[str], bool, str]:
    """钓一条鱼。有鱼饵会自动消耗 1 个，提高非普通鱼的概率。"""
    _roll_day(state, day)
    if int(state.get("caught_today", 0)) >= DAILY_LIMIT:
        return False, None, False, f"今天已经钓了 {DAILY_LIMIT} 条，明天再来吧"

    used_bait = int(state.get("bait", 0)) > 0
    if used_bait:
        state["bait"] = int(state.get("bait", 0)) - 1
    bonus = 2.6 if used_bait else 1.0
    pool = [FISH[fid] for fid in FISH_ORDER]
    weights = [fish.weight * (bonus if fish.rarity != "common" else 1.0) for fish in pool]
    generator = rng or random
    chosen = generator.choices(pool, weights=weights, k=1)[0]
    state["caught_today"] = int(state.get("caught_today", 0)) + 1
    state["total_caught"] = int(state.get("total_caught", 0)) + 1
    inventory = state.setdefault("inventory", {})
    inventory[chosen.id] = inventory.get(chosen.id, 0) + 1
    msg = f"钓到了{chosen.name}！"
    if used_bait:
        msg += "（用掉 1 个鱼饵）"
    return True, chosen.id, used_bait, msg


def buy_bait(farm: Dict, state: Dict, count: int = 1) -> Tuple[bool, str]:
    count = max(1, int(count))
    cost = BAIT_PRICE * count
    if farm.get("coins", 0) < cost:
        return False, f"金币不够，还差 {cost - farm.get('coins', 0)}"
    farm["coins"] = farm.get("coins", 0) - cost
    state["bait"] = int(state.get("bait", 0)) + count
    return True, f"买了鱼饵 ×{count}（-{cost} 金币）"


def sell_fish(farm: Dict, state: Dict, fish_id: str,
              count: Optional[int] = None) -> Tuple[bool, int, str]:
    fish = FISH.get(fish_id)
    inventory = state.setdefault("inventory", {})
    have = inventory.get(fish_id, 0)
    if not fish or have <= 0:
        return False, 0, "鱼篓里没有这种鱼"
    amount = have if count is None else min(count, have)
    income = fish.price * amount
    inventory[fish_id] = have - amount
    if inventory[fish_id] <= 0:
        inventory.pop(fish_id, None)
    farm["coins"] = farm.get("coins", 0) + income
    return True, income, f"卖出{fish.name} ×{amount}，+{income} 金币"


def release_fish(state: Dict, fish_id: str) -> Tuple[bool, str]:
    fish = FISH.get(fish_id)
    inventory = state.setdefault("inventory", {})
    if not fish or inventory.get(fish_id, 0) <= 0:
        return False, "鱼篓里没有这种鱼"
    inventory[fish_id] -= 1
    if inventory[fish_id] <= 0:
        inventory.pop(fish_id, None)
    return True, f"{fish.name}回到水里了，尾巴一摆就游远了。"


def sell_all(farm: Dict, state: Dict) -> Tuple[int, int]:
    total, items = 0, 0
    for fish_id in list((state.get("inventory") or {}).keys()):
        ok, income, _msg = sell_fish(farm, state, fish_id)
        if ok:
            total += income
            items += 1
    return total, items


def add_to_tank(state: Dict, fish_id: str) -> Tuple[bool, str]:
    fish = FISH.get(fish_id)
    tank = state.setdefault("tank", [])
    if not fish:
        return False, "没有这种鱼"
    if len(tank) >= TANK_SLOTS:
        return False, f"鱼缸最多养 {TANK_SLOTS} 条鱼，先取出一条吧"
    inventory = state.setdefault("inventory", {})
    if inventory.get(fish_id, 0) <= 0:
        return False, "鱼篓里没有这种鱼"
    inventory[fish_id] -= 1
    if inventory[fish_id] <= 0:
        inventory.pop(fish_id, None)
    tank.append(fish_id)
    return True, f"{fish.name}住进鱼缸了"


def remove_from_tank(state: Dict, index: int) -> Tuple[bool, str]:
    tank = state.get("tank") or []
    if not 0 <= index < len(tank):
        return False, "这个位置没有鱼"
    fish_id = tank.pop(index)
    inventory = state.setdefault("inventory", {})
    inventory[fish_id] = inventory.get(fish_id, 0) + 1
    return True, f"{FISH[fish_id].name}回到鱼篓了"


def rarity_info(key: str):
    return RARITY.get(key, RARITY["common"])
