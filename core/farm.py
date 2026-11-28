"""农场：种子、生长、浇水、收获、商店。

生长用真实时间（epoch 秒）计算，关掉程序、下班回家，菜照样在长。
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .mutations import MUTATIONS, maybe_mutate

MAX_PLOTS = 12
PLOT_COSTS = [120, 180, 260, 360, 480, 620]


@dataclass(frozen=True)
class Crop:
    id: str
    name: str
    seed_cost: int
    grow: int          # 秒
    sell: int
    hunger: int
    mood: int
    exp: int
    unlock: int        # 农场等级解锁
    leaf: str
    fruit: str
    tagline: str = ""


CROPS: Dict[str, Crop] = {
    "carrot": Crop("carrot", "胡萝卜", 10, 120, 18, 12, 3, 3, 1, "#5FAE58", "#E8823C", "长得快，回本也快"),
    "wheat": Crop("wheat", "小麦", 25, 300, 42, 18, 4, 6, 1, "#8FBF5C", "#D9A93F", "金灿灿的一片"),
    "berry": Crop("berry", "草莓", 55, 600, 92, 26, 7, 12, 2, "#4E9C58", "#D9506B", "团子最爱的甜味"),
    "pumpkin": Crop("pumpkin", "南瓜", 110, 1200, 185, 38, 10, 22, 3, "#4E8F4C", "#E08A2E", "沉甸甸的收获"),
    "sunflower": Crop("sunflower", "向日葵", 200, 1800, 330, 50, 14, 40, 5, "#4C8A4A", "#E7B62E", "朝着下班的方向"),
    "succulent": Crop("succulent", "多肉植物", 90, 900, 150, 20, 5, 25, 4, "#7FB08A", "#E8A0B4", "圆滚滚的一小盆"),
    "cactus": Crop("cactus", "仙人掌", 260, 2700, 420, 30, 8, 55, 6, "#8FAF6A", "#4E8F4C", "耐旱，也耐加班"),
    "pothos": Crop("pothos", "办公绿萝", 420, 3600, 680, 40, 12, 90, 8, "#5E9C58", "#3F7A45", "工位上的绿色瀑布"),
    "weed": Crop("weed", "杂草", 6, 60, 1, 0, 0, 0, 1, "#7C8C4A", "#9AA35A", "神秘商人的恶作剧"),
    "mystery": Crop("mystery", "神秘种子", 0, 600, 0, 0, 0, 0, 1, "#B48A5A", "#F2C94C", "种下后随机"),
}

MYSTERY_REVEALS = ["berry", "pumpkin", "sunflower", "succulent", "cactus", "pothos", "weed"]

CROP_ORDER = ["carrot", "wheat", "berry", "pumpkin", "sunflower",
              "succulent", "cactus", "pothos"]
PLANTABLE_ORDER = CROP_ORDER + ["weed", "mystery"]


# ----------------------------------------------------------------- 等级
def level_from_exp(exp: int) -> int:
    level = 1
    need = 20
    while exp >= need and level < 30:
        exp -= need
        level += 1
        need = int(round(need * 1.5))
    return level


def level_progress(exp: int) -> Tuple[int, int, int]:
    """返回 (等级, 当前等级内经验, 升级所需经验)。"""
    level = 1
    need = 20
    rest = max(0, int(exp))
    while rest >= need and level < 30:
        rest -= need
        level += 1
        need = int(round(need * 1.5))
    return level, rest, need


def level_up_happened(old_exp: int, new_exp: int) -> Optional[int]:
    old_level = level_from_exp(old_exp)
    new_level = level_from_exp(new_exp)
    return new_level if new_level > old_level else None


# ----------------------------------------------------------------- 地块
def plot_cost(farm: Dict) -> Optional[int]:
    extra = len(farm.get("plots") or []) - 6
    if extra < 0:
        extra = 0
    if extra >= len(PLOT_COSTS):
        return None
    return PLOT_COSTS[extra]


def plot_status(farm: Dict, index: int, now: Optional[float] = None) -> Dict:
    now = now if now is not None else time.time()
    plots = farm.get("plots") or []
    if not (0 <= index < len(plots)):
        return {"state": "locked"}
    plot = plots[index]
    if not plot:
        return {"state": "empty"}
    crop = CROPS.get(plot.get("crop", ""))
    if not crop:
        return {"state": "empty"}
    ready_at = float(plot.get("ready", now))
    remain = max(0.0, ready_at - now)
    total = float(plot.get("total") or crop.grow)
    state = "ready" if remain <= 0 else "growing"
    mystery = plot.get("crop") == "mystery"
    if mystery and state == "ready":
        crop = CROPS.get(plot.get("reveal"), crop)
    return {
        "state": state,
        "crop": crop,
        "remain": remain,
        "frac": 1.0 - min(1.0, remain / total) if total > 0 else 1.0,
        "watered": bool(plot.get("watered")),
        "mystery": mystery,
    }


def ready_count(farm: Dict, now: Optional[float] = None) -> int:
    now = now if now is not None else time.time()
    count = 0
    for index in range(len(farm.get("plots") or [])):
        if plot_status(farm, index, now)["state"] == "ready":
            count += 1
    return count


def growing_count(farm: Dict, now: Optional[float] = None) -> int:
    now = now if now is not None else time.time()
    return sum(
        1
        for index in range(len(farm.get("plots") or []))
        if plot_status(farm, index, now)["state"] == "growing"
    )


# ----------------------------------------------------------------- 操作
def plant(farm: Dict, index: int, crop_id: str, now: Optional[float] = None) -> Tuple[bool, str]:
    now = now if now is not None else time.time()
    crop = CROPS.get(crop_id)
    if not crop:
        return False, "没有这种种子"
    plots = farm.setdefault("plots", [])
    if not (0 <= index < len(plots)):
        return False, "这块地还没开垦"
    if plots[index]:
        return False, "这块地已经种上了"
    if level_from_exp(farm.get("exp", 0)) < crop.unlock:
        return False, f"{crop.name}要农场 {crop.unlock} 级才能种"
    seeds = farm.setdefault("seeds", {})
    if seeds.get(crop_id, 0) <= 0:
        return False, f"没有{crop.name}种子了，去商店买一点"
    seeds[crop_id] = seeds.get(crop_id, 0) - 1
    if crop_id == "mystery":
        plots[index] = {
            "crop": "mystery",
            "reveal": random.choice(MYSTERY_REVEALS),
            "planted": now,
            "ready": now + crop.grow,
            "total": crop.grow,
            "watered": False,
        }
        farm["planted"] = farm.get("planted", 0) + 1
        return True, f"种下了神秘种子，{_human(crop.grow)}后才知道长出了什么"
    plots[index] = {"crop": crop_id, "planted": now, "ready": now + crop.grow, "total": crop.grow, "watered": False}
    farm["planted"] = farm.get("planted", 0) + 1
    return True, f"种下了{crop.name}，{_human(crop.grow)}后可以收"


def water(farm: Dict, index: int, now: Optional[float] = None) -> Tuple[bool, str]:
    now = now if now is not None else time.time()
    plots = farm.get("plots") or []
    if not (0 <= index < len(plots)) or not plots[index]:
        return False, "这里没有在长的作物"
    plot = plots[index]
    if plot.get("watered"):
        return False, "已经浇过水了"
    remain = max(0.0, float(plot.get("ready", now)) - now)
    if remain <= 0:
        return False, "已经熟了，直接收吧"
    crop = CROPS.get(plot.get("crop", ""))
    saved = remain * 0.2
    plot["ready"] = now + remain - saved
    plot["watered"] = True
    name = crop.name if crop else "作物"
    return True, f"给{name}浇了水，快了 {_human(saved)}"


def harvest(farm: Dict, index: int, now: Optional[float] = None,
            rng=None) -> Tuple[bool, str]:
    now = now if now is not None else time.time()
    status = plot_status(farm, index, now)
    if status["state"] != "ready":
        return False, "还没熟呢，再等等"
    crop = status["crop"]
    mutation = maybe_mutate(crop.id, rng)
    if mutation:
        farm.setdefault("showcase", []).append(mutation)
    else:
        farm.setdefault("inventory", {})
        farm["inventory"][crop.id] = farm["inventory"].get(crop.id, 0) + 1
    farm["plots"][index] = None
    farm["exp"] = farm.get("exp", 0) + crop.exp
    farm["harvested"] = farm.get("harvested", 0) + 1
    level = level_up_happened(farm.get("exp", 0) - crop.exp, farm.get("exp", 0))
    if mutation:
        msg = f"{'盲盒长出了' if status.get('mystery') else '收获 '}{crop.name} · 变异成{MUTATIONS[mutation]['name']}！已放进荣誉展柜"
    else:
        msg = f"{'盲盒长出了' if status.get('mystery') else '收获 '}{crop.name} ×1（农场经验 +{crop.exp}）"
    if level:
        msg += f" · 农场升到 {level} 级！"
    return True, msg


def buy_seed(farm: Dict, crop_id: str, count: int = 1) -> Tuple[bool, str]:
    crop = CROPS.get(crop_id)
    if not crop:
        return False, "没有这种种子"
    if level_from_exp(farm.get("exp", 0)) < crop.unlock:
        return False, f"{crop.name}要农场 {crop.unlock} 级才解锁"
    cost = crop.seed_cost * count
    if farm.get("coins", 0) < cost:
        return False, f"金币不够，还差 {cost - farm.get('coins', 0)}"
    farm["coins"] = farm.get("coins", 0) - cost
    seeds = farm.setdefault("seeds", {})
    seeds[crop_id] = seeds.get(crop_id, 0) + count
    return True, f"买了{crop.name}种子 ×{count}"


def sell_crop(farm: Dict, crop_id: str, count: Optional[int] = None) -> Tuple[bool, int, str]:
    crop = CROPS.get(crop_id)
    inventory = farm.setdefault("inventory", {})
    have = inventory.get(crop_id, 0)
    if not crop or have <= 0:
        return False, 0, "仓库里没有这个"
    amount = have if count is None else min(count, have)
    income = crop.sell * amount
    inventory[crop_id] = have - amount
    if inventory[crop_id] <= 0:
        inventory.pop(crop_id, None)
    farm["coins"] = farm.get("coins", 0) + income
    farm["sold"] = farm.get("sold", 0) + amount
    return True, income, f"卖出 {crop.name} ×{amount}，+{income} 金币"


def sell_all(farm: Dict) -> Tuple[int, int]:
    """卖出仓库里所有作物，返回 (金币, 件数)。"""
    total, items = 0, 0
    for crop_id in list((farm.get("inventory") or {}).keys()):
        ok, income, _msg = sell_crop(farm, crop_id, None)
        if ok:
            total += income
            items += 1
    return total, items


def buy_plot(farm: Dict) -> Tuple[bool, str]:
    plots = farm.setdefault("plots", [None] * 6)
    if len(plots) >= MAX_PLOTS:
        return False, "已经开满 12 块地了"
    cost = plot_cost(farm)
    if cost is None:
        return False, "没有更多地了"
    if farm.get("coins", 0) < cost:
        return False, f"开垦需要 {cost} 金币，还差 {cost - farm.get('coins', 0)}"
    farm["coins"] = farm.get("coins", 0) - cost
    plots.append(None)
    return True, f"开垦了一块新地（-{cost} 金币）"


def empty_count(farm: Dict) -> int:
    """还有多少块空地。"""
    return sum(1 for plot in (farm.get("plots") or []) if not plot)


def plant_all(farm: Dict, crop_id: Optional[str] = None,
              now: Optional[float] = None) -> Tuple[int, str]:
    """一键种地：把所有空地尽量种满。

    不指定 crop_id 时，按当前仓库里的种子从贵到便宜自动选，优先把好种子
    种下去；指定 crop_id 时只用这一种，种完为止。
    """
    now = now if now is not None else time.time()
    plots = farm.setdefault("plots", [])
    empty = [index for index, plot in enumerate(plots) if not plot]
    if not empty:
        return 0, "没有空地了，等收了再种吧"

    level = level_from_exp(farm.get("exp", 0))
    seeds = farm.get("seeds") or {}
    if crop_id:
        crop = CROPS.get(crop_id)
        if not crop:
            return 0, "没有这种种子"
        if level < crop.unlock:
            return 0, f"{crop.name}要农场 {crop.unlock} 级才能种"
        candidates = [crop_id] if seeds.get(crop_id, 0) > 0 else []
    else:
        candidates = [
            cid for cid in sorted(PLANTABLE_ORDER,
                                  key=lambda item: CROPS[item].sell, reverse=True)
            if level >= CROPS[cid].unlock and seeds.get(cid, 0) > 0
        ]
    if not candidates:
        return 0, "没有种子了，去小卖部买一点"

    planted: Dict[str, int] = {}
    for index in empty:
        chosen = next((cid for cid in candidates if seeds.get(cid, 0) > 0), None)
        if chosen is None:
            break
        ok, _msg = plant(farm, index, chosen, now)
        if not ok:
            break
        planted[chosen] = planted.get(chosen, 0) + 1

    count = sum(planted.values())
    if count <= 0:
        return 0, "没能种下，可能是种子不够了"
    detail = "、".join(f"{CROPS[cid].name} ×{num}" for cid, num in planted.items())
    return count, f"一键种下 {count} 块地：{detail}"


def waterable_count(farm: Dict, now: Optional[float] = None) -> int:
    """还有多少块地可以浇水（生长中且没浇过）。"""
    now = now if now is not None else time.time()
    count = 0
    for index in range(len(farm.get("plots") or [])):
        status = plot_status(farm, index, now)
        if status["state"] == "growing" and not status.get("watered"):
            count += 1
    return count


def water_all(farm: Dict, now: Optional[float] = None) -> Tuple[int, str]:
    """一键给所有生长中的作物浇水。"""
    now = now if now is not None else time.time()
    count = 0
    for index in range(len(farm.get("plots") or [])):
        status = plot_status(farm, index, now)
        if status["state"] == "growing" and not status.get("watered"):
            ok, _msg = water(farm, index, now)
            if ok:
                count += 1
    if count == 0:
        return 0, "没有需要浇水的地"
    return count, f"给 {count} 块地浇了水，长得快了一点"


def collect_ready(farm: Dict, now: Optional[float] = None) -> Tuple[int, str]:
    """一键收所有成熟的作物。"""
    now = now if now is not None else time.time()
    count = 0
    for index in range(len(farm.get("plots") or [])):
        if plot_status(farm, index, now)["state"] == "ready":
            ok, _msg = harvest(farm, index, now)
            if ok:
                count += 1
    if count == 0:
        return 0, "还没有成熟的作物"
    return count, f"收下了 {count} 份作物"


def _human(seconds: float) -> str:
    seconds = int(max(0, seconds))
    if seconds < 60:
        return f"{seconds} 秒"
    minutes, secs = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes} 分钟"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} 小时 {minutes} 分" if minutes else f"{hours} 小时"
