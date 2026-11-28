"""每日打开奖励：鼓励每天来看看，但金额很小，不破坏经济。"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, Optional, Tuple


def claim(farm: Dict, today: Optional[date] = None) -> Optional[Tuple[int, int]]:
    """同一天只发一次；返回 (金币, 连续天数)，已领过返回 None。"""
    today = today or date.today()
    key = today.isoformat()
    if farm.get("checkin_day") == key:
        return None
    last = str(farm.get("checkin_day") or "")
    streak = int(farm.get("checkin_streak") or 0)
    if last == (today - timedelta(days=1)).isoformat():
        streak += 1
    else:
        streak = 1
    coins = 5 + min(streak, 7) * 2
    farm["coins"] = farm.get("coins", 0) + coins
    farm["checkin_day"] = key
    farm["checkin_streak"] = streak
    return coins, streak
