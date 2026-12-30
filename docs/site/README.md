# MusicCover Studio · 发布页（GitHub Pages）

这是 MusicCover Studio 的官方发布页（静态站点，模仿现代桌面应用 launch page 的深色风格），入口为 [`docs/index.html`](../index.html)。

## 如何启用（GitHub Pages）

1. 打开仓库 **Settings → Pages**。
2. **Build and deployment** → Source 选择 **Deploy from a branch**。
3. Branch 选择 **`main`**，目录选择 **`/docs`**，点击 **Save**。
4. 等待 1–2 分钟，访问：`https://<你的 GitHub 用户名>.github.io/music-cover/`（本仓库用户名为 `Naiteiy`，即 `https://naiteiy.github.io/music-cover/`）。
5. 页面已带 `docs/.nojekyll`，GitHub Pages 不会用 Jekyll 处理该目录；`docs/site/` 与 `docs/screenshots/` 直接作为静态资源提供。

> 若使用自定义域名或迁移到 `gh-pages` 分支，只需保证 `docs/` 下的内容在站点根目录即可；`docs/site/README.md` 本身无需发布。

## 文件结构

```
docs/
├── index.html              # 发布页（单页）
├── .nojekyll               # 关闭 Jekyll 处理
├── site/
│   ├── site.css            # 全部样式（无外部依赖）
│   ├── site.js             # 交互脚本（无依赖、无外部 CDN）
│   ├── icon.png            # 应用图标（来自 build/icon.png）
│   ├── favicon.svg         # 站点图标（来自 build/favicon.svg）
│   └── README.md           # 本说明
└── screenshots/            # 真实 Electron 截图（01–41；页面精选 12 张）
```

## 页面特性

- **下载入口与最新 Release**：页面上的下载入口（首屏主按钮、导航「下载」、平台快捷链接、底部 CTA、页脚、下载区）都会滚动到本页的 **下载区（`#download`）**；右上角单独的下载按钮已移除。点击首屏/快捷/导航/CTA/页脚等下载入口时，会**直接滚动到对应平台卡片**（Windows 按钮→Windows 卡、macOS 按钮→macOS 卡；`#dl-mac-arm64`/`#dl-mac-x64`/`#dl-win-x64`）并高亮该卡；下载区里的按钮/附件行默认指向 [`releases/latest`](https://github.com/Naiteiy/music-cover/releases/latest)，`site.js` 读取 GitHub API `repos/Naiteiy/music-cover/releases/latest` 后自动填最新版本号、6 个附件直链、大小与 SHA-256（API 不可用时回退到 Release 页面 + 当前 v0.2.7 静态值，不阻塞页面）。
- **设备识别**：自动识别 macOS（Apple Silicon / Intel）或 Windows，主按钮显示对应平台下载，并高亮对应下载卡片。
- **页面结构**：首屏 Hero（真实应用首页截图 + 浮动信息）、跑马灯、关键数字、简介（4 价值卡）、四步工作流 + 工具线、预览（12 张可切换 + 灯箱放大）、本地优先/隐私、下载区（3 平台 + 6 附件校验 + 首次打开 3 步）、FAQ、CTA、页脚。
- **基础动态效果**：滚动显现、数字滚动、吸顶玻璃导航 + 滚动进度条、截图切换/灯箱（键盘 ←/→/Esc）、FAQ 手风琴、复制校验值、跑马灯、Hero 截图轻微视差浮动、跳到下载区时高亮对应平台卡片；遵循 `prefers-reduced-motion`。
- **零外部依赖**：无外部字体/CDN/统计脚本；仅可选请求 GitHub API 获取最新 Release 元数据。

## 更新页面内容时

- 截图：沿用 `docs/screenshots/` 现有文件（新截图直接替换同名文件即可）；页面精选清单与标题/描述在 `site.js` 的 `screens` 数组维护（首项同时是 `index.html` 里初始大图/标题的兜底）。
- 版本/附件/SHA：无需手工改——页面会自动读取最新 Release；静态值是 v0.2.7 的兜底值（`index.html` + `site.js` 中 `SHA_FALLBACK`）。发布新版本后如需更新兜底值，可同步修改这两处。
- 如仓库/Pages 地址变化，请更新 `index.html` 中 `og:image` / `twitter:image` 的绝对地址与 `site.js` 的 `REPO` 常量。
- 本地预览：`python3 -m http.server 8765 -d docs` 然后打开 `http://127.0.0.1:8765/`（直接双击 `docs/index.html` 也可查看，但 GitHub API 可能因 `file://` 来源被浏览器限制，此时下载按钮回退到 Release 页面）。
