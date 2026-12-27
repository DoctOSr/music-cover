# MusicCover Studio · 安装指南（macOS / Windows）

> 面向第一次使用的普通用户。照着「快速开始」做即可；遇到问题查「常见问题」。
> 本文档与 `scripts/` 里的脚本一一对应；如果文档与脚本行为不一致，以脚本为准并欢迎反馈。
>
> 适用版本：MusicCover Studio 0.1.0（2026-12 文档）。最后验证环境见文末「已验证 / 未验证」。

---

## 0. 快速开始（先看这里）

**你不需要**：Node.js / bun（前端构建产物 `web/dist` 已随仓库提供）、浏览器或自己配置端口（应用是 pywebview 原生窗口，不启动自建 Web 服务；运行期 pywebview 会在 `127.0.0.1:42001` 起内部本地文件服务，无需你配置，关闭应用即释放；重复启动会提示「已经在运行」并退出，见 Q17/Q19）、手动装 Python 或 uv（安装脚本会自动处理）。

**你需要**：能联网（首次安装 + 下载模型）、约 10 GB 空闲磁盘、16 GB 内存（建议）、`ffmpeg`（建议提前装）、`git`（Windows 需先装；macOS 一般已有）。

### macOS（Apple Silicon）

```bash
# 1) 进入仓库根目录（下面用 ~/MusicCover 举例，换成你的实际路径）
cd ~/MusicCover

# 2)（建议）先装 ffmpeg；没有 Homebrew 先装 Homebrew：https://brew.sh
brew install ffmpeg

# 3) 一键安装依赖（自动装 uv / Python 3.12 / 三个运行环境；可重复运行）
bash scripts/setup_macos.sh

# 4) 启动应用（也可以到 Finder 里双击 scripts/start_macos.command）
bash scripts/start_macos.command
```

首次启动后，在应用左侧进入 **「设置」** 页 → 点击 **「一键下载缺失依赖」**（UVR / RVC 预训练 / 多人声模型，共约 1.5 GB）。下载完成后即可导入歌曲开始使用。

### Windows（x64；未在本机实测，见文末说明）

```powershell
# 1) 在仓库根目录打开 PowerShell（Shift + 右键 → 在此处打开 PowerShell 窗口）
# 2)（建议）安装 ffmpeg 与 Git for Windows 后重开 PowerShell
winget install --id Gyan.FFmpeg -e
#    Git for Windows: https://git-scm.com/download/win

# 3) 一键安装（PowerShell 执行策略只对本次生效）
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1

# 4) 启动：双击 scripts\start_windows.bat，或在终端执行
scripts\start_windows.bat
```

同样，首次启动后在应用「设置」页点「一键下载缺失依赖」。

> 只处理你自己合法获得的音频素材；不要用本工具侵权或传播他人作品。
> **多人声 / 合唱分离是实验性能力**：基于 sherpa-onnx 离线说话人分离，重叠段与合唱质量有限，结果仅供辅助参考。

---

## 1. 前置条件

| 项目 | 要求 | 说明 |
|---|---|---|
| 操作系统 | **macOS 12+，Apple Silicon（arm64）**；Windows 10 1903+ / 11（x64） | Intel Mac 未验证（PyTorch 新版已不提供 Intel mac 轮子，大概率无法安装）；Linux 未验证。 |
| 磁盘空间 | 建议 **≥ 10 GB** 空闲 | 依赖环境首次约 4–6 GB，模型约 1.5 GB，训练模型目录另计（60 epochs 可能 350 MB+），项目音频/导出也会增长。 |
| 内存 | 建议 **16 GB**；8 GB 仅适合轻量分离 | 训练、RVC 转换、多人声分离更吃内存；16 GB 是开发/验证机配置。 |
| 网络 | 首次安装与首次下载模型需要联网 | 下载量：依赖数 GB + 模型约 1.5 GB。国内网络建议配置代理或镜像（见 §6）。 |
| ffmpeg | **建议提前安装**（脚本不自动安装） | 导入/裁剪/导出 mp3、RVC 预处理需要。macOS：`brew install ffmpeg`；Windows：`winget install --id Gyan.FFmpeg -e`。脚本会检测并把路径写入 `workspace/settings.json`。 |
| git | macOS：命令行工具自带；Windows：需安装 Git for Windows | 仅用于克隆 Applio（`engines/Applio`）。macOS 若缺 git：`xcode-select --install`。 |
| Python / uv | **不需要手动准备** | 安装脚本会检测 uv，没有则用官方脚本安装（`curl -LsSf https://astral.sh/uv/install.sh \| sh` / `irm https://astral.sh/uv/install.ps1 \| iex`）；Python 由 uv 准备 3.12。 |
| 浏览器 | 不需要 | 应用使用 pywebview 原生窗口；运行期 pywebview 会在 `127.0.0.1:42001` 起内部本地文件服务（仅本机、无需配置、退出即释放）。只允许单实例：再次启动会弹窗提示「已经在运行」并退出（退出码 4）；42001 被其他程序占用时会自动改用随机空闲端口（见 Q17/Q19）。 |
| Node / bun | 不需要 | `web/dist` 已构建并随仓库提供。只有开发前端时才需要。 |

**关于 Homebrew**：macOS 脚本不要求 Homebrew。只有 `ffmpeg` 推荐用 Homebrew 安装；没有 Homebrew 时也可从 <https://evermeet.cx/ffmpeg/> 下载 ffmpeg 二进制放进 `PATH`，或直接跳过（应用能启动，但导入/导出会报找不到 ffmpeg）。

**关于目标路径**：脚本对路径做了引号处理，但为避免个别第三方工具（Applio / torch / ffmpeg）对空格或非 ASCII 路径的兼容问题，建议把仓库放在简单路径下，例如 `~/MusicCover` 或 `D:\MusicCover`。

---

## 2. macOS 安装（详细）

### 2.1 获取仓库

- 用 `git clone` 或解压发布包到本地目录；下文假设路径为 `~/MusicCover`，请替换为你的实际路径。
- 如果是从浏览器下载的 ZIP，执行位和隔离属性可能丢失，见 §2.3。

### 2.2 一键安装

在仓库根目录执行：

```bash
bash scripts/setup_macos.sh
```

脚本会按顺序做这些事（编号与输出一致）：

1. **检查 uv**：优先 `UV_BIN` → `PATH` 中的 `uv` → `~/.local/bin/uv`、`~/.cargo/bin/uv`、Homebrew 路径。都没有则用官方脚本安装到 `~/.local/bin`（失败会给出 `brew install uv` 等替代方案）。Python 版本默认 3.12，由 uv 自动准备（必要时下载 CPython 3.12）。
2. **检查 ffmpeg**：找到则记录路径；找不到只警告并提示 `brew install ffmpeg`，**不会自动安装**。装好 ffmpeg 后重跑脚本即可写入设置。
3. **`engines/app-venv`**：主程序 / bridge 环境，安装 `requirements.txt`（`pywebview`、`ncmdump`、`sherpa-onnx`、`numpy`、`soundfile`、`requests`）。已就绪则跳过。
4. **`engines/uvr-venv`**：UVR 人声分离环境，安装 `requirements-uvr.txt`（`audio-separator[cpu]`，会拉取 torch/onnxruntime，首次约 1–2 GB）。已就绪则跳过。
5. **`engines/Applio`**：`git clone --depth 1 https://github.com/IAHispano/Applio.git` 到 `engines/Applio`，创建 `engines/Applio/.venv`，只安装 Applio 的 `requirements-engine.txt`（不装 Gradio 界面依赖；macOS 不需要 `brew install faiss`，`faiss-cpu` 走 wheel）。已就绪则跳过。
6. **写 `workspace/settings.json`**：写入 `uvr_python`、`rvc_dir`、`rvc_python`、`uvr_models_dir`、`rvc_models_dir`、`ffmpeg`。**已有且仍指向有效路径的旧值会保留**（方便开发机 `../envs/uvr` 布局）；失效的旧值会被清除并替换。
7. **模型**：默认不下载，只打印提示；加 `--with-models` 才调用 `scripts/download_models.py`。

常用选项（`bash scripts/setup_macos.sh --help` 可看完整帮助）：

```bash
bash scripts/setup_macos.sh --with-models     # 安装后立即下载缺失模型（约 1.5 GB，需联网）
bash scripts/setup_macos.sh --update          # 强制同步已有 venv 的依赖（默认健康则跳过）
bash scripts/setup_macos.sh --update-applio   # 对已有 engines/Applio 执行 git pull --ff-only 并同步依赖
bash scripts/setup_macos.sh --skip-engines    # 只安装/更新主程序环境与 settings（跳过 UVR + Applio）
bash scripts/setup_macos.sh --skip-app        # 跳过主程序环境
bash scripts/setup_macos.sh --skip-uvr        # 跳过 UVR 环境
bash scripts/setup_macos.sh --skip-applio     # 跳过 Applio
bash scripts/setup_macos.sh --no-uv-install   # 找不到 uv 时直接报错，不自动安装
```

**幂等性**：脚本可重复运行；健康的环境自动跳过，不会删除已有引擎、模型或用户数据。失败时以非零状态退出并给出原因与处理建议；修好网络/代理后重跑即可。

**安装耗时**：取决于网速。首次完整安装（含 torch 等）通常 10–40 分钟；`--skip-engines` 只装主程序环境通常几分钟。

### 2.3 首次执行权限与 Gatekeeper

- 脚本文件需要执行位（安装 git 仓库通常保留；ZIP 解压可能丢失）：

  ```bash
  chmod +x scripts/setup_macos.sh scripts/start_macos.command scripts/dev_run_macos.sh
  ```

  不想改权限也可以直接 `bash scripts/start_macos.command`。
- 双击 `.command` 若提示「无法打开，因为无法验证开发者」：
  1. 右键（或 Control-点击）`scripts/start_macos.command` →「打开」→ 再点「打开」；或
  2. 系统设置 → 隐私与安全性 → 底部「仍要打开」；或
  3. 终端执行 `xattr -dr com.apple.quarantine ~/MusicCover`（针对浏览器下载的 ZIP）。
- 第一次双击 `.command` 会打开「终端」窗口并启动应用；终端里会显示日志，关闭应用窗口即退出，终端窗口可一并关闭。

### 2.4 启动

```bash
# 方式 A：Finder 双击 scripts/start_macos.command
# 方式 B：终端
bash scripts/start_macos.command

# 调试（打开 webview 开发者工具与更详细日志）
bash scripts/start_macos.command --debug

# 只查看版本（不打开窗口，可用于验证运行环境）
bash scripts/start_macos.command --version
```

`start_macos.command` 会 `cd` 到仓库根目录，然后 `exec <python> backend/main.py`。Python 选择顺序（实际探测 `import webview`，选第一个可用者）：

1. 环境变量 `MUSIC_COVER_PYTHON`（手动指定解释器）
2. `engines/app-venv/bin/python`（安装脚本创建的主程序环境，**首选**）
3. `engines/uvr-venv/bin/python`（只装了 UVR 环境时的后备）
4. `.venv/bin/python`、`venv/bin/python`（手动建在仓库根的虚拟环境）
5. `../envs/uvr/bin/python`（开发机布局 fallback）

若都不可用，会提示运行 `bash scripts/setup_macos.sh` 或用 `MUSIC_COVER_PYTHON` 指定。没有 `web/dist/index.html` 时也会在启动前明确报错。

### 2.5 验证安装（可选）

```bash
# 主程序环境依赖自检
engines/app-venv/bin/python -c "import webview, ncmdump, sherpa_onnx, numpy, soundfile, requests; print('app ok')"

# UVR 环境自检（应输出 audio-separator 入口路径与 import 成功）
engines/uvr-venv/bin/audio-separator --version || true
engines/uvr-venv/bin/python -c "import audio_separator; print('uvr ok')"

# Applio（RVC）环境自检
(cd engines/Applio && .venv/bin/python core.py --help >/dev/null && echo "applio ok")

# 查看 settings 与模型缺失情况
cat workspace/settings.json
engines/app-venv/bin/python scripts/download_models.py --list
```

---

## 3. Windows 安装（详细）

> **重要说明**：Windows 脚本（`scripts/setup_windows.ps1`、`scripts/start_windows.bat`）按 Applio 官方安装方式与各依赖的 Windows 轮子编写，并做了静态审查；但**本次开发环境为 macOS，未在 Windows 实机运行验证**。首次在 Windows 使用时如遇问题，请保留终端输出反馈。脚本使用 UTF-8（`.ps1` 带 BOM，`.bat` 用 `chcp 65001`）与 CRLF 换行。

### 3.1 前置准备

1. 安装 **Git for Windows**（<https://git-scm.com/download/win>），重开 PowerShell；`git --version` 可用。
2. （建议）安装 **ffmpeg**：

   ```powershell
   winget install --id Gyan.FFmpeg -e
   ```

   重开 PowerShell 后 `ffmpeg -version` 可用。也可从 <https://www.gyan.dev/ffmpeg/builds/> 下载并把 `bin` 目录加入 `PATH`。
3. **WebView2 Runtime**：Windows 11 与较新的 Windows 10 一般已自带；若应用窗口空白或报 WebView2 缺失，安装 Microsoft Edge WebView2 Evergreen Runtime（<https://developer.microsoft.com/microsoft-edge/webview2/>）或更新 Microsoft Edge。
4. 把仓库放到简单路径（如 `D:\MusicCover`），在该目录打开 PowerShell。
5. 不需要预装 Python/uv；脚本会自动装 uv（`irm https://astral.sh/uv/install.ps1 | iex`）并用 uv 准备 Python 3.12。

### 3.2 一键安装

```powershell
# 推荐：只对本次进程绕过 PowerShell 执行策略
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1

# 可选：安装后立刻下载模型（或在应用设置页下载）
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -WithModels

# 强制同步已有环境依赖 / 更新 Applio
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -Update
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -UpdateApplio

# 跳过部分环境（排查问题用）
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -SkipEngines
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -SkipUvr
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -SkipApplio
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -SkipApp

# 查看全部选项
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -Help
```

与 macOS 一一对应，Windows 版会：

- 创建 `engines\app-venv`、`engines\uvr-venv`（含 `Scripts\audio-separator.exe`）、`engines\Applio` + `engines\Applio\.venv`；
- 检测 `ffmpeg.exe`（不自动安装）、写入 `workspace\settings.json`；
- 模型默认不下载。

**Windows 上的 Applio（RVC）后端选择**（对应 `-ApplioBackend`）：

| 取值 | 行为 |
|---|---|
| `Auto`（默认） | 检测到 `nvidia-smi` 则用 **CUDA**，否则用 **CPU**。 |
| `CUDA` | 按 Applio 官方 `run-install.bat` 的方式安装：`requirements-engine.txt` + `--extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match`；`requirements-engine.txt` 中 `sys_platform == "win32"` 的 `onnxruntime-gpu` 与 `nvidia-*` 会一并安装。需要支持 CUDA 12 的 NVIDIA 驱动；显存建议 ≥ 6 GB。 |
| `CPU` | 生成 `engines\Applio\requirements-engine-cpu.txt`：把 `onnxruntime-gpu` 换成 CPU 版 `onnxruntime`、去掉 `nvidia-*`（否则会白下数 GB CUDA 库），并用 `--extra-index-url https://download.pytorch.org/whl/cpu` 安装 CPU 版 torch。训练会明显慢于 CUDA，但分离/转换/小模型训练可用。 |

- UVR 环境在 Windows 上固定使用 `audio-separator[cpu]`（CPU 推理；稳定优先，不要求 NVIDIA）。
- **切换 CUDA / CPU**：CPU 与 CUDA 的 `torch` 版本号同为 `2.11.0`，`uv pip install` 不会自动替换已安装的同版本轮子。要切换，请先删除 `engines\Applio\.venv`，再运行 `setup_windows.ps1 -ApplioBackend CUDA`（或 `CPU`）。
- 首次安装会下载数 GB 依赖，请保持网络/代理可用。

### 3.3 启动

- 双击 `scripts\start_windows.bat`；或在仓库根执行 `scripts\start_windows.bat`。
- Python 选择顺序（与 macOS 相同，探测 `import webview`）：`MUSIC_COVER_PYTHON` → `engines\app-venv\Scripts\python.exe` → `engines\uvr-venv\Scripts\python.exe` → `.venv\Scripts\python.exe` → `venv\Scripts\python.exe` → `..\envs\uvr\Scripts\python.exe`。
- 若被 SmartScreen 拦截：点「更多信息」→「仍要运行」。若从网络下载的脚本被「标记为来自网络」：

  ```powershell
  Get-ChildItem -Recurse scripts | Unblock-File
  ```

### 3.4 手动指定运行环境（排错）

若自动定位失败，可在 PowerShell 临时指定解释器（路径按实际改）：

```powershell
$env:MUSIC_COVER_PYTHON = "D:\MusicCover\engines\app-venv\Scripts\python.exe"
scripts\start_windows.bat
```

---

## 4. 首次启动与模型一键下载

### 4.1 应用内一键下载（主路径）

1. 启动应用后，若引擎或模型缺失，页面顶部会显示引导横幅；进入左侧 **「设置」** 页。
2. 在「引擎状态 / 缺失依赖」区域点击 **「一键下载缺失依赖」**。
3. 保持应用打开、不要休眠/断网，等待进度与日志完成；下载支持多镜像自动重试，已存在的文件会跳过。
4. 下载完成后状态会刷新为就绪，回到「素材库 / 分离台」即可开始使用。

下载目标与大致体积（以实际镜像/版本为准）：

| 资源 | 位置 | 约体积 |
|---|---|---|
| UVR 分离模型：HQ3 人声/伴奏、Kim Vocal 2、Karaoke、去混响 DeEcho-DeReverb、降噪 DeNoise + 3 个索引 JSON | `workspace/models/uvr/` | 约 583 MB |
| RVC 预训练：ContentVec、RMVPE、FCPE、Swift、f0G40k、f0D40k | `engines/Applio/rvc/models/`（`embedders/`、`predictors/`、`pretraineds/hifi-gan/`） | 约 781 MB |
| 多人声 diarization：Pyannote 分割模型（tar.bz2 解压）、3D-Speaker 声纹模型 | `workspace/models/diarization/` | 约 35 MB |
| **合计** | | **约 1.5 GB** |

- 你训练/导入的 RVC 模型在 `workspace/models/rvc/<模型名>/`，与预训练资源分开。
- 若模型下载中断：重新进入设置页点击下载，或终端重跑 `scripts/download_models.py`；已有完整文件会跳过，未完成的 `.part` 会被清理后重新下载。
- 下载速度取决于镜像与网络：实测环境（经本机代理访问 `gh-proxy`/`hf-mirror`）约数百 KB/s，且不同镜像/时段波动较大；慢网下全量约 1.5 GB 可能需要十几分钟到更久。可尝试调整/关闭代理（国内镜像有时直连更快）、换网络或时段；应用内会按镜像列表逐个重试，下载期间保持应用打开，已完成的文件不会重下。

### 4.2 命令行下载（可选）

`--with-models` 或单独运行（使用主程序环境的 Python；脚本会自动跳过已就绪项）：

```bash
# macOS
engines/app-venv/bin/python scripts/download_models.py --list   # 只列出缺失项
engines/app-venv/bin/python scripts/download_models.py          # 下载缺失项
bash scripts/setup_macos.sh --with-models                       # 安装 + 下载

# Windows
engines\app-venv\Scripts\python.exe scripts\download_models.py --list
engines\app-venv\Scripts\python.exe scripts\download_models.py
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -WithModels
```

命令行下载失败（非零退出）时会列出仍缺失项；应用内设置页仍是更推荐的主路径（有进度与日志）。

### 4.3 完全离线时手动放置模型

如果目标机器不能联网，可以在联网机器上下载好文件，按上表放到相同相对路径（`workspace/models/uvr/`、`engines/Applio/rvc/models/`、`workspace/models/diarization/`）。后端下载镜像顺序为：`hf-mirror` / GitHub 代理 → 官方源；对应的文件名与 `backend/separation.py`、`backend/rvc.py`、`backend/diarization.py` 的 `deps()` 清单一致，可用 `--list` 查看每项 `id` 与 `filename`。

---

## 5. 目录结构与运行环境

安装/运行后，仓库内会出现以下内容（`engines/`、`workspace/` 均已 `.gitignore`，不会提交）：

```
music-cover/
├── scripts/
│   ├── setup_macos.sh          一键安装（macOS）
│   ├── setup_windows.ps1       一键安装（Windows，PowerShell 5.1+）
│   ├── start_macos.command     macOS 启动器（双击）
│   ├── start_windows.bat       Windows 启动器（双击）
│   ├── dev_run_macos.sh        开发机专用启动（../envs/uvr 布局）
│   ├── configure_settings.py   合并写入 workspace/settings.json
│   └── download_models.py      模型下载 CLI（等价设置页一键下载）
├── requirements.txt            主程序环境依赖
├── requirements-uvr.txt        UVR 环境依赖（audio-separator[cpu]）
├── engines/                    （本机安装，gitignore）由 setup 脚本创建
│   ├── app-venv/               主程序 / bridge：Python 3.12 + requirements.txt
│   ├── uvr-venv/               UVR：Python 3.12 + audio-separator[cpu]；bin/audio-separator
│   └── Applio/                 RVC 引擎：Applio 仓库 + .venv（requirements-engine.txt）
├── workspace/                  （用户数据，gitignore）
│   ├── settings.json           引擎路径 / ffmpeg 路径（setup 脚本写入）
│   ├── models/uvr/             UVR 模型
│   ├── models/rvc/             用户训练/导入的 RVC 模型
│   ├── models/diarization/     多人声 sherpa-onnx 模型
│   ├── projects/               项目（原始音频、stems、导出）
│   ├── exports/                混音导出
│   └── logs/ 等
└── web/dist/                   前端构建产物（已提交；应用直接加载 web/dist/index.html）
```

Windows 下对应 `engines\app-venv\Scripts\python.exe`、`engines\uvr-venv\Scripts\python.exe`、`engines\uvr-venv\Scripts\audio-separator.exe`、`engines\Applio\.venv\Scripts\python.exe`、`workspace\settings.json`。

**三个环境互相隔离，不要混装**：

| 环境 | 用途 | 依赖来源 | 关键版本（实测） |
|---|---|---|---|
| `engines/app-venv` | 桌面窗口 + bridge 主进程 | `requirements.txt` | Python 3.12、pywebview 6.2.1、sherpa-onnx 2.0.4、ncmdump 0.1.1、numpy 2.x、soundfile 0.14、requests 2.x |
| `engines/uvr-venv` | UVR 人声分离（子进程） | `requirements-uvr.txt` | Python 3.12、audio-separator 0.49.1 + torch 2.15.0（requirements-uvr.txt 锁定实测组合）、onnxruntime |
| `engines/Applio/.venv` | RVC 训练/转换（子进程 `core.py`） | Applio 仓库 `requirements-engine.txt` | Python 3.12、torch 2.11.0、faiss-cpu 1.14.3、numpy 2.4.6、transformers 等 |

- 不要把 `requirements.txt` 或 Applio 的 `requirements-engine.txt` 装进 `uvr-venv`（torch/numpy 版本会冲突）。
- macOS arm64 上 `audio-separator` **没有 `[silicon]` extra**，正确写法是 `[cpu]`；`requirements-uvr.txt` 已固定。
- `workspace/settings.json` 里的路径优先级高于自动探测：启动脚本找到运行 Python 后，应用会读取它来定位 UVR / Applio / 模型 / ffmpeg。环境变量 `MUSIC_COVER_UVR_PYTHON`、`MUSIC_COVER_RVC_DIR`、`MUSIC_COVER_UVR_MODELS`、`MUSIC_COVER_RVC_MODELS`、`MUSIC_COVER_DATA`（自定义 workspace）可用于覆盖。
- **整体搬迁仓库后**：`workspace/settings.json` 里是旧绝对路径。重新运行一次 `setup_macos.sh` / `setup_windows.ps1`（已安装的环境会被跳过，只刷新 settings），或删除 `workspace/settings.json` 让应用重新自动探测。`engines/` 与 `workspace/` 只能在同一操作系统内拷贝复用（mac 的 venv 不能拿到 Windows 用）。

---

## 6. 网络、代理、镜像与离线

### 6.1 代理（脚本自动透传）

脚本不会假设某个固定代理，但会继承当前终端的环境变量，并透传给 `uv`、`git`、`curl`、模型下载（`urllib`）：

```bash
# macOS（端口按你的代理软件改，Clash 常见 7897）
export https_proxy=http://127.0.0.1:7897
export http_proxy=http://127.0.0.1:7897
bash scripts/setup_macos.sh
```

```powershell
# Windows PowerShell
$env:HTTPS_PROXY = "http://127.0.0.1:7897"
$env:HTTP_PROXY  = "http://127.0.0.1:7897"
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
```

- 应用运行时会强制 `NO_PROXY=localhost,127.0.0.1,::1`（应用本身不用 localhost 服务，但避免本地流量走代理）。
- 代理不通时先 `curl -I https://pypi.org/simple/`（mac）或 `Invoke-WebRequest https://pypi.org/simple/`（Windows）验证；也可改用下方镜像。

### 6.2 PyPI 镜像

```bash
# macOS / Linux
export UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple
bash scripts/setup_macos.sh
# 或沿用 pip 习惯：脚本会把 PIP_INDEX_URL 映射为 UV_DEFAULT_INDEX
export PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
```

```powershell
$env:UV_DEFAULT_INDEX = "https://pypi.tuna.tsinghua.edu.cn/simple"
```

其他可选镜像：`https://mirrors.aliyun.com/pypi/simple/`、`https://pypi.org/simple`（默认）。附加源用 `UV_EXTRA_INDEX_URL` / `PIP_EXTRA_INDEX_URL`。Windows 安装 Applio 时脚本会显式追加 PyTorch 官方源（`cu128` 或 `cpu`），与 PyPI 镜像并用（`--index-strategy unsafe-best-match`）；若镜像不含某些包，请换回官方 PyPI 或配置代理。

### 6.3 uv 下载 Python 3.12 失败

uv 默认从 GitHub 下载 CPython 3.12。若 GitHub 不可达：

- 先设置代理再运行；
- 或为 uv 配置 Python 安装镜像：`export UV_PYTHON_INSTALL_MIRROR=<镜像地址>`（Windows：`$env:UV_PYTHON_INSTALL_MIRROR`）；
- 或指定本机已有 Python 3.12：`MUSIC_COVER_PYTHON_VERSION=/path/to/python3.12 bash scripts/setup_macos.sh`（Windows：`$env:MUSIC_COVER_PYTHON_VERSION="C:\Path\To\python.exe"`）。

### 6.4 Applio 克隆失败

`git clone https://github.com/IAHispano/Applio.git` 可能因网络失败。设置代理后重试，或手动克隆：

```bash
git clone --depth 1 https://github.com/IAHispano/Applio.git engines/Applio
bash scripts/setup_macos.sh     # 检测到 engines/Applio 后只建 .venv 并装依赖
```

已有 `engines/Applio` 时默认**不会**自动更新；需要更新时加 `--update-applio`（Windows：`-UpdateApplio`）。

### 6.5 模型下载镜像

模型下载由后端按 `deps()` 中列出的 URL 依次尝试：通常优先 `hf-mirror.com`、GitHub 代理（`gh-proxy.com` / `ghproxy.net`），最后回退官方 HuggingFace/GitHub。应用/命令行下载同样继承 `HTTPS_PROXY`；后端给 Applio 子进程默认设置 `HF_ENDPOINT=https://hf-mirror.com`。一般无需额外配置。

### 6.6 完全离线 / 内网环境

脚本**不内置**离线安装包；完全离线需要提前准备，按难度从低到高：

1. **同系统克隆整目录（推荐内网批量部署）**：在一台能联网的同系统机器上完整安装（含模型），把整个仓库目录（至少 `engines/`、`workspace/`、`scripts/`、`requirements*.txt`、`web/dist/`）拷贝到离线机器；路径保持一致即可直接用；路径不同则重跑一次 setup 脚本刷新 `settings.json`（或删掉 `workspace/settings.json`）。**不要跨操作系统拷贝 venv**。
2. **人工准备轮子**：在联网机器用 `pip download` / uv 缓存准备 `requirements.txt`、`requirements-uvr.txt`、Applio `requirements-engine.txt` 的 wheel，连同 Python 3.12 与 Applio 源码、模型文件带到离线机器；离线机器上先安装 uv 并准备 Python 3.12，然后设置 `UV_OFFLINE=1`、`UV_FIND_LINKS=<wheel目录>`（或 `UV_DEFAULT_INDEX` 指向内网 devpi/镜像），`MUSIC_COVER_PYTHON_VERSION` 指向已有 Python 3.12，手动放置 `engines/Applio`，再运行 setup 脚本。该路径未经本次实测，需按内网实际条件调整。
3. **仅模型离线**：依赖已装好、只是模型下载不了时，按 §4.3 手动放模型文件即可；应用内下载器会自动跳过已存在的文件。

---

## 7. 常见问题（FAQ）

### Q1. 找不到 ffmpeg / 导入或导出 mp3 报 ffmpeg 错误

安装脚本不会自动装 ffmpeg。macOS：`brew install ffmpeg`；Windows：`winget install --id Gyan.FFmpeg -e`（重开终端）。装好后：

- 重跑一次 `setup_macos.sh` / `setup_windows.ps1` 把路径写入 `workspace/settings.json`；或
- 直接在「设置」页检查 `ffmpeg` 路径，或手动编辑 `workspace/settings.json` 的 `"ffmpeg": "/usr/local/bin/ffmpeg"`（Windows 例如 `"C:\\ffmpeg\\bin\\ffmpeg.exe"`）。
- 注意：本应用没有集成 `imageio-ffmpeg` 的 Python 包自动寻址；请提供真正的 `ffmpeg` 可执行文件路径。

### Q2. 启动时提示找不到 Python / 缺少 pywebview

说明 `engines/app-venv` 未安装或安装不完整。运行 `bash scripts/setup_macos.sh`（Windows：`powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1`）。脚本可重复运行；仍失败时加 `--update` 强制同步，或删除 `engines/app-venv` 后重跑。检查：`engines/app-venv/bin/python -c "import webview"`。注意模块导入名是 `webview`，不是 `pywebview`。

### Q3. macOS 上 `audio-separator[silicon]` 报错

macOS arm64 **没有** `[silicon]` extra；正确写法是 `audio-separator[cpu]`（`requirements-uvr.txt` 已固定）。不要手动改回 `[silicon]`；需要重装时删掉 `engines/uvr-venv` 再跑 setup。

### Q4. 报错 `No module named 'audio_separator'` / UVR 不可用

- 检查 `engines/uvr-venv/bin/audio-separator` 是否存在、`engines/uvr-venv/bin/python -c "import audio_separator"` 是否成功。
- 若手动装过其他包导致环境损坏：`rm -rf engines/uvr-venv && bash scripts/setup_macos.sh`。
- 检查 `workspace/settings.json` 的 `uvr_python` 是否指向正确解释器；或删除 settings 让应用重新探测。

### Q5. macOS 报 MPS 不可用 / 推理很慢

- 本应用要求 **Apple Silicon（arm64）**。在 Rosetta 或 x86_64 Python 下 MPS 不可用；确认 `uname -m` 输出 `arm64`，且 Python 为 arm64（`engines/app-venv/bin/python -c "import platform; print(platform.machine())"`）。
- 后端启动 Applio 时已设置 `PYTORCH_ENABLE_MPS_FALLBACK=1`、`OMP_NUM_THREADS=1`、`KMP_DUPLICATE_LIB_OK=TRUE`（见 `backend/config.py`）；部分算子在 MPS 上不可用时 PyTorch 会自动回退 CPU，速度会慢一些，属正常。
- 训练/RVC 转换前关闭其他吃内存的应用；16 GB 内存更稳。

### Q6. Windows：窗口空白 / 提示 WebView2 缺失

安装 Microsoft Edge WebView2 Evergreen Runtime（<https://developer.microsoft.com/microsoft-edge/webview2/>），或更新 Microsoft Edge。pywebview 在 Windows 上还依赖 `pythonnet`（`requirements.txt` 会自动安装）；若缺失，在仓库根执行 `powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -Update`。

### Q7. Windows：PowerShell 提示「禁止运行脚本」或 `.bat` 被 SmartScreen 拦截

- 用 `powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1`（只对本次进程生效，不修改系统策略）。
- `.bat` 双击被 SmartScreen 拦截：点「更多信息」→「仍要运行」；或 `Get-ChildItem -Recurse scripts | Unblock-File`。
- 仍不行可在「Windows 安全中心 → 病毒和威胁防护 → 管理设置」中按组织策略处理（公司电脑请联系管理员）。

### Q8. Windows：CUDA 还是 CPU？训练很慢

见 §3.2 表格。`-ApplioBackend Auto` 会在检测到 `nvidia-smi` 时装 CUDA 版；纯 CPU 机器会自动走 CPU 精简依赖。CPU 训练很慢（数小时级），建议小轮数验证；UVR 分离在 Windows 上是 CPU 推理。切换后端需先删 `engines\Applio\.venv` 再重装（同版本 torch 不会被 uv 自动替换）。

### Q9. 克隆 Applio / 下载依赖 / 下载模型失败

- 先设代理（§6.1）或镜像（§6.2）再重试；脚本可重复运行，已完成步骤会跳过。
- 模型下载中断：设置页重试，或 `scripts/download_models.py`；`hf-mirror` 与 GitHub 代理都在尝试列表里，若全部失败请检查代理/DNS/磁盘。
- `ncmdump` 只有源码包，安装时需要联网获取构建依赖；完全离线时需提前准备 wheel（见 §6.6）。
- 查看磁盘：`df -h .`（Windows：`Get-PSDrive C`）。

### Q10. 提示某个引擎 `ok=false`，但目录明明存在

- 优先看 `workspace/settings.json` 是否指向旧路径（搬迁过仓库/删过环境）；重跑 setup 或删除该文件。
- 或手动检查：
  ```bash
  engines/app-venv/bin/python -c "import webview, ncmdump, sherpa_onnx, numpy, soundfile, requests"
  engines/uvr-venv/bin/python -c "import audio_separator"
  (cd engines/Applio && .venv/bin/python core.py --help)
  ```
- 环境损坏可删除对应目录后重跑 setup（模型在 `workspace/` 与 `engines/Applio/rvc/models/`，删 venv 不会删模型；但删 `engines/Applio` 会连带删掉其中已下载的 RVC 预训练，需要重新下载）。
- 开发机使用 `../envs/uvr` 等并排布局时，务必用 `bash scripts/dev_run_macos.sh` 写入 settings，或手动设置 `MUSIC_COVER_UVR_PYTHON` 等环境变量。

### Q11. 更新依赖 / 更新 Applio 后行为异常

- 依赖同步：`bash scripts/setup_macos.sh --update`（Windows：`-Update`）。
- Applio 更新：`--update-applio`（Windows：`-UpdateApplio`）；更新可能带来依赖或行为变化，属上游改动。
- 想回到干净状态：删除 `engines/app-venv`、`engines/uvr-venv`、`engines/Applio/.venv` 后重跑 setup（保留 `engines/Applio` 源码可避免重下预训练目录，除非也删了它）。

### Q12. 模型下载完了但功能仍提示缺失

- 设置页点一次刷新/重进；或 `engines/app-venv/bin/python scripts/download_models.py --list` 看还剩哪些项。
- 确认 `workspace/settings.json` 的 `uvr_models_dir`、`rvc_models_dir` 与实际存放位置一致；UVR 模型必须包含 3 个 JSON 索引文件。
- 训练/导入的 RVC 模型放在 `workspace/models/rvc/<模型名>/`，其中推理 checkpoint 命名为 `<name>_<epoch>e_<step>s.pth`（`G_`/`D_` 开头的权重不会列出）。

### Q13. 应用启动后窗口空白 / 报找不到 `web/dist/index.html`

`web/dist` 是前端构建产物，应随仓库提交。若缺失：确认仓库完整（`git status` / 重新拉取）；开发机可在 `web/` 目录执行 `bun install && bun run build` 生成。普通用户无需安装 Node。

### Q14. 多人声 / 合唱效果不理想

多人声与合唱为**实验性能力**：使用 sherpa-onnx 离线说话人分割 + 声纹聚类，重叠段与合唱分离质量有限，且需要额外下载约 35 MB 模型；缺失时应用会降级为单人声。请以实际听感为准。

### Q15. 磁盘占用大 / 想清理

- `workspace/projects/`（原始音频、stems）、`workspace/models/rvc/`（训练模型）、`workspace/exports/` 会随使用增长；训练一个 60 epochs 的模型目录可能 350 MB 以上。可在应用内删除项目/模型，或手动清理对应目录（谨慎）。
- 训练用的数据集会保留在 `workspace/datasets/<模型名>/`（便于失败重试/复用），训练结束后可手动清理不再需要的数据集。
- `workspace/logs/` 可清理；不要删 `workspace/settings.json`（除非想重置路径探测）。

### Q16. macOS 提示需要安装命令行工具 / `git` 不存在

执行 `xcode-select --install`，按提示安装 Xcode Command Line Tools 后重试。uv 安装失败时也可 `brew install uv` 作为替代。

### Q17. 应用会占用端口或需要浏览器吗？

不需要浏览器，也不需要你配置任何端口；**但运行期间应用会监听本机 `127.0.0.1:42001`**（该端口被占用时自动改用随机空闲端口）：

- 应用使用 pywebview 直接加载本地 `web/dist/index.html`。pywebview 6.2 在加载本地文件（`file://`）时，即使 `http_server=False` 也会启动一个**仅绑定 127.0.0.1 的内部本地文件/JS bridge 服务**——这是 pywebview 的实现方式，不是 FastAPI/Flask 之类的自建 Web 服务，也不对外网开放；关闭应用即释放。
- 后端启动时优先使用固定端口 **42001**（`private_mode=False` + `storage_path` 让界面状态/localStorage 跨次启动保留）；若 42001 已被其他程序占用，会自动改用随机空闲端口（`backend/main.py` 的 `_find_free_port`），此时本次运行的界面状态不沿用，但不影响功能。
- 单实例保护：`backend/main.py` 用 `workspace/.app.lock` 文件锁（进程退出自动释放）阻止重复启动；第二个实例会弹窗/打印「MusicCover Studio 已经在运行，请切换到已打开的窗口。」并以退出码 4 退出，不会发生端口冲突。
- 所有计算通过 `window.pywebview.api.*` 调用；前端预览用 Web Audio API。
- 因此正常使用时**同时只有一个实例**；相关排查见 Q19。

### Q18. Intel Mac / Linux 能用吗？

当前安装脚本与依赖版本按 **macOS Apple Silicon + Windows x64** 准备。Intel Mac 上 PyTorch 新版无可用轮子，大概率装不上；Linux 未提供脚本与验证，不建议普通用户尝试。

### Q19. 打开第二个实例报 `Address already in use` / 界面显示异常

当前主程序已内置单实例保护与端口回退，正常重复启动不会再出现 `Address already in use`：

- **再次启动应用**：会提示「MusicCover Studio 已经在运行，请切换到已打开的窗口。」（macOS 弹窗 + 终端文字；Windows 消息框 + 终端文字），退出码 4，然后自动退出。请切换到已打开的窗口；如需重启，先关闭旧窗口。（macOS 若一直不点系统弹窗，第二实例最多等待约 30 秒后自行退出；终端文字会立即打印。）
- **提示「已经在运行」但找不到窗口 / 启动异常残留**：先检查是否有残留进程并结束（会关闭所有实例，请先保存工作）：
  ```bash
  # macOS
  lsof -nP -iTCP:42001 -sTCP:LISTEN
  ps aux | grep "backend/main.py" | grep -v grep
  # 确认是 MusicCover 的残留进程后可结束它，再重新启动
  ```
  ```powershell
  # Windows
  Get-NetTCPConnection -LocalPort 42001 -ErrorAction SilentlyContinue
  Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*backend\main.py*" }
  ```
  文件锁在进程退出时由操作系统自动释放；即使 `workspace/.app.lock` 残留，也不会阻止下次启动。
- **42001 被其他程序占用**：应用会自动改用随机空闲端口继续运行（见 Q17），无需手动处理；只是该次运行的界面状态（如上次所在页签）可能不保留。
- **不要用 `pkill -f backend/main.py` 误伤其他项目**：该命令会结束所有匹配进程；执行前先用上面的 `ps`/`Get-CimInstance` 确认。
- **若确实看到 `Address already in use` 且应用无法打开**：说明 42001 与随机端口都被占用或系统端口异常；先 `lsof -nP -iTCP:42001 -sTCP:LISTEN` 查看占用者，结束冲突程序或重启电脑后重试。

---

## 8. 卸载 / 重置

- **重置运行环境（不删数据）**：删除 `engines/app-venv`、`engines/uvr-venv`、`engines/Applio/.venv`（或整个 `engines/`），重跑 setup。注意删除 `engines/Applio` 会一并删掉 `engines/Applio/rvc/models` 里的 RVC 预训练（可重新下载）。
- **重置路径/设置**：删除 `workspace/settings.json`（应用会重新自动探测；开发机请重跑 `dev_run_macos.sh`）。
- **完全卸载**：删除整个仓库目录即可；uv 本体如不再需要可另行卸载（macOS 官方安装脚本安装的 uv 在 `~/.local/bin`；Windows 在 `%USERPROFILE%\.local\bin`）。
- **保留数据重装**：只删 `engines/`，保留 `workspace/`（项目、模型、设置）；重装后若路径未变可直接复用，路径变了则重跑 setup 刷新 settings。升级前建议备份 `workspace/`。

---

## 9. 开发机运行（并排布局）

本仓库在开发机上与已有工具链并排，不需要把 `engines/` 复制进来：

```
<parent>/
├── envs/uvr/bin/python       已装 audio-separator + pywebview 等
├── rvc/Applio/               Applio（RVC）
├── models/uvr/               UVR 模型
├── models/rvc/               用户 RVC 模型（如 test01）
└── music-cover/              本仓库
```

```bash
bash scripts/dev_run_macos.sh          # 用 ../envs/uvr/bin/python 启动，并写 workspace/settings.json
bash scripts/dev_run_macos.sh --debug  # 透传参数给 backend/main.py
```

- 脚本从仓库位置推导 `../envs/uvr`、`../rvc/Applio`、`../models/uvr`、`../models/rvc`，**不写死 `/Users/music/tool`**；可用 `MUSIC_COVER_DEV_PYTHON`、`MUSIC_COVER_RVC_DIR`、`MUSIC_COVER_UVR_MODELS`、`MUSIC_COVER_RVC_MODELS`、`FFMPEG_BIN` 覆盖。
- 写入的 `workspace/settings.json` 已 gitignore，不会提交；`dev_run_macos.sh` 使用 `--overwrite` 固定指向开发机布局。普通用户不要用该脚本，请用 `setup_macos.sh` + `start_macos.command`。
- 若开发机也已通过 `setup_macos.sh` 建了 `engines/app-venv`，`start_macos.command` 会优先用 app-venv；`dev_run_macos.sh` 始终用 `../envs/uvr` 的 Python。

---

## 10. 已验证 / 未验证与限制

**本次（2026-12-27）在 macOS 开发机上的实际验证**（Apple Silicon arm64，macOS 27.4，系统 bash 3.2.57 与 Homebrew bash 5 均验证；uv 0.13.14，Python 3.12.16，ffmpeg 9.0.2）：

- `scripts/setup_macos.sh --skip-engines` 在 `/bin/bash`（系统自带 bash 3.2）下实跑：全新创建 `engines/app-venv` 并安装 `requirements.txt`（24 包：pywebview 6.2.1、sherpa-onnx 2.0.4、ncmdump 0.1.1、numpy 2.5.5、soundfile 0.14.0、requests 2.34.2 等），写入/保留 `workspace/settings.json`；重复运行验证幂等（跳过已有环境、退出码 0）。
- uv 自动安装分支实测（隔离 `HOME` + 精简 `PATH` + `UV_NO_MODIFY_PATH=1`）：脚本通过官方脚本安装 uv 0.14.0 到临时 `~/.local/bin` 并继续完成后续步骤，退出码 0。
- `--update`（强制同步 app-venv 依赖）、`--with-models`（调用 `download_models.py`，当前模型均已就绪 → 正常退出 0）、`--skip-app` / `--skip-engines`、`--help`、未知参数（退出码 2）均实测。
- 已有引擎复用路径：用 APFS clone 在临时仓库副本中放入已有 UVR/Applio/app-venv 环境，实跑完整 setup：识别三者「已就绪」→ 全部跳过、不重装、不删除；settings 正确写入临时 workspace；退出码 0。
- `scripts/start_macos.command`、`scripts/dev_run_macos.sh` 实跑：`--version` 验证 Python 定位顺序（app-venv 优先；临时移走 app-venv 后 fallback 到 `../envs/uvr/bin/python`；空仓库给出提示并退出码 2）；`web/dist` 缺失时明确报错；启动参数透传；两者分别用 `--test-js` 做窗口冒烟（`web/dist` 就绪后）：均加载成功，窗口标题「素材库 · MusicCover Studio」、页面 ready、bridge API 可枚举（17 个方法）、退出码 0，退出后 `127.0.0.1:42001` 端口释放。
- 与 `backend/main.py` 新增的单实例/端口回退逻辑联调：先启动一个实例，再启动第二个 → 输出「MusicCover Studio 已经在运行…」并退出码 4（测试时通过 PATH 隐藏 `osascript` 以避免弹出系统对话框；正常双击会同时弹窗提示），第一个实例不受影响；用占位监听占用 42001 后启动应用 → 自动回退随机端口，页面与 bridge 正常（退出码 0）。此前未加保护时，双实例曾复现 `Address already in use`（已由 lead 修复）。
- `scripts/configure_settings.py`、`scripts/download_models.py --list`（含从仓库外目录运行）实跑；`requirements.txt` 与 `requirements-uvr.txt` 用 `uv pip install --dry-run` 验证可解析：前者与已装版本一致，后者锁定为实测组合 `audio-separator==0.49.1` + `torch==2.15.0`（未锁定时当前会解析到 0.49.2 + 2.16.0，故已锁定）；`[cpu]` extra 与已装 `audio-separator 0.49.1` / `audio-separator` 控制台脚本已核对；Applio `requirements-engine.txt` 与现有 `.venv` 的 import、`core.py --help` 已核对。
- **未在本次全量重装**：UVR 与 Applio 的**全新**下载安装（本机到 PyPI 速度约 50–300 KB/s，torch 等约数 GB，未做全量重装）；脚本的 UVR/Applio 安装分支依据 Applio 官方安装脚本、PyPI 元数据与现有环境核对，并用「已有环境」路径验证了跳过/校验逻辑。首次在干净机器上跑完整安装时如遇依赖版本变化，请反馈。
- **`--with-models` 真实下载**：在空 workspace 上实跑已确认会调用 `download_models.py`、按镜像拉取模型、显示进度并写入 `.part`（首项 UVR HQ3 约 64 MB 完整下载、Kim 下载至约 14.5 MB，约 4 分钟后为节省验证时间主动中止并清理临时目录，未等全量约 1.5 GB 完成）。下载器本身（多镜像重试、解压、跳过已完成项）由后端实现与测试负责；慢网下请预留时间或改在应用设置页重试。
- **Windows 完全未实机运行**（仅静态审查 + 元数据核对，如 `faiss-cpu` 有 win_amd64 cp312 轮子、`torch`/`sherpa-onnx`/`soundfile` 有 Windows 轮子、`pythonnet` 支持 cp312、Applio 官方 `run-install.bat` 使用 cu128 源）；`setup_windows.ps1` 已用 PowerShell 7.7.1 的 AST 解析器通过语法检查、`-Help` 可正常输出，CPU 模式的 `requirements-engine-cpu.txt` 生成逻辑已用真实 `requirements-engine.txt` 验证（`onnxruntime-gpu`→`onnxruntime`、去掉 `nvidia-*`、其余行保留、无 BOM）；`start_windows.bat` 仅逐行静态审查。Windows 上的实际安装/启动请以实机输出为准。

**已知限制**：

- 多人声 / 合唱分离为实验性能力（见 Q14）；分离质量受模型与素材影响。
- 首次安装依赖与模型体积大，需要稳定网络与 ≥10 GB 磁盘；安装脚本不提供断点续传（已存在的完整文件会跳过，未完成 `.part` 会重下）。
- 不提供 Windows 离线安装包；内网离线部署请参考 §6.6。
- 仅处理你有权使用的素材；请遵守所在地区法律与平台条款。
- 更详细的功能说明见 [README.md](../README.md)、[docs/QUICKSTART.md](QUICKSTART.md)、[docs/CONTRACT.md](CONTRACT.md)。
