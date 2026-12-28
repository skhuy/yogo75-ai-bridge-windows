# YOGO 75 PRO × AI 控制台 · Windows 版

把原 macOS 版（SwiftUI App + IOKit）完整重写为 **Windows 原生可用** 的版本：

- **驱动**：纯 Python 标准库 + ctypes 直连 Windows HID，复刻原版 `yogo-led` 的 `0x10` 解锁、`0x14` 读配置、`0x15` 写板载预设、`0x3C` 实时帧、`0x3D` 结束同步，支持 USB 有线（64 字节）与 2.4G 接收器（32 字节），有线优先。
- **灯效引擎**：20 款动态灯效、40 款静态图案、20 种动效、4 种配色模式、随机轮换、自定义 6×6/4 帧像素画、旋转/亮度/速度，逐行移植自 `Sources/yogo-led/main.swift`。
- **本地总线**：与 macOS 版同一套 HTTP API（`http://127.0.0.1:17575`），含智能联动、5 种联动模式、状态优先级/TTL、Codex 会话 JSONL 监听、预览与自动恢复。
- **Web 控制台**：自带深色中文/English 控制台（总览、灯效与自定义、AI 来源、按键联动、使用与集成），无需额外安装任何前端依赖。
- **AI 来源**：Claude Code Hooks、Antigravity Hooks、Codex 会话监听、浏览器扩展（11 个内置站点 + 自定义域名）——扩展源码原样复用，无需改动。
- **按键桥接**（可选自启）：Windows 低级键盘钩子，仅在 Antigravity / Codex 窗口或已上报的 AI 网页标签聚焦时接管旋钮与侧键；其它应用完全放行。
- **零第三方依赖**、**免管理员权限**、默认随登录自启。

> 仅支持 Windows 10/11 x64 + Python 3.10 及以上（已在 Python 3.12 实测脚本）。
> 蓝牙模式下固件不暴露厂商点阵通道，点阵联动请使用 **USB 有线** 或 **2.4G 接收器**。

## 快速开始

```powershell
git clone https://github.com/skhuy/yogo75-ai-bridge-windows.git
cd yogo75-ai-bridge-windows
powershell -ExecutionPolicy Bypass -File windows\scripts\install.ps1
```

安装脚本会：

1. 检查 Python 3.10+（`py -3` 或 `python`）；
2. 把程序复制到 `%LOCALAPPDATA%\Programs\Yogo75AIBridge\app`（不覆盖旧配置）；
3. 在 `%LOCALAPPDATA%\YogoAIBridge` 初始化 `hub-config.json`、`led-config.json`、`rules.json` 与 `logs\`；
4. 在当前用户「启动」文件夹写入 `Yogo75AIHub.vbs`、`Yogo75AIBridge.vbs`（可用 `-NoAutostart` 跳过）；
5. 启动总线与按键桥接，等待 `http://127.0.0.1:17575/health` 就绪并打开控制台。

可选参数：`-NoAutostart`（不注册自启）、`-NoStart`（安装后不启动）、`-NoBridge`（不安装/启动按键桥接）。

升级：重新拉取代码后再运行一次 `install.ps1`，配置保留。
卸载：`powershell -ExecutionPolicy Bypass -File windows\scripts\uninstall.ps1`（加 `-Purge` 同时删除配置与日志）。

## 使用说明

### 控制台

安装完成后打开 <http://127.0.0.1:17575/>：

| 页面 | 作用 |
|---|---|
| 总览 | 总线/键盘/守护进程在线状态、当前解析状态与来源、5 种联动模式、六状态测试与「交还固件」 |
| 灯效与自定义 | 六个状态分别配置灯效/图案/随机/板载预设/像素画，配色、亮度、周期、速度、20 种动效、方向、旋转，实机预览、保存生效、随机抽取、恢复默认 |
| AI 来源 | 桌面/网页来源开关、自定义域名、Claude Code / Antigravity Hook 配置复制、扩展路径复制与加载说明 |
| 按键联动 | 编辑 `rules.json`，查看 Windows 键位接管说明 |
| 使用与集成 | 程序/配置/日志/扩展路径，一键打开目录，健康检查与排障 |

也可在控制台右上角切换 中 / EN。

### AI 来源接入

- **Claude Code**：在控制台「AI 来源」复制 Hook 配置，合并进 `%USERPROFILE%\.claude\settings.json` 的 `hooks`。Hook 脚本为 `app\hooks\claude-led-hook.py`。
- **Antigravity**：在控制台复制 Hook 配置，合并进 `%USERPROFILE%\.gemini\config\hooks.json`。Hook 脚本为 `app\hooks\antigravity-led-hook.py`。
- **Codex（桌面 / CLI）**：自动增量读取 `%USERPROFILE%\.codex\sessions\*\*\*\*.jsonl`，无需配置。
- **浏览器扩展**：Chrome / Edge 打开扩展管理页 → 开发者模式 → 加载已解压的扩展程序 → 选择 `app\browser-extension`。修改 Hub 端口或站点域名时在扩展弹窗中授权。
- **桌面 AI 探测（`axProbeEnabled`）**：原版依赖 macOS Accessibility（AX）探针，Windows 版保留该开关字段用于配置兼容，但不会启用 AX 探测。

### 按键联动（ATK HUB 设置）

在 ATK HUB（Windows）中保持或设置：

- 上侧键 → **显示桌面**（Win+D）或映射为 `F13`
- 下侧键 → **PRTSC**（Print Screen）或映射为 `F14`
- 旋钮 → 保持默认音量键

`bridge.py` 通过 `WH_KEYBOARD_LL` 低级钩子工作：

- 仅当 **Antigravity / Codex 窗口在前台** 时接管：上侧键 → 语音（默认发送 `Ctrl+M`）；下侧键 → 智能发送/停止（忙碌时停止，空闲时发送 `Enter`）；
- 当浏览器（默认 Chrome / Chromium / Edge / Brave / Arc 等，可在 `rules.json` 调整）中已启用的 AI 标签页处于聚焦状态（扩展已上报 `webFocus.active`）时：上下侧键改为通过 `POST /web-action` 转发给扩展执行网页内的 `voice` / `smart_send_or_stop`；网页中旋钮仍保持系统音量；
- 其它任何应用（包括浏览器未启用网页联动时）所有键位原样放行；
- **旋钮**：默认不接管（保留系统音量/静音），因为 Windows 上未找到可验证的「步进推理等级」快捷键。`rules.json` 的 `windows` 段提供 `knobUpKey` / `knobDownKey` / `knobMuteKey`（旋钮实际发出的键）与 `knobUpKeys` / `knobDownKeys` / `knobMuteKeys`（接管后发送的按键序列，空数组 = 不接管）；同时 `windows.targets.<id>.shortcuts` 可按目标应用覆盖各动作快捷键（`null` 表示禁用）。
- 已验证默认值：Antigravity IDE（Windows）的语音 `Ctrl+M`、模型菜单 `Ctrl+/`、新建会话 `Ctrl+N`、会话切换 `Ctrl+K`、侧栏 `Ctrl+B`、接受步骤 `Alt+Enter`、拒绝步骤 `Alt+Shift+Backspace`、取消 `Ctrl+D` 来自本机安装包；独立 Antigravity 桌面应用的快捷键沿用同组默认值。Codex 未在本机安装，采用 macOS 默认值从 Cmd 映射到 Ctrl；macOS 上依赖 AX 点击的 `approve` / `reject` 以及 `side_question` 在 Windows 默认禁用，可在规则中显式配置键位后启用。
- 注入到以管理员身份运行的窗口会受 UIPI 限制（与常规键盘自动化一致）。

详细键位、动作与规则示例见 `windows\config\rules.example.json` 及 `windows\yogo_win\bridge.py` 顶部说明。

## 命令行

安装后 `%LOCALAPPDATA%\Programs\Yogo75AIBridge\app\yogo-led.cmd` 等价于原版 `yogo-led`：

```powershell
$led = "$env:LOCALAPPDATA\Programs\Yogo75AIBridge\app\yogo-led.cmd"
& $led --status
& $led --list-effects
& $led --list-statics
& $led --list-motions
& $led --self-test
& $led running
& $led idle
& $led --preview-json "$env:LOCALAPPDATA\YogoAIBridge\preview-style.json" 6
```

`--status` 返回 `{"connected": true, "transport": "2.4g"|"wired", "pid": 4607}` 一类 JSON；`transport` 来自厂商 HID 接口是否枚举成功。

环境变量（与原版兼容）：

| 变量 | 说明 |
|---|---|
| `YOGO_HUB_HOST` / `YOGO_HUB_PORT` | 总线监听地址，默认 `127.0.0.1:17575` |
| `YOGO_DATA_DIR` | 数据目录（默认 `%LOCALAPPDATA%\YogoAIBridge`） |
| `HUB_CONFIG_PATH` / `LED_CONFIG_PATH` / `RULES_PATH` | 单独覆盖三个配置文件 |
| `YOGO_LED_CONFIG` | 驱动读取的灯效配置 |
| `YOGO_LED_BIN` | 覆盖总线调用的驱动（测试用） |
| `YOGO_WEB_FOCUS_FILE` | 网页焦点状态文件 |
| `YOGO_HUB_MANAGED=1` | 由总线托管（安装启动脚本自动设置） |

手动启动/停止：

```powershell
& "$env:LOCALAPPDATA\Programs\Yogo75AIBridge\app\start-hub.cmd"
& "$env:LOCALAPPDATA\Programs\Yogo75AIBridge\app\start-bridge.cmd"
& "$env:LOCALAPPDATA\Programs\Yogo75AIBridge\app\stop-all.cmd"
```

## 目录结构

```
windows/
  yogo_win/
    render.py      # 20 灯效 / 40 图案 / 20 动效 / 调色板 / 帧渲染 / 播放（移植自 main.swift）
    protocol.py    # HID 报文打包（0x14/0x15/0x3C）
    hidwin.py      # Windows 枚举/重叠 I/O/ACK/配置读写/实时帧
    led.py         # yogo-led 命令行与动画守护进程（命名互斥体 + 独立子进程）
    hub.py         # 本地总线 HTTP 服务 + 控制台静态资源 + /catalog 等
    paths.py       # 路径映射与配置位置
    bridge.py      # Windows 低级键盘钩子与前台窗口识别
    web/           # index.html / app.js / styles.css（离线单页控制台）
    stop.py        # 停止后台进程
  hooks/           # claude-led-hook.py / antigravity-led-hook.py
  config/          # rules.example.json 等示例
  scripts/         # install.ps1 / uninstall.ps1
  tests/           # test_render.py / test_hub_win.py / test_bridge.py
```

## 测试

```powershell
py -3 windows\tests\test_render.py
py -3 windows\tests\test_hub_win.py
py -3 windows\tests\test_bridge.py
```

`test_hub_win.py` 使用 `windows\tools\mock_led.py` 替代真实 HID，无需键盘即可验证总线状态机、配置修订、预览、动作队列等；渲染测试逐条移植了 Swift 自检断言。

## 与 macOS 原版的差异

| 项目 | macOS 原版 | Windows 版 |
|---|---|---|
| 控制台 | SwiftUI 原生 App | 浏览器访问的本地 Web 控制台（总线同源提供） |
| 灯效/协议/状态机 | IOKit + Swift | ctypes HID + Python，协议与目录一致 |
| 浏览器扩展 | MV3 扩展 | 原样复用 |
| Hooks | python3 脚本 | Python 脚本，路径与 `python` 调用方式适配 Windows |
| 桌面 AX 探针（通用桌面 AI、Chrome Glic） | Accessibility API | 不可用；对应开关仅保留配置兼容 |
| 旋钮推理等级 | AX 定位并切换滑块/档位 | 不依赖 AX；默认保留系统音量，可在 `rules.json` 配置目标应用的推理快捷键序列后接管 |
| 自启动 | LaunchAgent | 当前用户「启动」文件夹 VBS |
| 日志/配置 | `~/Library/...`、`/tmp` | `%LOCALAPPDATA%\YogoAIBridge`、`%LOCALAPPDATA%\Programs\Yogo75AIBridge\app` |

## 故障排查

- **控制台打不开**：确认 `http://127.0.0.1:17575/health` 能否访问；查看 `%LOCALAPPDATA%\YogoAIBridge\logs\YogoAIHub.log`；端口被占用时可用 `YOGO_HUB_PORT` 改端口（扩展固定 17575，需同步修改）。
- **`--status` 显示 disconnected / 状态不变**：键盘必须在 **USB 有线** 或 **2.4G 接收器** 模式并处于唤醒状态（蓝牙不暴露点阵通道）；确认厂商 HID 接口存在（设备管理器中的 `HID-compliant vendor-defined device`，VID_373B）。
- **状态指令报 `Timeout(2.4g) waiting ACK`**：设备枚举成功但没有收到回包，说明键盘当前未通过 2.4G 与接收器保持活动连接（或休眠）。唤醒键盘/重新对码后重试 `yogo-led.cmd --status`、`yogo-led.cmd running`。
- **Hook 没反应**：确认 `YOGO_HUB_URL`（默认 `http://127.0.0.1:17575`）可达；用 `py -3 app\hooks\claude-led-hook.py` 手动喂入测试 JSON 查看 /health 的 sources。
- **按键联动无效**：确认 ATK HUB 侧键映射与 `rules.json` 一致；查看 `logs\YogoAIBridge.log`；`py -3 -m yogo_win.bridge --dump`（在 `app` 目录下）可查看前台窗口识别结果。

## 许可

MIT，沿用原项目 zhouguangyu123/yogo75-ai-bridge 的许可与署名。
