# 专辑封面（内嵌封面提取）实现记录 — v0.2.4 本地候选（未发布）

> 契约：`docs/CONTRACT_V2.md` §11.1。范围：**仅内嵌封面**（不联网抓取、不扫描同目录图片）；取不到就不展示。
> 本文记录后端实现口径、边界与验证证据，供 REVIEW/QA/PM 引用。**v0.2.4 为本地候选，未 push/tag/Release**。

## 1. 文件与职责

| 文件 | 变更 |
|---|---|
| `backend/covers.py`（新） | 纯 Python 内嵌封面解析（MP3 ID3v2 / FLAC PICTURE / M4A·MP4 covr）、magic 与 8 MiB 校验、可选 ffmpeg 回退、原子落盘、安全读取与 data URL 生成 |
| `backend/separation.py` | `_import_one` 在 probe 之后、`store.save_project` 之前调用 `covers.save_cover(pdir, audio_path)`；成功写 `project.source.cover = "cover.<ext>"` 并 log `[导入] 已提取专辑封面`；失败/无封面静默忽略 |
| `backend/bridge.py` | `Api.project_cover(project_id)` → `{data_url, mime, size}`（永不抛错） |
| `backend/rpc_server.py` | `ALLOWED_METHODS` 增加 `project_cover` |
| `electron/preload.js` / `electron/main.js` | `BACKEND_METHODS` 增加 `project_cover`（否则 IPC 不可调用；与 RPC 白名单保持同步） |
| `tests/test_covers_v024.py`（新） | 11 项：解析/边界/安全/落盘/导入/真实 NCM/回滚/RPC/allowlist |
| `docs/COVER_IMPL.md`（新） | 本记录 |

前端（`bridge.ts`、`ProjectDetailPage`、`mock`）由 frontend 的 T59 负责；`bridge.ts` 调用 `project_cover`。

## 2. 提取口径（`backend/covers.py`）

### 2.1 支持的容器

| 格式 | 解析 | 备注 |
|---|---|---|
| MP3 | ID3v2.2 `PIC`（3 字节帧头/3 字节大小）、ID3v2.3 `APIC`（4 字节大小）、ID3v2.4 `APIC`（syncsafe 大小） | 支持 ISO-8859-1 / UTF-16(BOM) / UTF-16BE / UTF-8 描述终止；处理 tag 级 unsynchronisation 与扩展头；忽略 mime 声明，按 magic 判定 |
| FLAC | 原生 `PICTURE` 元数据块（type 6） | 逐块读取元数据（不读音频数据）；处理多 PICTURE |
| M4A/MP4 | `moov/udta/meta/ilst/covr/data`（递归 atom 遍历；`meta` 跳过 4 字节 FullBox 头；支持 64-bit atom size；`data` 跳过 4 字节类型 + 4 字节 locale） | 只读取 `moov`（上限 64 MiB）；`covr` 内多 `data` 取第一个有效图 |
| NCM | 无 NCM 专用解析：`ncm.decrypt` 解密为 `original/<name>.mp3|flac` 后对**解密后文件**走同一提取器（ncmdump 会把内嵌 APIC 一并写入） | 实测真实样本：心安之地 → JPEG APIC 262,429 B；庐州月 → 无封面 |
| 其它（wav/ogg 等） | 纯解析返回 None；若系统 ffmpeg 可解析出 attached pic 才回退取得 | 通常无内嵌封面 → 不展示 |

### 2.2 选择与校验

- **front cover 优先**：收集容器内全部图片 `(picture_type, bytes)`，按 `type == 3（front cover）优先`、同优先级按文件内顺序排序；逐个校验，返回第一个合法图。因此：
  - 非 front 图在前、front 图在后 → 选 front；
  - front 图为不支持的格式/坏 magic/超限 → **回退**到下一个合法图；
  - 全部无效 → `None`。
  - M4A `covr` 无 picture type 概念：按 `data` 顺序取第一个合法图。
- **magic 校验**：JPEG `FF D8 FF`、PNG `89 50 4E 47 0D 0A 1A 0A`、WebP `RIFF....WEBP`；GIF/BMP/文本等一律拒绝。
- **上限**：`MAX_COVER_BYTES = 8 * 1024 * 1024`（**8 MiB = 8,388,608 字节**；`len == MAX` 允许，`len > MAX` 拒绝）。
- **字节原样保留**：纯解析直接返回嵌入的图片字节，**不转码、不缩放、不重编码**；ffmpeg 回退使用 `-c:v copy` 拷贝原始流。测试断言 `cover.<ext>` 字节 == 嵌入图片字节。
- **损坏/伪造**：截断 ID3 帧、截断 FLAC PICTURE、截断/伪造 MP4 atom、GIF/BMP 冒充、空文件、目录/缺失路径 → 全部返回 `None`，不抛异常。
- **解析上限**：ID3 tag ≤ 16 MiB、FLAC 单块 ≤ 16 MiB、MP4 `moov` ≤ 64 MiB、atom 递归深度 ≤ 8，避免畸形文件导致无界开销。

### 2.3 可选 ffmpeg 回退

- 仅当**纯解析返回 None** 且 `media._resolve_ffmpeg()` 可解析时尝试：`ffmpeg -v error -nostdin -i <file> -an -map 0:v:0 -c:v copy -f image2pipe pipe:1`，超时 20 s；失败/超时/空输出/超限/坏 magic 一律忽略。
- 测试验证：强制纯解析失败时，对带封面 mp3 回退结果与嵌入字节相同；对无封面 wav 回退返回 None。

### 2.4 公共 API

```python
MAX_COVER_BYTES = 8 * 1024 * 1024
detect_image(data) -> (ext, mime) | None                 # jpg/png/webp
extract_cover(path, *, use_ffmpeg=True) -> (bytes, mime) | None   # 永不抛错；字节原样
save_cover(project_dir, audio_path) -> "cover.<ext>" | None       # 原子写；无封面不写文件
cover_payload(project_dir, rel) -> {"data_url": str|None, "mime": str, "size": int}
project_cover_payload(project) -> 同上（只认 project["source"]["cover"]）
```

## 3. 存储与导入流程

- **路径**：`workspace/projects/<pid>/cover.<jpg|png|webp>`（项目根，不进 `original/`、`stems/`）；`project.source.cover = "cover.jpg"`（相对项目目录的纯文件名；**仅在成功时写入该键**，无封面时 `source` 中**没有** `cover` 键，不是 `null`）。
- **原子写**：先写 `pdir/.cover.<pid>.<tid>.tmp` → `os.replace` 到 `cover.<ext>`；成功后删除其它扩展名的旧 `cover.*` 兄弟；异常时清理 tmp。`save_cover` 永不抛错（`None`）。
- **`_import_one` 顺序**：解密/复制 → `media.probe`（时长 > 0 校验）→ `covers.save_cover(pdir, audio_path)` → 组装 project（成功时加 `source.cover`）→ `store.save_project` → log `[导入] 已提取专辑封面` → 完成日志。
  - 无封面/提取失败：不写字段、不写文件、不报错、不打印封面日志；导入照常成功。
  - **回滚**：`_import_one` 的 `except` 仍 `shutil.rmtree(pdir)`；cover/tmp 位于 pdir 内随目录删除。测试通过 monkeypatch `store.save_project` 抛错验证：失败后无新项目目录、无 cover/tmp 残留、未打印封面成功日志。
  - 每次导入生成新 `pid`（不存在“同名替换”问题）；NCM 导入（`ncm.decrypt` 到 `original/`）与普通导入走同一封面步骤。
  - 旧项目（`source` 无 `cover` 字段）：不补字段、不显示；即使目录里有遗留 `cover.jpg`，`project_cover` 也不返回（以字段为准）。

## 4. `project_cover` API 与安全

`bridge.Api.project_cover(project_id)`（RPC 方法名 `project_cover`，已加入 `backend/rpc_server.py::ALLOWED_METHODS` 与 `electron/{preload,main}.js` 的 `BACKEND_METHODS`）：

- 成功：`{"data_url": "data:image/<jpeg|png|webp>;base64,...", "mime": "image/...", "size": <bytes>}`。
- **任何失败/无封面/项目不存在/无效 id/读取错误**：`{"data_url": None, "mime": "", "size": 0}`，**永不抛错**（前端可静默隐藏）。
- 校验链：
  1. `store.get_project(project_id)` 存在（无效 id/不存在 → 空 payload）；
  2. 只读 `project["source"]["cover"]`；必须是纯文件名且匹配 `^cover\.(jpg|jpeg|png|webp)$`（拒绝 `/`、`..`、绝对路径、其它名字）；
  3. `(pdir / rel).resolve().parent == pdir.resolve()`（拒绝 symlink 逃逸）；
  4. 文件存在、`0 < size <= 8 MiB`；
  5. 读取后再次校验 `len <= 8 MiB`、magic（JPEG/PNG/WebP），且**扩展名与内容 mime 一致**（PNG 字节放 `cover.jpg` → 拒绝）；
  6. base64 data URL；`size` 为字节数。
- **按需加载**：`get_state` / `get_project` 只含 `source.cover` 文件名，不含 base64/data URL（测试断言 JSON 无 `data:image`/`base64`/图片前 64 字节的 base64）。
- 删除项目（`delete_project`）与 `cleanup_tool_projects` 删除整个项目目录 → cover 一并清理；删除后 `project_cover` 返回空 payload。
- RPC：实测经 stdio JSON-RPC `project_cover` 与 `Api.project_cover` 返回一致；无效 id 返回空 payload；`get_state`/`get_project` 经 RPC 无 base64。

## 5. 实测证据（v0.2.4 本地候选）

- `tests/test_covers_v024.py`：**11/11 OK，4.2 s**（`/tmp/covers-v024b.log`，QA root `/tmp/music-cover-qa-v024b`）：
  - 解析：ID3v2.2 PIC / v2.3 APIC / v2.4 syncsafe + UTF-16 desc；front type 3 优先（type 0 在前仍选 type 3；front 为 GIF 时回退 type 4）；WebP APIC；FLAC PICTURE type 3 优先 / 多图 / 截断回退；MP4 covr（JPEG/PNG、64-bit moov、多 data、伪造/GIF/截断拒绝）；ffmpeg 夹具 mp3(JPEG 3515B)/flac(PNG 867B)/m4a(JPEG 3515B) **字节逐位等于嵌入图**；无封面 mp3/m4a/wav → None；ffmpeg 回退同字节。
  - 边界/安全：8 MiB 整允许 / +1 拒绝（APIC 与 cover 文件均测）；GIF/BMP/坏 magic/空文件/截断/目录/缺失 → None；`cover_payload` 拒绝 `../`、绝对路径、子目录、`cover.gif`、symlink 逃逸、扩展名/内容不一致、8 MiB+1；文件缺失/旧项目/无效项目 id → 空 payload。
  - 导入：mp3/flac/m4a → `source.cover`、`cover.<ext>` 字节一致、唯一 cover 文件、不在 original/stems、`[导入] 已提取专辑封面` 日志、`project_cover` data_url 解码一致、`get_state`/`get_project` 无 base64；无封面 3 类 → 无 `cover` 键、无文件、无日志、空 payload；旧项目（磁盘有 cover 但字段缺失）→ 空 payload；无效/恶意 `source.cover` → 空 payload；坏 magic/空/冒充/超限/symlink/缺失 cover 文件 → 空 payload，恢复后可正常返回；`delete_project` 清目录与 cover；`_import_one` 失败回滚无残留。
  - **真实 NCM**：`许嵩 - 心安之地.ncm` → 导入成功、`cover.jpg` 262,429 B == 解密 mp3 APIC（JPEG）、`project_cover` 解码一致；`许嵩 - 庐州月.ncm` → 无封面、无键/无文件/空 payload，两条均导入成功。
  - RPC/白名单：`project_cover` 经 JSON-RPC 可调用且 == Api；`rpc_server.ALLOWED_METHODS`、`electron/preload.js`、`electron/main.js` 均包含 `project_cover`。
- 回归：`tests/test_pipeline.py --skip-uvr` **191 passed / 7 skipped / 0 failed**（7.3 s）；`test_v02_backend` 导入相关子集（01/02/03/07）**4/4 OK**（23.2 s）；旧 13 项 `test_mixer`、10 段 EQ、de_muffle 不受影响（未改相关代码）。

### 5.1 QA 独立验收（T60，v0.2.4 本地候选；未发布）

- QA 复跑 `tests/test_covers_v024.py`：**11/11 OK（4.304 s）**；QA 独立 `tests/test_covers_indep_qa.py`：**7/7 OK（4.170 s）**——自建夹具（PIL+ffmpeg+**mutagen 双图 type 0/type 3** + 手写 WebP）与真实 NCM。
- 独立覆盖：MP3 APIC(PNG)/FLAC PICTURE(JPEG)/M4A covr(PNG+JPEG) 字节**逐位一致**；front type 3 优先（MP3/FLAC 双图）；WebP magic 接受/原样；GIF/BMP/伪 magic/>8MiB 拒绝；**恰 8,388,608 B 允许**；`save_cover` 原子/清旧扩展名/无 tmp；无封面 wav/mp3/ogg → None 不写；真实 import：`source.cover`+cover 字节==嵌入、`project_cover` data_url 解码==嵌入（mime/size）、cover 仅在项目根、无 base64 入 `get_state`/`get_project`；无封面/无效 import 成功且**无 `cover` 键**、空 payload；真实 NCM：心安之地 → `cover.jpg` 262,429 B == 解密 APIC（JPEG）、庐州月 → 无封面导入成功；安全（无效 id/`../`/绝对/子目录/缺文件/无字段磁盘有图/symlink → 空 payload 不抛错）；`delete_project` 清 cover；带 APIC 的伪音频 import 失败 → 0 新项目/0 cover 残留。
- **真实 Electron 端到端（44/44 中封面相关 34/34 PASS）**：真实导入 mp3/flac/m4a/NCM → `project-cover` 84×84 / alt / 小标 / 三阶段保持；无封面/NCM 无封面/坏封面（改坏磁盘 cover.png）→ 0 元素不崩；`project_cover` 经真实 IPC 可调用（白名单生效）；`get_state` 无 base64。
- QA 回归：`test_v02_rpc` 6/6、`v02_backend` 7/7、`v02_import_model` 4/4、`test_pipeline --skip-uvr` 191、`test_scripts` 9/9、`test_state` 5/5、`test_downloads_v023` 14/14 全 PASS；`docs/QA_REPORT.md` §0.3e 记录（`project_cover` 白名单同步见 §0.3e.2；electron_probe 28→29 / test_packaging 18 backend/29 total 属预期新 API）。
- 状态：**v0.2.4 本地候选未发布；当前已发布仍 v0.2.3**。

## 6. 限制与说明

- **仅内嵌封面**：不联网、不读取同目录 `cover.jpg`/`folder.jpg` 等外部图片；Ogg/WAV 等无内嵌封面 → 不展示。项目列表卡片本轮不显示封面（仅修卡片重叠，T59）。
- **仅 magic 校验**：不解析图片尺寸/完整解码；畸形图片只要 magic 合法且 ≤8 MiB 会被接受（前端 `onerror` 隐藏作为兜底）；GIF/BMP 等不支持。
- **MP4 限制**：只扫描 `moov`（上限 64 MiB）；分片 MP4（`moof` 顶层）或 `moov` 超限时纯解析可能取不到，交由 ffmpeg 回退（若可用）。
- **ID3 限制**：仅首部 ID3v2 标签；ID3v1 无图；ID3v2.4 逐帧 unsynchronisation 未处理（罕见；可走 ffmpeg 回退）。
- **ffmpeg 回退**：仅纯解析失败且 ffmpeg 可解析时启用；每次对无封面文件也会尝试一次 ffmpeg（通常 <0.2 s，超时 20 s 上限）；不可用时直接跳过。
- **隐私**：封面完全本地读取/存储，无网络请求；data URL 仅在 `project_cover` 按需返回，不写入 state/project.json。
- **测试夹具**：`tests/test_covers_v024.py` 用 Pillow（仅测试生成 PNG/JPEG）+ ffmpeg 生成带封面 mp3/flac/m4a；运行时不依赖 Pillow。WebP 用最小 RIFF/WEBP 字节验证 magic（本机 ffmpeg 无 libwebp 编码器）；不伪造 ffmpeg 编码器。
- **未做**：封面编辑/替换/删除按钮（契约未要求；删除随项目）；列表卡片封面；多图轮播。
