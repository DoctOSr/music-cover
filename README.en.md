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

**Official website (GitHub Pages)**: <https://naiteiy.github.io/music-cover/> — overview, features, screenshots and latest downloads.

**MusicCover Studio** is a local-first desktop app for AI song covers: drop in a song, separate vocals and accompaniment, remove reverb and noise, convert the voice with RVC (or train your own voice model), mix with a 10-band EQ, and export WAV / MP3. Everything runs on your machine — **audio never leaves your device**.

Current release: **v0.2.7 (2026-12-30)** — fixes the misleading macOS "damaged / move to Trash" dialog on browser downloads with **deep ad-hoc signing** + first-launch allow guidance (System Settings → Privacy & Security → Open Anyway / DMG helper `Open MusicCover Studio.command` / `FIRST LAUNCH.txt` / `xattr` fallback) and no `__pycache__` written into the bundle on first run (seal stays valid); **no UI feature changes** (English UI and 41 screenshots carried over from v0.2.6). Available for macOS 12+ (Apple Silicon tested on real hardware) and Windows 10/11 x64 (CI-built).

## Quick Links

| Purpose | Link |
| --- | --- |
| Official website (GitHub Pages) | <https://naiteiy.github.io/music-cover/> |
| Download latest (v0.2.7) · changelog & checksums | <https://github.com/Naiteiy/music-cover/releases/tag/v0.2.7> · [RELEASE_NOTES_v0.2.7.md](docs/RELEASE_NOTES_v0.2.7.md) |
| Getting started · install & troubleshooting | [docs/QUICKSTART.md](docs/QUICKSTART.md) · [docs/INSTALL.md](docs/INSTALL.md) |
| Screenshots (41) · product spec & acceptance | [docs/screenshots/](docs/screenshots/) · [docs/PRODUCT.md](docs/PRODUCT.md) · [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) |
| Feedback | [GitHub Issues](https://github.com/Naiteiy/music-cover/issues) |

## What it does

Two workflows: a **project flow** for finishing a whole song (new project → separate → voice → mix → export) and **tools** for quick jobs (separator, voice conversion, voice training, mixer).

- **Import**: NetEase `.ncm` (auto-decrypted), mp3/wav/flac/m4a/aac/ogg, mp4/mkv/mov (audio extracted automatically); embedded album art is read on import (embedded only, no network; hidden when unavailable).
- **Separation & cleanup**: UVR vocal/accompaniment separation (HQ3 / Kim / Karaoke), dereverb, denoise, and optional multi-vocal split for duets/choruses.
- **RVC voice conversion**: pick a model and checkpoint, audition, batch convert; tune pitch, `rmvpe/fcpe`, `index_rate`, `protect`; import your own RVC models and train a voice.
- **"Fake/muffled" fixes**: de-electric (S/SH repair), clarity `de_muffle`, "Natural / Clear" presets, plus a **10-band graphic EQ**, brightness and dry/wet in the mixer. Deterministic DSP, not AI audio restoration (see [docs/DE_FAKE.md](docs/DE_FAKE.md)).
- **Logic-style mixer**: one horizontal row per track; 4-row left column (head / meta / volume / actions `FX`+`EQ`+`Reset`); Master on top; drag-scrub waveforms; WAV / MP3 export. Left column 192 px @1280 / 197 px @1440, waveform 786/941; track and master faders are **−24…+24 dB, 0 dB centered by default**.
- **Clean layout & local-first**: clickable stage progress, sub-tabs, a fixed 68 px single-row action bar (42 px primary button), equal-height cards, no horizontal scroll at 1440/1280; no account, no cloud upload, no telemetry — works offline once the runtime and models are installed.

## Screenshots

> Click a thumbnail to open the full image. All **41** real Electron screenshots (v0.2.6 adds 36–41 language switch / English UI; v0.2.5 adds 33–35) are in [docs/screenshots/](docs/screenshots/).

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
  <tr>
    <td align="center"><a href="docs/screenshots/36-settings-language.png"><img src="docs/screenshots/36-settings-language.png" width="200" alt="Settings · Language"></a><br><sub>Settings · Language</sub></td>
    <td align="center"><a href="docs/screenshots/38-home-en.png"><img src="docs/screenshots/38-home-en.png" width="200" alt="Home (English)"></a><br><sub>Home (English)</sub></td>
    <td align="center"><a href="docs/screenshots/39-project-en.png"><img src="docs/screenshots/39-project-en.png" width="200" alt="Project · Separate (English)"></a><br><sub>Project · Separate (English)</sub></td>
    <td align="center"><a href="docs/screenshots/40-mixer-en.png"><img src="docs/screenshots/40-mixer-en.png" width="200" alt="Mixer (English)"></a><br><sub>Mixer (English)</sub></td>
  </tr>
</table>

## Download & Install

Get the latest build from **[Releases v0.2.7](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.7)** (published 2026-12-30):

| Platform | Recommended download | Notes |
|---|---|---|
| macOS Apple Silicon | `MusicCover.Studio-0.2.7-arm64.dmg` | Tested on real hardware; portable build: `…-arm64.zip` |
| macOS Intel | `MusicCover.Studio-0.2.7-x64.dmg` | CI-built, not tested on real hardware |
| Windows 10/11 x64 | `MusicCover.Studio-0.2.7-x64-setup.exe` | CI-built, not tested on real hardware; portable build: `…-x64-win.zip` |

1. Open the DMG → drag **MusicCover Studio** into Applications. The DMG also contains **`FIRST LAUNCH.txt`** (first-launch guide, bilingual) and **`Open MusicCover Studio.command`** (first-launch helper). Builds are **ad-hoc locally signed, not notarized by Apple** (no Developer ID).
2. **First launch**: since v0.2.7 the misleading "damaged" dialog is gone. If macOS says "cannot verify the developer / Apple cannot verify": **System Settings → Privacy & Security → Open Anyway** (allow once); or double-click **`Open MusicCover Studio.command`** in the DMG (installs/upgrades to v0.2.7, clears quarantine and opens the app; if an old version is running it asks you to quit first — data is kept; if the script is blocked, right-click → Open); Terminal fallback: `xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"`.
3. On first run, follow the prompt to **install the runtime** (about 10–40 minutes; since v0.2.3 this also **downloads the missing models**, about 1.5 GB). If a model download is interrupted: Settings shows "N items need attention" — click **Download missing dependencies** or re-run "Install / Repair runtime" (see [QUICKSTART](docs/QUICKSTART.md) / [INSTALL](docs/INSTALL.md), mirrors included).
4. Once the runtime and models are ready, the app works **offline**. Projects, models and exports live under `~/Library/Application Support/MusicCover Studio/` by default.

<details>
<summary>SHA-256 checksums (v0.2.7 · 6 CI assets; matches the Release page)</summary>

| Asset | bytes | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.7-arm64.dmg` | 131,963,222 | `28bfc763833781f4c62c6fd516e4ce2b3cce294895172f8d9f6bf9882a3b0d59` |
| `MusicCover.Studio-0.2.7-arm64.zip` | 117,936,312 | `c706c5ec8807a222cae452c3e7e737f012b2b2f22f1be76f392348c4d3a700c4` |
| `MusicCover.Studio-0.2.7-x64.dmg` | 139,279,094 | `d1cfc72aacba68bec7cd85568d6180872c54e61c9f12df07f53d0adfcc51581f` |
| `MusicCover.Studio-0.2.7-x64.zip` | 123,861,625 | `2e67c98932fb4603dd8beea0745a0a0bfd615536308f9e3b59c9965074a7601a` |
| `MusicCover.Studio-0.2.7-x64-setup.exe` | 121,998,608 | `46f53e728956c16b560c80ba866b25e0d8d8722eebf142212292d137f10f11ca` |
| `MusicCover.Studio-0.2.7-x64-win.zip` | 154,081,886 | `a04a68c46e0c23c38cc645a3d9b5f999db6978b5870ab8e264c2772c7e7e8328` |

macOS: `shasum -a 256 <file>`; Windows: `Get-FileHash <file> -Algorithm SHA256`. **Full changelog and release notes: [RELEASE_NOTES_v0.2.7.md](docs/RELEASE_NOTES_v0.2.7.md)** (Chinese).

</details>

### Run from source / build locally

Requires Node.js ≥ 22.12, npm, bun 1.4.2, git (ffmpeg recommended); see [INSTALL.md](docs/INSTALL.md).

```bash
npm install && npm run install:web          # install dependencies
npm run build:web && npm run electron:dev   # run in development
npm run dist:mac                            # build for macOS (outputs to release/)
npm run dist:win                            # build for Windows (on Windows or CI)
```

## What's new in v0.2.7 (2026-12-30)

- **Fixes the macOS "damaged / move to Trash" dialog**: the outer `.app` is now **deep ad-hoc signed** (`codesign --verify --deep --strict` passes; `Identifier=com.naiteiy.musiccover`, `Signature=adhoc`, sealed resources). Gatekeeper no longer reports damage; it shows the standard "cannot verify the developer / Apple cannot verify" prompt instead; child processes set `PYTHONDONTWRITEBYTECODE=1` so the first run does not write `__pycache__` into the app bundle and the seal stays valid.
- **First-launch allow**: **System Settings → Privacy & Security → Open Anyway** (once; no need to disable Gatekeeper); the DMG bundles **`Open MusicCover Studio.command`** (copies to Applications, clears quarantine, opens; right-click → Open if blocked) and **`FIRST LAUNCH.txt`** (bilingual steps, "damaged" troubleshooting and the v0.2.6 note); Terminal fallback `xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"`. System Settings shows "MusicCover Studio.app was blocked to protect your Mac" + **Open Anyway**.
- **Still ad-hoc signed, NOT Developer ID / notarized**: the user allows it once on first launch — **not a silent install**. Configuring `CSC_LINK`/`CSC_NAME` later switches the build to real Developer ID signing and enables notarization in the future (build flow is prepared).
- **No UI feature changes**: UI, English option, mixer, album cover and export match v0.2.6; **all 41 screenshots carried over** (`12-setup-firstrun` re-shot with the 0.2.7 package); CI now verifies the signature and DMG helper files. Full changelog: **[RELEASE_NOTES_v0.2.7.md](docs/RELEASE_NOTES_v0.2.7.md)**.

**Earlier releases**: **v0.2.6 (2026-12-30; English UI option — Settings → Language: English / 简体中文, saves + reloads + persists across restarts, full English pages and visible backend messages, bilingual README, 41 shots)** — **v0.2.6 and earlier shipped an incompletely signed outer `.app`, so browser downloads may still show "damaged": run `xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"` first or upgrade to v0.2.7**; v0.2.5 (album cover, project buttons, 192/197 mixer column, ±24 dB faders centered at 0 dB, clip hint); v0.2.3 (10-band EQ, merged progress, Master on top, issue #1 fixes); v0.2.2 (waveform scrubbing, brightness/dry-wet, 68 px action bar, horizontal track rows); v0.2.1 (de-electric, new name and icon). See [v0.2.6](docs/RELEASE_NOTES_v0.2.6.md) / [v0.2.5](docs/RELEASE_NOTES_v0.2.5.md) / [v0.2.3](docs/RELEASE_NOTES_v0.2.3.md) / [v0.2.2](docs/RELEASE_NOTES_v0.2.2.md) / [v0.2.1](docs/RELEASE_NOTES_v0.2.1.md).

## Known limitations

- **Platforms / signing**: macOS arm64 is verified on real hardware; Windows, Linux, Intel Mac and a clean-machine first online install are not tested on real hardware; builds are **deep ad-hoc signed, not signed with an Apple Developer ID and not notarized**; `≤1120` / `≤900` viewports are covered by mocks only.
- **First launch (v0.2.7)**: release artifacts (the app inside the DMG/zip, before first run) pass `codesign --verify --deep --strict`; `electron/main.js` sets `PYTHONDONTWRITEBYTECODE=1` so no `__pycache__` is written into the bundle on first run; deep ad-hoc signing is **not** Apple notarization; allow once via **System Settings → Privacy & Security → Open Anyway**, the DMG helper script, or `xattr` — **not a silent install**; if "damaged" still appears, the download is likely incomplete — verify SHA-256 and re-download; v0.2.6 and earlier were not fully signed (`xattr` or upgrade to v0.2.7); Developer ID + notarization can be added later (no certificates/secrets today).
- **Album cover**: embedded art only (MP3/FLAC/M4A and decrypted NCM); no online fetch; missing, corrupt, >8 MB or unsupported formats (e.g. Ogg/WAV without embedded art) are hidden; project list cards and older projects show no cover.
- **±24 dB faders**: +24 dB will hard-clip normal-level material (backend hard-limits ±1 and logs; no auto-normalization; results contain no `peak`/`clipped` fields) — leave headroom. Existing projects with gains below −24 dB are clamped to −24 dB.
- **DSP is not AI restoration**: de-electric, `de_muffle`, 10-band EQ, brightness and dry/wet are deterministic DSP; they don't fix pitch, diction or emotion, and the model/training data still matters most. Subjective quality was not blind-tested.
- **UI language**: Simplified Chinese by default; English covers app pages and visible backend messages. Kept in Chinese/as-is: ① raw `job.log` lines and setup script output/tail; ② compound errors (outer prefix translated, rare uncovered inner messages may stay Chinese); ③ a few low-frequency internal errors fall back to Chinese; ④ user data (project/song/file/model names, paths, custom labels); ⑤ the native macOS app menu (this update covers the app UI; system dialogs/file pickers follow the system language). English copy makes some areas slightly taller (EQ overlay 880×406 vs 389 in Chinese; row height/26 px buttons unchanged); English mixer `FX` 59 / `Reset` 48 are slightly wider; long labels ellipsize inside the 192/197 left column (`title`/`aria` keep full text, master summary fits) — still fine at 1280/1440; switching language saves and refreshes the UI.
- **Downloads & heavy jobs**: model downloads depend on the network and mirrors (hf-mirror / ModelScope / HuggingFace), failures don't break the runtime and can be retried/resumed; run one separation/conversion/training task at a time; multi-vocal/duet splitting is experimental.

## Documentation

Detailed docs are currently written in **Simplified Chinese**; this README covers the essentials in English.

| Document | Content |
| --- | --- |
| [QUICKSTART.md](docs/QUICKSTART.md) | Getting started: install, page-by-page walkthrough, FAQ |
| [INSTALL.md](docs/INSTALL.md) | Install/troubleshooting, model downloads and mirrors, FAQ |
| [RELEASE_NOTES_v0.2.7.md](docs/RELEASE_NOTES_v0.2.7.md) · [v0.2.6](docs/RELEASE_NOTES_v0.2.6.md) · [v0.2.5](docs/RELEASE_NOTES_v0.2.5.md) | v0.2.7 (current release, 2026-12-30): macOS signing/first-launch fix, CI 6-asset checksums, CI and known limits; v0.2.6 (history, 2026-12-30): English UI changelog; v0.2.5 (history): historical checksums |
| [PRODUCT.md](docs/PRODUCT.md) · [ACCEPTANCE.md](docs/ACCEPTANCE.md) · [I18N.md](docs/I18N.md) | Product spec and feature reference; acceptance checklist and release acceptance; v0.2.6 interface-English conventions, glossary, scope & limits |
| [DE_FAKE.md](docs/DE_FAKE.md) · [MIXER_DSP.md](docs/MIXER_DSP.md) | "Fake/muffled" causes and fixes; brightness/dry-wet/10-band EQ and ±24 dB gain chain |
| [QA_REPORT.md](docs/QA_REPORT.md) · [REVIEW.md](docs/REVIEW.md) | Test evidence (v0.2.7 release acceptance §0.3k, 379,310 B/21:41:15: 1444/1444, 0 failed, 41 shots, quality 37/41; local candidate §0.3j, 361,351 B/21:17:14: 1433/1433; v0.2.6 release acceptance §0.3i, 344,722 B/16:51:54: 1352/1352; v0.2.5 §0.3g) and engineering review (part 13: local candidate 2026-12-30 21:18 + release approved 2026-12-30 21:40 (sign-off 2); part 12 v0.2.6 release approved; part 11) |
| [ELECTRON.md](docs/ELECTRON.md) · [UI_NOTES.md](docs/UI_NOTES.md) · [COVER_IMPL.md](docs/COVER_IMPL.md) | Electron architecture and packaging, UI notes, album-cover implementation |
| [RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md) · [ISSUE1_FIX.md](docs/ISSUE1_FIX.md) | v0.2.3 historical release notes; issue #1 fix record |
| [docs/screenshots/](docs/screenshots/) | 41 real Electron screenshots (v0.2.7: `12-setup-firstrun` re-shot with the 0.2.7 package; the rest carried over from v0.2.6) |

## License & Credits

[MIT License](LICENSE); third-party components and bundled code are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Thanks to Applio, audio-separator / UVR, sherpa-onnx, ncmdump, Electron, Vue, Vite, RVC_natural and the other open-source projects that make this possible.

Use it only with audio and voices you own or are authorized to process. Questions and suggestions are welcome in [Issues](https://github.com/Naiteiy/music-cover/issues).
