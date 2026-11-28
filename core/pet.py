"""桌宠：状态、衰减、投喂、互动、等级与皮肤。

农场赚的金币可以买零食喂它；作物可以直接投喂。它会饿、会困、会闹脾气，
但永远不会死——上班已经够累了，桌宠只负责陪着你。
"""
from __future__ import annotations

import random
import time
from bisect import bisect_right
from typing import Dict, List, Optional, Tuple

from .farm import CROPS, level_up_happened as farm_level_up  # noqa: F401  (便于外部复用)

PET_LEVELS = [0, 30, 90, 180, 320, 520, 800, 1200, 1700]

SKINS: Dict[str, Dict[str, str]] = {
    "cream": {"name": "奶油团", "body": "#F7E7CE", "belly": "#FFF8EE", "ear": "#E9CDAA", "cheek": "#F3B3A8"},
    "mint": {"name": "薄荷团", "body": "#D8EFE1", "belly": "#F3FCF7", "ear": "#B8DFC8", "cheek": "#F1AFA6"},
    "lilac": {"name": "葡萄团", "body": "#E7DEF8", "belly": "#F8F4FF", "ear": "#CDBCE8", "cheek": "#F0B0C0"},
    "peach": {"name": "蜜桃团", "body": "#FBDCCF", "belly": "#FFF2EC", "ear": "#EFBFAE", "cheek": "#EF9C97"},
}

SKIN_UNLOCK = {"cream": 1, "mint": 2, "lilac": 4, "peach": 6}

TREATS: Dict[str, Dict] = {
    "fish": {"id": "fish", "name": "小鱼干", "price": 24, "hunger": 20, "mood": 8, "energy": 0, "exp": 8,
             "desc": "咸香酥脆，团子的最爱"},
    "milk": {"id": "milk", "name": "热牛奶", "price": 38, "hunger": 8, "mood": 6, "energy": 28, "exp": 10,
             "desc": "喝完精神满满"},
    "cake": {"id": "cake", "name": "奶油蛋糕", "price": 62, "hunger": 34, "mood": 18, "energy": 4, "exp": 20,
             "desc": "过节一样的快乐"},
}

TREAT_ORDER = ["fish", "milk", "cake"]


# ----------------------------------------------------------------- 等级
def level_from_exp(exp: float) -> int:
    return max(1, min(len(PET_LEVELS), bisect_right(PET_LEVELS, max(0.0, float(exp)))))


def level_progress(exp: float) -> Tuple[int, float, float]:
    """返回 (等级, 当前等级内经验, 升到下一级需要的经验)。"""
    level = level_from_exp(exp)
    if level >= len(PET_LEVELS):
        return level, 1.0, 1.0
    low = PET_LEVELS[level - 1]
    high = PET_LEVELS[level]
    return level, float(exp) - low, float(high - low)


def skins_available(exp: float) -> List[str]:
    level = level_from_exp(exp)
    return [sid for sid, need in SKIN_UNLOCK.items() if level >= need]


def skin_colors(skin_id: str) -> Dict[str, str]:
    return SKINS.get(skin_id, SKINS["cream"])


# ----------------------------------------------------------------- 状态
def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, float(value)))


def mood_key(pet: Dict) -> str:
    if pet.get("sleeping"):
        return "sleeping"
    if pet.get("hunger", 100) < 25:
        return "hungry"
    if pet.get("energy", 100) < 22:
        return "sleepy"
    if pet.get("mood", 100) < 35:
        return "sad"
    if pet.get("mood", 0) >= 78 and pet.get("hunger", 0) >= 55:
        return "happy"
    return "ok"


MOOD_TEXT = {
    "happy": "心情很好",
    "ok": "还不错",
    "sad": "有点闷闷不乐",
    "hungry": "肚子饿了",
    "sleepy": "困得睁不开眼",
    "sleeping": "睡着啦",
}


def mood_text(pet: Dict) -> str:
    return MOOD_TEXT.get(mood_key(pet), "还不错")


def decay(pet: Dict, now: Optional[float] = None) -> Dict:
    """按真实时间衰减状态；离线最多补 10 小时，上班一天回来不会太惨。"""
    now = now if now is not None else time.time()
    last = float(pet.get("last_tick") or now)
    elapsed = max(0.0, now - last)
    pet["last_tick"] = now
    capped = min(elapsed, 10 * 3600)
    if capped < 3:
        return {"hunger": 0.0, "mood": 0.0, "energy": 0.0, "elapsed": elapsed}

    hunger = float(pet.get("hunger", 80))
    mood = float(pet.get("mood", 80))
    energy = float(pet.get("energy", 70))

    if pet.get("sleeping"):
        hunger -= capped / 320.0      # 睡觉时饿得慢
        energy += capped / 70.0       # 1.2 分钟回 1 点
        mood += capped / 3600.0
    else:
        hunger -= capped / 270.0      # 约 4.5 分钟掉 1 点
        mood -= capped / 540.0        # 约 9 分钟掉 1 点
        energy -= capped / 720.0      # 约 12 分钟掉 1 点
        if hunger < 20:
            mood -= capped / 900.0

    new_hunger = _clamp(hunger)
    new_mood = _clamp(mood)
    new_energy = _clamp(energy)
    delta = {
        "hunger": new_hunger - float(pet.get("hunger", 80)),
        "mood": new_mood - float(pet.get("mood", 80)),
        "energy": new_energy - float(pet.get("energy", 70)),
        "elapsed": elapsed,
    }
    pet["hunger"], pet["mood"], pet["energy"] = new_hunger, new_mood, new_energy
    if pet.get("sleeping") and new_energy >= 100:
        pet["sleeping"] = False
        delta["woke"] = True
    return delta


# ----------------------------------------------------------------- 互动
def _apply(pet: Dict, hunger=0, mood=0, energy=0, exp=0, affection=0) -> Optional[int]:
    old_exp = float(pet.get("exp", 0))
    pet["hunger"] = _clamp(float(pet.get("hunger", 80)) + hunger)
    pet["mood"] = _clamp(float(pet.get("mood", 80)) + mood)
    pet["energy"] = _clamp(float(pet.get("energy", 70)) + energy)
    pet["exp"] = max(0.0, old_exp + exp)
    pet["affection"] = int(pet.get("affection", 0)) + affection
    new_level = level_from_exp(pet["exp"])
    if exp and new_level > level_from_exp(old_exp):
        return new_level
    return None


def feed(pet: Dict, hunger: float = 0, mood: float = 0, energy: float = 0, exp: float = 0,
         source: str = "零食") -> Tuple[bool, str]:
    if pet.get("sleeping"):
        pet["sleeping"] = False
    level = _apply(pet, hunger=hunger, mood=mood, energy=energy, exp=exp, affection=1)
    msg = f"{pet.get('name', '团子')}吃掉了{source}"
    if level:
        msg += f"，升到 {level} 级啦！"
    return True, msg


def remember(pet: Dict, key: str, text: str) -> bool:
    """记录一次成长记忆；同一个 key 只记一次。"""
    keys = pet.setdefault("memory_keys", [])
    if key in keys:
        return False
    keys.append(key)
    pet.setdefault("memories", []).append({
        "day": time.strftime("%Y-%m-%d"),
        "text": text,
    })
    return True


def feed_crop(farm: Dict, pet: Dict, crop_id: str) -> Tuple[bool, str]:
    crop = CROPS.get(crop_id)
    inventory = farm.setdefault("inventory", {})
    if not crop:
        return False, "这个东西不能吃"
    if inventory.get(crop_id, 0) <= 0:
        return False, f"仓库里没有{crop.name}了"
    inventory[crop_id] -= 1
    if inventory[crop_id] <= 0:
        inventory.pop(crop_id, None)
    return feed(pet, crop.hunger, crop.mood, 0, crop.exp, source=crop.name)


def buy_treat(farm: Dict, pet: Dict, treat_id: str) -> Tuple[bool, str]:
    treat = TREATS.get(treat_id)
    if not treat:
        return False, "没有这种零食"
    price = int(treat["price"])
    if farm.get("coins", 0) < price:
        return False, f"金币不够，还差 {price - farm.get('coins', 0)}"
    farm["coins"] = farm.get("coins", 0) - price
    bag = pet.setdefault("treats", {})
    bag[treat_id] = int(bag.get(treat_id, 0)) + 1
    return True, f"{treat['name']} 已放进背包（-{price} 金币）"


def feed_treat(pet: Dict, treat_id: str) -> Tuple[bool, str]:
    treat = TREATS.get(treat_id)
    if not treat:
        return False, "没有这种零食"
    bag = pet.setdefault("treats", {})
    if int(bag.get(treat_id, 0)) <= 0:
        return False, f"背包里没有{treat['name']}了"
    bag[treat_id] = int(bag[treat_id]) - 1
    if bag[treat_id] <= 0:
        bag.pop(treat_id, None)
    return feed(
        pet,
        hunger=treat.get("hunger", 0),
        mood=treat.get("mood", 0),
        energy=treat.get("energy", 0),
        exp=treat.get("exp", 0),
        source=treat["name"],
    )



def pat(pet: Dict) -> Tuple[bool, str]:
    if pet.get("sleeping"):
        return False, "嘘，它在睡觉"
    level = _apply(pet, mood=3, exp=1.5, affection=1)
    lines = [
        "蹭了蹭你的手心。",
        "眯起眼睛，很受用的样子。",
        "发出小小的呼噜声。",
        "歪头看你，好像在说「继续」。",
    ]
    msg = f"{pet.get('name', '团子')}{random.choice(lines)}"
    if level:
        msg += f" 升到 {level} 级啦！"
    return True, msg


def play(pet: Dict) -> Tuple[bool, str]:
    if pet.get("sleeping"):
        return False, "它睡着了，先别吵它"
    if float(pet.get("energy", 0)) < 12:
        return False, "它太困了，先让它睡一会儿吧"
    level = _apply(pet, mood=8, energy=-10, hunger=-3, exp=4, affection=2)
    msg = "你陪它玩了一会儿小球，尾巴摇得很欢。"
    if level:
        msg += f" 升到 {level} 级啦！"
    return True, msg


def toggle_sleep(pet: Dict) -> str:
    if pet.get("sleeping"):
        pet["sleeping"] = False
        return "它醒了，伸了个懒腰。"
    pet["sleeping"] = True
    return "它蜷成一团，睡着了。"


def set_name(pet: Dict, name: str) -> str:
    name = (name or "").strip()[:8]
    if not name:
        return pet.get("name", "团子")
    pet["name"] = name
    return name


# ----------------------------------------------------------------- 说话
IDLE_LINES = [
    "下班还早吗？",
    "要不要喝口水。",
    "我在这儿陪你。",
    "今天的待办做完了吗？",
    "偷懒五分钟不算偷懒。",
    "腰挺直一点。",
    "眼睛累了吧，看看远处。",
]

HUNGRY_LINES = ["肚子在叫了……", "有胡萝卜吗？", "想吃小鱼干。", "农场里有熟的吗？"]
SLEEPY_LINES = ["好困……", "让我眯一会儿。", "眼皮好重。"]
SAD_LINES = ["有点无聊。", "摸摸我嘛。", "你是不是把我忘了。"]
HAPPY_LINES = ["今天心情很好！", "再来一块蛋糕？", "和你在一起真好。"]
SLEEP_LINES = ["Zzz……", "（翻了个身）"]


def speech(pet: Dict, kind: str = "idle") -> str:
    key = mood_key(pet)
    if key == "sleeping":
        return random.choice(SLEEP_LINES)
    if kind == "idle":
        if key == "hungry":
            return random.choice(HUNGRY_LINES)
        if key == "sleepy":
            return random.choice(SLEEPY_LINES)
        if key == "sad":
            return random.choice(SAD_LINES)
        if key == "happy":
            return random.choice(HAPPY_LINES)
        return random.choice(IDLE_LINES)
    if kind == "feed":
        return random.choice(["好吃！", "还要还要！", "谢谢～", "呜哇，太香了。"])
    if kind == "pat":
        return random.choice(["呼噜呼噜……", "再摸一下。", "嘿嘿。"])
    if kind == "play":
        return random.choice(["跑起来啦！", "接住！", "再来一次！"])
    if kind == "sleep":
        return random.choice(SLEEP_LINES)
    return random.choice(IDLE_LINES)
