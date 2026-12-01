# 美术接入完成报告

对照 `Zhuojiao_Art_DeepSeek_Package`（第一包）、`Zhuojiao_Art_Correction_v2`（修正包）
与 `Zhuojiao_Batch2_Ready`（第二批成品）执行。
生成时间：2026-11-30

## 〇、第二批成品（2026-11-30 晚）

第二批 19 张 PNG **全部是真 RGBA**，透明区没有纯白像素（脚本逐张核过）。
按包作者要求：**原样导入，跳过白底删除 / 绿幕 / 二次抠图**，alpha 一个字节都不动。

| 项 | 处理 |
|---|---|
| 导入路径 | 复制到 `art_ready/`，`tools/artpack.py` 优先取这里，`source` 字段记为 `ready` |
| 地块 | `dirt_plain`（干）/ `dirt_watered`（湿）替换原来的土，**表面无种子坑** |
| 干燥/浇水 | 按 `state.watered` 换图，两张轮廓逐像素一致 |
| 早期阶段 | 胡萝卜/小麦/草莓补上 stage_01、stage_02 |
| 放大版 | 南瓜/向日葵/多肉/仙人掌/绿萝的 stage_01、02 用第二批的放大版 |
| 金龙鱼 | 换成 `arowana_gold`，金色调，体型/鳍位/朝向不变 |
| 当前统计 | ready 成品 22 处、sliced 切图 13 处；作物 8/8、鱼 8/8 |

### 对齐：按可见主体，不按图片边界

成品图四周有透明画布，直接按图片边界对齐会让植物浮在土上方：

- 土 320×240，可见土面在 `y=91..149`，下方还有 91px 透明
- 植物 320×320，根部在 `y=286`，下方还有 34px 透明

所以 CSS 用负 `bottom` 抵掉透明留白（土 `-35px`、植物 `4px`），
三个数在 `styles.css` 的注释里写明了依赖关系，改任一个都要重算。

已知：胡萝卜/小麦/草莓只有 2 个早期阶段 + 成熟态，逻辑阶段 2 复用阶段 2 的图。

## 〇之二、右上角按钮重叠 & 改名

- 农场/鱼塘页的「回概览 / 去鱼塘」链接原先和右上角全局按钮（置顶/隐藏/更多）位置重叠。
  按第二批 `docs/04_layout_patch.css` 接入：页面链接移到标题下方第二行左侧，
  **没有靠提高 z-index**；`在线陪伴` 页的「可选 · 默认关闭」标签同样处理。
- 新增 `tools/head_check.py`：真实窗口里对三个按钮中心做 `elementFromPoint`，
  7 个页面（含农场/鱼塘两个子页）全部命中按钮本身。
- 原「Teams 轻推」改名 **「在线陪伴」**，所有用户可见文字里的第三方软件名已清除
  （`grep Teams|轻推` 在 `v2_ui/ backend/ core/ tests/` 下为 0 命中）。

## 一、早期：切分与抠图（第一批、修正包）

| 步骤 | 结果 |
|---|---|
| 切分素材源图 | 49 张独立 PNG（28 综合素材 + 20 作物阶段 + 1 神仙鱼） |
| 清边 | 边缘泛洪定背景 + 白底反解 alpha + 去白晕 + 颜色外扩 |
| 按真实 ID 打包 | `assets/art/`，manifest：`assets/art/manifests/art.json` |
| 主界面接入 | 农场地块+作物、鱼塘鱼+水草+螃蟹、鱼缸/鱼篓缩略图 |
| 桌宠接入 | `pet_app.py` 改为读 PNG，用 Win32 分层窗口做**逐像素透明** |
| 三主题截图 | light / warm / dark × 农场与鱼塘 |
| 透明实测 | 白 / 深绿 / 灰 / 洋红 四种背景 |

### 工具（开发机，不参与运行时）

- `tools/artslice.py` — 切分 + 清边（连通域，不按网格硬切）
- `tools/matte.py` — 抠图核心（白底反解 / 去白晕 / 颜色外扩 / 封闭白块处理）
- `tools/artpack.py` — 按真实 ID 打包 + 生成 manifest（优先用 ready 成品）
- `tools/head_check.py` — 右上角按钮可点性
- `tools/pet_alpha_check.py` — 四背景透明实测
- `tools/theme_shots.py` — 三主题截图
- `tools/shot_pages.py` — 页面截图（PrintWindow，不依赖桌面焦点）

## 二、真实 ID 映射（已核对项目源码）

### 作物（8/8 有图）

| 项目 ID | 名称 | 素材来源 | 阶段覆盖 |
|---|---|---|---|
| `carrot` | 胡萝卜 | 综合图-胡萝卜植株 | 成熟态专属；阶段 1/2 用通用幼苗 |
| `wheat` | 小麦 | 综合图-麦穗 | 成熟态专属；阶段 1/2 用通用幼苗 |
| `berry` | 草莓 | 综合图-草莓植株 | 成熟态专属；阶段 1/2 用通用幼苗 |
| `pumpkin` | 南瓜 | 修正包-第 1 行 | **4 阶段全部专属** |
| `sunflower` | 向日葵 | 修正包-第 2 行 | **4 阶段全部专属** |
| `succulent` | 多肉植物 | 修正包-第 3 行 | **4 阶段全部专属** |
| `cactus` | 仙人掌 | 修正包-第 4 行 | **4 阶段全部专属** |
| `pothos` | 办公绿萝 | 修正包-第 5 行 | **4 阶段全部专属** |

### 鱼（8/8 有图）

| 项目 ID | 名称 | 素材 | 评审 |
|---|---|---|---|
| `crucian` | 鲫鱼 | 银色细鱼 | ok：细长小身、叉尾 |
| `carp` | 鲤鱼 | 金色高身鱼 | ok：圆胖高背、金鳞 |
| `grass` | 草鱼 | 橄榄条纹鱼 | ok：长条、方尾 |
| `bass` | 鲈鱼 | 蓝灰流线鱼 | ok：细长、棘状背鳍 |
| `koi` | 锦鲤 | 奶油杏色锦鲤 | ok：奶油底+杏斑 |
| `moon` | 月光鱼 | 桃色扇尾 | ok：淡桃色、扇形长鳍 |
| `arowana` | 金龙鱼 | 浅青长鱼 | **approx**：体型对，但配色偏青，金龙鱼应为金 |
| `angel` | 神仙鱼 | 修正包-神仙鱼 | ok：高身、上下长鳍、腹部丝鳍 |

### 桌宠

| 物种 | 姿态 | 说明 |
|---|---|---|
| `cat` | awake / sleep | 修正版已补前爪 |
| `dog` | awake / sleep | 修正版已补前爪 |

其余状态（blink/happy/eat/play/wake）**全部回退到清醒静止图**，没有用交替或拉伸伪造动画。

## 三、缺项 / 未完成（如实列出）

| 项 | 状态 |
|---|---|
| 逐帧动画 | ❌ 未做。源图只有静态姿态，`manifest` 里明确标为静止回退 |
| 胡萝卜/小麦/草莓的阶段 1、2 | ⚠️ 用通用幼苗图代替，非该作物专属 |
| 金龙鱼配色 | ⚠️ 近似，建议后续调色 |
| 番茄植株 | 未接入（项目 8 种作物里没有番茄，不硬凑） |
| 鲶鱼素材 | 未接入（有触须，与项目 8 种鱼外形均不符） |
| 125% / 150% / 200% DPI | ❌ **未测**（当前机器 200% 缩放下功能正常，但未逐档截图核对） |
| 30 分钟挂机 | ❌ 未做 |

## 四、测试结果（实测）

```
tools/selfcheck.py              6/6 组通过
  ├ 逻辑测试 53 个           OK
  ├ V2 回归测试 31 个        OK
  ├ 前端自检（编码/语法/路由） OK
  ├ 提醒卡 8 项              OK
  ├ 农场鱼塘 23 项           OK
  └ 桌宠进程                 OK

tools/pet_alpha_check.py        四背景全部通过
  white     四角(255,255,255) 透明=OK  本体 34%
  darkgreen 四角(24,48,32)    透明=OK  本体 35%
  gray      四角(128,128,128) 透明=OK  本体 34%
  magenta   四角(255,0,255)   透明=OK  本体 35%

tools/theme_shots.py            6/6 张截图成功
  light/warm/dark × farm/fishing
```

## 五、截图索引

| 文件 | 内容 |
|---|---|
| `docs/art/ui_farm_v2.png` | 农场（真实地块 + 作物） |
| `docs/art/ui_fishing_v2.png` | 鱼塘（鱼 + 水草 + 螃蟹 + 鱼缸） |
| `docs/art/pet_alpha_check.png` | 桌宠四背景透明对照 |
| `docs/art/pet_bg_*.png` | 单背景桌宠截图 |
| `docs/art/themes/{light,warm,dark}_farm.png` | 三主题农场 |
| `docs/art/themes/{light,warm,dark}_fishing.png` | 三主题鱼塘 |
| `art_source/sliced/_contact_sheet.png` | 49 张切图对照表 |
| `art_source/sliced/slice_report.json` | 每张的尺寸与 alpha 统计 |

## 六、可替换性验证

替换一张图而不改业务逻辑：

1. 覆盖 `assets/art/pond/fish/koi.png`
2. 不改任何 `.py` / `.js`
3. 重启即生效

因为 `backend/art.py` 只按 manifest 里的 `relative_path` 取文件，
manifest 里的 ID 与游戏物种 ID 一一对应，文件名变化才需要改 manifest 一行。

## 七、回滚

- 原程序生成的素材保留在 `assets/art_procedural_v1/`（未删除）
- 源图与切图保留在 `art_source/`
- 用户数据未改动（`%APPDATA%\ZhuoJiao\data.json` 结构不变，只新增 `settings.companion` 字段，缺失时自动补默认值）
