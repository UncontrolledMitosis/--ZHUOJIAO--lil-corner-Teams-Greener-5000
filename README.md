# 桌角 Zhuojiao

**给工作日留一个安静的小角落。**

Windows 上的本地桌面陪伴工具：把下班倒计时、便笺、待办、每日心情和团子放在手边。
想休息时，可以去农场看看，或在鱼塘边待一会儿。
数据保存在本机，日常运行不需要互联网。

![桌角概览：下班倒计时、接下来要做的三件事，以及今天的心情](docs/readme/overview.png)

**[下载 Windows 版](https://github.com/UncontrolledMitosis/--ZHUOJIAO--lil-corner-Teams-Greener-5000/releases/latest)** ·
[怎么开始](#三步开始使用) ·
[环境要求](#环境要求) ·
[已知限制](#已知限制)


---

## 图文介绍

一页一页看完会更快一些：

| | | |
|---|---|---|
| ![防挂机工具还养了只猫](docs/readme/intro/01.png) | ![在线陪伴怎么防挂机](docs/readme/intro/02.png) | ![团子](docs/readme/intro/03.png) |
| ![桌面上的小农场](docs/readme/intro/04.png) | ![鱼塘](docs/readme/intro/05.png) | ![便笺待办倒计时](docs/readme/intro/06.png) |
| ![随手记和到点提醒](docs/readme/intro/07.png) | ![怎么开始使用](docs/readme/intro/08.png) | |

---

## 团子

桌面上那只奶油色的猫。它会轻轻摆尾巴、偶尔动一下耳朵；睡着的时候有很轻的呼吸。

![团子摆尾和动耳朵的循环动图](docs/readme/cat-motion.gif)

它不喊饿，不扣分，也不会因为你一天没理它就闹脾气。
想找它的时候，左侧「找回团子」随时把它叫回来。

---

## 便笺和待办

想到什么先记下来，不用先分类。便笺纸有几档柔和的颜色，挑一个顺眼的就好。

![便笺页：三张不同颜色的便笺](docs/readme/notes.png)

待办按优先级排，到点会提醒你一次——只在桌面上轻轻出现，不响铃。

![待办页：今天的几件事，按优先级排列](docs/readme/todos.png)

---

## 农场

种一块地，等它慢慢长。浇水、收获、攒点金币，都只是让人愿意回来看看。

![农场页：六块地，作物处在不同生长阶段](docs/readme/farm.png)

八种作物、四种生长阶段，长好以后会画成不同样子。

## 鱼塘

水面很安静，偶尔有鱼经过。想放空的时候，来这里坐一会儿。

![鱼塘页：清澈浅蓝的水、游动的鱼和岸边的小螃蟹](docs/readme/fishing.png)

八种鱼，靠体型和鳍的形状区分。钓上来的鱼可以放进鱼缸，也可以卖回小卖部。

---

## 在线陪伴

一个可选的小开关：电脑空闲超过两分钟时，程序会让鼠标轻轻移动一个像素，
让部分办公软件不要那么快把你判定为离开。

不点击、不按键、不发送任何消息，也不联网。默认关闭。
它只是本地空闲活动辅助，不承诺任何软件里一定显示「在线」，开关状态也不代表那边的真实状态。

![在线陪伴页：一个开关和当前状态说明](docs/readme/companion-keepalive.png)

---

## 三步开始使用

1. **下载** 最新的压缩包，完整解压到一个文件夹（不要只解压一部分）。
2. **双击 `打开桌角.bat`**。不用进入里面的「应用文件」。
3. 第一次打开如果提示缺少运行环境，双击 `检查环境.bat`，它会逐项告诉你是哪一项。

Python 依赖已经随包提供，**不需要联网、不需要 `pip install`**。
需要你电脑上已有的，只有下面这几样。

## 环境要求

| 需要 | 说明 |
|---|---|
| Windows 10 / 11（64 位） | |
| Python 3.11 – 3.14（64 位） | 运行环境本身。包内带的是 Python 库，不是 Python 本人 |
| .NET Framework 4.7.2+ | Windows 10/11 一般自带 |
| WebView2 运行时 | 随 Edge 一起装，一般已经存在 |

用到的 Python 库（pywebview、pythonnet、clr-loader、cffi 等）已经放在 `wheels/` 里，
首次启动会按你的 Python 版本自动准备。全程离线。

## 数据放在哪

```
%APPDATA%\ZhuoJiao\data.json     便笺、待办、农场、鱼塘、设置
%APPDATA%\ZhuoJiao\data.bak      上一次的备份
%APPDATA%\ZhuoJiao\error.log     出错时的记录（不含便笺内容）
```

想搬到新电脑，只复制 `data.json` 过去就行。
想做便携版，在程序文件夹里放一个空的 `portable.txt`，数据就跟着文件夹走。

## 已经验证过的

- **在线陪伴在真实办公环境实测有效**：在 Teams 下确认能避免被判定为离开，
  电脑空闲时鼠标会轻移，人回来以后一切照常。

## 已知限制

- **「点不同按钮会未响应」的完整原因还没确认。** 这一版加了锁等待超时、素材路径缓存和
  线程堆栈诊断，能改善响应性并留下线索，但没有复现出完整故障，所以不保证已经彻底解决。
- 在线陪伴的实测只覆盖 Teams；不同公司策略、不同办公软件对「离开」的判定都不一样，
  其他软件不保证全部生效。
- 素材的浅色边缘做过保守修整，但没有承诺所有白边百分之百消失。
- 狗狗伙伴还没做完，这一版只有猫。
- 界面目前只有中文。
- 动画是静态图 + 轻量形变，不是逐帧手绘动画。

如果遇到问题，可以先看 `%APPDATA%\ZhuoJiao\error.log`，或在
[Issues](https://github.com/UncontrolledMitosis/--ZHUOJIAO--lil-corner-Teams-Greener-5000/issues)
里说说你遇到的情况。

## 后面想做的

- **英文界面**：界面文案集中管理之后，支持中英文切换，并处理英文长度和日期格式的差异。
- **狗狗伙伴**：用和团子一致的柔软画风做一只狗，两个伙伴共享同一份进度。
- **持续改善**：动画、无障碍、小屏布局和稳定性。

这些是计划，不是已经完成的功能。

## 开发

- **V2（当前版本）**：`app_v2.py`，主界面用 pywebview / WebView2，桌宠是独立的原生进程，
  所有写操作走一个本地 HTTP API。
- **V1（稳定版，只修不扩）**：`app.py`，纯标准库 + tkinter。

```bash
# 全量测试（不需要窗口）
python -X utf8 -m unittest discover -s tests

# 一键自检
python -X utf8 tools/selfcheck.py

# 直接运行
python -X utf8 app_v2.py
```

目录说明见 [`docs/开发维护.md`](docs/开发维护.md)，使用说明见
[`docs/桌角-使用说明.pdf`](docs/桌角-使用说明.pdf)。

欢迎提 Issue。改动前请先跑一遍上面的测试；界面相关的改动请附上截图。

## 许可

[MIT](LICENSE) © 2026 UncontrolledMitosis

用到的第三方字体和库，授权说明见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。
---

## 支持

如果你觉得桌角有点用，可以请我喝杯咖啡。完全自愿，不影响任何功能。

<table>
<tr>
<td align="center"><strong>微信支付</strong></td>
<td align="center"><strong>PayPal</strong></td>
</tr>
<tr>
<td><img src="docs/readme/wechat-qr.png" alt="微信支付收款二维码" width="200"></td>
<td><img src="docs/readme/paypal-qr.png" alt="PayPal 收款二维码" width="200"></td>
</tr>
</table>

也可以先加微信聊聊想法、报个 bug，都欢迎。
