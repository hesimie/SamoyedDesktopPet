# SamoyedDesktopPet · 萨摩耶桌宠

完整解压 Windows x64 便携包，双击 `SamoyedDesktopPet.exe`。首次运行时，萨摩耶出现在主屏幕右下角。从旧版切换时，先在旧版的托盘菜单里退出。

- 按住左键拖动桌宠。松开后保存位置，透明区域可点击下方窗口。
- 右键点击桌宠或打开系统托盘菜单，可切换置顶、隐藏、显示、恢复默认位置或退出。单击托盘图标也能重新显示桌宠。
- 在右键或托盘菜单选择「吃饭」，萨摩耶播放一次约 3.6 秒的进食动画，结束后恢复待机、专注或雨天状态。拖动和到点提醒会打断进食。
- 「随机动作」默认开启。桌宠空闲时约每 45–100 秒尝试短距离走动或播放进食动画，可从右键或托盘菜单关闭。
- 「全屏时自动隐藏」默认开启。桌宠所在屏幕的前台应用全屏时，桌宠和气泡会暂时隐藏，退出全屏后恢复。到点提醒会等退出全屏再显示。
- 「专注倒计时」支持快捷时长、自定义 1–1440 分钟、暂停、继续和取消。桌宠气泡显示剩余时间、暂停状态和到点提示。默认快捷时长为 25 分钟，可在设置中修改。重启后恢复倒计时，退出时处于暂停的计时保持暂停。
- 在右键或托盘菜单选「查天气」，气泡会显示当前城市的天气。可在设置中选择杭州、北京、上海或广州，也可直接刷新。最近一次成功结果按城市保存在本机，断网时显示缓存及更新时间。[天气数据由 Open-Meteo 提供](https://open-meteo.com/)
- 设置中可新增、修改和删除一次性或每日提醒。到点时，气泡显示提醒，点「知道了」即可关闭或返回正在进行的倒计时。桌宠隐藏时仍会显示到点气泡。退出期间到期的提醒会在启动时标为「已错过」。每日提醒错过多天时提示一次，随后回到正常的每日计划。

在「设置 → 外观」选择「跟随系统」「浅色」或「深色」，主题会自动保存。专注页可直接操作倒计时。「系统状态」页打开时每秒更新 CPU 使用率、内存使用率、下载和上传速率、电池电量与供电状态。

同一 Windows 用户同时运行一个桌宠实例。可以从托盘找回已隐藏的桌宠。

天气缓存、提醒和倒计时保存在 %APPDATA%\SamoyedDesktopPet\state.json。窗口位置和置顶设置沿用原型的 Windows 用户设置。

## 从源码运行

在仓库的 `desktop-pet` 目录用 Windows PowerShell 执行以下命令。需要 64 位 Python 3.12。

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe desktop_pet.py

在正常 Windows 桌面会话中运行测试。

    .\.venv\Scripts\python.exe -m unittest discover -s tests -v

重建便携版时，把素材和说明复制到 EXE 所在目录，然后将整个目录打成 ZIP。

    .\.venv\Scripts\python.exe -m pip install PyInstaller==6.22.3
    .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --onedir --windowed --name SamoyedDesktopPet --specpath build --workpath build --distpath dist desktop_pet.py
    Copy-Item assets -Destination dist\SamoyedDesktopPet -Recurse -Force
    Copy-Item README.md,THIRD_PARTY_NOTICES.md -Destination dist\SamoyedDesktopPet
    New-Item -ItemType Directory -Force dist\SamoyedDesktopPet\licenses
    Copy-Item .venv\Lib\site-packages\psutil-7.2.2.dist-info\LICENSE dist\SamoyedDesktopPet\licenses\psutil-LICENSE.txt

[第三方组件及许可](THIRD_PARTY_NOTICES.md)

## 试播角色素材

在源码目录或便携版 EXE 旁创建 `assets/pet`，按以下名称放入透明 PNG 帧。重启桌宠后载入。

| 子目录 | 使用时机 |
| --- | --- |
| `idle` | 待机 |
| `click` | 单击后播放一次 |
| `eat` | 选择「吃饭」后播放一次 |
| `walk` | 屏幕内走动时循环播放 |
| `drag` | 拖动时 |
| `focus` | 专注计时运行中 |
| `alert` | 显示到点提示时 |
| `rain` | 所选城市最近一次天气显示有雨时 |

每种动作可放一张静态图或按 `000.png`、`001.png` 编号的帧序列。连续帧应使用同一画布和脚底位置。播放速度为每秒 10 帧，单边最大 2048 像素。缺少进食素材时，菜单中的「吃饭」会变灰。其他动作缺少素材时使用待机图，缺少待机图时显示圆形占位。

[走路素材生成提示词](ANIMATION_PROMPTS.md)
