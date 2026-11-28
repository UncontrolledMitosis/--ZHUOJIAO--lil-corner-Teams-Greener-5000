<p align="center">
  <img src="assets/icon.png" width="120" alt="桌角图标">
</p>

<h1 align="center">桌角</h1>

<p align="center">
  工位角落里的一小块安静世界。
</p>

<p align="center">
  纯 Python 标准库 · 完全离线 · 无账号 · Windows
</p>

<p align="center">
  <a href="https://github.com/UncontrolledMitosis/zhuojiao/releases/latest">下载最新版</a>
  ·
  <a href="README.en.md">English</a>
</p>

---

## 它是什么

桌角是一个陪你上班的小工具，也是一个很安静的小游戏：下班倒计时、便笺、待办，
加上一小块农场、一个鱼塘和一只小猫。

它不要求你努力，不催你打卡，也不会因为你几天没打开就生气。忙的时候它可以收成
一个小标签；累的时候，它就在角落里等你。

## 截图

![小标签](docs/screenshots/compact.png)
![概览](docs/screenshots/overview.png)
![桌宠](docs/screenshots/pet.png)

## 功能

- **倒计时**：上午、午休、下午分开设置；支持加班和紧凑小标签。
- **便笺**：五种颜色，自动保存，本地 JSON。
- **待办**：优先级、截止日、到点提醒，完成有少量金币/种子奖励。
- **农场**：8 种作物、浇水、变异、荣誉展柜、神秘盲盒种子。
- **鱼塘**：8 种鱼、每日上限、鱼饵、鱼缸、放生。
- **桌宠**：饱食/心情/精力、背包喂食、摸摸、陪玩、睡觉、四套皮肤。
- **情绪小事**：早上正向问候、下午一分钟微休息提醒、今日小结、记忆碎片。
- **外观**：跟随系统 / 浅色 / 深色 / 暖纸；楷体 / 文楷 / 小赖 / 雅黑。
- **数据**：原子写入、`data.bak` 备份、损坏恢复、单实例、便携模式。

## 在线保活（可选）

电脑空闲 2 分钟后，每 60 秒把鼠标相对移动 1px 再移回；不点击、不按键。默认关闭。

目前只实测 **Teams**。钉钉、企业微信、飞书、Slack 等使用系统空闲检测的客户端
*可能*有效，但不同客户端、版本和公司策略会有差异，不保证；它不能防止程序崩溃
或电脑死机。请先确认符合公司规定。

## 快速开始

1. 安装 **Python 3.8+**（勾选 *Add python.exe to PATH*）。
2. 下载 Release 里的便携版并解压。
3. 双击 `启动.bat`。

数据默认保存在本机；放了 `portable.txt` 就存到程序目录的 `data/`。

## 离线与隐私

- 不联网、不登录、无遥测、无自动更新。
- 所有数据只在本机 `data.json`。
- 随包分发的字体和图标见 `THIRD_PARTY_NOTICES.md`。

## 技术

- Python 3.8+，只用标准库；tkinter UI。
- 没有 `pip install`，没有 Electron，没有 WebView。
- Windows 10/11 优先；DPI、透明桌宠、全局热键通过标准库 `ctypes`。
- 52 个逻辑测试 + 9 个界面冒烟测试。

## 状态

当前为中文界面、Windows、原版小猫线 **v1.10.x**。

接下来：原创猫/狗角色、英文界面，然后进入 **v2.0.0**。
