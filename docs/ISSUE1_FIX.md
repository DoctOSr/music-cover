# Issue #1 技术修复记录：RVC 预训练资源缺失（下载重试/续传 + 国内镜像 + swift 可选）

> v0.2.3 本地候选（**未发布**；本轮不 push/tag/Release/gh）。契约见 `docs/CONTRACT_V2.md` §10；本文只记录**后端实现与验证**（Electron/安装脚本/前端按钮/文档由对应 owner 负责）。

## 1. 根因（issue #1，v0.2.1 macOS）

| # | 根因 | 修复 owner |
|---|---|---|
| ① | Electron `run_setup` 只装 Python/UVR/Applio/FFmpeg，**不下载**约 1.5 GB 模型资源 | Electron/脚本（task-47/50） |
| ② | RVC 预训练大文件走 HuggingFace Xet（`hf-mirror` 302 → `cas-bridge.xethub.hf.co`），国内易失败 | **本任务**：ModelScope 回退 + 重试/续传 |
| ③ | 失败后仅底部「缺失依赖」可重试，提示框无直接下载入口 | 前端/Electron（task-50） |
| ④ | 可选 `swift.onnx` 混在必需下载中，失败拖垮整批（应用未使用 swift） | **本任务**：标 optional，不参与必需下载/失败清单 |

## 2. 后端改动

### 2.1 `backend/downloads.py`

**`_download_to(url, dest, job, label, size_hint=0, *, retries=3, timeout=60.0, backoff=(0.5, 1.0, 2.0)) -> bool`**

- **重试**：默认首次 + 3 次重试（4 次尝试），退避 **0.5 / 1.0 / 2.0 s**，每次 socket 超时 **60 s**；HTTP 错误、断连、超时、Content-Length/大小不符均重试；`download_missing` 对备用 URL 传更小预算（见 2.2）。
- **断点续传**：`<dest>.part` + 元数据 sidecar `<dest>.part.json`（`{"url", "total"}`）。
  - 仅**同一 URL** 续传：发 `Range: bytes=<已有字节>-`；`206` → 校验 `Content-Range` 起始/总长后**追加**；`200`（服务端忽略 Range）→ **覆盖**重写并记日志「服务端忽略 Range，重新完整下载」。
  - 跨 URL / 无元数据的旧 `.part` 一律**丢弃后重下**（关键：ModelScope contentvec 189 MB 与官方 378 MB 文件字节不同，绝不能拼接）。
  - 失败保留有效前缀 `.part` + meta 供下次续传（日志「已保留断点 x MB」）；成功 `os.replace` 原子落盘并清理 `.part`/meta（日志「下载完成 …（来源：…，已续传）」）。
  - `416`（Range 不可满足/偏移超出）→ 丢弃断点并重试全新下载。
- **校验**：`Content-Length` 与实际收到字节数一致；最终文件大小等于 `Content-Range`/`Content-Length` 总长；空结果失败。
- **日志**：每次失败写明 `下载失败 <label>（来源：<source>，第 i/N 次）：原因；URL；已保留断点 x MB`；重试 `重试 <label>（i/N，x.xs 后，来源：…）`；来源文案 `hf-mirror 国内镜像` / `ModelScope 国内镜像` / `HuggingFace 官方`。
- 签名向后兼容（原 4–5 个位置参数不变）；`size_hint` 保留。

**`download_missing(job)`**

- `deps()` 中 `optional: True` 的条目**跳过**（日志 `跳过可选资源：…（不影响必需功能，可忽略）`），不进入 `done` / `failed`；全部必需项就绪时直接返回 `[]`（仅剩可选时日志 `所有必需依赖均已就绪（可选资源未安装，不影响使用）`，不报错）。
- 每个必需项按 `urls` 顺序尝试**全部 URL**；每 URL 尝试预算：**hf-mirror 1 次（不重试，失败即回退）**，ModelScope / HuggingFace 各 **2 次（1 次重试）**；日志 `尝试 <label> ← <来源>：<url>（最多 n 次）`、成功 `完成: <label>（来源：<来源>）`。
- 某项全部失败→记录 `失败: <label>（所有来源均失败）`，**继续其余项**；结束后若有失败：`RuntimeError("以下依赖下载失败，请检查网络或代理后重试：" + "、".join(failed))`。
- 返回已下载 `id` 列表；`download_deps_task` 返回 `{"downloaded": [...]}`，`finally invalidate_cache()`（随后 `get_state`/CLI 重新检测）。

**`engine_status()`**：`rvc.pretraineds` 仍保留全部键（含 `swift`）；只有**必需项**缺失才提示「RVC 预训练资源不完整」（仅缺 swift 时 `message=""`、`ok=true`）。`RVC_PRETRAINED` 字典保留 swift；新增 `RVC_OPTIONAL_PRETRAINED = {"swift"}`。

### 2.2 `backend/rvc.py`

`RVC_PRETRAINED_FILES` 中 `rvc.swift` 标 `"optional": True`；`deps()` **跳过 optional**，每项返回：

`id, label, module="rvc", filename=<rel>, dest=<绝对路径>, urls=[hf-mirror, ModelScope, huggingface], sources=["hf-mirror","modelscope","huggingface"], kind="file", size_mb, [mirror_note]`

- **URL 顺序（最终）**：**hf-mirror → ModelScope → HuggingFace**（hf-mirror 仅 1 次尝试即回退；ModelScope/HF 各最多 2 次）。
- `size_mb` 沿用原估算（361/1/173/41/70/136）；contentvec 镜像实际约 189 MB（字段/日志/文档已注明）。
- 已有非空文件跳过；空文件仍算缺失；`<rvc_dir>/rvc/models` 不存在时 `deps()` 仍返回 `[]`（原行为）。

| dep id | dest（`<rvc_dir>/rvc/models/` 下） | 估算 | ModelScope URL | 镜像校验 |
|---|---|---|---|---|
| `rvc.contentvec.bin` | `embedders/contentvec/pytorch_model.bin` | 361 MB | `https://www.modelscope.cn/models/baicai1145/usvc-pretrained/resolve/master/contentvec/pytorch_model.bin` | 189,206,647 B；SHA `ffb0dc37…`（≠官方 `d8dd400e…`）；**HubertModel 固定输入输出 maxdiff=0.0**；config 同 SHA |
| `rvc.contentvec.config` | `embedders/contentvec/config.json` | 1 MB | `…/baicai1145/usvc-pretrained/resolve/master/contentvec/config.json` | SHA `2ddde063b795d38d9051a7215a092fecf4cfe148b54251e38de51d88d356898b`（与官方逐位一致） |
| `rvc.rmvpe` | `predictors/rmvpe.pt` | 173 MB | `https://www.modelscope.cn/models/rookie6667/RVC-BaseModels/resolve/master/rmvpe/rmvpe.pt` | SHA `6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193`（逐位一致） |
| `rvc.fcpe` | `predictors/fcpe.pt` | 41 MB | `https://www.modelscope.cn/models/licyks/rvc-model/resolve/master/fcpe/fcpe_c_v001.pt` | SHA `b9aeaeb6…`（官方 `8544427e…`）；**torchfcpe 可加载+推理**（220 Hz 正弦 → 中位 f0 219.97 Hz，201/201 voiced）；非逐位一致，**仅最后回退**并注明 |
| `rvc.f0G40k` | `pretraineds/hifi-gan/f0G40k.pth` | 70 MB | `…/rookie6667/RVC-BaseModels/resolve/master/pretrained_v2/f0G40k.pth` | SHA `3b2c44035e782c4b14ddc0bede9e2f4a724d025cd073f736d4f43708453adfcb`（逐位一致） |
| `rvc.f0D40k` | `pretraineds/hifi-gan/f0D40k.pth` | 136 MB | `…/rookie6667/RVC-BaseModels/resolve/master/pretrained_v2/f0D40k.pth` | SHA `6b6ab091e70801b28e3f41f335f2fc5f3f35c75b39ae2628d419644ec2b0fa09`（逐位一致） |
| `rvc.swift`（optional） | `predictors/swift.onnx` | 1 MB | —（不下载） | 仅保留状态/`RVC_PRETRAINED`；不进 `deps()`/下载/失败清单 |

`mirror_note`：contentvec（189 MB/输出逐值一致/config 同 SHA）、fcpe（torchfcpe 兼容/非逐位/仅最后回退）、rmvpe/f0（SHA 与官方逐位一致）、swift（可选）各一条，随 dep 返回。

## 3. 测试与验证证据（2026-12-29）

- **新增 `tests/test_downloads_v023.py`：14/14 PASS，4.18 s**（`/tmp/test_downloads_v023.log`；命令：`/Users/music/tool/envs/uvr/bin/python tests/test_downloads_v023.py -v`，自包含本地 `ThreadingHTTPServer`，不依赖 QA harness/真实网络）：
  - `_download_to`：首次断连→重试成功（4 次尝试/3 次重试默认、退避 0.5/1/2）；Range 206 续传追加（`.part`+meta 保留→`bytes=300000-`→完整）；服务端忽略 Range（200 覆盖不重复拼接）；Content-Length 不符→失败保留 `.part`→416 丢弃→全新下载恢复；全失败返回 False（3 次、无 dest、日志）；`.part` 跨轮增长并续传；跨 URL `.part` 不拼接（189MB/378MB 场景）；无 meta 旧 `.part` 丢弃。
  - `download_missing`：URL 顺序 hf-mirror→ModelScope→HF、每 URL 预算（0/1/1 retries）、来源日志；某必需项失败不阻断其余并汇总报错；`optional` 跳过不入 done/failed；仅剩 optional 不报错；`download_deps_task` 返回 `{"downloaded":[...]}` 并清 probe cache。
  - `rvc.deps()`：6 项固定顺序、无 swift、URL 精确值/顺序、`sources`/`mirror_note`、existing/empty 文件处理；`RVC_PRETRAINED` 与 engine `pretraineds` 保留 swift；仅缺 swift 不报 engine 不完整、缺必需项才报并列出对应 dep。
- **既有测试**：
  - `tests/test_rvc.py::test_08`：PASS 4.92 s（已同步：缺失数 7→**6**、swift 不在 deps、每项 3 URL + sources + mirror_note；`/tmp/rvc_v023_t48_t08.log`）。
  - `tests/test_state.py`：**5/5 PASS**（`RVC_PRE` 仍含 swift、本机 deps 空；`/tmp/rvc_v023_t48_state.log`）。
  - `tests/test_scripts.py`：**9/9 PASS**（`/tmp/rvc_v023_t48_scripts.log`）。
  - `tests/test_packaging.py`：11/13 PASS；2 个 ERROR 为 `release/MusicCover Studio-0.2.3-arm64.dmg` 与 `release/mac-arm64/...app` **尚未构建**（环境缺产物，与本次改动无关）；静态/CI/setup 检查全过（`/tmp/rvc_v023_t48_pack.log`）。
  - CLI `scripts/download_models.py --list`（真实工作区）：**0 缺失**（`所有模型依赖均已就绪，无需下载。`）。
- **真实缺 1 项小文件链路**（备份→移走 `embedders/contentvec/config.json`→CLI 下载→校验→原样恢复）：
  - `--list` 报 1 项 `rvc.contentvec.config`；`scripts/download_models.py` **1 s 完成**（经代理，来源 `hf-mirror 国内镜像`，日志 `尝试 … ← hf-mirror 国内镜像（最多 1 次）` → `下载完成…（来源：hf-mirror 国内镜像）`）；下载文件 SHA=`2ddde063…`、与备份逐字节一致；日志 `/tmp/ms_test/real_download_config.log`。已恢复原文件（校验后仍为同 SHA）。
  - ModelScope config 真实直连下载（不走代理）：`ok=True, 0.4 s`，SHA 同 `2ddde063…`（`/tmp/ms_test/verify_v023.json` → `modelscope_config_real_download`）。
- **镜像证据**（保留于 `/tmp/ms_test/`）：`verify_v023.json`（含各文件 local vs ModelScope SHA/size、contentvec config JSON 相等、contentvec HubertModel 输出 maxdiff=0.0、fcpe 加载+推理 219.97 Hz、ModelScope config 直连下载）；样本 `rmvpe.pt`、`f0G40k.pth`、`f0D40k.pth`、`cv_ms/`、`fcpe_v001.pt`。
  - 逐位一致：rmvpe / f0G40k / f0D40k / contentvec config；**输出等价**：contentvec bin（maxdiff 0.0）；**兼容非逐位**：fcpe（仅最后回退）。

## 4. 边界与未纳入本任务

- 仅改后端；Electron `run_setup --with-models`、setup 脚本非致命模型下载、提示框「一键下载」按钮、`docs/INSTALL.md`/README/QUICKSTART 等由对应 owner 处理（见 CONTRACT_V2 §10.1/10.2/10.4）。
- `hf-mirror` 首次尝试仍可能有最长 60 s 超时（Xet 卡住场景）；已通过「hf-mirror 1 次 + ModelScope 回退」降低代价；未做 HEAD 探测（避免额外请求/兼容问题）。
- contentvec 镜像文件（189 MB）与官方（378 MB）**非逐位一致**但 `HubertModel` 输出逐值一致；因此 `.part` 严格按 URL 元数据隔离，禁止跨源拼接。
- fcpe 镜像为 torchfcpe 兼容文件，**非 Applio 同名文件逐位一致**，仅作最后回退；若严格审计可只用 HF 源（可通过 `deps()` 的 `sources` 过滤）。
- `size_mb` 为估算值，contentvec 镜像实际更小（189 MB vs 估算 361 MB）。
- 未 push/tag/Release/gh；未改 RVC 推理/转换逻辑。
