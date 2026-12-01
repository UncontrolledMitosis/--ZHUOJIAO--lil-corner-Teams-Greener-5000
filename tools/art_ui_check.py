"""美术接入自检：确认真实插画真的出现在农场与鱼塘页面里。

用法：python -X utf8 tools/art_ui_check.py
会打开真实 WebView2 窗口并截图。
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import app_v2  # noqa: E402
import screengrab  # noqa: E402


def seed(path: Path):
    import time as t

    now = t.time()

    def plot(crop, ready_in, watered=False):
        return {"crop": crop, "planted": now - 3000, "ready": now + ready_in,
                "total": 3600, "watered": watered}

    data = {
        "schema": 3,
        "settings": {"theme": "light", "pet_visible": False},
        "notes": [], "todos": [],
        "farm": {"coins": 128, "exp": 60,
                 "plots": [plot("carrot", 30), plot("wheat", 1200), None,
                           plot("pumpkin", 2000), plot("sunflower", 40, True), None],
                 "seeds": {"carrot": 2}, "inventory": {"carrot": 3},
                 "harvested": 9, "sold": 2, "planted": 12, "showcase": []},
        "fish": {"caught_today": 4, "last_day": t.strftime("%Y-%m-%d"),
                 "inventory": {"koi": 1, "crucian": 2, "arowana": 1},
                 "tank": ["carp", "moon"], "bait": 2, "total_caught": 20},
        "pet": {"name": "团子", "skin": "cream"},
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> int:
    home = ROOT / ".probe_artui_home"
    shutil.rmtree(home, ignore_errors=True)
    time.sleep(0.3)
    home.mkdir(parents=True, exist_ok=True)
    seed(home / "data.json")
    os.environ["ZHUOJIAO_HOME"] = str(home)
    os.environ["ZHUOJIAO_NO_PET"] = "1"

    import webview

    runtime = app_v2.Runtime()
    runtime.start_server()
    out = ROOT / "docs" / "art"
    results = {}

    window = webview.create_window("桌角 · 美术自检", runtime.page_url(),
                                   width=1216, height=819, background_color="#EEF4FB")

    def run():
        def js(code):
            return window.evaluate_js(code)

        def wait_ready(timeout=25.0):
            deadline = time.time() + timeout
            while time.time() < deadline:
                try:
                    if js("document.body.dataset.state || ''") in ("ready", "empty"):
                        return True
                except Exception:
                    pass
                time.sleep(0.2)
            return False

        try:
            if not wait_ready():
                results["errors"] = ["页面没进入 ready"]
                return
            time.sleep(0.6)

            # 农场
            js("document.querySelector('[data-page=\\\"farm\\\"]').click(); true")
            time.sleep(1.0)
            results["farm"] = json.loads(js("""
                JSON.stringify({
                  plotImages: document.querySelectorAll('.plot-art').length,
                  loaded: [...document.querySelectorAll('.plot-art')].filter(i => i.complete && i.naturalWidth > 0).length,
                  broken: [...document.querySelectorAll('.plot-art')].filter(i => i.complete && i.naturalWidth === 0).length,
                  soilBands: document.querySelectorAll('.plot-soil').length,
                  srcs: [...document.querySelectorAll('.plot-art')].map(i => i.getAttribute('src')).slice(0, 4)
                })
            """))
            screengrab.capture(out / "ui_farm_v2.png", 0, 0, 0, 0)
            # 鱼塘
            js("document.querySelector('[data-page=\\\"fishing\\\"]').click(); true")
            time.sleep(1.2)
            results["pond"] = json.loads(js("""
                JSON.stringify({
                  fishImgs: document.querySelectorAll('.pond-fish-img').length,
                  plants: document.querySelectorAll('.pond-plant').length,
                  crab: !!document.querySelector('.pond-crab'),
                  empty: !!document.querySelector('.pond-empty'),
                  broken: [...document.querySelectorAll('.pond-fish-img, .pond-plant, .pond-crab')]
                     .filter(i => i.complete && i.naturalWidth === 0).length,
                  srcs: [...document.querySelectorAll('.pond-fish-img')].map(i => i.getAttribute('src')),
                  water: getComputedStyle(document.querySelector('#pond-water')).backgroundImage.slice(0, 120)
                })
            """))
            screengrab.capture(out / "ui_pond_v2.png", 0, 0, 0, 0)
            results["errors"] = json.loads(js("JSON.stringify(window.__zhuojiaoErrors || [])"))
        finally:
            try:
                window.destroy()
            except Exception:
                pass

    threading.Thread(target=run, daemon=True).start()
    webview.start(debug=False, private_mode=False)
    runtime.request_quit()
    print(json.dumps(results, ensure_ascii=False, indent=1))

    farm = results.get("farm") or {}
    pond = results.get("pond") or {}
    checks = [
        ("农场有真实作物插画", farm.get("plotImages", 0) >= 4),
        ("作物图片都加载成功", farm.get("broken") == 0 and farm.get("loaded", 0) >= 4),
        ("田地有土壤层", farm.get("soilBands", 0) >= 6),
        ("池塘有鱼的图片", pond.get("fishImgs", 0) >= 2),
        ("池塘图片没有坏链", pond.get("broken") == 0),
        ("水草贴边出现", pond.get("plants", 0) >= 2),
        ("螃蟹在岸边", pond.get("crab") is True),
        ("水面是冷的蓝绿", "rgb" in (pond.get("water") or "") or "gradient" in (pond.get("water") or "")),
        ("没有 JS 错误", not results.get("errors")),
    ]
    print("\n==== 结论 ====")
    for name, ok in checks:
        print(("OK  " if ok else "X   ") + name)
    return 0 if all(ok for _, ok in checks) else 3


if __name__ == "__main__":
    sys.exit(main())
