![桌角](docs/screenshots/hero.png)

# 桌角

### 上班已经够累了，让桌角陪你一小会儿。

Windows 10/11 · 纯 Python · 完全离线 · 不登录

**[⬇ 下载 Windows 便携版](https://github.com/UncontrolledMitosis/--ZHUOJIAO--lil-corner-Teams-Greener-5000/releases/latest)** ·
[先看看它](#先看看它) · [远程办公友好](#远程办公友好) · [English](README.en.md)

---

## 远程办公，少一点“你怎么离线了”

下午三点，你只是离开工位接了杯水，Teams 已经把你标成了「离开」。

桌角可以在电脑空闲时，轻轻把鼠标移动 1px 再移回——不点击、不按键，
让使用系统空闲检测的办公软件继续认为你在线。

默认关闭，需要你自己在设置里打开。目前**只实测 Teams**；钉钉、企业微信、飞书、
Slack 等客户端*可能*有效，但不同版本和公司策略会有差异，不保证。
它不能防止死机，也不能绕过公司的监控策略；使用前请确认符合公司规定。

> Remote-work friendly: an optional presence nudge for Teams. Tested with Teams only;
> other clients may work, but are not guaranteed.

## 先看看它

![概览](docs/screenshots/overview.png)
![桌宠](docs/screenshots/pet.png)

## 它会怎么陪你

- **早上打开电脑**：它已经在角落等你，说一句早安。
- **下午最困的时候**：提醒你伸个懒腰，喝口水。
- **下班前**：陪你收个尾，说一声“今天也辛苦了”。
- **周末不想打开**：它不会催你；周一回来，它还在。
- **远程办公**：帮你看着那点“在线状态”，你专心做自己的事。

## 它是什么

桌角是一个 Windows 桌面小工具，也是一个很安静的小游戏。

倒计时、便笺、待办是上班要用的；
农场、鱼塘和一只小猫，是上班时偷偷喘口气的地方。

它不会给你排行榜，不会用红点追着你，也不会因为几天没打开就生气。
小猫偶尔会饿、会困，会小小地撒个娇，提醒你歇一会儿。

## 它不会让你更忙

- 不登录、不联网、没有云端。
- 没有排行榜，没有连续签到惩罚。
- 没有“付费解锁情绪价值”。
- 数据只写在本机 JSON。

## 下载（真的不用动脑版）

### 方式 1：自己点三下

1. **先装 Python**
   打开 [Python 官方下载页](https://www.python.org/downloads/windows/)，选最新的
   **Windows installer (64-bit)**。安装第一页记得勾选 **Add python.exe to PATH**，
   然后一路 Next。
2. **下载桌角**
   到 [Releases](https://github.com/UncontrolledMitosis/--ZHUOJIAO--lil-corner-Teams-Greener-5000/releases/latest)
   下载 `zhuojiao-...-portable.zip`。
3. **解压并启动**
   解压到一个普通文件夹（别放 `C:\Program Files`），双击 `启动.bat`。

如果双击一闪而过：双击 `启动（调试）.bat`，窗口会留下错误原因。

> 不需要 `pip install`，不需要管理员权限，不会写注册表。

### 方式 2：让 AI 帮你装（最省事）

不想自己找文件？把下面这段直接复制给 **DSH** 或 **Codex**：

**给 DSH：**

```text
帮我安装并启动「桌角」这个 Windows 小工具。

1. 先检查本机是否有 Python 3.8+。如果没有，打开
   https://www.python.org/downloads/windows/ 让我安装，并提醒我勾选
   "Add python.exe to PATH"。
2. 从
   https://github.com/UncontrolledMitosis/--ZHUOJIAO--lil-corner-Teams-Greener-5000/releases/latest
   下载最新的 Windows 便携版 zip。
3. 解压到 %USERPROFILE%\Zhuojiao，然后运行 启动.bat。
4. 不要 pip install，不要改系统设置，不要上传任何数据。
5. 完成后告诉我：有没有启动成功、数据目录在哪里。
```

**给 Codex：**

```text
You are helping me install a small Windows app called Zhuojiao.

1. Check whether Python 3.8+ is installed. If not, open
   https://www.python.org/downloads/windows/ and ask me to install the latest
   Windows 64-bit installer with "Add python.exe to PATH" checked.
2. Download the latest portable zip from
   https://github.com/UncontrolledMitosis/--ZHUOJIAO--lil-corner-Teams-Greener-5000/releases/latest
3. Extract it to %USERPROFILE%\Zhuojiao and launch 启动.bat.
4. Do not pip install, do not change system settings, and do not upload data.
5. Tell me whether it launched and where the data folder is.
```

就这样，剩下的交给它。你可以去倒杯水，回来应该已经看到角落里的小猫了。


## 隐私与技术

- 纯 Python 标准库 + tkinter；没有 Electron，没有 WebView。
- 不联网、不登录、无遥测、无自动更新。
- 数据只在本机；原子写入 + `data.bak` 备份。
- 52 个逻辑测试 + 9 个界面冒烟测试。

## 常见问题

**会联网吗？**
不会。没有 requests / urllib / socket 网络调用。

**数据在哪？**
默认 `%APPDATA%\ZhuoJiao`；便携模式在程序目录的 `data/`。

**支持 Mac / Linux 吗？**
优先 Windows 10/11；其他系统能跑，但透明桌宠和全局热键会降级。

## 支持桌角

桌角是一个独立作者利用兴趣和业余时间做的小工具。

如果它给你的上班日带来了一点点暖意，可以请作者喝杯咖啡。
完全自愿，不影响任何功能。

<p align="center">
  <img src="docs/support/wechat.png" width="240" alt="微信赞赏码">
</p>

## 许可

代码 MIT；内置字体为 OFL-1.1，详见 `THIRD_PARTY_NOTICES.md`。
