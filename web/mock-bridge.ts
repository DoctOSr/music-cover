/**
 * Browser mock bridge for MusicCover Studio (DEV / QA only).
 *
 * Installs a fake `window.pywebview.api` that mirrors docs/CONTRACT.md §5, so the whole UI can be
 * exercised in a plain browser without Python:
 *   - in-memory projects / models / jobs with realistic delays, stages and logs
 *   - synthesized WAV audio (base64) + waveform peaks for every stem and checkpoint preview
 *   - simulated R-07 same-project job exclusion, error messages, downloads and exports
 *
 * This file is imported ONLY by dev-main.ts (dev.html) — never by the production index.html entry.
 * Scenarios: `?scenario=demo` (default) | `firstrun` | `deps` | `nomodel`.
 */
import type {
  AppState,
  AudioPayload,
  Checkpoint,
  DepItem,
  Job,
  JobSummary,
  Model,
  Project,
  Stem,
  StemKind,
} from './src/lib/types'

export interface MockOptions {
  scenario?: string
}

type Params = Record<string, any>

interface InternalJob extends Job {
  params: Params
}

/* ========================================================================== utils */

const sleep = (ms: number): Promise<void> => new Promise((resolve) => setTimeout(resolve, ms))
const nowIso = (): string => new Date().toISOString()
const clone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T
const clamp = (v: number, a: number, b: number): number => Math.min(b, Math.max(a, v))
const randHex = (len = 8): string => {
  let out = ''
  for (let i = 0; i < len; i++) out += Math.floor(Math.random() * 16).toString(16)
  return out
}
const newPid = (): string => `p_${randHex(8)}`
const newSid = (): string => `s_${randHex(8)}`
const newCid = (): string => `c_${randHex(8)}`

function hashStr(s: string): number {
  let h = 2166136261
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

function mulberry32(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a |= 0
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/* ========================================================================== audio synthesis */

const SR = 16000

/** Deterministic, lightweight WAV synthesis so the mock UI has audible stems & real waveforms. */
function synthSamples(kind: string, duration: number, seed: number): Float32Array {
  const n = Math.max(1, Math.floor(duration * SR))
  const out = new Float32Array(n)
  const rng = mulberry32(seed || 1)
  const TAU = Math.PI * 2

  if (kind === 'instrumental') {
    const roots = [220, 174.61, 261.63, 196]
    const intervals = [1, 1.25, 1.5, 2]
    const beat = 0.5
    for (let b = 0; b * beat < duration; b++) {
      const root = roots[b % roots.length]
      for (let k = 0; k < intervals.length; k++) {
        const f = root * intervals[k]
        const start = Math.floor((b * beat + k * 0.065) * SR)
        const len = Math.floor(0.44 * SR)
        for (let i = 0; i < len; i++) {
          const idx = start + i
          if (idx >= n) break
          const t = i / SR
          const env = Math.min(1, t / 0.02) * Math.exp(-t * 4.4)
          out[idx] += Math.sin(TAU * f * t) * env * 0.17
        }
      }
      const start = Math.floor(b * beat * SR)
      const len = Math.min(n - start, Math.floor(beat * SR))
      for (let i = 0; i < len; i++) {
        const t = i / SR
        const env = Math.min(1, t / 0.03) * Math.exp(-t * 2.4)
        out[start + i] += Math.sin(TAU * (root / 2) * t) * env * 0.2
      }
    }
  } else {
    const isSpeaker = kind === 'speaker'
    const base = isSpeaker ? (seed % 2 === 0 ? 174.61 : 220) : kind === 'converted' ? 329.63 : 261.63
    const scale = [0, 2, 4, 7, 9, 12, 9, 7, 4, 2, 0, 5]
    let tGlobal = 0.05
    let noteIdx = 0
    while (tGlobal < duration) {
      const len = 0.3 + rng() * 0.26
      const semis = scale[(noteIdx * 3 + (seed % 5)) % scale.length]
      const f = base * Math.pow(2, semis / 12)
      const start = Math.floor(tGlobal * SR)
      const count = Math.min(n - start, Math.floor(len * SR))
      for (let i = 0; i < count; i++) {
        const t = i / SR
        const env = Math.min(1, t / 0.035) * Math.max(0, Math.min(1, (len - t) / 0.09))
        const vib = 1 + 0.009 * Math.sin(TAU * 5.2 * t + seed)
        const phase = TAU * f * vib * t
        let s = 0.6 * Math.sin(phase) + 0.26 * Math.sin(2 * phase) + 0.1 * Math.sin(3 * phase)
        if (kind === 'converted') s += 0.16 * Math.sin(4 * phase) + 0.08 * Math.sin(5 * phase)
        if (kind === 'chorus') {
          const p2 = TAU * f * 1.26 * vib * t
          s = s * 0.62 + 0.72 * (0.55 * Math.sin(p2) + 0.22 * Math.sin(2 * p2))
        }
        out[start + i] += s * env * (kind === 'chorus' ? 0.24 : 0.3)
      }
      tGlobal += len
      noteIdx++
    }
  }

  let peak = 0
  for (let i = 0; i < n; i++) {
    const a = Math.abs(out[i])
    if (a > peak) peak = a
  }
  const norm = peak > 0 ? 0.82 / peak : 1
  const fade = Math.floor(0.03 * SR)
  for (let i = 0; i < n; i++) {
    let g = 1
    if (i < fade) g = i / fade
    else if (i > n - fade) g = (n - i) / fade
    out[i] = Math.tanh(out[i] * norm * g * 1.04)
  }
  return out
}

function computePeaks(samples: Float32Array, bins = 256): number[] {
  const out: number[] = []
  const size = Math.max(1, Math.floor(samples.length / bins))
  let max = 0
  for (let b = 0; b < bins; b++) {
    let m = 0
    const start = b * size
    const end = Math.min(samples.length, start + size)
    for (let i = start; i < end; i++) {
      const a = Math.abs(samples[i])
      if (a > m) m = a
    }
    out.push(m)
    if (m > max) max = m
  }
  return out.map((v) => clamp(max > 0 ? v / max : 0.04, 0.04, 1))
}

function encodeWav(samples: Float32Array, sampleRate: number): Uint8Array {
  const dataLen = samples.length * 2
  const buf = new ArrayBuffer(44 + dataLen)
  const view = new DataView(buf)
  const writeStr = (off: number, s: string): void => {
    for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i))
  }
  writeStr(0, 'RIFF')
  view.setUint32(4, 36 + dataLen, true)
  writeStr(8, 'WAVE')
  writeStr(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true) // PCM
  view.setUint16(22, 1, true) // mono
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * 2, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  writeStr(36, 'data')
  view.setUint32(40, dataLen, true)
  let off = 44
  for (let i = 0; i < samples.length; i++) {
    const s = clamp(samples[i], -1, 1)
    view.setInt16(off, s < 0 ? s * 0x8000 : s * 0x7fff, true)
    off += 2
  }
  return new Uint8Array(buf)
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = ''
  const chunk = 0x8000
  for (let i = 0; i < bytes.length; i += chunk) {
    const sub = bytes.subarray(i, i + chunk)
    binary += String.fromCharCode.apply(null, sub as unknown as number[])
  }
  return btoa(binary)
}

const audioCache = new Map<string, AudioPayload>()

function makeAudio(kind: string, duration: number, seed: number): AudioPayload {
  const dur = clamp(Number(duration) || 12, 2, 40)
  const key = `${kind}:${duration}:${seed}`
  const hit = audioCache.get(key)
  if (hit) return hit
  const samples = synthSamples(kind, dur, seed)
  const wav = encodeWav(samples, SR)
  const payload: AudioPayload = {
    b64: bytesToBase64(wav),
    peaks: computePeaks(samples),
    duration: dur,
    format: 'wav',
  }
  audioCache.set(key, payload)
  return payload
}

/* ========================================================================== demo data */

const WORKSPACE = '/Users/demo/music-cover/workspace'
const DEMO_SETTINGS = {
  uvr_python: '/Users/demo/envs/uvr/bin/python',
  rvc_dir: '/Users/demo/rvc/Applio',
  rvc_python: '/Users/demo/rvc/Applio/.venv/bin/python',
  uvr_models_dir: '/Users/demo/models/uvr',
  rvc_models_dir: `${WORKSPACE}/models/rvc`,
  ffmpeg: '/opt/homebrew/bin/ffmpeg',
}

const ALL_TASKS = ['convert', 'download_deps', 'export_mix', 'import', 'preview_checkpoints', 'separate', 'train']

function ago(minutes: number): string {
  return new Date(Date.now() - minutes * 60_000).toISOString()
}

interface Seed {
  state: AppState
  uploads: Map<string, { name: string; b64: string }>
  nextTs: number
}

function stem(
  id: string,
  kind: StemKind,
  label: string,
  duration: number,
  createdAt: string,
  extra: Partial<Stem> = {},
): Stem {
  return {
    id,
    kind,
    label,
    rel: `stems/${id}.wav`,
    duration,
    sample_rate: 44100,
    channels: kind === 'instrumental' ? 2 : 1,
    source_stem_id: null,
    model_id: null,
    checkpoint_id: null,
    model_label: null,
    created_at: createdAt,
    ...extra,
  }
}

function demoProjects(): Project[] {
  const p1: Project = {
    id: 'p_demo0001',
    name: '晚风 (Live Cover)',
    created_at: ago(180),
    updated_at: ago(12),
    state: 'separated',
    source: {
      filename: '晚风.ncm',
      rel: 'original/晚风.mp3',
      duration: 14,
      sample_rate: 44100,
      channels: 2,
      format: 'mp3',
      size: 4_823_112,
    },
    options: { vocal_model: 'hq3', dereverb: true, denoise: true, multi_singer: false },
    stems: [
      stem('s_inst0001', 'instrumental', '伴奏', 14, ago(100)),
      stem('s_voc0001', 'vocals', '人声（已去混响/降噪）', 14, ago(100)),
      stem('s_conv0002', 'converted', '人声 → 晚风男声', 14, ago(42), {
        source_stem_id: 's_voc0001',
        model_id: '晚风男声',
        checkpoint_id: 'c_wanfeng_60',
        model_label: '晚风男声',
      }),
      stem('s_conv0001', 'converted', '人声 → 星野', 14, ago(10), {
        source_stem_id: 's_voc0001',
        model_id: '星野',
        checkpoint_id: 'c_xingye_60',
        model_label: '星野',
      }),
    ],
  }
  const p2: Project = {
    id: 'p_demo0002',
    name: '晴天 (对唱版)',
    created_at: ago(340),
    updated_at: ago(80),
    state: 'separated',
    source: {
      filename: '晴天.flac',
      rel: 'original/晴天.flac',
      duration: 18,
      sample_rate: 44100,
      channels: 2,
      format: 'flac',
      size: 38_204_120,
    },
    options: { vocal_model: 'kim', dereverb: true, denoise: true, multi_singer: true },
    stems: [
      stem('s_inst0002', 'instrumental', '伴奏', 18, ago(200)),
      stem('s_spk0001', 'speaker', '人声 A', 18, ago(200)),
      stem('s_spk0002', 'speaker', '人声 B', 18, ago(200)),
      stem('s_cho0001', 'chorus', '合唱/重叠', 18, ago(200)),
    ],
  }
  const p3: Project = {
    id: 'p_demo0003',
    name: '夜曲 (待分离)',
    created_at: ago(20),
    updated_at: ago(20),
    state: 'imported',
    source: {
      filename: '夜曲.mp3',
      rel: 'original/夜曲.mp3',
      duration: 16,
      sample_rate: 44100,
      channels: 2,
      format: 'mp3',
      size: 5_140_880,
    },
    options: null,
    stems: [],
  }
  return [p1, p2, p3]
}

function demoModels(): Model[] {
  return [
    {
      id: '星野',
      dir: `${WORKSPACE}/models/rvc/星野`,
      name: '星野',
      source: 'trained',
      checkpoints: [
        {
          id: 'c_xingye_20',
          label: '第 20 轮 · step 120',
          epoch: 20,
          step: 120,
          filename: '星野_20e_120s.pth',
          rel: '星野_20e_120s.pth',
          preview_rel: 'previews/星野_20e_120s.mp3',
          preview_duration: 7,
        },
        {
          id: 'c_xingye_40',
          label: '第 40 轮 · step 240',
          epoch: 40,
          step: 240,
          filename: '星野_40e_240s.pth',
          rel: '星野_40e_240s.pth',
          preview_rel: null,
          preview_duration: null,
        },
        {
          id: 'c_xingye_60',
          label: '第 60 轮 · step 360',
          epoch: 60,
          step: 360,
          filename: '星野_60e_360s.pth',
          rel: '星野_60e_360s.pth',
          preview_rel: 'previews/星野_60e_360s.mp3',
          preview_duration: 7,
        },
      ],
      active_checkpoint_id: 'c_xingye_60',
      index_rel: '星野.index',
      created_at: ago(160),
      params: { sample_rate: 40000, f0_method: 'rmvpe' },
    },
    {
      id: '晚风男声',
      dir: `${WORKSPACE}/models/rvc/晚风男声`,
      name: '晚风男声',
      source: 'imported',
      checkpoints: [
        {
          id: 'c_wanfeng_60',
          label: '第 60 轮 · step 360',
          epoch: 60,
          step: 360,
          filename: '晚风男声_60e_360s.pth',
          rel: '晚风男声_60e_360s.pth',
          preview_rel: 'previews/晚风男声_60e_360s.mp3',
          preview_duration: 7,
        },
        {
          id: 'c_wanfeng_100',
          label: '第 100 轮 · step 600',
          epoch: 100,
          step: 600,
          filename: '晚风男声_100e_600s.pth',
          rel: '晚风男声_100e_600s.pth',
          preview_rel: null,
          preview_duration: null,
        },
      ],
      active_checkpoint_id: 'c_wanfeng_60',
      index_rel: null,
      created_at: ago(600),
      params: { sample_rate: 40000, f0_method: 'fcpe' },
    },
  ]
}

function demoRecentJobs(): JobSummary[] {
  return [
    {
      id: 'j_demo_conv',
      task: 'convert',
      status: 'done',
      progress: 100,
      stage: '完成',
      message: '转换完成，已生成 1 条转换轨',
      created_at: ago(10),
      updated_at: ago(9),
    },
    {
      id: 'j_demo_train',
      task: 'train',
      status: 'done',
      progress: 100,
      stage: '完成',
      message: '训练完成，已生成 3 个保存点',
      created_at: ago(160),
      updated_at: ago(150),
    },
    {
      id: 'j_demo_sep',
      task: 'separate',
      status: 'done',
      progress: 100,
      stage: '完成',
      message: '分离完成，已生成 2 个 stems',
      created_at: ago(180),
      updated_at: ago(176),
    },
  ]
}

function defaultDeps(): DepItem[] {
  return [
    {
      id: 'uvr.hq3',
      label: 'UVR · MDX HQ3 人声模型',
      module: 'uvr',
      size_mb: 120,
      filename: 'UVR-MDX-NET-Inst_HQ_3.onnx',
      dest: '/Users/demo/models/uvr/UVR-MDX-NET-Inst_HQ_3.onnx',
      kind: 'file',
    },
    {
      id: 'uvr.kim',
      label: 'UVR · Kim Vocal 2 人声模型',
      module: 'uvr',
      size_mb: 110,
      filename: 'Kim_Vocal_2.onnx',
      dest: '/Users/demo/models/uvr/Kim_Vocal_2.onnx',
      kind: 'file',
    },
    {
      id: 'uvr.karaoke',
      label: 'UVR · HP-Karaoke 人声模型',
      module: 'uvr',
      size_mb: 55,
      filename: '5_HP-Karaoke-UVR.pth',
      dest: '/Users/demo/models/uvr/5_HP-Karaoke-UVR.pth',
      kind: 'file',
    },
    {
      id: 'uvr.dereverb',
      label: 'UVR · 去混响模型（DeEcho-DeReverb）',
      module: 'uvr',
      size_mb: 90,
      filename: 'UVR-DeEcho-DeReverb.pth',
      dest: '/Users/demo/models/uvr/UVR-DeEcho-DeReverb.pth',
      kind: 'file',
    },
    {
      id: 'uvr.denoise',
      label: 'UVR · 降噪模型（DeNoise）',
      module: 'uvr',
      size_mb: 121,
      filename: 'UVR-DeNoise.pth',
      dest: '/Users/demo/models/uvr/UVR-DeNoise.pth',
      kind: 'file',
    },
    {
      id: 'rvc.contentvec',
      label: 'RVC · ContentVec 编码器',
      module: 'rvc',
      size_mb: 380,
      filename: 'pytorch_model.bin',
      dest: '/Users/demo/rvc/Applio/rvc/models/embedders/contentvec/pytorch_model.bin',
      kind: 'file',
    },
    {
      id: 'rvc.rmvpe',
      label: 'RVC · RMVPE 音高模型',
      module: 'rvc',
      size_mb: 180,
      filename: 'rmvpe.pt',
      dest: '/Users/demo/rvc/Applio/rvc/models/predictors/rmvpe.pt',
      kind: 'file',
    },
    {
      id: 'rvc.fcpe',
      label: 'RVC · FCPE 音高模型',
      module: 'rvc',
      size_mb: 170,
      filename: 'fcpe.pt',
      dest: '/Users/demo/rvc/Applio/rvc/models/predictors/fcpe.pt',
      kind: 'file',
    },
    {
      id: 'rvc.f0G40k',
      label: 'RVC · 训练预训练模型 f0G40k',
      module: 'rvc',
      size_mb: 60,
      filename: 'f0G40k.pth',
      dest: '/Users/demo/rvc/Applio/rvc/models/pretraineds/hifi-gan/f0G40k.pth',
      kind: 'file',
    },
    {
      id: 'rvc.f0D40k',
      label: 'RVC · 训练预训练模型 f0D40k',
      module: 'rvc',
      size_mb: 60,
      filename: 'f0D40k.pth',
      dest: '/Users/demo/rvc/Applio/rvc/models/pretraineds/hifi-gan/f0D40k.pth',
      kind: 'file',
    },
    {
      id: 'diarization.segmentation',
      label: '多人声 · 说话人分割模型（sherpa-onnx）',
      module: 'diarization',
      size_mb: 40,
      dest: `${WORKSPACE}/models/diarization/segmentation`,
      kind: 'tar.bz2',
    },
    {
      id: 'diarization.embedding',
      label: '多人声 · 说话人 Embedding 模型（sherpa-onnx）',
      module: 'diarization',
      size_mb: 30,
      dest: `${WORKSPACE}/models/diarization/embedding`,
      kind: 'tar.bz2',
    },
  ]
}

function buildSeed(scenario: string): Seed {
  const sc = ['demo', 'firstrun', 'deps', 'nomodel'].includes(scenario) ? scenario : 'demo'
  if (sc === 'firstrun') {
    const deps = defaultDeps()
    return {
      state: {
        version: '0.1.0',
        platform: 'darwin',
        workspace: WORKSPACE,
        engines: {
          uvr: {
            ok: false,
            python: '',
            message: '未找到 UVR 环境（需要安装 audio-separator）',
            models: { hq3: false, kim: false, karaoke: false, dereverb: false, denoise: false },
            aux: false,
          },
          rvc: {
            ok: false,
            dir: '',
            python: '',
            message: '未找到 RVC（Applio）环境',
            pretraineds: { contentvec: false, rmvpe: false, fcpe: false, swift: false, f0G40k: false, f0D40k: false },
          },
          diarization: { ok: false, message: '未安装 sherpa-onnx（多人声分离不可用）', num_speakers: 0 },
        },
        deps,
        models: [],
        projects: [],
        active_project_id: null,
        settings: {
          uvr_python: '',
          rvc_dir: '',
          rvc_python: '',
          uvr_models_dir: '',
          rvc_models_dir: `${WORKSPACE}/models/rvc`,
          ffmpeg: '',
        },
        recent_jobs: [],
        task_errors: {},
        tasks: ALL_TASKS,
      },
      uploads: new Map(),
      nextTs: 1000,
    }
  }

  const engines: AppState['engines'] = {
    uvr: {
      ok: true,
      python: DEMO_SETTINGS.uvr_python,
      message: '',
      models: { hq3: true, kim: true, karaoke: true, dereverb: true, denoise: true },
      aux: true,
    },
    rvc: {
      ok: true,
      dir: DEMO_SETTINGS.rvc_dir,
      python: DEMO_SETTINGS.rvc_python,
      message: '',
      pretraineds: { contentvec: true, rmvpe: true, fcpe: true, swift: true, f0G40k: true, f0D40k: true },
    },
    diarization: { ok: true, message: '', num_speakers: 2 },
  }
  let deps: DepItem[] = []
  if (sc === 'deps') {
    engines.uvr.models = { hq3: true, kim: true, karaoke: true, dereverb: true, denoise: false }
    engines.rvc.pretraineds = { contentvec: true, rmvpe: true, fcpe: true, swift: false, f0G40k: true, f0D40k: true }
    deps = [
      {
        id: 'uvr.denoise',
        label: 'UVR · 降噪模型（DeNoise）',
        module: 'uvr',
        size_mb: 121,
        filename: 'UVR-DeNoise.pth',
        dest: '/Users/demo/models/uvr/UVR-DeNoise.pth',
        kind: 'file',
      },
      {
        id: 'rvc.swift',
        label: 'RVC · Swift 音高模型',
        module: 'rvc',
        size_mb: 78,
        filename: 'swift.onnx',
        dest: '/Users/demo/rvc/Applio/rvc/models/predictors/swift.onnx',
        kind: 'file',
      },
    ]
  }
  const models = sc === 'nomodel' ? [] : demoModels()
  return {
    state: {
      version: '0.1.0',
      platform: 'darwin',
      workspace: WORKSPACE,
      engines,
      deps,
      models,
      projects: demoProjects(),
      active_project_id: sc === 'nomodel' ? 'p_demo0003' : 'p_demo0001',
      settings: { ...DEMO_SETTINGS },
      recent_jobs: sc === 'nomodel' ? [] : demoRecentJobs(),
      task_errors: {},
      tasks: ALL_TASKS,
    },
    uploads: new Map(),
    nextTs: 1000,
  }
}

/* ========================================================================== mock server */

export function installMockBridge(options: MockOptions = {}): void {
  if (typeof window === 'undefined') return
  const scenario = options.scenario || 'demo'
  const seed = buildSeed(scenario)
  const state = seed.state
  const jobs = new Map<string, InternalJob>()
  const jobOrder: string[] = []
  let jobSeq = 0

  /* ------------------------------------------------------------ jobs */

  function touch(job: InternalJob): void {
    job.updated_at = nowIso()
  }

  function report(job: InternalJob, patch: { progress?: number; stage?: string; message?: string }): void {
    if (job.status === 'queued') job.status = 'running'
    if (patch.progress != null) job.progress = clamp(patch.progress, 0, 100)
    if (patch.stage != null) job.stage = patch.stage
    if (patch.message != null) job.message = patch.message
    touch(job)
  }

  function log(job: InternalJob, line: string): void {
    job.log.push(line)
    if (job.log.length > 1200) job.log = job.log.slice(-1200)
    touch(job)
  }

  function summary(job: InternalJob): JobSummary {
    return {
      id: job.id,
      task: job.task,
      status: job.status,
      progress: Math.round(job.progress * 10) / 10,
      stage: job.stage,
      message: job.message,
      created_at: job.created_at,
      updated_at: job.updated_at,
    }
  }

  function toJobDto(job: InternalJob): Job {
    return {
      id: job.id,
      task: job.task,
      status: job.status,
      progress: Math.round(job.progress * 10) / 10,
      stage: job.stage,
      message: job.message,
      log: [...job.log],
      result: job.result ? clone(job.result) : null,
      error: job.error,
      created_at: job.created_at,
      updated_at: job.updated_at,
    }
  }

  function listJobs(limit = 20): JobSummary[] {
    const ids = jobOrder.slice(-Math.max(1, limit))
    return ids
      .map((id) => jobs.get(id))
      .filter((j): j is InternalJob => !!j)
      .reverse()
      .map(summary)
  }

  function hasRunningForProject(pid: string): boolean {
    for (const j of jobs.values()) {
      if ((j.status === 'queued' || j.status === 'running') && j.params.project_id === pid) return true
    }
    return false
  }

  async function runJob(job: InternalJob, runner: (job: InternalJob) => Promise<Record<string, unknown>>): Promise<void> {
    await sleep(320)
    if (job.status !== 'queued') return
    job.status = 'running'
    touch(job)
    try {
      const result = await runner(job)
      job.result = result ?? {}
      job.progress = 100
      job.status = 'done'
      job.stage = job.stage || '完成'
      job.message = job.message || '完成'
      touch(job)
      job.log.push('== 任务完成 ==')
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err)
      job.status = 'error'
      job.error = msg
      job.message = msg
      job.log.push(`ERROR: ${msg}`)
      touch(job)
    }
  }

  function submitJob(task: string, params: Params): { id: string } {
    const id = `j_${++jobSeq}_${randHex(4)}`
    const job: InternalJob = {
      id,
      task,
      status: 'queued',
      progress: 0,
      stage: '已提交',
      message: '等待开始…',
      log: [],
      result: null,
      error: null,
      created_at: nowIso(),
      updated_at: nowIso(),
      params: params || {},
    }
    jobs.set(id, job)
    jobOrder.push(id)
    return { id }
  }

  /* ------------------------------------------------------------ state helpers */

  function getStateDto(): AppState {
    return clone(state)
  }

  function findProject(pid: string): Project | undefined {
    return state.projects.find((p) => p.id === pid)
  }

  function findStemIn(project: Project, sid: string): Stem | undefined {
    return (project.stems || []).find((s) => s.id === sid)
  }

  function stemPayload(stem: Stem): AudioPayload {
    const kind = stem.kind
    const dur = stem.duration || 14
    return makeAudio(kind, dur, hashStr(stem.id))
  }

  function projectPayloadForAudio(project: Project): AudioPayload {
    // Unused helper kept for clarity.
    return makeAudio('vocals', project.source?.duration || 14, hashStr(project.id))
  }

  function ensureActiveAfterDelete(): void {
    if (state.active_project_id && !findProject(state.active_project_id)) {
      state.active_project_id = state.projects.length ? state.projects[0].id : null
    }
  }

  function projectFromPath(path: string, index: number): Project {
    const upload = seed.uploads.get(path)
    const rawName = upload?.name || path.split(/[\\/]/).pop() || `导入歌曲 ${index + 1}`
    const cleanName = rawName.replace(/^\d{10,}_/, '')
    const extMatch = /\.([A-Za-z0-9]+)$/.exec(cleanName)
    const ext = extMatch ? extMatch[1].toLowerCase() : 'mp3'
    const baseName = extMatch ? cleanName.slice(0, -extMatch[0].length) : cleanName
    const duration = 12 + (hashStr(cleanName) % 7)
    const pid = newPid()
    const now = nowIso()
    return {
      id: pid,
      name: baseName || '未命名歌曲',
      created_at: now,
      updated_at: now,
      state: 'imported',
      source: {
        filename: cleanName,
        rel: `original/${baseName}.${ext === 'ncm' ? 'mp3' : ext}`,
        duration,
        sample_rate: 44100,
        channels: 2,
        format: ext === 'ncm' ? 'mp3' : ext,
        size: 4_000_000 + (hashStr(cleanName) % 3_000_000),
      },
      options: null,
      stems: [],
    }
  }

  /* ------------------------------------------------------------ task runners */

  async function runImport(job: InternalJob): Promise<Record<string, unknown>> {
    const paths: string[] = Array.isArray(job.params.paths) ? job.params.paths.filter((p: unknown) => typeof p === 'string') : []
    if (!paths.length) throw new Error('RuntimeError: 未提供导入路径')
    log(job, `== 开始导入 ${paths.length} 个文件 ==`)
    const projectIds: string[] = []
    for (let i = 0; i < paths.length; i++) {
      const path = paths[i]
      const name = seed.uploads.get(path)?.name || path.split(/[\\/]/).pop() || path
      const base = clamp(6 + (i / paths.length) * 82, 0, 100)
      report(job, { progress: base, stage: '导入歌曲', message: `正在处理 ${name}` })
      log(job, `== 导入 ${name} ==`)
      if (/bad|损坏|corrupt/i.test(name)) {
        log(job, `导入失败: ${name} 无法识别为音频`)
        continue
      }
      if (/\.ncm$/i.test(name)) {
        await sleep(220)
        log(job, '检测到 .ncm，调用 ncmdump 解密…')
        report(job, { progress: base + 4, message: `${name} 解密完成` })
        log(job, '解密完成，得到标准音频')
      }
      await sleep(140)
      log(job, '复制音频到项目 original/ 目录…')
      report(job, { progress: base + 8, message: `${name} 复制完成` })
      await sleep(140)
      log(job, '分析音频元数据（ffprobe）…')
      const project = projectFromPath(path, i)
      // Reuse hash-based deterministic project data, but keep unique id.
      state.projects.unshift(project)
      state.active_project_id = project.id
      projectIds.push(project.id)
      log(job, `已创建项目「${project.name}」(${project.id})，时长 ${project.source?.duration}s`)
      report(job, { progress: base + 12, message: `已创建项目「${project.name}」` })
    }
    if (!projectIds.length) throw new Error('RuntimeError: 导入失败：没有可用文件（请检查文件格式或解密是否成功）')
    state.active_project_id = projectIds[projectIds.length - 1]
    report(job, { progress: 100, stage: '完成', message: `已导入 ${projectIds.length} 个项目` })
    log(job, `== 导入完成：${projectIds.length} 个项目 ==`)
    return { project_ids: projectIds, active_project_id: state.active_project_id }
  }

  async function runSeparate(job: InternalJob): Promise<Record<string, unknown>> {
    const pid = String(job.params.project_id || '')
    const project = findProject(pid)
    if (!project) throw new Error(`RuntimeError: 项目不存在或已被删除: ${pid}`)
    const opts = {
      vocal_model: job.params.options?.vocal_model || 'hq3',
      dereverb: job.params.options?.dereverb !== false,
      denoise: job.params.options?.denoise !== false,
      multi_singer: !!job.params.options?.multi_singer,
    }
    const uvr = state.engines.uvr
    if (!uvr.ok) throw new Error('RuntimeError: UVR 引擎未就绪，无法分离')
    const modelName = opts.vocal_model === 'kim' ? 'Kim Vocal 2' : opts.vocal_model === 'karaoke' ? 'HP-Karaoke' : 'MDX HQ3'
    const modelFile =
      opts.vocal_model === 'kim' ? 'Kim_Vocal_2.onnx' : opts.vocal_model === 'karaoke' ? '5_HP-Karaoke-UVR.pth' : 'UVR-MDX-NET-Inst_HQ_3.onnx'
    log(job, '== 开始分离 ==')
    log(job, `原曲：${project.source?.filename || project.name}（${project.source?.duration || '?'}s）`)
    log(job, `选项：模型=${modelName} 去混响=${opts.dereverb ? '开' : '关'} 降噪=${opts.denoise ? '开' : '关'} 多人声=${opts.multi_singer ? '开' : '关'}`)
    report(job, { progress: 4, stage: '准备分离', message: '分析原曲并准备临时目录…' })
    await sleep(420)
    report(job, { progress: 14, stage: 'UVR 人声/伴奏分离', message: `加载模型 ${modelFile}` })
    log(job, '运行 audio-separator…')
    log(job, `[UVR] 模型: ${modelFile}`)
    await sleep(500)
    log(job, '[UVR] 正在分离 人声 / 伴奏…')
    report(job, { progress: 34, stage: 'UVR 人声/伴奏分离', message: '正在分离人声与伴奏（约 50%）' })
    await sleep(900)
    log(job, '[UVR] 100% 完成，输出 instrumental.wav / vocals_raw.wav')
    report(job, { progress: 48, stage: 'UVR 人声/伴奏分离', message: '伴奏与人声已分离' })
    await sleep(360)

    let progress = 50
    if (opts.dereverb) {
      report(job, { progress: 56, stage: '去混响', message: '运行 UVR-DeEcho-DeReverb…' })
      log(job, '运行 UVR-DeEcho-DeReverb（去混响）…')
      await sleep(700)
      log(job, '去混响完成')
      progress = 64
    }
    if (opts.denoise) {
      report(job, { progress: 68, stage: '降噪', message: '运行 UVR-DeNoise…' })
      log(job, '运行 UVR-DeNoise（降噪）…')
      await sleep(650)
      log(job, '降噪完成')
      progress = 74
    }

    const diarDepsMissing = (state.deps || []).some((d) => d.module === 'diarization')
    const canDiar = !!state.engines.diarization?.ok && !diarDepsMissing
    let stemsOut: Stem[] = []
    const now = nowIso()
    if (opts.multi_singer) {
      if (!canDiar) {
        log(job, '多人声模型不可用，已自动降级为单人声输出')
      } else {
        report(job, { progress: 82, stage: '多人声分轨', message: '运行 sherpa-onnx 说话人分离…' })
        log(job, '运行 sherpa-onnx 离线说话人分离…')
        await sleep(800)
        log(job, '检测到 2 位说话人：人声 A / 人声 B')
        log(job, '提取同时发声的重叠段 → 合唱/重叠')
        progress = 88
      }
    }

    report(job, { progress: Math.max(progress, 90), stage: '清理中间产物', message: '清理中间文件，仅保留最终 stem…' })
    log(job, '清理中间文件（原始人声 / 去混响中间 / 降噪中间 / 临时 wav）…')
    await sleep(450)
    log(job, '仅保留最终 stem，中间产物已清理')

    const dur = project.source?.duration || 14
    const vocalLabel =
      opts.dereverb && opts.denoise
        ? '人声（已去混响/降噪）'
        : opts.dereverb
          ? '人声（已去混响）'
          : opts.denoise
            ? '人声（已降噪）'
            : '人声'
    stemsOut.push(stem(newSid(), 'instrumental', '伴奏', dur, now))
    if (opts.multi_singer && canDiar) {
      stemsOut.push(stem(newSid(), 'speaker', '人声 A', dur, now))
      stemsOut.push(stem(newSid(), 'speaker', '人声 B', dur, now))
      stemsOut.push(stem(newSid(), 'chorus', '合唱/重叠', dur, now))
    } else {
      stemsOut.push(stem(newSid(), 'vocals', vocalLabel, dur, now))
    }
    project.stems = stemsOut
    project.state = 'separated'
    project.options = opts
    project.updated_at = now
    log(job, `生成最终片段：${stemsOut.map((s) => s.label).join('、')}`)
    report(job, { progress: 100, stage: '完成', message: `分离完成，已生成 ${stemsOut.length} 个 stems` })
    return { stem_ids: stemsOut.map((s) => s.id) }
  }

  async function runConvert(job: InternalJob): Promise<Record<string, unknown>> {
    const pid = String(job.params.project_id || '')
    const project = findProject(pid)
    if (!project) throw new Error(`RuntimeError: 项目不存在或已被删除: ${pid}`)
    if (!state.engines.rvc.ok) throw new Error('RuntimeError: RVC 引擎（Applio）未就绪')
    const model = state.models.find((m) => m.id === job.params.model_id)
    if (!model) throw new Error(`RuntimeError: 模型不存在: ${job.params.model_id}`)
    const cp = model.checkpoints.find((c) => c.id === job.params.checkpoint_id)
    if (!cp) throw new Error(`RuntimeError: 保存点不存在: ${job.params.checkpoint_id}`)
    const stemIds: string[] = Array.isArray(job.params.stem_ids) ? job.params.stem_ids : []
    if (!stemIds.length) throw new Error('RuntimeError: 未选择要转换的源人声')
    const sources: Stem[] = []
    for (const sid of stemIds) {
      const s = findStemIn(project, sid)
      if (!s) throw new Error(`RuntimeError: 音轨不存在或已被删除: ${sid}`)
      if (!['vocals', 'speaker', 'chorus'].includes(s.kind)) {
        throw new Error(`RuntimeError: 该音轨不可转换（仅 vocals / speaker / chorus）：${s.label}`)
      }
      sources.push(s)
    }
    const pitch = Number(job.params.pitch) || 0
    const indexRate = job.params.index_rate ?? 0.75
    const protect = job.params.protect ?? 0.33
    const f0 = job.params.f0_method || 'rmvpe'
    log(job, `== 开始转换：${sources.length} 条源人声 → ${model.name} ==`)
    log(job, `模型：${model.id} · 保存点：${cp.label}${cp.filename ? `（${cp.filename}）` : ''}`)
    log(job, `参数：pitch=${pitch} index_rate=${indexRate} protect=${protect} f0_method=${f0}`)
    report(job, { progress: 6, stage: '加载模型', message: `加载 ${cp.filename || cp.label}` })
    await sleep(650)
    log(job, '推理引擎初始化完成（Applio core.py infer）')
    const newIds: string[] = []
    const n = sources.length
    for (let i = 0; i < n; i++) {
      const src = sources[i]
      const startP = 10 + (i / n) * 80
      report(job, {
        progress: startP,
        stage: `转换人声 ${i + 1}/${n}`,
        message: `${src.label} → ${model.name}`,
      })
      log(job, `== 转换 ${src.label} → ${model.name} ==`)
      const segs = Math.max(1, Math.round((src.duration || 14) / 2))
      for (let k = 1; k <= segs; k++) {
        await sleep(150)
        report(job, {
          progress: startP + (k / segs) * (78 / n),
          stage: `转换人声 ${i + 1}/${n}`,
          message: `${src.label} → ${model.name}（${Math.round((k / segs) * 100)}%）`,
        })
        if (k === 1 || k === segs || k === Math.ceil(segs / 2)) {
          log(job, `[infer] ${src.label} ${Math.round((k / segs) * 100)}%`)
        }
      }
      log(job, `完成：${src.label} → ${model.name}`)
    }
    report(job, { progress: 94, stage: '写入转换结果', message: '保存转换后人声并更新项目…' })
    await sleep(300)
    // Replace any previous conversion for the same source + model (latest wins).
    project.stems = (project.stems || []).filter((s) => !(s.kind === 'converted' && s.source_stem_id && model.id === s.model_id && stemIds.includes(s.source_stem_id)))
    for (const src of sources) {
      const cid = newSid()
      const newStem: Stem = stem(cid, 'converted', `${src.label} → ${model.name}`, src.duration || 14, nowIso(), {
        source_stem_id: src.id,
        model_id: model.id,
        checkpoint_id: cp.id,
        model_label: model.name,
        sample_rate: src.sample_rate || 44100,
        channels: 1,
      })
      project.stems.push(newStem)
      newIds.push(cid)
    }
    project.updated_at = nowIso()
    log(job, `生成转换轨：${newIds.map((id) => findStemIn(project, id)?.label || id).join('、')}`)
    report(job, { progress: 100, stage: '完成', message: `转换完成，已生成 ${newIds.length} 条转换轨` })
    return { converted_stem_ids: newIds }
  }

  async function runTrain(job: InternalJob): Promise<Record<string, unknown>> {
    const name = String(job.params.name || '').trim()
    if (!name) throw new Error('RuntimeError: 模型名称不能为空')
    if (state.models.some((m) => m.id === name || m.name === name)) {
      throw new Error(`RuntimeError: 已存在同名模型，请换一个名称: ${name}`)
    }
    if (!state.engines.rvc.ok) throw new Error('RuntimeError: RVC 引擎（Applio）未就绪，无法训练')
    const sources: Array<{ project_id: string; stem_id: string }> = Array.isArray(job.params.sources) ? job.params.sources : []
    if (!sources.length) throw new Error('RuntimeError: 未选择训练素材')
    const epochs = Number(job.params.epochs) || 60
    const batch = Number(job.params.batch_size) || 4
    const saveEvery = Number(job.params.save_every_epoch) || 10
    const sampleRate = Number(job.params.sample_rate) || 40000
    const f0 = String(job.params.f0_method || 'rmvpe')
    if (!(epochs >= 1 && epochs <= 10000)) throw new Error('RuntimeError: 训练轮数需在 1–10000 之间')
    if (!(batch >= 1 && batch <= 50)) throw new Error('RuntimeError: batch size 需在 1–50 之间')
    if (!(saveEvery >= 1 && saveEvery <= 100)) throw new Error('RuntimeError: 保存间隔需在 1–100 之间')
    if (sampleRate !== 40000) throw new Error('RuntimeError: 当前版本仅支持 sample_rate=40000')
    if (!['rmvpe', 'fcpe'].includes(f0)) throw new Error(`RuntimeError: 不支持的 f0_method: ${f0}`)

    let totalDur = 0
    for (const src of sources) {
      const p = findProject(src.project_id)
      const s = p ? findStemIn(p, src.stem_id) : undefined
      if (s) totalDur += s.duration || 0
    }
    log(job, `== 开始训练：${name} ==`)
    log(job, `素材：${sources.length} 段，共约 ${Math.round(totalDur)} 秒`)
    log(job, `参数：epochs=${epochs} batch_size=${batch} save_every_epoch=${saveEvery} sample_rate=${sampleRate} f0_method=${f0}`)
    report(job, { progress: 2, stage: '准备训练数据', message: '拷贝素材并转为 44.1k 单声道…' })
    await sleep(450)
    log(job, '运行 Applio preprocess（预处理切片）…')
    report(job, { progress: 5, stage: '预处理切片', message: '切片为训练片段…' })
    await sleep(550)
    log(job, '预处理完成')
    report(job, { progress: 8, stage: '提取特征', message: '提取 ContentVec 特征与 F0…' })
    log(job, '运行 Applio extract（特征提取）…')
    await sleep(650)
    log(job, '特征提取完成')

    const model: Model = {
      id: name,
      dir: `${state.settings.rvc_models_dir || `${WORKSPACE}/models/rvc`}/${name}`,
      name,
      source: 'trained',
      checkpoints: [],
      active_checkpoint_id: null,
      index_rel: null,
      created_at: nowIso(),
      params: { sample_rate: sampleRate, f0_method: f0, epochs, batch_size: batch, save_every_epoch: saveEvery },
    }
    state.models.unshift(model)

    const previewSource = job.params.preview || sources[0]
    const previewProject = findProject(previewSource?.project_id)
    const previewStem = previewProject ? findStemIn(previewProject, previewSource?.stem_id) : undefined
    log(job, `试听参考：${previewProject?.name || '自动'} · ${previewStem?.label || '最长素材'}`)
    log(job, '开始训练（--save-every-weights）…')

    const totalMs = clamp(epochs * 110, 2600, 9000)
    const perEpoch = totalMs / epochs
    for (let epoch = 1; epoch <= epochs; epoch++) {
      await sleep(perEpoch)
      const progress = 10 + (epoch / epochs) * 76
      const step = epoch * 6
      report(job, {
        progress,
        stage: `训练中 · 第 ${epoch} / ${epochs} 轮`,
        message: `epoch=${epoch}/${epochs}`,
      })
      if (epoch === 1 || epoch === epochs || epoch % Math.max(1, Math.floor(epochs / 8)) === 0) {
        log(job, `epoch=${epoch} step=${step} loss_g=${(1.8 - epoch / epochs * 0.9).toFixed(3)} loss_d=${(1.2 - epoch / epochs * 0.5).toFixed(3)}`)
      }
      if (epoch % saveEvery === 0 || epoch === epochs) {
        const cpId = newCid()
        const filename = `${name}_${epoch}e_${step}s.pth`
        model.checkpoints.push({
          id: cpId,
          label: `第 ${epoch} 轮 · step ${step}`,
          epoch,
          step,
          filename,
          rel: filename,
          preview_rel: null,
          preview_duration: null,
        })
        model.active_checkpoint_id = cpId
        log(job, `保存保存点：${filename}`)
      }
    }
    report(job, { progress: 90, stage: '生成索引', message: '训练索引文件…' })
    log(job, '运行 Applio index（生成索引）…')
    await sleep(450)
    model.index_rel = `${name}.index`
    log(job, `索引已生成：${model.index_rel}`)

    report(job, { progress: 94, stage: '生成试听', message: `为 ${model.checkpoints.length} 个保存点生成 12 秒试听…` })
    for (const cp of model.checkpoints) {
      await sleep(140)
      const base = (cp.filename || `${name}_${cp.epoch}e_${cp.step}s.pth`).replace(/\.pth$/i, '')
      cp.preview_rel = `previews/${base}.mp3`
      cp.preview_duration = 7
      log(job, `生成试听：${cp.label}（${cp.preview_rel}）`)
    }
    if (model.checkpoints.length) {
      model.active_checkpoint_id = model.checkpoints[model.checkpoints.length - 1].id
    }
    report(job, { progress: 100, stage: '完成', message: `训练完成，已生成 ${model.checkpoints.length} 个保存点` })
    log(job, `模型已就绪：${name}，共 ${model.checkpoints.length} 个保存点`)
    return { model_id: model.id }
  }

  async function runPreview(job: InternalJob): Promise<Record<string, unknown>> {
    const model = state.models.find((m) => m.id === job.params.model_id)
    if (!model) throw new Error(`RuntimeError: 模型不存在: ${job.params.model_id}`)
    if (!model.checkpoints.length) throw new Error('RuntimeError: 该模型没有保存点，无法生成试听')
    const missing = model.checkpoints.filter((c) => !c.preview_rel)
    if (!missing.length) {
      log(job, '所有保存点均已存在试听音频，无需生成')
      report(job, { progress: 100, stage: '完成', message: '所有保存点已有试听' })
      return { previews: [] }
    }
    const project = job.params.project_id ? findProject(job.params.project_id) : null
    const refStem = project && job.params.stem_id ? findStemIn(project, job.params.stem_id) : undefined
    const hasExistingPreview = model.checkpoints.some((c) => c.preview_rel)
    const hasReference = !!refStem || hasExistingPreview
    if (!hasReference) {
      throw new Error('RuntimeError: 没有可用的参考音频，请先选一个已分离的人声作为参考')
    }
    log(job, '== 生成保存点试听 ==')
    log(job, `模型：${model.name}，待生成 ${missing.length} 个保存点`)
    log(job, `参考音频：${refStem ? `${project?.name || ''} · ${refStem.label}` : '模型自带参考 / 已有试听'}`)
    report(job, { progress: 6, stage: '准备参考音频', message: '加载参考音频并截取前 12 秒…' })
    await sleep(500)
    const previews: Array<{ checkpoint_id: string; preview_rel: string }> = []
    for (let i = 0; i < missing.length; i++) {
      const cp = missing[i]
      const base = (cp.filename || `${model.name}_${cp.epoch}e_${cp.step}s.pth`).replace(/\.pth$/i, '')
      report(job, {
        progress: 12 + ((i + 0.4) / missing.length) * 82,
        stage: '生成试听',
        message: `${cp.label}（${i + 1}/${missing.length}）`,
      })
      log(job, `推理生成试听：${cp.label}…`)
      await sleep(520)
      cp.preview_rel = `previews/${base}.mp3`
      cp.preview_duration = 7
      previews.push({ checkpoint_id: cp.id, preview_rel: cp.preview_rel })
      log(job, `试听已生成：${cp.preview_rel}`)
    }
    report(job, { progress: 100, stage: '完成', message: `已生成 ${previews.length} 个试听` })
    return { previews }
  }

  async function runExport(job: InternalJob): Promise<Record<string, unknown>> {
    const pid = String(job.params.project_id || '')
    const project = findProject(pid)
    if (!project) throw new Error(`RuntimeError: 项目不存在或已被删除: ${pid}`)
    const fmt = job.params.format === 'mp3' ? 'mp3' : 'wav'
    const tracks: Array<{ stem_id: string; gain_db?: number; pan?: number; muted?: boolean }> = Array.isArray(job.params.tracks)
      ? job.params.tracks
      : []
    if (!tracks.length) throw new Error('RuntimeError: 没有可导出的音轨')
    const audible = tracks.filter((t) => !t.muted)
    if (!audible.length) throw new Error('RuntimeError: 没有可导出的音轨（全部被静音）')
    const masterGain = Number(job.params.master_gain_db) || 0
    log(job, '== 开始导出混音 ==')
    log(job, `格式：${fmt.toUpperCase()}，主音量：${masterGain > 0 ? '+' : ''}${masterGain} dB`)
    report(job, { progress: 6, stage: '准备音轨', message: '读取原始 WAV 音轨…' })
    await sleep(450)
    let duration = 0
    for (const t of tracks) {
      const s = findStemIn(project, t.stem_id)
      if (!s) {
        log(job, `跳过不存在的音轨：${t.stem_id}`)
        continue
      }
      if (t.muted) {
        log(job, `跳过（静音）：${s.label}`)
      } else {
        log(job, `参与混音：${s.label}  gain=${Number(t.gain_db) || 0}dB  pan=${Number(t.pan) || 0}`)
        duration = Math.max(duration, s.duration || 0)
      }
    }
    report(job, { progress: 34, stage: '混音计算', message: 'numpy 求和 + 等功率声像平衡…' })
    await sleep(700)
    log(job, '硬性混音（16-bit PCM 求和）…')
    log(job, `长度按最长音轨：${duration.toFixed(1)}s`)
    report(job, { progress: 62, stage: '写入文件', message: '渲染并写入导出文件…' })
    await sleep(550)
    if (fmt === 'mp3') {
      if (!state.settings.ffmpeg) {
        throw new Error('RuntimeError: MP3 编码不可用：未检测到 ffmpeg，请改导 WAV 或在设置中指定 FFmpeg 路径')
      }
      report(job, { progress: 80, stage: '编码 MP3', message: '调用 FFmpeg 编码 MP3…' })
      log(job, '调用 ffmpeg 编码 MP3（192 kbps）…')
      await sleep(600)
    }
    const ts = new Date()
    const stamp = `${ts.getFullYear()}${String(ts.getMonth() + 1).padStart(2, '0')}${String(ts.getDate()).padStart(2, '0')}_${String(ts.getHours()).padStart(2, '0')}${String(ts.getMinutes()).padStart(2, '0')}${String(ts.getSeconds()).padStart(2, '0')}`
    const rel = `exports/mix_${stamp}.${fmt}`
    const abs = `${WORKSPACE}/projects/${pid}/${rel}`
    await sleep(300)
    log(job, `已保存：${abs}`)
    report(job, { progress: 100, stage: '完成', message: `导出完成：${rel}` })
    return { rel, path: abs, duration: Number(duration.toFixed(2)) }
  }

  async function runDownload(job: InternalJob): Promise<Record<string, unknown>> {
    const deps = state.deps || []
    if (!deps.length) {
      log(job, '所有依赖均已就绪。')
      report(job, { progress: 100, stage: '完成', message: '没有需要下载的依赖' })
      return { downloaded: [] }
    }
    log(job, `== 开始下载缺失依赖：${deps.length} 项 ==`)
    const done: string[] = []
    for (let i = 0; i < deps.length; i++) {
      const dep = deps[i]
      const label = dep.label || dep.id
      report(job, {
        progress: (i / deps.length) * 100,
        stage: '下载依赖',
        message: `准备下载：${label}`,
      })
      log(job, `== 下载 ${label}（${dep.id}）==`)
      log(job, `尝试镜像源…`)
      await sleep(340)
      report(job, {
        progress: ((i + 0.55) / deps.length) * 100,
        stage: '下载依赖',
        message: `${label} 下载中 ${Math.round(((i + 0.55) / deps.length) * 100)}%`,
      })
      log(job, `下载完成并校验：${dep.filename || dep.dest || dep.id}`)
      if (dep.module === 'uvr' && dep.id.startsWith('uvr.')) {
        const key = dep.id.slice(4)
        if (key === 'aux' || key.startsWith('aux.') || key.startsWith('json')) {
          state.engines.uvr.aux = true
        } else {
          state.engines.uvr.models = { ...(state.engines.uvr.models || {}), [key]: true }
        }
      } else if (dep.module === 'rvc' && dep.id.startsWith('rvc.')) {
        const key = dep.id.slice(4)
        state.engines.rvc.pretraineds = { ...(state.engines.rvc.pretraineds || {}), [key]: true }
      }
      done.push(dep.id)
      await sleep(180)
    }
    state.deps = []
    report(job, { progress: 100, stage: '完成', message: `完成 ${done.length}/${deps.length}` })
    log(job, `== 依赖下载完成：${done.length}/${deps.length} ==`)
    return { downloaded: done }
  }

  /* ------------------------------------------------------------ API */

  const api = {
    ping: async (): Promise<{ ok: boolean; version: string }> => {
      await sleep(30)
      return { ok: true, version: '0.1.0-mock' }
    },

    get_state: async (): Promise<AppState> => {
      await sleep(140)
      const dto = getStateDto()
      dto.recent_jobs = listJobs(12)
      return dto
    },

    submit: async (task: string, params?: Params): Promise<{ id: string }> => {
      await sleep(140)
      if (!ALL_TASKS.includes(task)) {
        throw new Error(`RuntimeError: unknown task: ${task}`)
      }
      const p = params || {}
      const projectExclusive = ['separate', 'convert', 'export_mix', 'preview_checkpoints']
      if (projectExclusive.includes(task) && p.project_id && hasRunningForProject(String(p.project_id))) {
        throw new Error('RuntimeError: 该项目有任务正在运行，请等待完成后再试')
      }
      const runners: Record<string, (j: InternalJob) => Promise<Record<string, unknown>>> = {
        import: runImport,
        separate: runSeparate,
        convert: runConvert,
        train: runTrain,
        preview_checkpoints: runPreview,
        export_mix: runExport,
        download_deps: runDownload,
      }
      const runner = runners[task]
      if (!runner) throw new Error(`RuntimeError: unknown task: ${task}`)
      const { id } = submitJob(task, p)
      const job = jobs.get(id)!
      void runJob(job, runner)
      return { id }
    },

    job: async (jobId: string): Promise<Job | null> => {
      await sleep(35)
      const job = jobs.get(jobId)
      return job ? toJobDto(job) : null
    },

    jobs: async (limit = 20): Promise<JobSummary[]> => {
      await sleep(35)
      return listJobs(Number(limit) || 20)
    },

    pick_files: async (): Promise<string[]> => {
      await sleep(420)
      return ['/Users/demo/Music/大概是因为你.ncm', '/Users/demo/Music/海阔天空.flac']
    },

    save_upload: async (filename: string, b64: string): Promise<{ path: string }> => {
      if (!filename) throw new Error('RuntimeError: 文件名为空')
      if (!b64) throw new Error('RuntimeError: 文件内容为空')
      const len = typeof b64 === 'string' ? b64.length : 0
      await sleep(220 + Math.min(800, Math.floor(len / 20000)))
      const safe = String(filename).split(/[\\/]/).pop() || 'upload.bin'
      const ts = Date.now()
      const path = `${WORKSPACE}/uploads/${ts}_${safe}`
      seed.uploads.set(path, { name: safe, b64 })
      return { path }
    },

    audio: async (projectId: string, stemId: string): Promise<AudioPayload> => {
      await sleep(110)
      const project = findProject(projectId)
      if (!project) throw new Error('RuntimeError: 项目不存在')
      const s = findStemIn(project, stemId)
      if (!s) throw new Error('RuntimeError: 音轨不存在')
      if (/missing/i.test(s.rel || '')) throw new Error('RuntimeError: 音频文件已丢失，请重新分离')
      return stemPayload(s)
    },

    checkpoint_audio: async (modelId: string, checkpointId: string): Promise<AudioPayload | null> => {
      await sleep(90)
      const model = state.models.find((m) => m.id === modelId)
      if (!model) throw new Error('RuntimeError: 模型不存在')
      const cp = model.checkpoints.find((c) => c.id === checkpointId)
      if (!cp) throw new Error('RuntimeError: 保存点不存在')
      if (!cp.preview_rel) return null
      return makeAudio('preview', cp.preview_duration || 7, hashStr(`${modelId}:${checkpointId}`))
    },

    delete_project: async (projectId: string): Promise<boolean> => {
      await sleep(120)
      const idx = state.projects.findIndex((p) => p.id === projectId)
      if (idx >= 0) state.projects.splice(idx, 1)
      if (state.active_project_id === projectId) {
        state.active_project_id = state.projects.length ? state.projects[0].id : null
      }
      return true
    },

    delete_stem: async (projectId: string, stemId: string): Promise<boolean> => {
      await sleep(120)
      const project = findProject(projectId)
      if (!project) return false
      const before = project.stems.length
      project.stems = project.stems.filter((s) => s.id !== stemId && s.source_stem_id !== stemId)
      project.updated_at = nowIso()
      return project.stems.length < before
    },

    set_active_project: async (projectId: string | null): Promise<boolean> => {
      await sleep(70)
      if (projectId !== null && !findProject(projectId)) {
        throw new Error(`RuntimeError: project not found: ${projectId}`)
      }
      state.active_project_id = projectId
      return true
    },

    set_active_checkpoint: async (modelId: string, checkpointId: string): Promise<boolean> => {
      await sleep(100)
      const model = state.models.find((m) => m.id === modelId)
      if (!model) throw new Error(`RuntimeError: 模型不存在: ${modelId}`)
      const cp = model.checkpoints.find((c) => c.id === checkpointId)
      if (!cp) throw new Error(`RuntimeError: 保存点不存在: ${checkpointId}`)
      model.active_checkpoint_id = checkpointId
      return true
    },

    delete_model: async (modelId: string): Promise<boolean> => {
      await sleep(120)
      const before = state.models.length
      state.models = state.models.filter((m) => m.id !== modelId)
      return state.models.length < before
    },

    reveal: async (path: string): Promise<boolean> => {
      await sleep(100)
      if (!path) throw new Error('RuntimeError: 路径为空')
      return true
    },

    save_settings: async (patch: Params): Promise<Record<string, string>> => {
      await sleep(120)
      for (const key of ['uvr_python', 'rvc_dir', 'rvc_python', 'uvr_models_dir', 'rvc_models_dir', 'ffmpeg']) {
        if (patch && typeof patch[key] === 'string') state.settings[key] = patch[key]
      }
      // Simulate re-detection so advanced path overrides are testable in mock.
      const s = state.settings
      if (s.uvr_python) {
        state.engines.uvr.ok = true
        state.engines.uvr.python = s.uvr_python
        state.engines.uvr.message = ''
      }
      if (s.rvc_dir && s.rvc_python) {
        state.engines.rvc.ok = true
        state.engines.rvc.dir = s.rvc_dir
        state.engines.rvc.python = s.rvc_python
        state.engines.rvc.message = ''
      }
      if (s.ffmpeg) {
        // ffmpeg is represented in settings only.
      }
      return clone(state.settings) as Record<string, string>
    },

    open_workspace: async (): Promise<boolean> => {
      await sleep(100)
      return true
    },
  }

  window.__MUSICCOVER_MOCK__ = true
  window.pywebview = { api: api as unknown as PywebviewApi }
  // Fire the same event pywebview dispatches once its API is ready.
  setTimeout(() => {
    window.dispatchEvent(new Event('pywebviewready'))
  }, 20)
  // eslint-disable-next-line no-console
  console.info(`[MusicCover mock] bridge installed · scenario=${scenario}`)
  // Silent helper kept out of the public UI; useful for quick console checks.
  void projectPayloadForAudio
  void ensureActiveAfterDelete
}
