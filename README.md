# GalPort

**PC Galgame → Android 路线识别与本地打包工具**（v0.6.7 Alpha）

[GitHub 仓库](https://github.com/HE360-9/galport) · [Releases](https://github.com/HE360-9/galport/releases)

GalPort 的目标是：输入一个 PC Galgame 的目录、exe 或 Windows 快捷方式，自动判断它使用什么引擎，然后选择最省钱、最现实的 Android 路线，并尽可能把下一步做成可重复的工作流。

它不是一个“把任意 exe 变成 APK”的通用二进制转译器。真正能自动化的是**引擎识别、运行时选择、数据清洗、官方构建工具编排和打包检查**；不同引擎的可行路线差别很大。

> 只处理你有版权或已获移植授权的游戏。GalPort 不绕过 DRM/加密、不下载游戏、不上传游戏文件，也不提供游戏素材。公开分发前需要单独解决游戏、汉化、字体、音乐和运行时许可证。

## 当前已经能做什么

| 引擎 | 识别 | Android 路线 | v0.6.7 状态 |
|---|---|---|---|
| Ren'Py | ✅ | Ren'Py 官方 Android 构建 | ✅ CLI 和 GUI 都可调用 `android_build`；需本机 SDK 已配置 RAPT/JDK/Android SDK |
| NScripter / ONScripter | ✅ | OnscripterYuri 运行时 | ✅ 数据目录 + ✅ 单游戏 APK（OnscripterYuri 引擎） |
| KiriKiri | ✅ | Krkr2 运行时 | ✅ 可生成清理后的安卓数据目录；诊断嵌套 DLL/SO 和 data.xp3 缺失 |
| TyranoScript | ✅ | Capacitor / WebView（规划）；Tyranor-Next 可作现实兜底 | 路线规划 |
| Unity | ✅ | Unity Android Build Support | 仅能操作有源码的工程 |
| RPG Maker MV/MZ | ✅ | WebView / Capacitor | 路线规划 |
| Artemis | ✅ | Tyranor-Next 内置 Artemis 运行时 | ✅ 可生成 Tyranor 数据包；外部运行时未实测 |
| SiglusEngine / RealLive / AVG32 | ✅ | Tyranor-Next 内置运行时 | ✅ 可生成 Tyranor 数据包；外部运行时未实测 |
| FVP / CMVS | ✅ | Tyranor-Next 内置运行时 | ✅ 可生成 Tyranor 数据包；外部运行时未实测 |
| AliceSoft System35 / System4 | ✅ | Tyranor-Next 内置运行时 | ✅ 可生成 Tyranor 数据包；外部运行时未实测 |
| SystemNNN | ✅ | Tyranor-Next 内置 SystemNNN-Emberfall | ✅ 可生成 Tyranor 数据包；外部运行时未实测 |
| Ethornell / BGI | ✅ | Tyranor-Next 内置运行时 | ✅ 可生成 Tyranor 数据包；外部运行时未实测 |
| YU-RIS | ✅ | Tyranor-Next + YU-RIS 外置宿主 | ✅ 可生成 Tyranor 数据包；外部运行时未实测 |
| CatSystem2 | ✅ | Tyranor-Next + 外置 Winlator | ✅ 可生成 Tyranor 数据包；保留 exe/DLL；外部运行时未实测 |
| Minori | ✅ | Tyranor-Next + Minori 外置宿主 | ✅ 可生成 Tyranor 数据包；外部运行时未实测 |
| ShiinaRio | ✅ | Tyranor-Next + ShiinaRio 外置宿主 | ✅ 可生成 Tyranor 数据包；外部运行时未实测 |
| AGE | ✅ | Tyranor-Next + AGE 外置宿主 | ✅ 可生成 Tyranor 数据包；外部运行时未实测 |
| LiveMaker | ✅ | 暂无已验证 Android 路线 | 诚实标记“不支持自动路线” |
| 未知引擎 | — | 人工审计 | 不猜测、不强行转译 |

已用一个真实案例验证：`Tsukihime.lnk` → NScripter 2.61 → OnscripterYuri；检测证据包括 `arc.nsa`、`0.txt`、`NScrflog.dat` 和主程序内的 `NScripter Version 2.61`。v0.3 加入了运行时数据 ZIP + SHA256 导出和 GUI 内的 Ren'Py 构建控件。v0.4 已实际生成并验证了《月姬》的 **348.3 MB 单游戏 APK**：在 Android 11 模拟器上安装、首次启动解压、进入 ONScripter 引擎并显示中文对白。v0.5 建立了**多引擎运行时目录**：扩展检测 14 个引擎家族，把 [Tyranor-Next](https://github.com/SIRENA-Core/Tyranor-Next) 作为多引擎外部运行时介绍给用户，并对 LiveMaker 等暂时没有验证路线的情况明确说“不支持”。v0.6 把 Tyranor-Next 路线从“建议”推进到“可准备”：可以生成清理后的 Tyranor 数据包，同时保留 Winlator 等引擎需要的 exe/DLL 和顶层脚本文件。

## 快速开始

环境：Python 3.10+；主界面使用 CustomTkinter。核心逻辑没有第三方 Python 依赖；源运行 GUI 需要安装 `.[gui]`（customtkinter、pillow、tkinterdnd2），打包版已经内置。没有 CustomTkinter 时会回退到旧版 Tkinter 界面。

```powershell
cd D:\GalPort

# 从源码直接运行，无需安装
python -m galport --help
python -m galport scan "D:\Games\Tsukihime.lnk"
python -m galport engines

# 也可以使用仓库根目录的批处理入口
.\galport.cmd scan "D:\Games\Tsukihime.lnk"

# 启动 GUI
python -m galport gui

# 源运行安装拖拽支持（可选）
python -m pip install -e ".[gui]"
```

### Windows 便携版

仓库提供 PyInstaller 构建脚本：

```powershell
python -m pip install pyinstaller customtkinter pillow tkinterdnd2
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1 -Python "D:\91\python.exe" -Zip
```

输出是 `dist\GalPort\GalPort.exe`（目录版），以及 `release\GalPort-<版本>-win64-portable.zip`。

这里的构建使用 **onedir** 而不是 onefile：onefile 在当前环境的非 ASCII（中文）路径下启动会报
`Could not create temporary directory!`，目录版可以从中文路径运行。分发时请保留 `GalPort.exe` 和 `_internal` 目录的相对位置。

便携包还附带 `Create-Desktop-Shortcut.cmd`。双击它可以选择直接启动、创建桌面快捷方式、创建并启动，或删除快捷方式；创建后的 `GalPort.lnk` 指向当前目录里的 `GalPort.exe`。移动或重命名解压目录后重新运行脚本即可更新快捷方式。

前端选定的是 V2 的 **F · TouchGal 卡片风**，已经实现到 `galport/gui_touch.py`：顶部导航、浅蓝 banner、大路径输入、游戏卡片、运行时卡片和单独的分析详情页。三版概念稿仍在 [frontend-designs/v2/index.html](frontend-designs/v2/index.html)，旧版 V1 在 [frontend-designs/index.html](frontend-designs/index.html)。

![GalPort F 版界面](docs/screenshots/ui-f-workbench.png)

也可以安装为命令：

```powershell
python -m pip install -e .
galport scan "E:\月姫 Ver0.91\月姫 Ver0.91"
```

### 1. 识别引擎和路线

```powershell
python -m galport scan "D:\Games\Tsukihime.lnk"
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
python -m galport scan "..." --save-plan "D:\GalPort\port-plan.json"
```

### 1.5 多引擎运行时目录（v0.5）

```powershell
python -m galport engines
```

现在的检测不止 Ren'Py / NScripter / KiriKiri。v0.5 新增了对以下引擎家族的本地识别和路线规划：

- Artemis、FVP、CMVS、Ethornell / BGI
- SiglusEngine / RealLive / AVG32
- AliceSoft System35 / System4、SystemNNN
- YU-RIS、CatSystem2、Minori、ShiinaRio、AGE、LiveMaker

除 LiveMaker 外的 13 类会映射到外部应用 [Tyranor-Next](https://github.com/SIRENA-Core/Tyranor-Next)。Tyranor-Next 是多引擎视觉小说 Android 运行时，但它是 **GPL-3.0 的独立应用**，要求 Android 8+ / arm64；部分引擎还依赖外置宿主 APK 或 Winlator。GalPort 不内置、不下载、也不重新分发它。

当前边界：

- Tyranor-Next 路线可以生成**数据包**，但不会生成 APK；用户仍需安装 Tyranor 并手动导入。数据包会保留原始 exe/DLL 和顶层 txt，以兼容 Winlator / 外置宿主路线。
- Tyranor-Next 的内置引擎和外部宿主能力需要真机验证，GalPort 目前没有为这些引擎做设备级兼容性测试。
- LiveMaker 检测到了，但当前 Tyranor-Next 文档化引擎表没有列出它；GalPort 会如实报告“暂无已验证 Android 路线”，而不是生成跑不起来的 APK。
- Tyranor-Next 还支持 SoftPAL、MAGES.、RPG Maker XP/VX/VX Ace、EasyRPG、VN、PSP 等；GalPort 目前尚未把这些全部纳入检测。
- 这一节的目标是提高覆盖率并给出诚实路线，不是宣称支持所有 PC Galgame。

引擎识别的文件特征参考了 Tyranor-Next 的公开支持范围；具体检测仍由 GalPort 本地实现，不包含 Tyranor 的代码。完整状态词表、外部宿主模块说明和未覆盖范围见 [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md)。

### 2. 生成运行时数据包（NScripter / KiriKiri / Tyranor-Next）

```powershell
python -m galport prepare "D:\Games\Tsukihime.lnk" `
  --output "D:\GalPort-out" `
  --zip `
  --ack-rights
```

KiriKiri 也一样：

```powershell
python -m galport prepare "D:\Games\SomeKiriGame" `
  --output "D:\GalPort-out" `
  --zip `
  --ack-rights
```

输出结构：

```text
D:\GalPort-out\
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

Tyranor-Next 引擎（Artemis、Siglus、BGI、CatSystem2 等）同样使用 `prepare`：

```powershell
python -m galport prepare "D:\Games\SomeArtemisGame" `
  --output "D:\GalPort\tyranor-out" `
  --zip `
  --ack-rights
```

输出：

```text
tyranor-out\
├─ SomeArtemisGame-Tyranor\
│  ├─ README_TYRANOR.txt
│  ├─ manifest.json
│  └─ SomeArtemisGame\
│     ├─ system.ini
│     ├─ data.pfs
│     └─ ...
└─ SomeArtemisGame-Tyranor.zip
```

Tyranor 数据包的行为和 NScripter 数据包不同：

- **保留**原始 exe/DLL 和顶层 `.txt`；CatSystem2 等 Winlator 路线需要这些文件，RealLive/AVG32 也需要顶层 `SEEN.TXT`。
- 仍然跳过存档、日志、旧偏好文件和备份目录。
- 不会自动生成 `default.ttf`，避免破坏原字体文件。
- 不会生成 APK，也不包含 Tyranor-Next 本体；需要在手机上安装 Tyranor-Next，并通过 SAF 导入数据包里的游戏目录。
- YU-RIS、Minori、ShiinaRio、AGE 需要 Tyranor 的外置宿主模块；CatSystem2 需要外置 Winlator。
- 这些路线目前没有做过真机兼容性验证，数据包能复制不等于游戏一定能运行。

### 3. 直接构建 Ren'Py APK/AAB

前提：

- 本机安装了 Ren'Py SDK，SDK 中包含 `launcher/` 和 `rapt/`。
- 已在 Ren'Py Launcher 的 Android 页面完成 Install SDK、Generate Keys 和 Configure。
- 项目目录中存在 `android.json` 或 `.android.json`。

先做一次只检查、不构建的 dry run：

```powershell
python -m galport build "E:\Games\MyRenPyGame" `
  --renpy-sdk "C:\renpy-sdk" `
  --output "D:\GalPort\renpy-dist" `
  --dry-run `
  --ack-rights
```

实际构建：

```powershell
# 通用 APK
python -m galport build "E:\Games\MyRenPyGame" `
  --renpy-sdk "C:\renpy-sdk" `
  --output "D:\GalPort\renpy-dist" `
  --ack-rights

# Play AAB
python -m galport build "E:\Games\MyRenPyGame" `
  --renpy-sdk "C:\renpy-sdk" `
  --output "D:\GalPort\renpy-dist" `
  --bundle `
  --ack-rights

# 构建、安装到设备并启动
python -m galport build "E:\Games\MyRenPyGame" `
  --renpy-sdk "C:\renpy-sdk" `
  --output "D:\GalPort\renpy-dist" `
  --install --launch `
  --ack-rights
```

也可以用环境变量 `GALPORT_RENPY_SDK` 代替 `--renpy-sdk`。构建流程是：

1. 把源项目复制到临时目录；源目录保持只读
2. 在临时副本上运行 `renpy.exe <project-copy> lint`（lint 警告写入日志，不阻止打包）
3. 在临时副本上运行 `renpy.exe launcher android_build <project-copy> --destination <output>`
4. 从输出目录收集新的 `.apk`/`.aab`，计算大小和 SHA256，并写入 `galport-renpy-build.log`
5. 清理临时副本

Ren'Py 的 lint/build 可能会生成 `.rpyc`、缓存或构建文件；因为实际命令跑在临时副本上，这些副作用不会写回源项目。

如果 SDK、RAPT 或项目 Android 配置缺失，会在执行构建前给出明确错误。

### 4. 生成单游戏 APK（NScripter / OnscripterYuri）

这是 NScripter 的“安装即玩”路线：以 OnscripterYuri 为引擎，把游戏数据放进 APK assets，注入一个启动器 dex；首次启动时由启动器把数据解压到应用专属目录，再启动 ONScripter。

需要准备：

- [OnscripterYuri 0.7.7beta APK](https://github.com/YuriSizuku/OnscripterYuri/releases/tag/v0.7.7beta)（已验证版本）
- JDK（当前使用 JDK 21）
- Android build-tools（需要 `apksigner.jar` 和 `zipalign`）
- [apktool 3.0.3](https://github.com/iBotPeaches/Apktool/releases/tag/v3.0.3) 的 jar

路径可以通过参数或环境变量提供：

```text
GALPORT_ONSYURI_APK  OnscripterYuri APK
GALPORT_JDK          JDK 根目录
GALPORT_ANDROID_SDK  Android SDK 根目录
GALPORT_APKTOOL      apktool.jar
```

最小命令：

```powershell
python -m galport standalone "D:\Games\Tsukihime.lnk" `
  --runtime-apk "C:\Tools\galport\onsyuri.apk" `
  --jdk "C:\Tools\galport\jdk\jdk-21.0.13.1+2" `
  --android-sdk "C:\Tools\galport\android-sdk" `
  --apktool "C:\Tools\galport\apktool.jar" `
  --output "C:\Tools\galport\standalone-out" `
  --ack-rights
```

输出：

```text
standalone-out\
├─ Tsukihime-standalone.apk
├─ Tsukihime-standalone.apk.sha256
└─ Tsukihime-standalone.log
```

实现细节：

- 包名默认 `com.galport.<slug>`，可以安装多个不同游戏的单 APK，不会与 OnscripterYuri 原始包冲突。
- 首次启动会复制游戏数据到 `/Android/data/<包名>/files/game`；数据大小会写进应用配置，并有可用空间检查。
- 应用名、包名、编码和字体可以覆盖：`--label`、`--package-name`、`--encoding`、`--font`。
- 使用自动生成的本地调试签名密钥（`~/.galport/standalone.keystore`），只建议自用；公开分发请换正式签名。
- 旧式 GBK 字体可能没有 Unicode cmap，Android 上会显示为方框。月姬的 `微软简楷体.TTF` 就属于这种情况；实测需要 `--font C:\Windows\Fonts\simkai.ttf` 或 Noto Sans SC 等 Unicode 中文字体。
- 这一路线只支持 NScripter；Ren'Py 走官方构建，KiriKiri 仍走 Krkr2 数据目录路线。

真实项目验证记录：

- 生成：`Tsukihime-standalone.apk`，348.3 MB，包名 `com.galport.tsukihime`，应用名 `Tsukihime`。
- 在 Android 11（Google Play x86_64 镜像，启用 ARM 翻译）模拟器上安装、启动成功。
- 首次启动自动复制 383.2 MB 数据，ONScripter 引擎加载游戏并显示中文对白。
- 未修改原游戏目录；测试用 APK 未放入仓库。

单游戏 APK 的限制：

- 首次运行有一次数据复制，安装包和复制后的数据都会占用手机空间。
- 目前仍使用 OnscripterYuri 原始应用图标；`--label` 只改应用名。
- KiriKiri 的 standalone 封装还未实现，原因和后续方案见 [docs/KRKR2_WRAPPER.md](docs/KRKR2_WRAPPER.md)。

## 图形界面

```powershell
python -m galport gui
```

GUI 已切换为选定的 **F · TouchGal 卡片风**：

- 白底 + 亮蓝/粉色点缀；顶部导航为“工作台 / 文件库 / Ren'Py 构建 / 运行时目录 / 分析详情”
- 路径栏左侧文件夹图标可直接打开目录选择器，选完自动分析；输入框仍支持 Ctrl+V、粘贴地址和拖入，“浏览…”菜单可选文件夹或 exe/.lnk
- 当前游戏卡会显示封面样图、引擎、变体标签、置信度、推荐路线和按引擎变化的操作按钮
- 生成数据包、单游戏 APK 和 Ren'Py 构建默认写入“文件库”，不再每次要求选择输出目录
- 文件库页可直接打开输出文件夹、复制路径、查看条目、删除或更换文件库位置
- 如果 360/Defender 等安全软件拦截自动打开，点“复制路径”后按 Win+E，把路径粘贴到资源管理器地址栏即可
- Ren'Py 使用独立构建页；运行时目录和分析详情也各自成页
- 对 NScripter / KiriKiri 以及 Tyranor-Next 支持的引擎生成运行时数据包
- 对 NScripter 打开同风格的“生成单游戏 APK”对话框
- 构建或打包在后台线程运行，结果追加到“分析详情”页

仅识别为 Ren'Py 且后端可用时，Ren'Py 构建按钮启用；单游戏 APK 按钮只在识别为 NScripter 时出现。

## 文件库

GUI 主界面新增“文件库”页，用来集中存放输出：

- 默认位置：软件目录下的 `library\`（便携版就是 `GalPort\library\`，可用 `GALPORT_LIBRARY` 覆盖）
- 如果软件目录不可写，会自动切换到 `C:\Users\<用户名>\GalPort Library`
- 文件库位置保存在软件目录的 `galport-settings.json`
- “生成数据包”直接写入文件库根目录；单游戏 APK 和 Ren'Py 构建的输出目录默认也是文件库
- 文件库页可点击“打开文件夹”，逐项“打开”或“删除”，也可以用“更改位置”切换目录
- 输出前仍会确认授权；文件库只保存 GalPort 生成的产物，不是游戏素材仓库

![文件库页面](docs/screenshots/ui-f-library.png)

## 源目录安全

- `scan` 只读，不写游戏目录。
- “生成数据包”只读源目录，输出到单独的输出根目录；输出目录不允许位于游戏目录内，已有输出包也不会被覆盖。
- “单游戏 APK”把运行时 APK 和游戏数据复制到临时工作目录处理，再输出到独立目录；输出目录同样禁止放在游戏目录内。
- Ren'Py 构建现在会先把项目复制到临时目录，再运行 `lint` 和 `android_build`；`.rpyc`、缓存和构建文件不会写回源项目。
- 测试覆盖了数据包源目录哈希不变、Ren'Py 临时副本隔离、单 APK 输出目录守卫等场景。

## 后端插件

引擎识别和 Android 路线规划在核心里；真正执行打包的是 `galport/backends/` 下的后端插件：

- `RenPyBackend`：调用官方 `android_build`
- `NScripterBackend`：生成 OnscripterYuri 数据目录
- `KiriKiriBackend`：生成 Krkr2 数据目录
- `TyranorBackend`：为 13 个 Tyranor-Next 引擎生成数据包（保留 exe/DLL 和顶层 txt）

每个后端声明自己的 `engine`、`route_id`、`can_stage`、`can_build`，并实现 `prepare()` / `build()`。需要自动数据打包或构建的引擎接检测器、路线规划器和后端；没有自动打包路线的引擎（如 LiveMaker）只在 `runtime_catalog` 中标记状态并明确报不支持。API 细节见 [docs/BACKENDS.md](docs/BACKENDS.md)。

## 它如何判断引擎

检测器使用本地、可解释的文件签名，不执行游戏，也不尝试解密资源：

- **Ren'Py**：`game/` 下的 `.rpy`/`.rpyc`、`renpy.exe`/`renpy/`
- **NScripter**：`arc.nsa`、`0.txt`/`00.txt`、`nscript.dat`、`NScrflog.dat`，以及 exe 中的 `NScripter Version x.x`
- **KiriKiri**：`.xp3`、`startup.tjs`、`.ks`，以及 exe 中的 `KiriKiri`
- **TyranoScript**：`tyrano/`、`data/scenario/*.ks`、`index.html`
- **Unity**：`*_Data/Managed/Assembly-CSharp.dll`、`UnityPlayer.dll`
- **RPG Maker MV/MZ**：`www/js/rpg_core.js`、`System.json`
- **Artemis**：`system.ini` + `.pfs`
- **SiglusEngine / RealLive / AVG32**：`Gameexe.dat`/`Gameexe.ini` + `Scene.pck` 或 `SEEN.TXT` / `SEEN###.TXT`
- **FVP / CMVS / Ethornell·BGI**：`.hcb`/`.bch`、`data/pack/script.cpz`、`system.arc` 内的 `ipl._bp`
- **AliceSoft System35 / System4**：`.ALD`、`System39.ini`、`System40.ini`/`AliceStart.ini`
- **SystemNNN**：`spt/sys.spt`
- **YU-RIS / CatSystem2 / Minori / ShiinaRio / AGE**：`yscfg.dat`、`config/startup.xml`、`scr.paz`、`RIO.INI`、`SYS4INI.BIN`
- **LiveMaker**：`.lpb`、`.lsb`、`live.dll`

每个命中都会计入候选得分，最终输出置信度和证据。若两个引擎得分接近，会标记为歧义，提示人工确认。

## 明确不做什么

- 不把 exe 包进安卓模拟器充当“移植”
- 不把 NScripter 游戏当成 KiriKiri 游戏处理
- 不自动反编译 Unity/商业引擎成品
- 不绕过 DRM、加密或商店校验
- 不自动下载游戏、字体或受限素材
- 不保证任意 PC Galgame 都有一键安卓版

## 路线图

- **v0.6.7（当前）**：Ren'Py lint 改为默认模式，警告写入日志但不再阻止 Android 构建
- **v0.6.6**：文件库“打开文件夹”改为直接启动 explorer.exe，失败时复制路径；新增“复制路径”按钮
- **v0.6.5**：新增内置“文件库”，输出自动存入用户目录，可在页面打开或删除
- **v0.6.4**：源目录保护加固；Ren'Py 构建改在临时副本上执行；数据包/单 APK 增加源目录校验测试
- **v0.6.3**：路径栏文件夹图标可直接打开目录选择器，选完自动分析
- **v0.6.2**：便携版附带桌面快捷方式创建脚本，支持“创建快捷方式并启动”
- **v0.6.1**：F · TouchGal 卡片风主界面；CustomTkinter；路径粘贴/拖入；游戏卡与运行时卡；同风格单 APK 对话框
- **v0.6**：Tyranor-Next 数据包生成；保留 exe/DLL 和顶层脚本
- **v0.7**：Krkr2 单游戏 APK（源码级 bootstrap）；Tyranor 外部运行时的真机兼容性测试
- **v0.8**：TyranoScript/Capacitor、RPG Maker MV/MZ 后端；音频/字体体积优化
- **v0.9**：失败诊断、Android 真机 smoke test、CI
- **长期**：集成运行时下载与固定 SHA256、游戏兼容性数据库、插件兼容性检测

## 目录结构

```text
galport/
├─ galport/
│  ├─ detector.py       引擎识别和证据
│  ├─ planner.py        引擎 → Android 路线
│  ├─ staging.py        NScripter / KiriKiri 安卓数据目录
│  ├─ standalone.py     NScripter 单游戏 APK 打包流水线
│  ├─ runtime_catalog.py 多引擎运行时/兼容性目录
│  ├─ toolchain.py      JDK / build-tools / apktool 查找
│  ├─ backends/         后端插件：Ren'Py / NScripter / KiriKiri / Tyranor
│  ├─ data/             图标、封面、banner、启动器 dex、manifest 模板
│  ├─ wrapper/          GalPortLauncher.java 源码
│  ├─ shortcut.py       .lnk / exe / 文件夹输入解析
│  ├─ service.py        CLI 和 GUI 共享入口
│  ├─ formatting.py     文本输出
│  ├─ cli.py            命令行
│  ├─ library.py        输出文件库路径与目录管理
│  ├─ gui_touch.py      F 版 CustomTkinter 主界面
│  ├─ gui.py            旧版 Tkinter 界面
├─ scripts/             Windows 打包脚本
├─ packaging/           便携版说明、桌面快捷方式脚本
├─ frontend-designs/    三版前端概念稿和截图
├─ galport_app.py       桌面版入口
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
