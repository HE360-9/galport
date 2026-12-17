# GalPort

**PC Galgame → Android 路线识别与本地打包工具**（v0.3.0 Alpha）

GalPort 的目标是：输入一个 PC Galgame 的目录、exe 或 Windows 快捷方式，自动判断它使用什么引擎，然后选择最省钱、最现实的 Android 路线，并尽可能把下一步做成可重复的工作流。

它不是一个“把任意 exe 变成 APK”的通用二进制转译器。真正能自动化的是**引擎识别、运行时选择、数据清洗、官方构建工具编排和打包检查**；不同引擎的可行路线差别很大。

> 只处理你有版权或已获移植授权的游戏。GalPort 不绕过 DRM/加密、不下载游戏、不上传游戏文件，也不提供游戏素材。公开分发前需要单独解决游戏、汉化、字体、音乐和运行时许可证。

## 当前已经能做什么

| 引擎 | 识别 | Android 路线 | v0.3 状态 |
|---|---|---|---|
| Ren'Py | ✅ | Ren'Py 官方 Android 构建 | ✅ CLI 和 GUI 都可调用 `android_build`；需本机 SDK 已配置 RAPT/JDK/Android SDK |
| NScripter / ONScripter | ✅ | OnscripterYuri 运行时 | ✅ 可生成清理后的安卓数据目录 |
| KiriKiri | ✅ | Krkr2 运行时 | ✅ 可生成清理后的安卓数据目录；诊断嵌套 DLL/SO 和 data.xp3 缺失 |
| TyranoScript | ✅ | Capacitor / WebView | 路线规划 |
| Unity | ✅ | Unity Android Build Support | 仅能操作有源码的工程 |
| RPG Maker MV/MZ | ✅ | WebView / Capacitor | 路线规划 |
| 未知引擎 | — | 人工审计 | 不猜测、不强行转译 |

已用一个真实案例验证：`Tsukihime.lnk` → NScripter 2.61 → OnscripterYuri；检测证据包括 `arc.nsa`、`0.txt`、`NScrflog.dat` 和主程序内的 `NScripter Version 2.61`。打包流程已实际生成过 376.1 MB 的 NScripter Android 数据目录并清理。v0.3 又为运行时数据加入了可选 ZIP + SHA256 导出和 GUI 内的 Ren'Py 构建控件。

## 快速开始

环境：Python 3.10+；Windows 下可以使用 Tkinter GUI。当前没有第三方 Python 依赖。

```powershell
cd E:\项目\galport

# 从源码直接运行，无需安装
python -m galport --help
python -m galport scan "C:\Users\ASUS\Desktop\Tsukihime.lnk"
python -m galport engines

# 也可以使用仓库根目录的批处理入口
.\galport.cmd scan "C:\Users\ASUS\Desktop\Tsukihime.lnk"

# 启动 GUI
python -m galport gui
```

也可以安装为命令：

```powershell
python -m pip install -e .
galport scan "E:\月姫 Ver0.91\月姫 Ver0.91"
```

### 1. 识别引擎和路线

```powershell
python -m galport scan "C:\Users\ASUS\Desktop\Tsukihime.lnk"
```

输出包括：

- 解析后的游戏根目录和启动 exe
- 引擎、版本/分支、置信度
- 所有候选引擎的得分
- 命中证据（文件名和 exe 内标识）
- 推荐 Android 运行时
- 执行步骤、所需工具、警告
- 下一步命令

保存完整 JSON：

```powershell
python -m galport scan "..." --json
python -m galport scan "..." --save-plan "E:\项目\port-plan.json"
```

### 2. 生成安卓数据目录（NScripter / KiriKiri）

```powershell
python -m galport prepare "C:\Users\ASUS\Desktop\Tsukihime.lnk" `
  --output "E:\项目\galport-out" `
  --zip `
  --ack-rights
```

KiriKiri 也一样：

```powershell
python -m galport prepare "D:\Games\SomeKiriGame" `
  --output "E:\项目\galport-out" `
  --zip `
  --ack-rights
```

输出结构：

```text
E:\项目\galport-out\
├─ Tsukihime-Android\
│  ├─ README_ANDROID.txt
│  ├─ manifest.json
│  └─ Tsukihime\
│     ├─ 0.txt
│     ├─ arc.nsa
│     ├─ default.ttf
│     └─ bgm\
│        ├─ 01.wav
│        └─ ...
├─ Tsukihime-Android.zip
└─ Tsukihime-Android.zip.sha256
```

`prepare` 的行为：

- 不修改源目录
- 不覆盖已有输出包
- 拒绝把输出目录放在源目录内部
- 复制 NScripter 所需的脚本、NSA 资源、外部资源目录和字体
- 复制 KiriKiri 所需的 XP3、TJS/KS 脚本、资源目录和 Android 可用的 `.so`
- 跳过 Windows exe/DLL、存档、日志、旧偏好文件、`全CG存档` 和备份目录
- 把可用字体复制为 `default.ttf`
- 写入 `README_ANDROID.txt` 和 `manifest.json`
- 加 `--zip` 时生成 `<游戏名>-Android.zip`、对应 `.sha256` 文件，并把哈希和大小写入结果
- 生成的是**运行时数据目录**，不是单游戏 APK

后续操作：

- **NScripter**：手机安装 [OnscripterYuri](https://github.com/YuriSizuku/OnscripterYuri/releases)，把 `Tsukihime` 文件夹复制到 `Download/ONS/`，在应用里选择上一级目录；编码选 GBK，4:3 游戏关闭拉伸全屏，建议打开 scoped savedir。
- **KiriKiri**：手机安装 Krkr2，把生成的游戏文件夹复制到手机可访问的位置，在 Krkr2 里选择含 `data.xp3` 的目录运行；Windows DLL 已排除，自定义插件兼容性需要单独验证。

### 3. 直接构建 Ren'Py APK/AAB

前提：

- 本机安装了 Ren'Py SDK，SDK 中包含 `launcher/` 和 `rapt/`。
- 已在 Ren'Py Launcher 的 Android 页面完成 Install SDK、Generate Keys 和 Configure。
- 项目目录中存在 `android.json` 或 `.android.json`。

先做一次只检查、不构建的 dry run：

```powershell
python -m galport build "E:\Games\MyRenPyGame" `
  --renpy-sdk "C:\renpy-sdk" `
  --output "E:\项目\renpy-dist" `
  --dry-run `
  --ack-rights
```

实际构建：

```powershell
# 通用 APK
python -m galport build "E:\Games\MyRenPyGame" `
  --renpy-sdk "C:\renpy-sdk" `
  --output "E:\项目\renpy-dist" `
  --ack-rights

# Play AAB
python -m galport build "E:\Games\MyRenPyGame" `
  --renpy-sdk "C:\renpy-sdk" `
  --output "E:\项目\renpy-dist" `
  --bundle `
  --ack-rights

# 构建、安装到设备并启动
python -m galport build "E:\Games\MyRenPyGame" `
  --renpy-sdk "C:\renpy-sdk" `
  --output "E:\项目\renpy-dist" `
  --install --launch `
  --ack-rights
```

也可以用环境变量 `GALPORT_RENPY_SDK` 代替 `--renpy-sdk`。构建流程是：

1. `renpy.exe <project> lint --error-code`
2. `renpy.exe launcher android_build <project> --destination <output>`
3. 从输出目录收集新的 `.apk`/`.aab`，计算大小和 SHA256，并写入 `galport-renpy-build.log`

如果 SDK、RAPT 或项目 Android 配置缺失，会在执行构建前给出明确错误。

## 图形界面

```powershell
python -m galport gui
```

GUI 支持：

- 选择目录或 exe/.lnk
- 分析引擎
- 查看路线、证据和警告
- 保存分析 JSON
- 对 NScripter / KiriKiri 执行“生成安卓数据包”，可选同时生成 ZIP，带授权确认
- 对 Ren'Py 填写 SDK 目录、输出目录，勾选 AAB / 安装 / 启动 / Dry run 后直接构建
- 构建或打包在后台线程运行，结果和日志路径追加到文本区

GUI 的构建按钮只在识别为 Ren'Py 且后端可用时启用。

## 后端插件

引擎识别和 Android 路线规划在核心里；真正执行打包的是 `galport/backends/` 下的后端插件：

- `RenPyBackend`：调用官方 `android_build`
- `NScripterBackend`：生成 OnscripterYuri 数据目录
- `KiriKiriBackend`：生成 Krkr2 数据目录

每个后端声明自己的 `engine`、`route_id`、`can_stage`、`can_build`，并实现 `prepare()` / `build()`。新增引擎时只需要检测器、路线规划器和后端三处接入。API 细节见 [docs/BACKENDS.md](docs/BACKENDS.md)。

## 它如何判断引擎

检测器使用本地、可解释的文件签名，不执行游戏，也不尝试解密资源：

- **Ren'Py**：`game/` 下的 `.rpy`/`.rpyc`、`renpy.exe`/`renpy/`
- **NScripter**：`arc.nsa`、`0.txt`/`00.txt`、`nscript.dat`、`NScrflog.dat`，以及 exe 中的 `NScripter Version x.x`
- **KiriKiri**：`.xp3`、`startup.tjs`、`.ks`，以及 exe 中的 `KiriKiri`
- **TyranoScript**：`tyrano/`、`data/scenario/*.ks`、`index.html`
- **Unity**：`*_Data/Managed/Assembly-CSharp.dll`、`UnityPlayer.dll`
- **RPG Maker MV/MZ**：`www/js/rpg_core.js`、`System.json`

每个命中都会计入候选得分，最终输出置信度和证据。若两个引擎得分接近，会标记为歧义，提示人工确认。

## 明确不做什么

- 不把 exe 包进安卓模拟器充当“移植”
- 不把 NScripter 游戏当成 KiriKiri 游戏处理
- 不自动反编译 Unity/商业引擎成品
- 不绕过 DRM、加密或商店校验
- 不自动下载游戏、字体或受限素材
- 不保证任意 PC Galgame 都有一键安卓版

## 路线图

- **v0.3（当前）**：ZIP + SHA256 导出；Ren'Py GUI 构建；KiriKiri 插件/主包诊断
- **v0.4**：Onscripter/Krkr2 单游戏 APK 封装；字体/音频体积优化
- **v0.5**：TyranoScript/Capacitor、RPG Maker MV/MZ 后端；更多引擎识别
- **v0.6**：失败诊断、Android 真机 smoke test、CI
- **长期**：集成运行时下载与固定 SHA256、游戏兼容性数据库、插件兼容性检测

## 目录结构

```text
galport/
├─ galport/
│  ├─ detector.py       引擎识别和证据
│  ├─ planner.py        引擎 → Android 路线
│  ├─ staging.py        NScripter / KiriKiri 安卓数据目录
│  ├─ backends/         后端插件：Ren'Py / NScripter / KiriKiri
│  ├─ shortcut.py       .lnk / exe / 文件夹输入解析
│  ├─ service.py        CLI 和 GUI 共享入口
│  ├─ formatting.py     文本输出
│  ├─ cli.py            命令行
│  └─ gui.py            Tkinter GUI
├─ tests/               单元测试
├─ docs/                架构与路线图
├─ pyproject.toml
└─ README.md
```

## 版权与许可

GalPort 自身代码采用 MIT License。它调用或引用的第三方运行时是独立项目，各自许可证独立：

- OnscripterYuri：GPLv2
- Krkr2 / Kirikiroid2：以各自仓库许可证为准
- Ren'Py：以 Ren'Py 官方许可证为准

游戏本体、汉化文本、字体、音乐和语音不因使用 GalPort 而获得任何额外授权。
