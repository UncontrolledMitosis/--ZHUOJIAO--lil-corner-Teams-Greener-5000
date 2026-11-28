"""神秘商人：按日期 Hash 每天刷新一个种子。"""
from __future__ import annotations

import hashlib
from datetime import date
from typing import Dict, Optional, Tuple

from .farm import CROPS

MYSTERY_POOL = ["berry", "pumpkin", "sunflower", "weed"]


def daily_offer(day: Optional[date] = None) -> Dict:
    day = day or date.today()
    digest = hashlib.sha256(day.isoformat().encode("utf-8")).hexdigest()
    crop_id = MYSTERY_POOL[int(digest, 16) % len(MYSTERY_POOL)]
    crop = CROPS[crop_id]
    if crop_id == "weed":
        price = 6
    else:
        price = max(8, int(crop.seed_cost * 0.6))
    return {"day": day.isoformat(), "crop_id": crop_id,
            "name": crop.name, "price": price, "weed": crop_id == "weed"}


def buy(farm: Dict, day: Optional[date] = None) -> Tuple[bool, str]:
    offer = daily_offer(day)
    key = offer["day"]
    if farm.get("mystery_day") == key and farm.get("mystery_bought"):
        return False, "今天的秘密种子已经买过了，明天再来"
    if farm.get("coins", 0) < offer["price"]:
        return False, f"金币不够，还差 {offer['price'] - farm.get('coins', 0)}"
    farm["coins"] = farm.get("coins", 0) - offer["price"]
    seeds = farm.setdefault("seeds", {})
    seeds["mystery"] = seeds.get("mystery", 0) + 1
    farm["mystery_day"] = key
    farm["mystery_bought"] = True
    return True, f"买下了神秘盲盒种子（-{offer['price']} 金币），种下后随机"
