# 美术审计与生产状态（brief §2 / §18）

生成时间：2026-11-30
对照文件：`Zhuojiao_DeepSeek_Art_Execution_Brief.md`

## 1. 渲染器与入口（实测）

| 项 | 实际值 |
|---|---|
| 主界面渲染器 | pywebview 6.2.1 / WebView2，本地 HTML + 原生 JS |
| 启动入口 | `app_v2.py` → `启动-V2.bat`（pythonw） |
| 本地资源路由 | `backend/api.py` `_serve_static`，根为 `v2_ui/`，另有 `assets/` 与 `features/assets/` |
| 主题变量 | `v2_ui/styles.css` 的 CSS 变量，三套：light / dark / warm |
| 农场布局 | 3×N 网格，`.plot` 卡片 + `.plot-bed`（土壤层）+ `.plot-art`（插画） |
| 鱼塘布局 | `.fishing-card` 内 `.pond-water` 场景 + 右侧控制栏 |

## 2. 陪伴动物（Tk 进程）

| 项 | 实际值 |
|---|---|
| 进程 | `pet_app.py` 独立进程，由 `app_v2.py` 以 DETACHED_PROCESS 拉起 |
| 窗口 | Tk `Toplevel` 级 `overrideredirect(True)`，224×252 |
| 透明方式 | `attributes("-transparentcolor", "#010203")` 色键透明 |
| 帧格式 | PNG（RGBA） |
| 资源 | `assets/art/pets/{cat,dog}/*.png`，manifest：`assets/art/manifests/art.json` |
| 依赖 | 仅 Python 标准库 tkinter（运行时） |

**已知限制**：色键透明对半透明边缘会有轻微描边感；未做「白/深绿/灰/花纹桌面」四背景实测（见 §6 未测项）。

## 3. 现有实体（以代码为准）

| 类别 | 数量 | 来源 |
|---|---|---|
| 作物 | 8 | `core/farm.py` `CROP_ORDER` |
| 生长阶段 | 4（0 播种 / 1 发芽 / 2 生长 / 3 成熟） | `backend/state.py` 映射 |
| 鱼 | 8 | `core/fishing.py` `FISH_ORDER` |
| 每日垂钓上限 | 10 | `fishing.DAILY_LIMIT` |
| 鱼缸容量 | 3 | `fishing.TANK_SLOTS` |
| 螃蟹 | 彩蛋，4% 概率 | `backend/actions.py` `fish_cast` |
| 桌宠状态 | idle / blink / happy / eat / play / sleep / wake | `tools/artgen2.py` |

## 4. 每个图形：来源与替换点

| 图形 | 改造前 | 改造后 |
|---|---|---|
| 作物（田地内） | CSS 画的绿色/橙色色块（`<i>` 标签 + border-radius） | `<img class="plot-art">` ← `assets/art/farm/crops/<id>/stage_N.png` |
| 土壤 | `rgba(160,122,74,.22)` 半透明色块 | `.plot-soil` 渐变土床（soil / watered / empty 三态） |
| 池塘水面 | 浅蓝渐变 | 冷色蓝绿渐变 + 内描边石框（brief §4「水必须明显比毛和土冷」） |
| 鱼（池塘） | CSS 椭圆圆点 | `<img class="pond-fish-img">` ← 真实鱼图，只放玩家拥有的鱼 |
| 鱼缸 | 色块圆点 | `<img class="tank-fish-img">` ← 该鱼缩略图 |
| 鱼篓 | 色块圆点 | `<img class="basket-thumb">` ← 该鱼缩略图 |
| 水草 | 无 | 贴边贴底三种（ribbon / cluster / tall） |
| 螃蟹 | 无 | 岸边一角，独立区域 |

## 5. 本轮实际改动的文件

- 新增 `backend/art.py`：美术清单加载与查询（状态 → 素材映射）
- 新增 `tools/artgen2.py`：按 brief §4-§10 重画的素材生成器
- 新增 `tools/art_ui_check.py`：真实窗口里验证插画是否真的显示
- 新增 `tools/shot_pages.py`：PrintWindow 截图（不依赖桌面焦点）
- 改 `backend/state.py`：作物阶段映射、鱼缩略图、池塘鱼列表、螃蟹/水草 URL
- 改 `backend/api.py`：修复 `/assets/...` 静态路由（之前 404）
- 改 `v2_ui/app.js` / `styles.css` / `index.html`：农场与鱼塘接真实素材

## 6. 完成状态（诚实标注）

| 项 | 状态 |
|---|---|
| 猫 / 狗 各 4 外观 × 7 状态 | ✅ 已生成，程序绘制（provisional） |
| 8 作物 × 4 阶段 | ✅ 已生成，接入页面 |
| 8 鱼（体型/鳍/尾区分） | ✅ 已生成，接入池塘/鱼缸/鱼篓 |
| 螃蟹 3 帧 | ✅ 已生成 |
| 水草 3 种 × 3 帧 | ✅ 已生成 |
| 农场/鱼塘真实截图（三主题） | ⚠️ 只有浅色主题；深色/暖纸未逐页截图 |
| 桌宠四背景透明实测 | ❌ 未做 |
| 125% / 150% / 200% DPI 实测 | ❌ 未做 |
| **AI 生成或画师成品插画** | ❌ **blocked：服务器无图像生成能力** |

## 7. 阻塞说明（brief §6 / §16 要求如实报告）

本环境**没有任何图像生成或 AI 绘图能力**：无模型 API、无 Krita、无图像生成脚本。

因此 `tools/artgen2.py` 产出的是**程序绘制的临时素材**，可以：
- 验证整条「状态 → manifest → 渲染」管线是通的
- 作为尺寸/锚点/图层的占位，等真素材替换

它**不能**替代真正的插画。brief 里「eight recolors of the same fish fail acceptance」这类质量门槛，程序绘制只能做到「体型/鳍/尾可辨」，达不到插画质感。

**要真正达标，需要**：
1. 有图像生成能力的模型（并且能给到桌角的具体风格参考图），或
2. 一位画师按 `assets/art/manifests/art.json` 的规格交付 PNG

这两种情况下，替换只需覆盖 `assets/art/` 下的文件并更新 manifest，**不需要改任何 Python 业务逻辑**。
