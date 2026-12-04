# SamoyedDesktopPet · 萨摩耶桌宠

一个面向 Windows 10/11 x64 的桌面宠物。萨摩耶会待在桌面角落，可以拖动、点击互动，并按当前状态播放对应动画。

<img src="desktop-pet/assets/samoyed-icon.png" alt="萨摩耶桌宠图标" width="260">

## 功能

- 透明无边框窗口，可拖动、置顶、隐藏和恢复位置。
- 待机、点击、拖动、专注、提醒、雨天和进食动画。
- 空闲时随机短距离走动或进食，可从右键或托盘菜单关闭随机动作。
- 桌宠所在屏幕进入全屏时自动隐藏，退出全屏后恢复。
- 设置中的「系统状态」实时显示 CPU、内存、下载与上传速率和电池状态。
- 专注倒计时支持快捷时长、自定义时长、暂停、继续和取消。
- 支持一次性及每日提醒，应用隐藏时也会显示到点气泡。
- 可选择杭州、北京、上海或广州天气，雨天自动切换角色画面。
- 天气缓存、提醒和倒计时保存在本机；断网时仍可使用核心功能。
- 适配 Windows 浅色和深色模式，同时只运行一个桌宠实例。

## 下载与运行

前往 [Releases](https://github.com/hesimie/SamoyedDesktopPet/releases/latest) 下载最新的 Windows x64 便携包。

1. 完整解压 ZIP。
2. 双击 `SamoyedDesktopPet.exe`。
3. 右键桌宠或使用系统托盘菜单操作。

## 从源码运行

需要 64 位 Python 3.12。在 `desktop-pet` 目录中打开 Windows PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe desktop_pet.py
```

运行测试：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

更完整的角色素材、打包和配置说明见 [desktop-pet/README.md](desktop-pet/README.md)。

## 项目结构

```text
desktop-pet/
├── assets/             角色动画、图标与界面素材
├── tests/              自动化测试
├── desktop_pet.py      应用入口与主窗口
├── focus_timer.py      专注计时状态机
├── reminders.py        提醒规则与调度
├── weather.py          Open-Meteo 天气与缓存
└── settings_panel.py   设置界面
```

## 数据与隐私

桌宠不需要账号。设置、提醒和天气缓存仅保存在当前 Windows 用户的本地数据目录中。系统状态读数来自本机。天气查询会直接访问 [Open-Meteo](https://open-meteo.com/)。

[第三方组件及许可](desktop-pet/THIRD_PARTY_NOTICES.md)
