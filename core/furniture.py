"""团子的赛博工位：家具购买、展示开关与使用台词。"""
from __future__ import annotations

import random
from typing import Dict, List, Tuple

FURNITURE: Dict[str, Dict] = {
    "coffee": {"name": "迷你咖啡杯", "emoji": "☕", "price": 50, "hint": "☕ 喝一口主人的迷你咖啡~"},
    "lamp": {"name": "小台灯", "emoji": "💡", "price": 80, "hint": "💡 台灯亮起来，团子也要加班吗？"},
    "keyboard": {"name": "迷你键盘", "emoji": "⌨️", "price": 100, "hint": "⌨️ 噼里啪啦...团子在认真敲键盘"},
    "squishy": {"name": "解压捏捏乐", "emoji": "🫧", "price": 120, "hint": "🫧 捏一捏，今天的不开心都捏掉"},
}

ORDER = ["coffee", "lamp", "keyboard", "squishy"]


def owned(pet: Dict) -> List[str]:
    return list(pet.get("owned_furniture") or pet.get("furniture") or [])


def active(pet: Dict) -> List[str]:
    if "active_furniture" in pet:
        return list(pet.get("active_furniture") or [])
    return owned(pet)


def buy(farm: Dict, pet: Dict, item_id: str) -> Tuple[bool, str]:
    item = FURNITURE.get(item_id)
    if not item:
        return False, "没有这件家具"
    owned_list = pet.setdefault("owned_furniture", [])
    active_list = pet.setdefault("active_furniture", [])
    if item_id in owned_list:
        return False, "这件家具已经买过了"
    if farm.get("coins", 0) < item["price"]:
        return False, f"金币不够，还差 {item['price'] - farm.get('coins', 0)}"
    farm["coins"] = farm.get("coins", 0) - item["price"]
    owned_list.append(item_id)
    active_list.append(item_id)
    return True, f"买下了{item['name']}，团子的工位更热闹了"


def toggle(pet: Dict, item_id: str) -> bool:
    """切换展示状态，返回切换后是否展示。"""
    if item_id not in owned(pet):
        return False
    active_list = pet.setdefault("active_furniture", [])
    if item_id in active_list:
        active_list.remove(item_id)
        return False
    active_list.append(item_id)
    return True


def random_line(pet: Dict):
    shown = active(pet)
    if not shown:
        return None
    return FURNITURE[random.choice(shown)]["hint"]
