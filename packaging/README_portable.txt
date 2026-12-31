GalPort 0.6.7 - Windows 便携版
================================

启动方式：
 双击 GalPort.exe。
 必须保留 GalPort.exe 和 _internal 文件夹的相对位置；不要只移动 exe。

桌面快捷方式：
 双击 Create-Desktop-Shortcut.cmd，可选择：
   [1] 直接启动 GalPort
   [2] 创建桌面快捷方式并启动
   [3] 只创建桌面快捷方式
   [4] 删除桌面快捷方式
   [5] 退出
 快捷方式指向当前解压目录里的 GalPort.exe；如果移动或重命名了该目录，请重新运行本脚本。
 创建后，双击桌面的 GalPort.lnk 即可启动。

界面：
 - 工作台采用白底蓝/粉的 TouchGal 风格界面，顶部有路径输入、当前游戏卡和运行时卡片。
 - 点击路径栏左侧的文件夹图标可以直接选择游戏目录，选完自动分析。
 - 也可以粘贴地址、打开“浏览…”菜单，或把文件/文件夹拖进窗口。
 - 顶部导航可切换工作台、文件库、Ren'Py 构建、运行时目录和分析详情。
 - 生成数据包和 APK 默认保存到软件目录下的 library 文件夹；在文件库页可以打开文件夹、复制路径、查看或删除输出。
 - 如果软件目录不可写，会自动改用 C:\Users\<用户名>\GalPort Library。
 - 如果安全软件拦截自动打开文件夹，可在文件库页点“复制路径”，再按 Win+E 粘贴到资源管理器地址栏。
 - 数据包生成和单游戏 APK 都只读取源游戏目录；输出目录不允许放在游戏目录内。
 - Ren'Py 构建会先复制到临时目录再运行，lint/build 产生的 .rpyc、缓存或构建文件不会写回源项目。

功能概要：
 - 识别 Ren'Py、NScripter/ONScripter、KiriKiri、TyranoScript、Unity、
   RPG Maker MV/MZ，以及 Artemis、Siglus/RealLive/AVG32、FVP、CMVS、
   AliceSoft System35/System4、SystemNNN、BGI/Ethornell、YU-RIS、
   CatSystem2、Minori、ShiinaRio、AGE、LiveMaker 等。
 - Ren'Py：调用官方 Android 构建（需要本机 SDK/RAPT/JDK 配置）。
 - NScripter：生成 OnscripterYuri 数据目录或单游戏 APK。
 - KiriKiri：生成 Krkr2 数据目录。
 - Tyranor-Next 支持的 13 个引擎：生成 Tyranor 数据包。
 - LiveMaker 当前只识别，没有自动路线。

注意：
 - 仅用于你拥有版权或已获移植授权的游戏。
 - 不绕过 DRM/加密，不下载游戏，不上传游戏文件。
 - Tyranor-Next、Krkr2、OnscripterYuri 等运行时不在本软件内，需要从各自上游安装。
 - 外部运行时及具体游戏的兼容性需要真机测试。

版本：0.6.7
仓库：https://github.com/HE360-9/galport
