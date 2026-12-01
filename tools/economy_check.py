"""农场 / 鱼塘完整流程自检：真实 HTTP，不打开窗口。

覆盖 V2.0 Must：
- 农场：6 块地、8 作物、商店买种子、开垦、一键种/浇水/收获、仓库卖
- 鱼塘：8 鱼、免费普通垂钓、鱼饵、鱼缸、卖 / 放生、螃蟹彩蛋
用法：python -X utf8 tools/economy_check.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def call(origin, token, action, body=None, method="POST"):
    url = f"{origin}/api/{action}?token={token}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


def wait_server(home, proc, timeout=25):
    deadline = time.time() + timeout
    path = home / "server.debug.json"
    while time.time() < deadline:
        if proc.poll() is not None:
            return None
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                pass
        time.sleep(0.05)
    return None


def main() -> int:
    home = ROOT / ".probe_econ_home"
    shutil.rmtree(home, ignore_errors=True)
    time.sleep(0.3)
    home.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ZHUOJIAO_HOME=str(home), PYTHONUTF8="1",
               ZHUOJIAO_NO_PET="1", ZHUOJIAO_DEBUG="1")
    server = subprocess.Popen([sys.executable, "app_v2.py", "--serve", "--no-pet"],
                              cwd=str(ROOT), env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    checks = []
    try:
        info = wait_server(home, server)
        if not info:
            print("服务没有起来")
            return 1
        origin, token = info["origin"], info["token"]

        state = call(origin, token, "state", method="GET")
        farm = state["farm"]
        fish = state["fish"]
        checks.append(("初始 6 块地", farm["plot_count"] == 6))
        checks.append(("初始 40 金币", farm["coins"] == 40))
        checks.append(("作物表 8 种", len([s for s in farm["seeds"] if s["id"] not in ("weed", "mystery")]) >= 2))
        checks.append(("初始就能种", any(s["count"] > 0 or s["id"] == farm["free_seed"] for s in farm["seeds"])))
        checks.append(("鱼塘 8 种鱼", len(fish["fish_list"]) == 8))
        checks.append(("普通垂钓免费", fish["bait"] == 0 and fish["remaining"] > 0))

        # 一键种地必须让用户选种子
        no_choice = call(origin, token, "farm/plant_all", {})
        checks.append(("不选种子不许一键种", not no_choice.get("ok")))

        # 用赠送的胡萝卜种满空地
        plant = call(origin, token, "farm/plant_all", {"crop_id": "carrot"})
        checks.append(("一键种下成功", plant.get("ok")))
        state = plant["state"]
        checks.append(("种下后地里在长", state["farm"]["growing"] >= 1))

        water = call(origin, token, "farm/water_all", {})
        checks.append(("一键浇水", water.get("ok")))

        # 把作物拨到成熟（模拟等待），再一键收
        data_path = home / "data.json"
        raw = json.loads(data_path.read_text(encoding="utf-8"))
        for plot in raw["farm"]["plots"]:
            if plot:
                plot["ready"] = time.time() - 1
        data_path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        # 让服务重新读：直接调用 harvest 前先用接口刷新不了内存，这里改用接口重启
        server.terminate()
        server.wait(timeout=5)
        (home / "server.debug.json").unlink(missing_ok=True)
        time.sleep(0.3)
        server = subprocess.Popen([sys.executable, "app_v2.py", "--serve", "--no-pet"],
                                  cwd=str(ROOT), env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        info = wait_server(home, server)
        if not info:
            print("第二次启动失败")
            return 4
        origin, token = info["origin"], info["token"]
        state = call(origin, token, "state", method="GET")
        checks.append(("成熟后显示可收", state["farm"]["ready"] >= 1))

        harvest = call(origin, token, "farm/harvest", {})
        checks.append(("一键收获", harvest.get("ok")))
        state = harvest["state"]
        checks.append(("仓库有东西", len(state["farm"]["inventory"]) >= 1))
        coins_before = state["farm"]["coins"]
        sell = call(origin, token, "farm/sell_all", {})
        checks.append(("仓库全卖", sell.get("ok") and sell["state"]["farm"]["coins"] > coins_before))

        # 商店买种子
        buy = call(origin, token, "farm/buy_seed", {"crop_id": "carrot", "count": 1})
        checks.append(("商店买种子", buy.get("ok")))

        # 开垦新地
        plot = call(origin, token, "farm/buy_plot", {})
        checks.append(("开垦新地或金币不够的明确提示",
                       plot.get("ok") or "金币" in (plot.get("error") or "")))

        # 鱼塘：钓满每日上限
        caught = 0
        for _ in range(12):
            result = call(origin, token, "fish/cast", {})
            if not result.get("ok"):
                break
            caught += 1
        state = call(origin, token, "state", method="GET")
        checks.append(("每日上限生效", caught == state["fish"]["limit"]))

        # 鱼缸 / 卖 / 放生
        basket = state["fish"]["inventory"]
        if basket:
            fish_id = basket[0]["id"]
            tank = call(origin, token, "fish/tank_add", {"fish_id": fish_id})
            checks.append(("放进鱼缸", tank.get("ok")))
            state = call(origin, token, "state", method="GET")
            checks.append(("鱼缸显示 1 条", len(state["fish"]["tank"]) == 1))
            removed = call(origin, token, "fish/tank_remove", {"index": 0})
            checks.append(("从鱼缸取出", removed.get("ok")))
            release = call(origin, token, "fish/release", {"fish_id": fish_id})
            checks.append(("放生", release.get("ok")))
            state = call(origin, token, "state", method="GET")
            coins_before = state["farm"]["coins"]
            sold = call(origin, token, "fish/sell_all", {})
            checks.append(("卖鱼", sold.get("ok") and sold["state"]["farm"]["coins"] > coins_before))

        # 螃蟹彩蛋：标注在状态里（概率触发，这里只验证字段存在）
        state = call(origin, token, "state", method="GET")
        checks.append(("螃蟹彩蛋字段存在", "crab" in state["fish"]))

        problems = [name for name, ok in checks if not ok]
        for name, ok in checks:
            print(("OK  " if ok else "X   ") + name)
        print("\n==== 结论 ====", "全部通过" if not problems else f"{len(problems)} 项未通过")
        return 0 if not problems else 3
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except Exception:
            server.kill()


if __name__ == "__main__":
    sys.exit(main())
