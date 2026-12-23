# GalPort 前端概念 V2

基于用户反馈“更简约、更二次元、减少 AI 感、类似 TouchGal 网站”做的三版修订。

| 版本 | 文件 | 特点 |
|---|---|---|
| D | [design-d-minimal-blue.html](design-d-minimal-blue.html) | 白蓝极简；只保留路径输入、识别结果、推荐路线 |
| E | [design-e-light-anime.html](design-e-light-anime.html) | 轻二次元；小猫看板娘、樱花、粉蓝配色、圆润标题 |
| F | [design-f-touchgal-cards.html](design-f-touchgal-cards.html) | TouchGal 卡片风；顶部路径/搜索、游戏封面卡、运行时卡片（**已选，已实现**） |

截图在 `screenshots/`，总览页是 [index.html](index.html)。

## 设计取向

- 白底为主，亮蓝主色，粉色/浅紫作点缀；避免大面积霓虹渐变和深色玻璃面板。
- 减少英文大标签、步骤编号和密集徽章；中文用自然短句。
- 保留“粘贴地址”和“拖入文件/文件夹”的入口。
- 使用原创的蓝色小猫 logo / 看板娘和樱花图案；不使用 TouchGal 的商标、logo 或游戏素材。
- 配色参考了 TouchGal 开源仓库的 HeroUI 主题（主色 hue 212、辅助色 hue 270、白底、圆角卡片）。

已选定 **F**，并已实现到 `galport/gui_touch.py`（CustomTkinter 主界面，v0.6.1）。D/E 仍为概念稿。
