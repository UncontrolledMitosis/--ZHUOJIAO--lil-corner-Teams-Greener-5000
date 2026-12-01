"""桌宠：状态、衰减、投喂、互动、等级、物种与外观。

V2 规则（09_REVIEW_DECISIONS.md / 10_UI_DIRECTION.md）：
- 自给自足：不喊饿、不催、几天没打开也不掉好感、不死亡
- 摸摸 / 喂食 / 陪玩是「增加反应」，不是「维持它活着」
- 猫和狗共用同一套行为与进度，只是素材清单不同（species-specific manifest）
- 外观按物种分别记住（preferences per species），换物种不丢进度与库存

V1 的 SKINS（需解锁的皮肤）保留给稳定版界面用；V2 主界面不再用它。
"""
from __future__ import annotations

import random
import time
from bisect import bisect_right
from typing import Dict, List, Optional, Tuple

from .farm import CROPS, level_up_happened as farm_level_up  # noqa: F401  (便于外部复用)

# ----------------------------------------------------------------- 物种 / 外观
COMPANION_SPECIES = ("cat", "dog")

SPECIES_META = {
    "cat": {"name": "猫咪", "default_look": "cream"},
    "dog": {"name": "狗狗", "default_look": "oatmeal"},
}

# 每个物种各自的外观（都对应 asset manifest 里的 appearance id）
LOOKS: Dict[str, Dict[str, Dict[str, str]]] = {
    "cat": {
        "cream": {"name": "奶油猫", "body": "#F7E7CE", "ear": "#F3B3A8", "line": "#6B5A48"},
        "peach": {"name": "蜜桃猫", "body": "#FBDCCF", "ear": "#EFBFAE", "line": "#7A5347"},
    },
    "dog": {
        "oatmeal": {"name": "燕麦狗", "body": "#E8D3B0", "ear": "#C8A87E", "line": "#6B5740"},
        "caramel": {"name": "焦糖狗", "body": "#E2B98D", "ear": "#BE9161", "line": "#6E5033"},
    },
}

DEFAULT_COMPANION = {
    "visible": False,          # 首次启动默认不显示，等用户自己选
    "species": "cat",
    "looks": {},               # 每个物种各自记住外观 {"cat": "cream", "dog": "oatmeal"}
    "size": "standard",        # small / standard
    "edge": "bottom_right",    # 平时贴着哪个屏幕边缘
}

PET_LEVELS = [0, 30, 90, 180, 320, 520, 800, 1200, 1700]

# V1 稳定版的皮肤表（V2 主界面不用，保留避免破坏旧界面与旧测试）
SKINS: Dict[str, Dict[str, str]] = {
    "cream": {"name": "奶油团", "body": "#F7E7CE", "belly": "#FFF8EE", "ear": "#E9CDAA", "cheek": "#F3B3A8"},
    "mint": {"name": "薄荷团", "body": "#D8EFE1", "belly": "#F3FCF7", "ear": "#B8DFC8", "cheek": "#F1AFA6"},
    "lilac": {"name": "葡萄团", "body": "#E7DEF8", "belly": "#F8F4FF", "ear": "#CDBCE8", "cheek": "#F0B0C0"},
    "peach": {"name": "蜜桃团", "body": "#FBDCCF", "belly": "#FFF2EC", "ear": "#EFBFAE", "cheek": "#EF9C97"},
    "leo": {"name": "Leo", "body": "#0E6E86", "belly": "#FFF6D8", "ear": "#0A5568", "cheek": "#F3A6A0"},
}

SKIN_UNLOCK = {"cream": 1, "mint": 2, "lilac": 4, "peach": 6, "leo": 1}

TREATS: Dict[str, Dict] = {
    "fish": {"id": "fish", "name": "小鱼干", "price": 24, "hunger": 20, "mood": 8, "energy": 0, "exp": 8,
             "desc": "咸香酥脆，团子的最爱"},
    "milk": {"id": "milk", "name": "热牛奶", "price": 38, "hunger": 8, "mood": 6, "energy": 28, "exp": 10,
             "desc": "喝完精神满满"},
    "cake": {"id": "cake", "name": "奶油蛋糕", "price": 62, "hunger": 34, "mood": 18, "energy": 4, "exp": 20,
             "desc": "过节一样的快乐"},
}

TREAT_ORDER = ["fish", "milk", "cake"]


# ----------------------------------------------------------------- 物种 / 外观
def normalize_companion(raw: Optional[Dict]) -> Dict:
    """把存档里的陪伴物设置补全成当前结构（老存档没有这些字段也能用）。"""
    data = dict(DEFAULT_COMPANION)
    if isinstance(raw, dict):
        data.update({k: v for k, v in raw.items() if k in DEFAULT_COMPANION})
    if data.get("species") not in COMPANION_SPECIES:
        data["species"] = "cat"
    if data.get("size") not in ("small", "standard"):
        data["size"] = "standard"
    if data.get("edge") not in ("bottom_right", "bottom_left", "top_right", "top_left", "keep"):
        data["edge"] = "bottom_right"
    looks = data.get("looks")
    if not isinstance(looks, dict):
        looks = {}
    fixed: Dict[str, str] = {}
    for species in COMPANION_SPECIES:
        allowed = list(LOOKS[species])
        value = looks.get(species)
        fixed[species] = value if value in allowed else SPECIES_META[species]["default_look"]
    data["looks"] = fixed
    data["visible"] = bool(data.get("visible"))
    return data


def companion_look(companion: Dict, species: Optional[str] = None) -> str:
    """当前（或指定物种的）外观 id。"""
    companion = normalize_companion(companion)
    species = species if species in COMPANION_SPECIES else companion["species"]
    return companion["looks"][species]


def companion_colors(companion: Dict) -> Dict[str, str]:
    companion = normalize_companion(companion)
    species = companion["species"]
    look = companion["looks"][species]
    palette = dict(LOOKS[species][look])
    palette["species"] = species
    palette["look"] = look
    return palette


def set_companion_species(companion: Dict, species: str) -> Tuple[Dict, bool]:
    """换物种：只改物种与可见性，进度 / 库存 / 每个物种的外观都保留。"""
    data = normalize_companion(companion)
    if species not in COMPANION_SPECIES:
        raise ValueError("没有这个物种")
    changed = data["species"] != species
    data["species"] = species
    return data, changed


def set_companion_look(companion: Dict, look: str, species: Optional[str] = None) -> Dict:
    data = normalize_companion(companion)
    species = species if species in COMPANION_SPECIES else data["species"]
    if look not in LOOKS[species]:
        raise ValueError("这个物种没有这个外观")
    data["looks"][species] = look
    return data


def companion_manifest_path(species: str, look: Optional[str] = None) -> str:
    """素材清单的稳定路径（业务逻辑只认 id，不认具体文件名）。"""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    species = species if species in COMPANION_SPECIES else "cat"
    base = root / "assets" / "companions" / species
    if look:
        return str(base / f"{look}.json")
    return str(base / "manifest.json")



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
    "sad": "有点安静",
    "hungry": "在打盹",
    "sleepy": "在打盹",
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
# V2 规则：桌宠自给自足——不喊饿、不说「你是不是把我忘了」、不催、不制造内疚。
# 饱食/心情数值还在（摸摸、喂食会增加反应），但不再是「维持它活着」。
IDLE_LINES = [
    "这里很暖和。",
    "窗边有点亮。",
    "我在角落里，不吵你。",
    "要不要喝口水。",
    "坐累了就起来走两步。",
    "看看远处吧，眼睛歇一会儿。",
    "这个下午的节奏，还行吗。",
]

HAPPY_LINES = ["今天天气不错。", "我在晒太阳。", "尾巴自己摇起来了。"]
SLEEPY_LINES = ["眯一会儿。", "打个盹，不叫你。"]
SLEEP_LINES = ["Zzz……", "（翻了个身）"]

# 旧的「饿了 / 好无聊 / 把我忘了」不再主动说；保留一组只在被摸时用的柔和回复
QUIET_LINES = ["（安静地待着）", "嗯，我在。", "不用管我也没关系。"]


def speech(pet: Dict, kind: str = "idle") -> str:
    key = mood_key(pet)
    if key == "sleeping":
        return random.choice(SLEEP_LINES)
    if kind == "idle":
        if key in ("hungry", "sleepy"):
            return random.choice(SLEEPY_LINES)
        if key == "sad":
            return random.choice(QUIET_LINES)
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
