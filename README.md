![桌角](docs/screenshots/hero.png)

# 桌角

工位角落里的一小块安静世界。

倒计时、便笺、待办、迷你农场、鱼塘和一只小猫。纯 Python 标准库，完全离线，
不登录、不上传、没有 `pip install`。

[下载最新版](https://github.com/UncontrolledMitosis/zhuojiao/releases/latest) · [English](README.en.md)

## 它能做什么

- **下班倒计时**：上午 / 午休 / 下午分开设置，支持加班和紧凑小标签。
- **便笺和待办**：颜色、优先级、截止日、本地提醒，全部存在本机。
- **一小块农场**：8 种作物、浇水、变异、荣誉展柜、神秘盲盒种子。
- **一个鱼塘**：8 种鱼、每日上限、鱼饵、鱼缸，还可以把鱼放回水里。
- **一只小猫**：会饿、会困、会开心；从背包喂食、摸摸、陪玩、睡觉。
- **情绪小事**：早上正向问候、下午一分钟微休息、今日小结、记忆碎片。
- **不打扰**：没有排行榜、没有签到惩罚、没有必须完成的任务。

## 安装

1. 安装 **Python 3.8+**（勾选 *Add python.exe to PATH*）。
2. 到 [Releases](https://github.com/UncontrolledMitosis/zhuojiao/releases/latest) 下载便携版并解压。
3. 双击 `启动.bat`。

数据默认在本机；放了 `portable.txt` 就保存到程序目录的 `data/`。

## 设置里有什么

| 页面 | 关键项 |
|---|---|
| 界面 | 外观（跟随系统 / 浅色 / 深色 / 暖纸）、字体（楷体 / 文楷 / 小赖 / 雅黑） |
| 桌宠 | 名字、皮肤、背包喂食 |
| 提醒 | 下班前提醒时间、待办提醒 |
| 数据 | 打开数据文件夹、导出 / 导入备份 |
| 其它 | 隐藏窗口、置顶、启动时收成小标签 |

## 在线保活（可选）

电脑空闲 2 分钟后，每 60 秒把鼠标相对移动 1px 再移回；不点击、不按键。默认关闭。

目前只实测 **Teams**。钉钉、企业微信、飞书、Slack 等使用系统空闲检测的客户端
*可能*有效，但不同客户端、版本和公司策略会有差异，不保证；它不能防止程序崩溃
或电脑死机。请先确认符合公司规定。

## 常见问题

**打不开 / 双击没反应？**
确认 Python 3.8+ 已安装，再双击 `启动（调试）.bat` 看错误。

**数据在哪里？**
默认在 `%APPDATA%\ZhuoJiao`；便携模式在程序目录的 `data/`。有 `data.bak` 自动备份。

**会联网吗？**
不会。没有 requests / urllib / socket 网络调用，也没有遥测和自动更新。

**支持 Mac / Linux 吗？**
优先支持 Windows 10/11；其他系统可以跑，但透明桌宠、全局热键等会降级。

## 隐私与技术

- 纯 Python 标准库 + tkinter；没有 Electron，没有 WebView。
- 数据只写本地 JSON；原子写入、`data.bak`、损坏自动恢复。
- 字体和图标授权见 `THIRD_PARTY_NOTICES.md`。
- 52 个逻辑测试 + 9 个界面冒烟测试。

## 自己运行

```powershell
python app.py
python -m unittest discover -s tests
```

## 状态

当前中文界面、Windows、原版小猫线 **v1.10.x**。
接下来：原创猫/狗角色、英文界面，然后进入 **v2.0.0**。

## 支持桌角 / Support

桌角是一个独立作者利用兴趣和业余时间做的小工具。

如果它给你的上班日带来了一点点暖意，可以请作者喝杯咖啡。完全自愿，不影响任何功能。

<p align="center">
  <img src="docs/support/wechat.png" width="260" alt="微信赞赏码">
</p>

## 许可

代码 MIT；内置字体为 OFL-1.1，详见 `THIRD_PARTY_NOTICES.md`。
