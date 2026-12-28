# Third-Party Notices

MusicCover Studio 本身以 MIT License 发布（见 [LICENSE](LICENSE)）。运行/构建时使用或依赖以下第三方组件；
它们各自遵循其原始许可，本仓库不重新分发其源码或二进制（除已注明 vendored 的片段）。

## 运行环境（首次启动时由用户安装，不随安装包分发）

| 组件 | 用途 | 许可 | 链接 |
|---|---|---|---|
| Applio | RVC 训练/推理 | MIT | <https://github.com/IAHispano/Applio> |
| Ultimate Vocal Remover / audio-separator | 人声/伴奏分离、去混响、降噪 | MIT | <https://github.com/nomadkaraoke/python-audio-separator> |
| ncmdump | 网易云 `.ncm` 解密 | MIT | <https://pypi.org/project/ncmdump/> |
| sherpa-onnx | 多人声离线说话人分离 | Apache-2.0 | <https://github.com/k2-fsa/sherpa-onnx> |
| FFmpeg（可选） | 音频转码 / MP3 导出 | LGPL/GPL（取决于构建） | <https://ffmpeg.org/> |

## 桌面应用与前端

| 组件 | 用途 | 许可 |
|---|---|---|
| Electron | 桌面外壳 | MIT |
| Vue 3 / Vite / TypeScript | 渲染层界面 | MIT / MIT / Apache-2.0 |
| electron-builder | 打包 | MIT |
| Lucide（图标） | 界面图标 | ISC |

## 内嵌/适配的代码

- **RVC_natural** — 去电音（S/SH sibilant transplant）后处理适配自
  <https://github.com/yurij-maruda/RVC_natural>，MIT License。
  - 许可全文：[third_party/RVC_natural-LICENSE](third_party/RVC_natural-LICENSE)
  - 上游源文件（未修改）：[third_party/RVC_natural-sibilant_transplant.py](third_party/RVC_natural-sibilant_transplant.py)
  - 本项目适配实现：[backend/de_electric.py](backend/de_electric.py)；调研与限制：[docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)
- **RVC WebUI / Applio** 的模型格式、推理接口与预训练资源归其原作者所有。

## 声音与素材

- 本项目不附带任何歌曲、音色模型或训练素材。请只处理你**合法拥有或已获明确授权**的音频与声音；
  导入/训练/转换他人未授权的音色模型、发布翻唱前请自行确认版权与平台规则。
- 网易云 `.ncm` 解密仅限你个人合法获得的内容；本项目不提供音乐下载能力。

## 历史说明

- v0.1 曾使用 pywebview（BSD-3-Clause）；v0.2 起已移除，不再依赖。
