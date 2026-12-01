"""农场变异作物：5% 收获变异，进入荣誉展柜。"""
from __future__ import annotations

import random
from typing import Dict, Optional

MUTATIONS: Dict[str, Dict] = {
    "mouse_carrot": {
        "name": "鼠标胡萝卜", "emoji": "🥕🖱️", "base": "carrot",
        "reply": "这胡萝卜怎么长得像主人的鼠标？(⊙_⊙)？",
    },
    "keyboard_coffee": {
        "name": "键盘咖啡豆", "emoji": "☕⌨️", "base": "wheat",
        "reply": "喝了这个，团子能帮你敲一整天的键盘！☕⌨️",
    },
    "excel_pumpkin": {
        "name": "Excel南瓜", "emoji": "🎃📊", "base": "pumpkin",
        "reply": "这个南瓜表面全是表格……团子不会做表呀 (；一_一)",
    },
    "pixel_berry": {
        "name": "像素草莓", "emoji": "🍓🖥️", "base": "berry",
        "reply": "草莓变成像素的了！咬一口会不会掉帧？🍓✨",
    },
    "usb_sunflower": {
        "name": "U盘向日葵", "emoji": "🌻💾", "base": "sunflower",
        "reply": "向日葵底下长了个 USB 头……要插在哪里呀？🌻💾",
    },
}

BASE_TO_MUTATION = {item["base"]: key for key, item in MUTATIONS.items()}


def maybe_mutate(crop_id: str, rng: Optional[random.Random] = None) -> Optional[str]:
    if crop_id not in BASE_TO_MUTATION:
        return None
    if (rng or random).random() >= 0.05:
        return None
    return BASE_TO_MUTATION[crop_id]
