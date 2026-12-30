<div align="center">
  <img src="build/icon.png" width="120" alt="MusicCover Studio icon">
  <h1>MusicCover Studio</h1>
  <p><strong>Local AI cover studio · separate, convert, mix and export without leaving your computer</strong></p>
  <p>
    <a href="https://github.com/Naiteiy/music-cover/releases/latest"><img src="https://img.shields.io/github/v/release/Naiteiy/music-cover?style=for-the-badge&label=release&color=4da3ff" alt="Latest release"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2ea44f?style=for-the-badge" alt="MIT License"></a>
    <a href="https://github.com/Naiteiy/music-cover/releases/latest"><img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows-1f6feb?style=for-the-badge&logo=apple&logoColor=white" alt="Platforms: macOS / Windows"></a>
    <a href="package.json"><img src="https://img.shields.io/badge/desktop-Electron%20%2B%20Vue-41B883?style=for-the-badge&logo=electron&logoColor=white" alt="Electron + Vue"></a>
    <a href="backend/"><img src="https://img.shields.io/badge/AI-RVC%20%2B%20UVR-FF6F00?style=for-the-badge&logo=python&logoColor=white" alt="RVC + UVR"></a>
  </p>
  <p>
    <a href="README.md">简体中文</a> ·
    <strong>English</strong>
  </p>
</div>

---

**MusicCover Studio** is a local-first desktop app for AI song covers: drop in a song, separate vocals and accompaniment, remove reverb and noise, convert the voice with RVC (or train your own voice model), mix with a 10-band EQ, and export WAV / MP3. Everything runs on your machine — **audio never leaves your device**.

Current release: **v0.2.5 (2026-12-30)** — embedded album covers, tidier project-page buttons, a narrower 4-row mixer left column, and volume faders at ±24 dB with 0 dB centered. Available for macOS 12+ (Apple Silicon tested on real hardware) and Windows 10/11 x64 (CI-built).

## Quick Links

| Purpose | Link |
| --- | --- |
| Download latest (v0.2.5) | <https://github.com/Naiteiy/music-cover/releases/tag/v0.2.5> |
| Changelog & checksums | [RELEASE_NOTES_v0.2.5.md](docs/RELEASE_NOTES_v0.2.5.md) |
| Getting started | [docs/QUICKSTART.md](docs/QUICKSTART.md) |
| Install & troubleshooting | [docs/INSTALL.md](docs/INSTALL.md) |
| Screenshots (35) | [docs/screenshots/](docs/screenshots/) |
| Product spec & acceptance | [docs/PRODUCT.md](docs/PRODUCT.md) · [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) |
| Feedback | [GitHub Issues](https://github.com/Naiteiy/music-cover/issues) |

## What it does

Two workflows: a **project flow** for finishing a whole song (new project → separate → voice → mix → export) and **tools** for quick jobs (separator, voice conversion, voice training, mixer).

- **Import**: NetEase `.ncm` (auto-decrypted), mp3/wav/flac/m4a/aac/ogg, mp4/mkv/mov (audio extracted automatically); embedded album art is read on import (embedded only, no network; hidden when unavailable).
- **Separation & cleanup**: UVR vocal/accompaniment separation (HQ3 / Kim / Karaoke), dereverb, denoise, and optional multi-vocal split for duets/choruses.
- **RVC voice conversion**: pick a model and checkpoint, audition, batch convert; tune pitch, `rmvpe/fcpe`, `index_rate`, `protect`; import your own RVC models and train a voice.
- **"Fake/muffled" fixes**: de-electric (S/SH repair), clarity `de_muffle`, "Natural / Clear" presets, plus a **10-band graphic EQ**, brightness and dry/wet in the mixer. Deterministic DSP, not AI audio restoration (see [docs/DE_FAKE.md](docs/DE_FAKE.md)).
- **Logic-style mixer**: one horizontal row per track; 4-row left column (head / meta / volume / actions `FX`+`EQ`+`Reset`); Master on top; drag-scrub waveforms; WAV / MP3 export. Left column 192 px @1280 / 197 px @1440, waveform 786/941; track and master faders are **−24…+24 dB, 0 dB centered by default**.
- **Clean layout**: clickable stage progress, sub-tabs, a fixed 68 px single-row action bar (42 px primary button), equal-height cards; no horizontal scroll at 1440 or 1280.
- **Local-first**: no account, no cloud upload, no telemetry; works offline once the runtime and models are installed.

## Screenshots

> Click a thumbnail to open the full image. All **35** real Electron screenshots (v0.2.5 adds 33 album cover / 34 mixer left column / 35 centered volume) are in [docs/screenshots/](docs/screenshots/).

<table>
  <tr>
    <td align="center"><a href="docs/screenshots/01-home.png"><img src="docs/screenshots/01-home.png" width="200" alt="Home"></a><br><sub>Home</sub></td>
    <td align="center"><a href="docs/screenshots/02-projects.png"><img src="docs/screenshots/02-projects.png" width="200" alt="Projects"></a><br><sub>Projects</sub></td>
    <td align="center"><a href="docs/screenshots/03-new-project.png"><img src="docs/screenshots/03-new-project.png" width="200" alt="New project"></a><br><sub>New project</sub></td>
    <td align="center"><a href="docs/screenshots/04-project-separate.png"><img src="docs/screenshots/04-project-separate.png" width="200" alt="Project · Separate"></a><br><sub>Project · Separate</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="docs/screenshots/05-project-voice.png"><img src="docs/screenshots/05-project-voice.png" width="200" alt="Project · Voice (RVC)"></a><br><sub>Project · Voice (RVC)</sub></td>
    <td align="center"><a href="docs/screenshots/28-mixer-master-eq.png"><img src="docs/screenshots/28-mixer-master-eq.png" width="200" alt="Project · Mixer + 10-band EQ"></a><br><sub>Project · Mixer + 10-band EQ</sub></td>
    <td align="center"><a href="docs/screenshots/07-tool-separate.png"><img src="docs/screenshots/07-tool-separate.png" width="200" alt="Tool · Separator"></a><br><sub>Tool · Separator</sub></td>
    <td align="center"><a href="docs/screenshots/29-tool-voice-demuffle.png"><img src="docs/screenshots/29-tool-voice-demuffle.png" width="200" alt="Tool · Voice conversion (de-muffle)"></a><br><sub>Tool · Voice conversion (de-muffle)</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="docs/screenshots/09-tool-train.png"><img src="docs/screenshots/09-tool-train.png" width="200" alt="Tool · Voice training"></a><br><sub>Tool · Voice training</sub></td>
    <td align="center"><a href="docs/screenshots/10-tool-mixer.png"><img src="docs/screenshots/10-tool-mixer.png" width="200" alt="Tool · Mixer"></a><br><sub>Tool · Mixer</sub></td>
    <td align="center"><a href="docs/screenshots/11-settings.png"><img src="docs/screenshots/11-settings.png" width="200" alt="Settings"></a><br><sub>Settings</sub></td>
    <td align="center"><a href="docs/screenshots/31-settings-warning-download.png"><img src="docs/screenshots/31-settings-warning-download.png" width="200" alt="Settings · One-click dependency download"></a><br><sub>Settings · One-click dependency download</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="docs/screenshots/06-project-mixer.png"><img src="docs/screenshots/06-project-mixer.png" width="200" alt="Project · Mixer (4-row left column + cover)"></a><br><sub>Project · Mixer (4-row left column + cover)</sub></td>
    <td align="center"><a href="docs/screenshots/33-project-cover.png"><img src="docs/screenshots/33-project-cover.png" width="200" alt="Project header · Embedded album cover"></a><br><sub>Project header · Embedded album cover</sub></td>
    <td align="center"><a href="docs/screenshots/34-mixer-left-spacious.png"><img src="docs/screenshots/34-mixer-left-spacious.png" width="200" alt="Mixer · 4-row left column (narrower)"></a><br><sub>Mixer · 4-row left column (narrower)</sub></td>
    <td align="center"><a href="docs/screenshots/35-mixer-volume-center.png"><img src="docs/screenshots/35-mixer-volume-center.png" width="200" alt="Mixer · Volume ±24 dB, 0 dB centered"></a><br><sub>Mixer · Volume ±24 dB, 0 dB centered</sub></td>
  </tr>
</table>

## Download & Install

Get the latest build from **[Releases v0.2.5](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.5)** (published 2026-12-30):

| Platform | Recommended download | Notes |
|---|---|---|
| macOS Apple Silicon | `MusicCover.Studio-0.2.5-arm64.dmg` | Tested on real hardware; portable build: `…-arm64.zip` |
| macOS Intel | `MusicCover.Studio-0.2.5-x64.dmg` | CI-built, not tested on real hardware |
| Windows 10/11 x64 | `MusicCover.Studio-0.2.5-x64-setup.exe` | CI-built, not tested on real hardware; portable build: `…-x64-win.zip` |

1. Open the downloaded file. Builds are **unsigned / not notarized**: on first launch, right-click the app in Applications and choose **Open** (or System Settings → Privacy & Security → Open Anyway).
2. On first run, follow the prompt to **install the runtime** (about 10–40 minutes). Since v0.2.3 this also **downloads the missing models** (about 1.5 GB; RVC pretrained models about 780 MB), so the first run takes longer.
3. If a model download is interrupted: Settings shows "N items need attention" — click **Download missing dependencies** in the warning box, or re-run "Install / Repair runtime". See [QUICKSTART](docs/QUICKSTART.md) and [INSTALL](docs/INSTALL.md) (Chinese; includes mirror notes for mainland China).
4. Once the runtime and models are ready, the app works **offline**. Projects, models and exports live under `~/Library/Application Support/MusicCover Studio/` by default.

<details>
<summary>SHA-256 checksums (v0.2.5 · 6 CI assets; matches the Release page)</summary>

| Asset | bytes | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.5-arm64.dmg` | 131,837,718 | `da4100717d226900a576a4aeab71d864c48ced58dd4879dfb2628fbc26e4e026` |
| `MusicCover.Studio-0.2.5-arm64.zip` | 117,835,576 | `95cea69a6d73f9ff5a032d05bea458b682ae184ab0e63ffc59c61d3b90232c4c` |
| `MusicCover.Studio-0.2.5-x64.dmg` | 137,371,369 | `8c3b0416b343a909217d310a025739d0f29eeab4396199c71171ee58ae523b34` |
| `MusicCover.Studio-0.2.5-x64.zip` | 121,987,679 | `c38d35d46c2578775517d9da185ed5dee0fd259df74b05e6538e9548dd7148c8` |
| `MusicCover.Studio-0.2.5-x64-setup.exe` | 121,948,626 | `fc8978934361c6ee32d2396ceeb475e4149b1dd592e5dab1d5604e0c4183980f` |
| `MusicCover.Studio-0.2.5-x64-win.zip` | 154,003,555 | `9e117efcf46af31b9d676a9f19a8356a765fefdbe41c95218e5b1e35692a6632` |

macOS: `shasum -a 256 <file>`; Windows: `Get-FileHash <file> -Algorithm SHA256`. **Full changelog and release notes: [RELEASE_NOTES_v0.2.5.md](docs/RELEASE_NOTES_v0.2.5.md)** (Chinese).

</details>

### Run from source / build locally

Requires Node.js ≥ 22.12, npm, bun 1.4.2, git (ffmpeg recommended); see [INSTALL.md](docs/INSTALL.md).

```bash
npm install && npm run install:web          # install dependencies
npm run build:web && npm run electron:dev   # run in development
npm run dist:mac                            # build for macOS (outputs to release/)
npm run dist:win                            # build for Windows (on Windows or CI)
```

## What's new in v0.2.5 (2026-12-30)

- **Album cover**: reads the song's **embedded** cover on import (MP3/FLAC/M4A and decrypted NCM; embedded only, no network; missing/corrupt/unsupported → nothing shown); an ~84×84 rounded cover appears in the project-flow header across all three stages; project list cards do not show covers; older projects don't get covers.
- **Project-page buttons**: the floating delete icon on project-card covers is gone (delete lives in the bottom action row); header actions are separated and wrap safely — no overlap with long names at 1280/1440.
- **Narrower 4-row mixer left column**: left column **192 px @1280 / 197 px @1440**, waveforms **786×52 / 941×52** (was 746/895); row height **122**, Master same width/height, 26 px buttons, Reset right-aligned; 5 tracks scroll, no horizontal scroll.
- **Volume faders ±24 dB, 0 dB centered**: track and Master faders are `−24…+24 dB`, step 0.5, default 0 dB at center; bipolar center fill + 0 dB tick + `−24`/`+24` ends; +24 ≈ 15.85×, −24 ≈ 0.063×; default 0 dB exports remain bit-identical.
- **Clip warning & protection**: a hint appears when Master or any audible track exceeds +12 dB; the backend hard-limits to ±1 and logs a warning (no auto-normalization) — leave 1–3 dB of headroom when boosting.
- **Kept from v0.2.3**: 10-band EQ, brightness/dry-wet, de-electric, clarity/de-muffle, merged progress, Master on top, slim action bar and the issue #1 fixes. Full changelog: **[RELEASE_NOTES_v0.2.5.md](docs/RELEASE_NOTES_v0.2.5.md)** (Chinese).

**Earlier releases**: v0.2.3 (10-band EQ, merged progress, issue #1 fixes); v0.2.2 (waveform scrubbing, brightness/dry-wet, 68 px action bar, horizontal track rows); v0.2.1 (de-electric, new app name and icon). See [v0.2.3](docs/RELEASE_NOTES_v0.2.3.md) / [v0.2.2](docs/RELEASE_NOTES_v0.2.2.md) / [v0.2.1](docs/RELEASE_NOTES_v0.2.1.md).

## Known limitations

- **Platforms**: macOS arm64 is verified on real hardware; Windows, Linux, Intel Mac and a clean-machine first online install are not tested on real hardware; builds are unsigned/not notarized.
- **Album cover**: embedded art only (MP3/FLAC/M4A and decrypted NCM); no online fetch; missing, corrupt, >8 MB or unsupported formats (e.g. Ogg/WAV without embedded art) are hidden; project list cards and older projects show no cover.
- **±24 dB faders**: +24 dB will hard-clip normal-level material (backend hard-limits ±1 and logs; no auto-normalization; results contain no `peak`/`clipped` fields) — leave headroom. Existing projects with gains below −24 dB are clamped to −24 dB.
- **DSP is not AI restoration**: de-electric, `de_muffle`, 10-band EQ, brightness and dry/wet are deterministic DSP; they don't fix pitch, diction or emotion, and the model/training data still matters most. Subjective quality was not blind-tested.
- **Model downloads depend on the network and mirrors** (hf-mirror / ModelScope / HuggingFace); failures don't break the runtime and can be retried/resumed.
- **Heavy jobs**: run only one separation/conversion/training task at a time; multi-vocal/duet splitting is experimental.

## Documentation

Detailed docs are currently written in **Simplified Chinese**; this README covers the essentials in English.

| Document | Content |
| --- | --- |
| [QUICKSTART.md](docs/QUICKSTART.md) | Getting started: install, page-by-page walkthrough, FAQ |
| [INSTALL.md](docs/INSTALL.md) | Install/troubleshooting, model downloads and mirrors, FAQ |
| [RELEASE_NOTES_v0.2.5.md](docs/RELEASE_NOTES_v0.2.5.md) | v0.2.5 (current release, 2026-12-30): changelog, CI 6-asset checksums, CI and known limits |
| [PRODUCT.md](docs/PRODUCT.md) · [ACCEPTANCE.md](docs/ACCEPTANCE.md) | Product spec and feature reference; acceptance checklist and release acceptance |
| [DE_FAKE.md](docs/DE_FAKE.md) · [MIXER_DSP.md](docs/MIXER_DSP.md) | "Fake/muffled" causes and fixes; brightness/dry-wet/10-band EQ and ±24 dB gain chain |
| [QA_REPORT.md](docs/QA_REPORT.md) · [REVIEW.md](docs/REVIEW.md) | Test evidence (§0.3g release acceptance) and engineering review (part 11 release appendix) |
| [ELECTRON.md](docs/ELECTRON.md) · [UI_NOTES.md](docs/UI_NOTES.md) · [COVER_IMPL.md](docs/COVER_IMPL.md) | Electron architecture and packaging, UI notes, album-cover implementation |
| [RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md) · [ISSUE1_FIX.md](docs/ISSUE1_FIX.md) | v0.2.3 historical release notes; issue #1 fix record |
| [docs/screenshots/](docs/screenshots/) | 35 real Electron screenshots (v0.2.5) |

## License & Credits

[MIT License](LICENSE); third-party components and bundled code are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Thanks to Applio, audio-separator / UVR, sherpa-onnx, ncmdump, Electron, Vue, Vite, RVC_natural and the other open-source projects that make this possible.

Use it only with audio and voices you own or are authorized to process. Questions and suggestions are welcome in [Issues](https://github.com/Naiteiy/music-cover/issues).
