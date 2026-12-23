# GalPort 前端界面概念稿

这是供评审的三版桌面界面概念，不是最终实现。三版都包含：

- 显眼的“粘贴地址 / 拖入游戏目录、exe 或 .lnk”入口
- 引擎识别结果与置信度
- 推荐 Android 路线
- 生成运行时数据包 / 单游戏 APK 的入口
- “本地处理、不上传、仅处理授权游戏”的提示

| 版本 | 文件 | 风格 | 适合 |
|---|---|---|---|
| A | [design-a-light-dashboard.html](design-a-light-dashboard.html) | 浅色工作台 | 日常使用，信息密度适中 |
| B | [design-b-dark-studio.html](design-b-dark-studio.html) | 深色工作室 | 喜欢深色界面、查看工作流日志 |
| C | [design-c-guided-wizard.html](design-c-guided-wizard.html) | 引导式三步 | 第一次使用、希望按步骤操作 |

截图在 `screenshots/`，总览页是 [index.html](index.html)。

## 说明

- 这些是 HTML/CSS 视觉概念，不是可直接运行的 Tkinter 界面。
- 当前可运行版本仍然是 v0.6.0 基线界面，已经加入“粘贴地址”和拖拽支持；三版概念稿是在这个基础上准备改版的候选。
- 选择版本后，需要把对应布局实现到 `galport/gui.py`，重新打包 Windows 便携版，并做粘贴、拖拽、分析、打包和构建的回归测试。
- 如果用户的机器没有安装 `tkinterdnd2`，源运行版会回退为仅支持粘贴和浏览；打包版会内置它。
