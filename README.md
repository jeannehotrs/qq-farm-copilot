# QQ Farm Copilot

基于 OpenCV + PyQt6 的 QQ 农场自动化工具，支持 PC 端 QQ和微信平台多开和后台运行。

## 预览

<img src="images/preview.png" alt="QQ Farm Copilot 预览" width="600" />

## 使用提示

- 本软件完全免费，若付费购买请立即退款。
- 请认准项目主页获取版本与说明，谨防二次售卖、捆绑分发与虚假收费。
- 项目地址：`https://github.com/490720818/qq-farm-copilot`
- 原项目地址：`https://github.com/megumiss/qq-farm-copilot`
- macOS 移植版：`https://github.com/jeannehotrs/qq-farm-copilot`
- 本项目基于 [qq-farm-auto](https://github.com/Z7ANN/qq-farm-auto) 重构而来

## 已实现功能

- [x] 一键收获 / 务农
- [x] 自动购买种子
- [x] 自动播种（不会支持四格，占用四格土地收益太低，建议手动有机肥料速刷）
- [x] 自动施肥（通过作物剩余成熟时间判断后自动施肥并收获，需开启地块巡查）
- [x] 自动扩建土地
- [x] 自动升级土地
- [x] 仓库批量出售
- [x] 任务奖励领取
- [x] 分享奖励领取
- [x] 商城免费商品领取
- [x] QQSVIP礼包领取
- [x] 邮件领取
- [x] 月卡领取
- [x] 好友农场偷菜
- [x] 好友农场帮忙
- [x] 自动同步等级
- [x] 地块巡查
- [x] 任务调度时间自定义
- [x] 数据统计
- [x] 一键启动
- [x] 异常发送通知
- [x] 异常自动重启（QQ端可以选择优先修复重启）
- [x] 定时重启窗口（也可修复重启）
- [x] 支持QQ/微信平台后台运行
- [x] 支持QQ/微信平台多开
- [x] 通用活动（活动更新后适配，过时自动关闭）ps.一次性领取活动不作适配（如6.19粽叶活动）
- [x] 自动种草
- [x] 游戏窗口隐藏
- [x] 微信鼠标防占用
- [x] 神秘商人

## 当前实现概览

- 架构：`BotEngine` + `TaskExecutor` + UI 页面识别（`core/ui`）
- 异常恢复：`executor/runtime` 统一异常分支处理 + 内置 `restart` 任务重启窗口
- 定时重启：可配置任务 `restart`（默认关闭，间隔 `4` 小时；重启等待由实例设置控制）
- 调度：统一任务执行器，支持 `INTERVAL` / `DAILY`
- 实例配置：`%APPDATA%\QQFarmCopilot\instances\<instance_id>\configs\config.json` 中 `tasks` 为**动态字典**
- 配置清理：启动加载时会按 `configs/config.template.json` 自动清理 `tasks.<name>.features` 中模板未定义的历史字段并写回
- 全局设置：`%APPDATA%\QQFarmCopilot\app_settings.json` 支持 `logging.retention_days`（日志保留天数，单位天）
- 数据统计：`%APPDATA%\QQFarmCopilot\instances\<instance_id>\stats\daily_action_stats.csv` 按天累计 `harvest/operation/friend_steal/friend_help`
- 任务顺序：`executor.task_order`（使用 `>` 分隔，越靠左越先执行）
- UI：左侧实时截图、中间实例运行面板、最右侧竖向实例栏（新增/删除/切换/克隆/重命名）

当前内置任务（通过 `_run_task_*` 自动发现）：

- `main`：农场主流程（收获维护、神秘商人、播种、施肥、扩建、升级）
- `friend`：独立好友任务（支持 `features.blacklist`、`features.steal_stats`、`features.help_only_guard_dog`，以及偷菜/帮忙各自的 `enabled_time_range` 与 `limit_count`；主界面仅显示黑名单条目数，详情弹窗可维护名单）
- `grass`：自动种草任务（默认关闭；依次访问好友农场，先帮忙（若需要），点击 `1-1` 地块打开弹窗后拖拽草种到全部地块；支持 `features.skip_probability: float`，默认 `0.2`，`1` 与 `0` 时不跳过，介于 `0` 与 `1` 之间才按概率跳过）
- `share`：独立分享任务（仅支持微信平台，通常配合每日触发）
- `reward`：独立任务奖励领取（默认每 6 小时执行一次）
- `gift`：物品领取任务（QQSVIP礼包、商城礼包、月卡领取（如有）、可选邮件领取；支持分项开关）
- `event`：通用活动任务（默认关闭；每日 `10:01` 执行；按配置资源依次点击，`use_coupon` 控制点券资源，`end_time` 到达后自动关闭）
- `sell`：独立出售任务（仓库批量出售）
- `land_scan`：地块巡查任务（默认关闭；每 30 分钟；按实例配置的左右滑动次数分段点击地块并 OCR 采集）
- `timed_harvest`：定时收获任务（默认开启；每日 `00:00` 启动计算；依赖地块巡查结果并按聚合时间生成后续收获执行点；支持 `features.priority_window_seconds` 调度判断间隔）
- `restart`：定时重启任务（默认关闭；每 4 小时；重启窗口并收敛回主页面）

## 后台/多开说明

1. 启动程序后，右侧竖向实例栏可进行实例管理（新增/删除/切换/克隆/重命名）。
2. 每个实例有独立配置与运行目录：
   - `%APPDATA%\QQFarmCopilot\instances\<instance_id>\configs\config.json`
   - `%APPDATA%\QQFarmCopilot\instances\<instance_id>\logs\`
   - `%APPDATA%\QQFarmCopilot\instances\<instance_id>\screenshots\`
3. 切换实例后，中间面板显示并控制当前实例；开始/暂停/停止/立即执行仅作用于当前实例。
4. 多开场景建议先在每个实例的设置中手动选择窗口。
5. 微信选择后台模式运行时，有可能会把窗口拉到前台，暂不清楚原因

## 环境要求

- Windows 10/11 或 macOS 12+（Apple Silicon / Intel 均可）
- PC 端手动打开 QQ 农场
- macOS 上首次使用需要在「系统设置 → 隐私与安全性 → 辅助功能」中授权，用于窗口激活、移动与点击

## 下载安装运行

### 方式一：下载 Release（推荐）

下载链接：
- [https://github.com/490720818/qq-farm-copilot/releases/latest](https://github.com/490720818/qq-farm-copilot/releases/latest)

1. 打开上方链接，下载最新的：
   - `QQFarmCopilot-<tag>-windows-x64.exe`
2. 将 `exe` 放到任意目录后双击运行。
3. 首次运行会自动在用户目录生成实例元数据与默认实例配置：
   - `%APPDATA%\QQFarmCopilot\profiles.json`
   - `%APPDATA%\QQFarmCopilot\instances\default\configs\config.json`
4. 打开 QQ 农场窗口，点击程序内“开始”。

### 方式二：源码运行

1. 安装 Python（建议 `3.10`）。
2. 在项目根目录执行：

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

说明：`requirements.txt` 已默认配置清华源（`pypi.tuna.tsinghua.edu.cn`）。

### 方式三：macOS 可运行包

#### 3.1 直接运行（推荐先用源码版验证）

```bash
chmod +x run_macos.sh
./run_macos.sh
```

脚本行为：

- 虚拟环境建在 `~/Library/Application Support/QQFarmCopilot/venv`（**不写入项目目录**），用 `--copies` 模式创建，不依赖符号链接。
- 自动挑选 `python3.13/3.12/3.11/3.10`，找不到时提示安装方式。
- 按平台安装依赖（自动跳过 pywin32 / pyvda / keyboard 等 Windows 专属包）。
- 项目若位于共享卷（`/Volumes/...`，如 Parallels 的 Windows 磁盘）或不支持符号链接的磁盘，会先同步一份到 `~/Library/Application Support/QQFarmCopilot/app` 再运行。

可选参数：

```bash
./run_macos.sh --reinstall        # 删除并重建虚拟环境
./run_macos.sh --copy             # 强制同步到本地副本后运行
./run_macos.sh --inplace          # 强制在项目原目录运行（不复制）
./run_macos.sh --no-install       # 跳过依赖安装，直接启动
./run_macos.sh --bootstrap-python # 免管理员权限，自动下载便携版 Python 3.12
./run_macos.sh --install-python   # 用 Homebrew 安装 python@3.12 后再启动
./run_macos.sh --help
```

> 脚本要求 Python 3.10+，并优先选用 3.12（项目依赖的预编译轮子在这版最全）；只找到 3.9 时会直接给出安装指引并退出，不会带着不满足要求的解释器继续跑。
> 若机器上没有 3.10+ 也没有 Homebrew，用 `--bootstrap-python`：脚本会从 python-build-standalone 下载官方预编译的 Python 3.12，解压到 `~/Library/Application Support/QQFarmCopilot/python/`，不需要 sudo、不污染系统环境。
> 用 3.13/3.14 时，`requirements.txt` 会自动把 `onnxruntime` 从 1.19.2 切到 1.24+（该分支仅提供 macOS 14+ Apple Silicon 轮子）；Intel Mac 或 macOS 13 及以下请用 `--bootstrap-python` 固定到 3.12。

#### 3.2 自行构建 .app

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
python tools/make_icns.py build/app_icon.icns
pyinstaller --noconfirm --clean build_macos.spec
./scripts/macos_smoke_test.sh dist/QQFarmCopilot.app
```

> 构建请在**本地磁盘**（如 `~/Projects`）上进行。项目放在 Parallels / SMB 共享卷时，`python -m venv` 会因无法创建符号链接而崩溃（`SIGABRT`），PyInstaller 也可能因权限/扩展属性问题失败。

产物为 `dist/QQFarmCopilot.app`。每次打 tag 时，GitHub Actions 的 `release-macos.yml` 会自动完成上述构建、测试并上传 `QQFarmCopilot-<tag>-macos-universal.zip`。

#### 3.3 macOS 数据目录

| 用途 | Windows | macOS |
| --- | --- | --- |
| 用户数据 | `%APPDATA%\QQFarmCopilot\` | `~/Library/Application Support/QQFarmCopilot/` |
| 数据目录覆盖配置 | HKCU 注册表 | `~/Library/Application Support/QQFarmCopilot/preferences.json` |
| 实例配置 | `...\instances\<id>\configs\config.json` | `.../instances/<id>/configs/config.json` |

#### 3.4 macOS 平台能力差异

| 能力 | Windows | macOS |
| --- | --- | --- |
| 窗口枚举/截图 | Win32 + PrintWindow | Quartz CGWindowList，可抓被遮挡窗口 |
| 点击/拖拽 | SendMessage 后台消息 | Quartz CGEvent；无法向隐藏窗口投递事件，需保持窗口可见 |
| 后台运行 | 支持 | 受限（退化为前台事件），窗口被遮挡时截图仍可用 |
| 虚拟桌面 | 支持 | 不支持 Spaces 程序化切换，相关配置会被忽略 |
| 微信鼠标防占用 | `m.dll` hook | 不支持（安全空实现） |
| 本地通知 | Windows Toast | macOS 通知中心（osascript） |
| 全局热键 F9/F10 | 全局生效 | 窗口级生效，需应用处于焦点 |
| UIA 控件点击 | 支持 | 不支持（自动跳过该策略） |
| `.lnk` 快捷方式启动 | 支持 | 可填写 `.app` 路径，通过 `open` 启动 |

> 重要：QQ 经典农场本身是 Windows PC 客户端游戏。macOS 上运行本工具需要先在 macOS 上具备对应的游戏窗口（例如通过虚拟机/兼容层运行 QQ 并打开农场）。本移植版解决的是**工具自身**在 macOS 上的可运行性，不包含游戏本体。

#### 3.5 常见报错

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `Unable to symlink ... .venv/bin/python` + `died with <Signals.SIGABRT: 6>` | 项目在 Parallels / SMB 共享卷（路径含 `/Volumes/`）上，该文件系统不支持符号链接，`python -m venv` 直接崩溃 | 用最新版 `run_macos.sh`（venv 已移到本地 `~/Library/Application Support`）；或把项目复制到 `~/Projects` 等本地磁盘再运行 |
| `Unsupported Python version` / 3.9 下报语法或类型错误 | 系统自带 `python3` 是 3.9，低于项目要求 | `./run_macos.sh --bootstrap-python`（免 sudo 下载便携版 3.12），或 `--install-python`（需 Homebrew），或装 python.org 的 3.12 安装包 |
| `run_macos.sh: line 109: PY_ID: unbound variable` | 旧版脚本在 macOS bash 3.2 + `set -u` 下中止 | `git pull` 更新到最新脚本（已去掉 `set -u` 并重写版本探测） |
| `No matching distribution found for onnxruntime==1.19.2` | 解释器过新（3.13/3.14），1.19.2 只提供到 cp312 的轮子 | 已按解释器版本自动分流；仍报错说明平台不支持（Intel 或 macOS < 14），改用 `./run_macos.sh --bootstrap-python` 固定到 3.12 |
| 提示里的路径/版本显示成 `??` | 终端编码或字体导致变量回显异常，不影响逻辑 | 查看 `~/Library/Application Support/QQFarmCopilot/launcher.log`，里面是原始环境信息 |
| `zsh: no such file or directory: ~/.local/bin/env` | 与本项目无关，是 `~/.zshrc` 第 2 行的环境变量文件缺失 | 删掉或修正 `~/.zshrc` 中该行 |
| 运行后点击无反应 / 截图全黑 | 未授予辅助功能与屏幕录制权限 | 「系统设置 → 隐私与安全性」中给终端（或 `QQFarmCopilot.app`）勾选「辅助功能」与「屏幕录制」 |

### VSCode 调试使用独立实例目录

- 在 VSCode `launch.json` 的 `env` 设置 `QFARM_DEV=true`。
- 开启后实例元数据与实例目录会隔离到项目内：`.dev_appdata/QQFarmCopilot/`。
- 调试与发布版都使用实例配置路径：`<instances>/<instance_id>/configs/config.json`。
- 设置 `QFARM_DEV=false`（或不设置）后，实例目录恢复到 `%APPDATA%\QQFarmCopilot\instances\`。

### 首次运行建议检查

1. `window_title_keyword` 与实际窗口标题一致（默认 `QQ经典农场`）。
2. 可在设置里选择小程序“添加到桌面”后生成的快捷方式（`window_shortcut_path`，`.lnk`）。
3. 多窗口场景可在设置里指定“选择窗口”（保存匹配顺序，不保存句柄）。
4. 多屏场景可在“窗口位置”中指定目标屏幕（仅保存序号）与该屏幕内位置；也可指定目标虚拟桌面序号（`0` 表示不移动）。
5. `planting.window_platform` 与当前平台一致（QQ / 微信）。
6. 游戏窗口已打开且未最小化。

热键：

- `F9`：暂停 / 恢复
- `F10`：停止

## 配置说明

实例主配置文件（按实例隔离）：

- `%APPDATA%\QQFarmCopilot\instances\<instance_id>\configs\config.json`

应用级配置文件（全局）：

- `%APPDATA%\QQFarmCopilot\app_settings.json`
- `logging.retention_days`：日志保留天数（单位天，默认 `7`）；启动时与全局设置变更时会清理过期 `.log` 文件

核心字段：

- `window_title_keyword`：窗口标题关键词（默认 `QQ经典农场`）
- `window_shortcut_path`：小程序桌面快捷方式路径（`.lnk`）
- `window_shortcut_launch_delay_seconds`：快捷方式启动后延迟初始化窗口的秒数（默认 `3`）
- `window_restart_delay_seconds`：窗口重启流程中“关闭后到重新拉起前”的等待秒数（默认 `5`）
- `window_select_rule`：窗口选择规则（`auto` 或 `index:N`，`auto` 会按当前平台优先匹配）
- `safety`：运行方式、随机延迟、点击抖动、单轮点击上限、卡死判定阈值（`stuck_seconds` 默认 `60`、`stuck_long_wait_seconds` 默认 `120`）、`debug_log_enabled`
- `screenshot`：截图相关配置；`capture_interval_seconds` 控制最小截图间隔（秒，默认 `0.3`，`0` 表示不限制）
- `planting`：种植策略、等级、平台、窗口定位（`window_screen_index` 为目标屏幕序号，和显示器查询序号一致；`0` 表示默认主屏；`window_position` 为屏幕内位置；`virtual_desktop_index` 为目标虚拟桌面序号，`0` 表示不移动）、`warehouse_first`（仓库优先选种；按固定底色数字块识别最左种子）、`skip_event_crops`（与仓库优先同时开启时，按关闭仓库优先处理；固定排除作物始终生效）、等级 OCR 开关、`planting_stable_seconds`（播种稳定时间）、`planting_stable_timeout_seconds`（背景树锚点稳定等待超时）、`land_swipe_right_times/land_swipe_left_times`（土地相关流程右滑/左滑次数，地块巡查与土地升级共用，滑动坐标固定）
- `executor`：调度顺序与默认间隔配置；`min_task_interval_seconds`（任务最小执行间隔）
- `recovery`：异常恢复策略；`task_restart_attempts`（任务异常重启窗口次数）、`task_retry_delay_seconds`（重启后重试延迟秒数）、`window_launch_wait_timeout_seconds`（每轮等待窗口出现超时）、`startup_retry_step_sleep_seconds`（启动重试轮询步进）、`startup_stabilize_timeout_seconds`（启动收敛总超时）
- `notification`：异常通知配置；`exception_notify_enabled`（是否在异常停机时推送通知）、`win_toast_enabled`（是否发送 Windows 本地通知，依赖 `winotify`）、`onepush_config`（可选 OnePush YAML 配置文本）
- `executor.task_order`：任务固定顺序配置（示例：`land_scan>timed_harvest>main>friend>grass>sell>reward>gift>event>share>restart`）
- `land`：农场详情配置；`land.plots` 为 24 格地块状态列表（元素：`{ "plot_id": "1-1", "level": "unbuilt|normal|red|black|gold|amethyst|blue", "maturity_countdown": "HH:MM:SS", "countdown_sync_time": "YYYY-MM-DD HH:MM:SS", "need_upgrade": false, "need_planting": false }`）；`countdown_sync_time` 为该地块倒计时采样时间；`land.profile` 为个人信息（`level/gold/coupon/exp`，由等级同步 OCR 回写）
- `tasks`：动态任务字典
- `tasks.<task>.next_run`：任务下次执行时间（持久化到配置，默认 `2026-01-01 00:00`）
- `tasks.<task>.enabled_time_range`：任务启用时间段（`HH:MM:SS-HH:MM:SS`，默认 `00:00:00-23:59:59`，仅 `INTERVAL` 生效）
- `tasks.<task>.daily_times`：每日触发时间点列表（`list[HH:MM]`，仅 `DAILY` 生效）

等级 OCR 相关（`planting`）：

- `level_ocr_enabled`：是否启用播种前等级 OCR（对应设置面板“等级”右侧“自动同步”开关）
- 等级 OCR 识别区域由统一代码常量维护（见 `tasks/main.py`，不区分平台）

`tasks` 示例：

```json
{
  "main": {
    "enabled": true,
    "trigger": "interval",
    "interval_seconds": 60,
    "enabled_time_range": "00:00:00-23:59:59",
    "daily_times": ["04:00"],
    "next_run": "2026-01-01 00:00",
    "failure_interval_seconds": 30,
    "features": {
      "auto_harvest": true,
      "auto_merchant": false,
      "auto_plant": false,
      "auto_expand": false,
      "auto_upgrade": false,
      "auto_fertilize": false,
      "maturity_threshold_seconds": 3600,
      "auto_buy_fertilizer": false,
      "fertilizer_purchase_threshold_seconds": 108000
    }
  },
  "friend": {
    "enabled": true,
    "trigger": "interval",
    "daily_times": ["04:00"],
    "next_run": "2026-01-01 00:00",
    "interval_seconds": 1800,
    "enabled_time_range": "00:00:00-23:59:59",
    "failure_interval_seconds": 60,
    "features": {
      "auto_steal": false,
      "steal_enabled_time_range": "00:00:00-23:59:59",
      "steal_limit_count": 0,
      "steal_stats": false,
      "auto_help": true,
      "help_only_guard_dog": false,
      "help_enabled_time_range": "00:00:00-23:59:59",
      "help_limit_count": 0,
      "auto_accept_request": true,
      "blacklist": [
        "测试好友-张三",
        "测试好友-李四"
      ]
    }
  },
  "grass": {
    "enabled": false,
    "trigger": "interval",
    "daily_times": ["00:01"],
    "next_run": "2026-01-01 00:00",
    "interval_seconds": 21600,
    "enabled_time_range": "00:00:00-23:59:59",
    "failure_interval_seconds": 300,
    "features": {
      "skip_probability": 0.2
    }
  },
  "share": {
    "enabled": true,
    "trigger": "daily",
    "daily_times": ["04:00", "12:00", "20:00"],
    "next_run": "2026-01-01 00:00",
    "interval_seconds": 86400,
    "enabled_time_range": "00:00:00-23:59:59",
    "failure_interval_seconds": 300,
    "features": {}
  },
  "reward": {
    "enabled": true,
    "trigger": "interval",
    "daily_times": ["04:00"],
    "next_run": "2026-01-01 00:00",
    "interval_seconds": 21600,
    "enabled_time_range": "00:00:00-23:59:59",
    "failure_interval_seconds": 300,
    "features": {
      "claim_growth_task": false,
      "claim_daily_task": true
    }
  },
  "gift": {
    "enabled": true,
    "trigger": "daily",
    "daily_times": ["04:00", "16:00"],
    "enabled_time_range": "00:00:00-23:59:59",
    "interval_seconds": 86400,
    "failure_interval_seconds": 300,
    "features": {
      "auto_svip_gift": true,
      "auto_mall_gift": true,
      "auto_mail": true
    }
  },
  "event": {
    "enabled": false,
    "trigger": "daily",
    "daily_times": ["10:01"],
    "enabled_time_range": "00:00:00-23:59:59",
    "interval_seconds": 86400,
    "failure_interval_seconds": 300,
    "features": {
      "activity_name": "",
      "resources": [],
      "use_coupon": false,
      "end_time": ""
    }
  },
  "land_scan": {
    "enabled": false,
    "trigger": "interval",
    "daily_times": ["04:00"],
    "next_run": "2026-01-01 00:00",
    "interval_seconds": 1800,
    "enabled_time_range": "00:00:00-23:59:59",
    "failure_interval_seconds": 300,
    "features": {}
  },
  "timed_harvest": {
    "enabled": true,
    "trigger": "daily",
    "daily_times": ["00:00"],
    "next_run": "2026-01-01 00:00",
    "interval_seconds": 86400,
    "enabled_time_range": "00:00:00-23:59:59",
    "failure_interval_seconds": 300,
    "features": {
      "aggregation_seconds": 60,
      "priority_window_seconds": 120
    }
  },
  "restart": {
    "enabled": false,
    "trigger": "interval",
    "daily_times": ["04:00"],
    "next_run": "2026-01-01 00:00",
    "interval_seconds": 14400,
    "enabled_time_range": "00:00:00-23:59:59",
    "failure_interval_seconds": 300,
    "features": {}
  }
}
```

`tasks.<task>.features` 字段说明：

- 布尔开关：`{ "feature_x": true }`
- 数值参数：`{ "feature_num": 5 }`
- 字符串参数（例如启用时段）：`{ "steal_enabled_time_range": "00:00:00-23:59:59" }`
- 列表项（例如好友黑名单）：`{ "blacklist": ["好友A", "好友B"] }`

调度规则：

- 到期任务按 `executor.task_order` 从左到右执行（`>` 分隔）
- 当 `timed_harvest` 被更早任务阻塞且 `next_run` 时间差不超过 `features.priority_window_seconds` 时，执行器会将阻塞任务 `next_run` 顺延至少 `1` 秒，再按 `executor.task_order` 选取任务，使 `timed_harvest` 优先执行
- 任务执行后按成功/失败间隔或 `TaskResult.next_run_seconds` 计算下一次执行
- `INTERVAL` 任务仅在 `enabled_time_range` 内执行；不在时间段内会跳过本轮并延迟到下个启用时段起点
- `interval_seconds` / `failure_interval_seconds` 生效下限为 `executor.min_task_interval_seconds`（默认 `5` 秒）
- 每次计算出的下次执行时间会回写到 `tasks.<task>.next_run`
- `DAILY` 与 `INTERVAL` 共用同一套执行器队列

## UI 面板

- 左侧：当前实例截图预览
- 中间：当前实例状态、日志、任务调度、任务设置、设置（保留原逻辑）
- 右侧实例栏（竖向）：新增、删除、切换、克隆、重命名
- 启停控制：仍在中间面板内，按当前实例执行

### UI 文案配置

- 任务/功能/状态面板文案读取 `configs/ui_labels.json`（内置配置）。
- 修改文案后需要重新运行程序，运行中不会热重建已创建面板。

> 说明：任务顺序统一由 `executor.task_order` 维护，任务面板不提供编辑控件。

## 新增任务（当前实现方式）

1. 在 `core/engine/bot/executor.py` 增加 `_run_task_<name>` 方法
2. 在实例配置 `instances/<instance_id>/configs/config.json` 的 `tasks` 增加 `<name>` 配置
3. 在任务代码中通过强类型入口读取参数：`self.task.<task_name>.feature.<field>`（任务 features）和 `self.config.planting.<field>`（播种配置）
4. 若新增或修改 `tasks.<name>.features` 字段，执行 `.\.venv\Scripts\python.exe tools\gen_task_views.py` 生成/更新 `models/task_views.py`
5. （可选）在 `configs/ui_labels.json` 增加任务与功能文案

执行器会自动发现 `_run_task_*` 并参与调度。

## 目录结构（当前）

```text
core/
  engine/
    bot/        # Bot 入口、运行态、执行器桥接、视觉桥接
    task/       # 通用任务执行器、任务模型、统计调度器
  platform/     # 窗口/截图/点击执行适配
  ui/           # 页面图、assets 按钮、UI 导航
  vision/       # CV 检测器
tasks/          # 业务任务实现
configs/
  config.template.json
  config.json
tools/
  template_collector.py
  button_extract.py
  import_seeds.py
```

## 免责声明

本项目仅供学习研究 OpenCV 视觉识别技术使用。自动化操作可能违反游戏服务条款，由此产生的一切后果由使用者自行承担。

## 许可证

本项目采用 `GNU General Public License v3.0 (GPLv3)`，详见根目录 [LICENSE](LICENSE)。

