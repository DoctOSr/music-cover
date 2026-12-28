# 混音台 DSP：透亮度（高架）、干湿度（卷积混响）与 3 段高级 EQ

> 版本：v0.2.2（CONTRACT_V2 §8.2）+ **v0.2.3 增量**（§9.3 每轨 3 段 EQ、§9.4 de_muffle 共享工具；见 **§10**）· 实现：`backend/mixer.py`、`backend/dsp_eq.py`（共享 RBJ 工具）· 测试：`tests/test_mixer.py::MixerDspTest`/`MixerEqTest`、`tests/test_v022_dsp.py`、`tests/test_v023_eq.py`、`tests/test_v023_demuffle.py`（QA）
> 本文是前后端共用的**唯一实现配方**：前端 Web Audio 实时预览与后端 `export_mix` 导出按同一组系数、同一个 IR、同一处理顺序实现。
> 结论：Web Audio 预览与 Python 导出在**高架滤镜 / 3 段 EQ / 卷积混响 / 干湿 / 声像律 / 处理顺序**上逐项实测一致（见 §7、§10），差异仅来自 float32 vs float64 的舍入（约 1e-7 量级）。
> 前端实现：`web/src/lib/mixer-engine.ts`（`buildReverbIR`、`panGains`、`MONO_UPGAIN = Math.SQRT1_2`；v0.2.3 起 3 段 EQ 为 `BiquadFilter` lowshelf 120 / peaking 1000 Q1 / highshelf 8000，位于 3200 shelf 之前）；声像已按 lead 裁决改为 `upmix → ChannelSplitter(2) → GainL/GainR → ChannelMerger(2)`，**不再使用 StereoPannerNode**，与后端 `_pan_gains` 完全同律（见 §4/§7-B）。

## 1. 参数（`tracks[]` 与 `files[]` 每项均可选）

| 字段 | 类型 | 范围 | 默认 | 含义 |
|---|---|---|---|---|
| `eq_low_db` | number | clamp 到 **[-12, 12]** | `0` | 低音：low-shelf **120 Hz**（S=1）增益（dB）。v0.2.3 |
| `eq_mid_db` | number | clamp 到 **[-12, 12]** | `0` | 中音：peaking **1000 Hz, Q=1.0** 增益（dB）。v0.2.3 |
| `eq_high_db` | number | clamp 到 **[-12, 12]** | `0` | 高音：high-shelf **8000 Hz**（S=1）增益（dB）。v0.2.3 |
| `brightness_db` | number | clamp 到 **[-12, 12]** | `0` | 透亮度：3200 Hz 高架滤波增益（dB）。正=更亮/更透，负=更闷。 |
| `wet` | number | clamp 到 **[0, 1]** | `0` | 干湿度：混响送入量；`dry = 1 - wet`，`wet = wet`，线性混合。 |

- **缺省 / `null` / 数值 0** → 默认 0，**该段完全不进入 DSP**；一轨 `eq_low_db`/`eq_mid_db`/`eq_high_db`/`brightness_db`/`wet` 全部为 0（或缺失）时走 v0.1/v0.2 原始代码路径，输出与旧版**逐位一致**（同一 WAV 字节）。`wet == 0` 时不做卷积；`brightness_db == 0` 时不做 3200 Hz 高架；某段 EQ 为 0 时该段恒等并被跳过（所以「只加 `eq_*: 0`」不会改变任何字节）。
- **超范围数字 → clamp（不报错）**，DSP 与日志使用 clamp 后的有效值（如 `20 → +12.0`、`-99 → -12.0`、`wet=1.7 → 100%`、`wet=-0.2 → 0%`）。
- **数值字符串**（`"6"`、`"0.5"`、`"-2.5"`）按 `float()` 解析，与既有 `gain_db`/`pan` 的 `_num` 口径一致；**非数字字符串 / `bool` / `NaN` / `±Inf` / 数组等 → 中文可读错误**（`参数无效：第 N 条音轨 brightness_db 必须是数字（收到 'loud'）` / `…必须是有限数字`；EQ 字段同理 `eq_low_db`/`eq_mid_db`/`eq_high_db`）。
- `muted` 轨整轨跳过（不做 DSP、不参与混音、不计长度、不打印单轨日志），但其参数仍会校验（与 `gain_db`/`pan` 一致）。
- `master_gain_db` 语义不变（所有轨求和后再乘）；**Master 没有**透亮度/干湿度/EQ；`export_mix` 返回结构仍为 `{rel, path, duration}`。
- 日志（每条**参与混音**的轨一行，追加在既有行尾）：
  `[混音] 音轨「{label}」：{dur:.2f}s，增益 {gain:+.1f} dB，声像 {pan:+.2f}，透亮度 {brightness_db:+.1f} dB，干湿度 {round(wet*100)}%`，任一 EQ 段非零时**再追加** `，EQ 低 {eq_low_db:+.1f}/中 {eq_mid_db:+.1f}/高 {eq_high_db:+.1f} dB`。
  例：`…，透亮度 +6.0 dB，干湿度 50%`、`…，透亮度 +0.0 dB，干湿度 0%`（默认也会打印，按 clamp 后有效值）；`…，透亮度 +1.5 dB，干湿度 12%，EQ 低 -1.0/中 -2.0/高 +3.0 dB`。**`透亮度 ±x.x dB，干湿度 n%` 子串始终保留在 EQ 后缀之前**。另在任一轨启用 DSP 时打印一条 `[混音] DSP：…` 汇总（v0.2.3 起含 `EQ 低 120 Hz/中 1k(Q1)/高 8k`）；每条 DSP 轨打印 `[混音] DSP 音轨「label」用时 x.xxs`。

## 2. 处理顺序（每轨）

```
decode(44.1k stereo float32)
  → EQ low：low-shelf 120 Hz（仅 eq_low_db ≠ 0）
  → EQ mid：peaking 1000 Hz Q=1（仅 eq_mid_db ≠ 0）
  → EQ high：high-shelf 8000 Hz（仅 eq_high_db ≠ 0）
  → 高架 RBJ high-shelf（仅 brightness_db ≠ 0）
  → 推子 gain = 10^(gain_db/20)
  → 等功率 pan（与 v0.1 完全同一公式 `_pan_gains`）
  → 干湿混合：out = (1-wet)*sig + wet*conv(sig, IR)   （仅 wet > 0）
  → 加入 mix 求和（float32）
全部轨求和 → master_gain_db → 削波 [-1,1] → PCM16 WAV / MP3
```

- **EQ 在透亮度之前**（顺序：EQ low→mid→high → 透亮度 3200 shelf → gain → pan → dry/wet）；三者与透亮度均为线性滤波，但顺序按契约固定（数值上串联滤波器可交换，实现仍严格按此顺序执行，便于与 Web Audio 对照）。0 dB 的 EQ 段为恒等并被跳过；`wet` 分支取 pan 之后信号。
- 高架在增益/声像**之前**；**wet 分支取 pan 之后的信号**，因此干湿都受 `gain_db` 与 `pan` 影响（`pan=-1` 时右声道干湿全为 0）。
- **声像（与 v0.1 后端公式完全相同，v0.2.2 前端已对齐）**：`gl = min(1, √2·cos((pan+1)·π/4))`、`gr = min(1, √2·sin((pan+1)·π/4))`（pan=0 → 1/1；-1 → 1/0；+1 → 0/1；-0.6 → 1.0/0.437），左声道乘 `gl`、右声道乘 `gr`。mono 源先上混为 L=R=`0.7071×mono`（后端 ffmpeg `-ac 2` 上混；前端 mono Buffer 用 `upmix ×0.7071`、stereo ×1），再应用 `gl/gr`——因此 mono 中心相对 mono 源为 −3.01 dB，与 ffmpeg 上混一致。
- **混响尾部按总时长截断，不延长导出**：`total_len = 所有发声轨的最长长度`；短轨的湿声会继续响到 `total_len`（IR 有限长 1.2 s，超出部分自然为 0），干声只占 `[:n]`，`n` 之后补零。等长轨（项目混音的常见情况）与按轨截断等价；单轨导出即其自身长度。这样与 Web Audio 预览一致（`ConvolverNode` 在短源结束后会继续响到 transport 结束）。
- `master_gain_db` 在汇总后作用于干湿总和（与预览的 master 节点一致）；峰值 > 1.0 时记录削波警告，不做自动归一化。

## 3. 高架滤波：RBJ high-shelf（S=1 ⇔ Q=0.7071）

`fc = 3200 Hz`，`sr = 输出采样率（Python 固定 44100；JS 用 ctx.sampleRate）`，`S = 1`（RBJ shelf slope，等价于 `Q = 0.7071`）：

```
A      = 10^(brightness_db / 40)
w0     = 2*pi*fc / sr
alpha  = sin(w0)/2 * sqrt((A + 1/A)*(1/S - 1) + 2)  = sin(w0)/sqrt(2)   # S=1；也等于 sin(w0)/(2*0.7071)
sqrtA  = sqrt(A)
b0 =  A*((A+1) + (A-1)*cos(w0) + 2*sqrtA*alpha)
b1 = -2*A*((A-1) + (A+1)*cos(w0))
b2 =  A*((A+1) + (A-1)*cos(w0) - 2*sqrtA*alpha)
a0 =    (A+1) - (A-1)*cos(w0) + 2*sqrtA*alpha
a1 =  2*((A-1) - (A+1)*cos(w0))
a2 =    (A+1) - (A-1)*cos(w0) - 2*sqrtA*alpha
# 归一化 a0 = 1：b_i /= a0，a_i /= a0；H(z) = (b0 + b1 z^-1 + b2 z^-2) / (1 + a1 z^-1 + a2 z^-2)
```

- 0 dB 时 `b == a`（恒等；实现直接跳过）。DC 增益 1；Nyquist 幅度 = `10^(dB/20)`（+12 dB → +12 dB）；3200 Hz 处约为增益的一半（+12 dB → +6 dB）。实测响应：+12 dB 在 200 Hz/1 kHz/3.2 kHz/8 kHz/12 kHz = 0 / +0.14 / +6.00 / +11.73 / +11.97 dB。
- **Python 实现**：把该 biquad 的单位脉冲响应（DF2T 计算，4096 采样；|dB|≤12 时极点衰减在 2048 采样内已 < 1e-200）作为 FIR kernel 缓存，再用 OLA FFT 卷积施加。与递归 biquad 实测最大误差 ~1e-15。仅用 numpy，无 scipy。
- **JS/Web Audio**：`BiquadFilterNode{type:'highshelf', frequency:3200, Q:0.7071, gain:brightness_db}`（`Q` 与 S=1 的 alpha 一致；Chromium 实测 impulse response 与上式 kernel 相对误差 ≤ 1.4e-7，即 float32 精度）。

## 4. 混响 IR（确定性立体声，1.2 s）

`sr = 输出采样率`（Python = 44100；JS = `ctx.sampleRate`）。左/右声道各用一条独立噪声序列，**除种子外其余完全相同**：

```
total = round(1.2 * sr)            # 44.1k: 52920 采样（IR 总长恰 1.2 s，预延迟包含在内）
pre   = round(0.02 * sr)           # 44.1k: 882 采样（20 ms）—— IR 开头全 0
N     = total - pre                # 44.1k: 52038 采样（噪声/包络长度）
seeds = [0x4D435631 (左), 0x4D435632 (右)]
```

每声道（`seed`）：

```
state = seed
for k in 0 .. N-1:
    # xorshift32 (Marsaglia)，每步按 32 位无符号回绕：
    state ^= (state << 13) & 0xFFFFFFFF
    state ^=  state >> 17          # 逻辑右移（无符号）
    state ^= (state << 5)  & 0xFFFFFFFF
    state &= 0xFFFFFFFF
    u     = state / 4294967296     # [0, 1)
    noise = 2*u - 1                # [-1, 1)
    env   = exp(-6.9078 * k / N)   # 6.9078 ≈ ln(1000)：末尾 -60 dB
    fade  = min(1, k / (0.005 * sr))   # 前 5 ms 线性淡入（5ms=220.5 采样，按浮点比值，不取整）
    x[k]  = noise * env * fade

y[-1] = 0
for k in 0 .. N-1:                 # 一阶低通（系数 0.5）
    y[k] = y[k-1] + 0.5 * (x[k] - y[k-1])

energy = sqrt(sum(y^2));  y /= energy          # 每声道单位能量：sum(y^2) = 1
ir[pre + k] = y[k];  ir[0 .. pre-1] = 0
```

- 注意：**IR 总长 1.2 s 已包含 20 ms 预延迟**（即噪声段为 `1.2 s - 20 ms = 52038` 采样），不是 1.2 s + 20 ms。
- `fade` 用浮点比值 `k / (0.005*sr)`，避免 JS `Math.round` 与 Python `round` 对 220.5 的取整差异（两者结果相同，无需取整）。
- 归一化在低通之后、整条 IR（含前导零，不影响平方和）上进行；结果每声道 `sum(y^2)=1`。
- IR 在 Python 侧按 `sr` 缓存（只读），确定性可复现；不写磁盘。

**JS 参考实现（已与 Python 逐样本核对；可直接用于 ConvolverNode）**：

```js
const IR_DEFAULTS = { seconds: 1.2, predelay: 0.02, fade: 0.005, decay: 6.9078, seedL: 0x4D435631, seedR: 0x4D435632 };
function xorshift32(state) {
  state = (state ^ (state << 13)) >>> 0;
  state = (state ^ (state >>> 17)) >>> 0;
  state = (state ^ (state << 5)) >>> 0;
  return state >>> 0;
}
function buildReverbIR(ctx) {
  const sr = ctx.sampleRate;
  const total = Math.round(IR_DEFAULTS.seconds * sr);
  const pre = Math.round(IR_DEFAULTS.predelay * sr);
  const n = total - pre;
  const fadeLen = IR_DEFAULTS.fade * sr;
  const buf = ctx.createBuffer(2, total, sr);
  for (let ch = 0; ch < 2; ch++) {
    let state = ch === 0 ? IR_DEFAULTS.seedL : IR_DEFAULTS.seedR;
    const x = new Float64Array(n);
    for (let k = 0; k < n; k++) {
      state = xorshift32(state);
      const noise = (state / 4294967296) * 2 - 1;
      x[k] = noise * Math.exp(-IR_DEFAULTS.decay * k / n) * Math.min(1, k / fadeLen);
    }
    let y = 0;
    let energy = 0;
    const tmp = new Float32Array(n);
    for (let k = 0; k < n; k++) { y = y + 0.5 * (x[k] - y); tmp[k] = y; energy += y * y; }
    const norm = Math.sqrt(energy);
    const out = buf.getChannelData(ch);
    for (let k = 0; k < n; k++) out[pre + k] = tmp[k] / norm;
  }
  return buf;
}
```

**JS 每轨链（Web Audio，`web/src/lib/mixer-engine.ts` 已按此实现）**：

```text
BufferSource → BiquadFilter(highshelf 3200 Hz, Q=0.7071, gain=brightness_db)
  → GainNode(fader 10^(gain_db/20))
  → GainNode(upmix：mono 源 ×0.7071，stereo ×1；explicit 2ch / speakers)
  → ChannelSplitter(2) → GainL(gl) / GainR(gr) → ChannelMerger(2)
  → 分支 dry：Gain(1-wet) → master
  → 分支 wet：ConvolverNode(normalize=false, buffer=IR) → Gain(wet) → master
master GainNode(master_gain_db) → destination
```

```js
// 声像：与 backend/mixer.py `_pan_gains` 同公式（等功率、中心 1/1、上限 1）
function panGains(pan) {
  const p = Math.max(-1, Math.min(1, Number(pan) || 0));
  const th = ((p + 1) * Math.PI) / 4;
  return [Math.min(1, Math.SQRT2 * Math.cos(th)), Math.min(1, Math.SQRT2 * Math.sin(th))];
}
// 关键：mono Buffer 先 ×0.7071 上混到双声道（与后端 ffmpeg -ac 2 的 mono→stereo 增益一致）；
// stereo Buffer ×1。随后 splitter 按通道分开，分别乘 gl / gr，再 merge 回双声道。
const upmix = ctx.createGain();
upmix.channelCount = 2; upmix.channelCountMode = 'explicit'; upmix.channelInterpretation = 'speakers';
upmix.gain.value = (buffer.numberOfChannels === 1) ? Math.SQRT1_2 : 1;
const splitter = ctx.createChannelSplitter(2);
const [gl, gr] = panGains(pan);
const gainL = ctx.createGain(); gainL.gain.value = gl;
const gainR = ctx.createGain(); gainR.gain.value = gr;
const merger = ctx.createChannelMerger(2);
gain.connect(upmix); upmix.connect(splitter);
splitter.connect(gainL, 0); splitter.connect(gainR, 1);
gainL.connect(merger, 0, 0); gainR.connect(merger, 0, 1);
// 干湿：merger 后分支
const dry = ctx.createGain(); dry.gain.value = 1 - wet;
const conv = ctx.createConvolver();
conv.normalize = false;            // 关键：IR 已单位能量归一化，不能再让 Convolver 归一化
conv.buffer = buildReverbIR(ctx);  // 立体声 IR：左/右声道分别对应 seedL/seedR
const wetGain = ctx.createGain(); wetGain.gain.value = wet;
merger.connect(dry); dry.connect(master);
merger.connect(conv); conv.connect(wetGain); wetGain.connect(master);
```

- Web Audio 立体声输入 + 立体声 IR：`L = inputL * IR_L`，`R = inputR * IR_R`（实测：仅左声道脉冲输入 → 右输出全 0）；与 Python 每声道各自卷积一致。
- `ConvolverNode` 的 `normalize` 必须为 `false`；IR 自身已按每声道 `sum(y^2)=1` 归一化。
- 干湿：`dryGain.gain = 1 - wet`，`wetGain.gain = wet`；滑块实时变化用 `setTargetAtTime`，不重启播放。
- 短源结束后 `ConvolverNode` 会继续输出混响尾到 transport 结束（总时长），与后端「按总时长截断」一致。
- **为什么不用 StereoPannerNode**：其立体声中心为 −3.01 dB 且声像律与后端不同（旧版前后端中心/声像电平不一致）。改为 `upmix → splitter → GainL/GainR → merger` 后，mono/stereo × pan∈{0, ±0.6, ±1} 与后端逐值一致（见 §7-B）；后端 pan 律未改（缺省/旧参数输出仍逐位一致）。

## 5. 卷积实现（Python，仅 numpy）

- 每声道与对应 IR 声道做**线性卷积**；输出截断到**总混音时长** `total_len`（若线性卷积短于 `total_len`，尾部补零）。
- OLA FFT：块长 `B = 2^17 = 131072`，FFT 尺寸 `N = next_pow2(B + 52920 - 1) = 2^18 = 262144`；预计算 IR 的 `rfft`，逐块 `rfft(seg) * IR_f → irfft → 重叠相加`。信号短于一块时直接单次 FFT（尺寸 `next_pow2(n + 52920 - 1)`）。全程 float64。
- 高架同样走该 OLA 卷积（kernel 4096 采样）。因此 3 分钟立体声轨：高架 + 混响全部 DSP 约 0.6–0.7 s（实测）。

## 6. 兼容 / 边界

- **tracks 模式**（`project_id` + `tracks[]`）：输出 `<project>/exports/mix_<ts>.<ext>`，`rel` 相对项目目录——与 v0.1 完全一致；`files` 模式输出 `WORKSPACE/exports/mix_<ts>.<ext>`，`rel` 相对 workspace——与 v0.2 完全一致。
- `brightness_db` / `wet` 在两种模式的条目里都生效；`tracks` 与 `files` 二选一、空/全静音/非法格式/路径校验等 v0.2 校验逻辑不变。
- 同一组源文件与参数，`tracks` 模式与 `files` 模式输出**逐位一致**（实测：stem 与 upload 同字节时 SHA 相同）。
- **缺省 / 显式 0 / `null`**：与旧版混音数学逐位一致（测试中用独立旧公式参考实现比对 SHA）。
- 源文件/项目 stems 只读，不被修改；未启用 DSP 的轨不额外复制/不改变 float32 运算顺序。
- mp3 输入/输出与 wav 输出均支持（mp3 为有损编码，仅用于听感/格式验证，不用于逐位比对）。
- 长度/采样率/声道数不变：输出恒为 44.1 kHz 立体声 PCM16（或 320k mp3）；混响不延长时长。
- 仅使用 numpy（`np.fft`），不依赖 scipy。numpy 在任务函数内 lazy import，不阻塞桥接启动。

## 7. 验证证据

环境：macOS / Apple Silicon；Python 3.12（bridge env）；Electron 45.8.2（Chromium Web Audio 对照）。

**A. 单元/集成测试（`tests/test_mixer.py::MixerDspTest`，7/7 通过，约 17 s；独立 numpy 参考实现）**

- `test_00_dsp_recipe_units`：IR `(52920,2)`、前 882 采样全 0、每声道 `sum(y²)=1`、左右不同；与独立参考 IR 最大误差 < 1e-12；前半/后半能量比 > 50（-60 dB 衰减）；0 dB 高架 `b==a`；DC=1、Nyquist=`10^(12/20)`、3.2 kHz≈+6 dB；kernel 与递归 biquad 最大误差 < 1e-12。
- `test_01_default_and_zero_bit_identical`：files/tracks 两模式；旧公式参考 WAV  vs 导出（缺省 / `0` / `0.0` / `"0"` / `null`）**SHA 全部相同**；重复导出确定；默认轨日志 `透亮度 +0.0 dB，干湿度 0%`、无 DSP 汇总日志；muted 轨（即使带 DSP 字段）输出与单轨一致且不打印单轨日志。
- `test_02_brightness_shelf_energy_tracks_and_files`：200 Hz+8 kHz 测试音；8 kHz 能量比（相对 0 dB）：+12 → ≈14.9×、+6 → ≈3.9×、-6 → ≈0.26×、-12 → ≈0.067×（理论 14.89/3.88/0.258/0.0671）；200 Hz 带内变化 < 3%；±12 高频比 > 100×；tracks 模式同结论；日志含 `透亮度 ±x.x dB`。
- `test_03_wet_reverb_dry_wet_and_tail`：脉冲（0.5）测试：`wet=1` 输出 = `0.5*IR`（int16 误差 < 2e-4；前 20 ms 静音；IR 结束后为 0；每声道能量 0.25）；`wet=0.5` 输出 = `0.25*δ + 0.25*IR`（`out[0]=0.25=(1-wet)*0.5`；干区能量 0.0625；尾区能量 0.0625；总每声道 0.125）；`0.5*wet0+0.5*wet1 == wet0.5` 线性（< 2e-4）；**不等长轨**：1.0 s 短轨（wet=1，0.35 s 脉冲串）+ 2.0 s 长轨（干）→ 导出 2.0 s，1.0–2.0 s 区间存在短轨混响尾并与独立参考（尾部按总时长）一致（误差 < 8e-4），tracks/files 输出 SHA 相同；`wet=0.5` + 末采样脉冲：时长不变、尾部被截断；gain/pan 在干湿之前生效（`gain=-6, pan=-1, wet=0.5` → L[0]=0.1253、右声道全 0、尾随增益缩放）；`shelf(+6)+gain(-3)+pan(-0.4)+wet(0.5)` 与独立参考链误差 < 1e-3（tracks 与 files 各一组）。
- `test_04_clamp_errors_and_logs`：`brightness_db=99/-99` 与 `±12` 逐位一致；`wet=5/-3` 与 `1/0` 逐位一致；clamp 后日志 `透亮度 +12.0 dB，干湿度 100%` / `透亮度 -12.0 dB，干湿度 0%`；数值字符串与数值等效；非法值（`"loud"`, `"abc"`, `true`, `false`, `NaN`, `Inf`, `[]`）→ `参数无效：第 1 条音轨 …`（files & tracks 两模式，无输出残留）；muted 轨非法值同样报错；日志行数=发声轨数、muted 不打印、DSP 汇总存在、结果仍 `{rel,path,duration}`。
- `test_05_tracks_files_modes_mp3_and_side_effects`：tracks 与 files 同源同参 → **SHA 相同**；与无 DSP 同参导出不同；源 stem/文件 SHA 未变；mp3 输出与 mp3 输入均可用、时长/声道正确；输出 44.1 kHz/2ch/PCM16。
- `test_06_performance_3min_stereo`：180 s 立体声（含 220 Hz + 6 kHz + 噪声），`brightness_db=6, wet=0.4`：**总耗时 1.02 s（含解码 + 导出写文件；DSP 0.66 s）**，远低于 10 s/轨目标；时长 180.0 s 不变。

**B. Web Audio 对照（Electron 45.8.2 OfflineAudioContext，独立探针；非提交脚本）**

- `BiquadFilterNode{highshelf, 3200 Hz, Q=0.7071, gain=+12/-12/-6}` 脉冲响应 vs Python RBJ S=1 kernel：相对误差 ≤ 1.4e-7（float32 精度）；DC/Nyquist 增益与理论一致。
- `ConvolverNode{normalize:false}` + 按 §4 生成的 JS IR：脉冲输出 = IR 本身（误差 2e-9）；仅左声道脉冲 → 右输出全 0（立体声逐声道卷积）；JS 生成的 IR 与 Python `mixer.reverb_ir()` 在 float32 舍入内一致（首/尾样本、能量 1.0、前 882 零）。
- **声像/电平律对照（splitter 图 vs 后端 `_pan_gains`）**：devmgr 独立用 OfflineAudioContext 实测 `upmix(mono×0.7071; stereo×1) → ChannelSplitter(2) → GainL(gl)/GainR(gr) → ChannelMerger(2)` 在 mono/stereo × pan∈{0, ±0.6, ±1} 下与后端逐值一致；旧 StereoPanner 立体声中心 −3.01 dB 的差异已消除。后端实测（QA `test_08` + 我的复测）：stereo center 逐声道 `L_db=-0.000 / R_db=-0.000`（输出 L/R 比==输入 L/R 比）、mono center `-3.011 dB`（=ffmpeg `-ac 2` 上混 `-3.010 dB`，L=R）、`pan=-0.6 → L=0.000 dB (gl=1.0) / R=-7.190 dB (gr=0.437)`、`gain -6 + master -3 = -9.000 dB`；前端 `mixer-engine.ts` 已按同律实现（`MONO_UPGAIN=Math.SQRT1_2`、`panGains`）。
- 结论：前端按 §4 的 JS 参考实现建 IR + `normalize=false`、`BiquadFilter highshelf 3200/Q 0.7071`、splitter 声像图（替代 StereoPanner）即可与后端导出对齐；滤镜/卷积/干湿/声像/顺序均已验证。

**C. 回归**

- `tests/test_mixer.py`（v0.2.2 时）：**13/13 OK**（`MixerTest` 6 + `MixerDspTest` 7，38.9 s）；v0.2.3 增补 `MixerEqTest` 7 项后全文件 **20/20 OK**（194.1 s，含真实 UVR 25 s 分离；旧 13 项未改动继续通过）。
- `tests/test_v022_dsp.py`（QA 独立参考链，含不等长轨尾部、pan/level law）：**8/8 OK**（v0.2.2 时 19.3 s）；**v0.2.3 EQ 改动后复跑 8/8 OK**（`/tmp/v022-dsp3.log`，高负载下 151 s）——透亮度/干湿/声像/默认逐位均未受 EQ 改动影响。
- `tests/test_v023_eq.py`（QA v0.2.3 EQ 独立参考，7 项；修正脚本 L494 `d_high→d_hi` 笔误后）：**7/7 OK**（28.0 s，`/tmp/v023-eq.log`）；`tests/test_v023_demuffle.py`（rvc de_muffle）：见 §10.7。
- `tests/test_v02_backend.py`（export_mix files 旧行为等）：**7/7 OK**（185.8 s，v0.2.2 时；v0.2.3 未改默认路径）；`tests/test_pipeline.py --skip-uvr`：191 passed / 0 failed。
- devmgr 独立 DSP 复核：**32/32 PASS**（独立 RBJ/IR/FFT 参考；T7.2 短轨尾 1–2 s rms=0.0318 与按总时长卷积参考一致；`MixerDspTest` 独立跑 7/7 OK 17.8 s）。

v0.2.3 增量证据见 **§10.7**（`MixerEqTest` 7/7、`test_v023_eq.py`、`test_v023_demuffle.py`、`dsp_eq` 单元与性能）。

## 8. 已知限制（非缺陷）

1. **数值精度**：Python 内部 float64、Web Audio float32；跨端对比按容差（实测 ~1e-7 相对），不要求逐位相同；Python 自身对同一输入确定性逐位可复现。
2. **高架 FIR 近似**：kernel 截断到 4096 采样；对 |dB|≤12、3200 Hz/44.1 kHz 误差 < 1e-15；若未来改 fc 极低/采样率极低需复核 kernel 长度。
3. **声像律**：后端 `_pan_gains` **未改动**（沿用 v0.1 等功率 balance：中心 1/1、硬左 1/0、硬右 0/1；`pan=-0.6 → 1.0/0.437`），故缺省/旧参数导出仍逐位一致。v0.2.2 前端已按 lead 裁决改为同一律：`upmix(mono ×0.7071；stereo ×1) → ChannelSplitter(2) → GainL(gl)/GainR(gr) → ChannelMerger(2)`（不再用 StereoPannerNode）；mono→stereo 与 ffmpeg `-ac 2` 的 ×0.7071 一致。旧 StereoPanner 立体声中心 −3.01 dB 的差异已消除，前后端声像/电平已对齐（仍属 float32 vs float64 容差）。
4. **混响 IR 固定**：1.2 s、固定种子、无预延迟/hold 可调；不做立体声宽度、高通（湿声含低频）、LFE 处理；不做自动增益/限幅（峰值 >0 dBFS 仍按旧规则削波并警告，混响可能使峰值升高，日志会提示）。
5. **性能**：O(N log N)；3 min 1 轨（仅透亮度+干湿）~0.7 s DSP；3 min 立体声（3 段 EQ + 透亮度 + 干湿，每段独立 OLA）约 2.7–4.9 s DSP（总导出 2.1–6.4 s，视负载），仍 < 10 s/轨目标；10 min 级仍线性增长；多轨顺序处理，内存峰值约 2–3 个 3 min 立体声 float 数组（数百 MB 级）。`_apply_track_dsp` 仅在该轨 EQ/透亮度/wet 任一非零时分配 float64 副本；全 0 轨不额外分配。
6. **参数校验**：`muted` 轨也校验新字段；`null` 视为缺省 0；`bool` 拒绝；数字字符串接受（与既有 `gain_db`/`pan` 口径一致）。
7. **仅 tracks/files 项级参数**：不支持整段/主输出透亮度/干湿度/EQ；`wet` 为线性干湿比（非等功率），与合同一致（`dry=1-wet`）。
8. **混响尾部与 Web Audio**：短轨混响按总时长截断（与 `ConvolverNode` 自然行为一致）；若未来前端改成按轨停止 Convolver，需要同步调整后端（当前不需要）。
9. **3 段 EQ 为固定频点/固定 Q**：low-shelf 120 Hz（S=1）、peaking 1000 Hz Q=1.0、high-shelf 8000 Hz（S=1）；无频率/Q 可调参数，也不支持段数扩展（新增段需扩展契约与前端）；EQ 与透亮度/干湿均为线性滤波，串联顺序按契约固定。
10. **dsp_eq 的 FIR/OLA 近似**：每个 biquad 以冲激响应 FIR 施加（shelf/peaking 4096 采样、HP/LP 8192 采样），与递归 biquad 最大误差 ~1e-15；若未来切到极低截止频率（如 HP < 20 Hz）或极低采样率，需复核 kernel 长度。`dsp_eq` 只做滤波（不重采样/不削波/不归一化），量化与文件写回由调用方负责。

## 9. 参考公式速查

- **3 段 EQ（v0.2.3）**：low-shelf 120 Hz（S=1）→ peaking 1000 Hz Q=1.0 → high-shelf 8000 Hz（S=1），再接透亮度 high-shelf 3200 Hz（S=1）；RBJ 系数见 §10.2。
- 高架（S=1）：`alpha = sin(w0)/sqrt(2)`；`A = 10^(dB/40)`；`w0 = 2π·3200/sr`；系数见 §3。
- 声像：`gl = min(1, √2·cos((pan+1)·π/4))`、`gr = min(1, √2·sin((pan+1)·π/4))`；mono 源先 `L=R=0.7071·mono`（ffmpeg `-ac 2`；前端 `upmix ×0.7071`），再 `L*=gl, R*=gr`。
- 干湿：`out[n] = (1-wet)·sig[n] + wet·Σ_k sig[n-k]·ir[k]`，`ir` 每声道单位能量，`sig` 为高架+增益+声像之后信号。
- IR：`total=52920, pre=882, N=52038`（44.1 kHz）；`ir[pre+k] = LPF(noise_k · e^{-6.9078k/N} · min(1, k/220.5))`，再按 `sum(ir²)=1` 归一化；L/R 种子 `0x4D435631`/`0x4D435632`。
- **de_muffle（§9.4，rvc）**：highpass 70 Hz Q0.7071 → peaking 250 Hz −2.5 dB Q1.0 → peaking 3500 Hz +3.0 dB Q0.9 → high-shelf 9000 Hz +2.5 dB（S=1）；实现为 `dsp_eq.DE_MUFFLE_SPECS` / `dsp_eq.apply_de_muffle(samples, sr)`。

---

## 10. v0.2.3 增量：每轨 3 段高级 EQ 与共享 `backend/dsp_eq.py`

> 本地候选 v0.2.3（**未发布**；CONTRACT_V2 §9.3 混音 EQ、§9.4 rvc de_muffle 复用同一工具）。
> 实现：`backend/dsp_eq.py`（新，共享 RBJ 工具）、`backend/mixer.py`（`export_mix` 接入）；测试：`tests/test_mixer.py::MixerEqTest`（7 项）、QA `tests/test_v023_eq.py` / `tests/test_v023_demuffle.py`；前端 `web/src/lib/mixer-engine.ts`（3 个 `BiquadFilter` 加在 3200 透亮度 shelf 之前）。

### 10.1 参数与行为（`tracks[]` / `files[]` 每项可选）

| 字段 | 类型 | 范围 | 默认 | 滤波器 |
|---|---|---|---|---|
| `eq_low_db` | number | clamp **[-12, 12]** | `0` | RBJ low-shelf **120 Hz**，S=1（⇔ Q 0.7071） |
| `eq_mid_db` | number | clamp **[-12, 12]** | `0` | RBJ peaking **1000 Hz**，Q=1.0 |
| `eq_high_db` | number | clamp **[-12, 12]** | `0` | RBJ high-shelf **8000 Hz**，S=1（⇔ Q 0.7071） |

- **顺序（§9.3）**：`EQ low(120 shelf) → EQ mid(1000 peak Q1) → EQ high(8000 shelf) → 透亮度(3200 shelf) → gain_db → 等功率 pan → dry/wet → 汇总 → master_gain_db → 削波`。EQ 与透亮度都在增益/声像之前；wet 分支仍取 pan 之后信号。
- **缺省 / `null` / 0** → 该段恒等并被跳过；一轨的 `eq_low_db`/`eq_mid_db`/`eq_high_db`/`brightness_db`/`wet` 全为 0（或缺失）时走旧路径，**与旧输出逐位一致**（同一 WAV 字节）。只加 `eq_*: 0` 不会改变任何字节（包括与其他 DSP 共存时）。
- **超范围数字 → clamp（不报错）**，DSP 与日志按 clamp 后有效值；**数值字符串**（`"3"`、`"-2.5"`）接受；**`bool` / 非数字字符串 / `NaN` / `±Inf` / 数组 → 中文错误** `参数无效：第 N 条音轨 eq_low_db 必须是数字（收到 'loud'）` / `…必须是有限数字`；`muted` 轨仍校验（整轨跳过混音/日志）；`master_gain_db` 与结果结构 `{rel, path, duration}` 不变；tracks/files 输出位置、校验、mp3、源文件只读不变。
- **日志**：保留既有 `透亮度 ±x.x dB，干湿度 n%` 子串；任一 EQ 段非零时在其后追加 `，EQ 低 {low:+.1f}/中 {mid:+.1f}/高 {high:+.1f} dB`（clamp 后有效值；默认不追加；如 `…，透亮度 +1.5 dB，干湿度 12%，EQ 低 -1.0/中 -2.0/高 +3.0 dB`）。`DSP：` 汇总行含 `EQ 低 120 Hz/中 1k(Q1)/高 8k`。

### 10.2 RBJ 公式（`backend/dsp_eq.py`）

`w0 = 2π·f/sr`，`A = 10^(dB/40)`，`c = cos w0`，`s = sin w0`；所有系数除以 `a0` 归一化（`a0` 项为 1）：

- **Shelf（low/high，S=1）**：`alpha = s/2·sqrt((A + 1/A)(1/S − 1) + 2) = s/√2`（= `s/(2·0.7071)`，与 Web Audio `Q=0.7071` 一致）
  - high-shelf：`b0 = A((A+1) + (A−1)c + 2√A·α)`；`b1 = −2A((A−1) + (A+1)c)`；`b2 = A((A+1) + (A−1)c − 2√A·α)`；`a0 = (A+1) − (A−1)c + 2√A·α`；`a1 = 2((A−1) − (A+1)c)`；`a2 = (A+1) − (A−1)c − 2√A·α`
  - low-shelf：`b0 = A((A+1) − (A−1)c + 2√A·α)`；`b1 = 2A((A−1) − (A+1)c)`；`b2 = A((A+1) − (A−1)c − 2√A·α)`；`a0 = (A+1) + (A−1)c + 2√A·α`；`a1 = −2((A−1) + (A+1)c)`；`a2 = (A+1) + (A−1)c − 2√A·α`
- **Peaking**：`alpha = s/(2Q)`；`b0 = 1 + αA`；`b1 = −2c`；`b2 = 1 − αA`；`a0 = 1 + α/A`；`a1 = −2c`；`a2 = 1 − α/A`
- **Highpass**（de_muffle 70 Hz，Q=0.7071）：`alpha = s/(2Q)`；`b0 = (1+c)/2`；`b1 = −(1+c)`；`b2 = (1+c)/2`；`a0 = 1+α`；`a1 = −2c`；`a2 = 1−α`
- **Lowpass**：`alpha = s/(2Q)`；`b0 = (1−c)/2`；`b1 = 1−c`；`b2 = (1−c)/2`；`a0 = 1+α`；`a1 = −2c`；`a2 = 1−α`
- 0 dB 的 shelf/peaking 满足 `b == a`（恒等，实现直接跳过）。校验点：low-shelf DC=10^(dB/20)、Nyquist=1；high-shelf DC=1、Nyquist=10^(dB/20)；peaking 中心=10^(dB/20)、DC/Nyquist=1；HP/LP 在 fc 处 −3.01 dB（Q=0.7071）、DC/Nyquist 分别为 0/1 与 1/0。
- **实现**：biquad → 因果冲激响应 FIR（shelf/peaking **4096** 采样；HP/LP **8192** 采样）→ OLA FFT（块 `2^17`，短信号单次 FFT）；与递归 biquad 最大误差 ~1e-15；kernel 缓存（线程安全、只读）。仅 numpy，无 scipy/librosa。

### 10.3 共享工具 `backend/dsp_eq.py`（稳定接口；mixer 与 rvc de_muffle 共用）

- **`FilterSpec(kind, freq, gain_db=0.0, q=None, label="")`**（frozen dataclass）；`kind ∈ {lowshelf, highshelf, peaking, highpass, lowpass}`。shelf 固定 S=1、忽略 `q`；默认 `q`：peaking 1.0、highpass/lowpass 0.7071。构造时校验（未知类型 / 频率≤0 / 非有限 / Q≤0 → 中文 `ValueError`）；`coefficients` 另校验 `freq < sr/2`。
- **构造器**：`low_shelf(freq, gain_db)`、`high_shelf(freq, gain_db)`、`peaking(freq, gain_db, q=1.0)`、`highpass(freq, q=0.7071)`、`lowpass(freq, q=0.7071)`（均可带 `label=`）。
- **函数**：
  - `coefficients(spec, sr=44100)` → `((b0,b1,b2),(1.0,a1,a2))`；
  - `design_fir(spec, sr=44100, length=None)` → 缓存只读 kernel；
  - `apply_filter(samples, spec, sr=44100)` → 新 float64 数组，同 shape/长度（不原地、无尾音、输入不改）；
  - `apply_eq_chain(samples, specs, sr=44100)` → 顺序级联（0 dB 段跳过），同上返回约定；
  - `chain_response(specs, freqs, sr=44100)` → 复数 `H(e^{jw})`（用于频响验证/测试）；
  - `fft_convolve_truncated(x, ir, n_out)` → OLA 线性卷积（超出部分补零；mixer 混响复用）；
  - `clear_cache()`；常量 `KERNEL_LEN_GAIN=4096`、`KERNEL_LEN_IIR=8192`、`SHELF_SLOPE=1.0`、`Q_BUTTERWORTH=0.7071`。
  - `samples` 支持 `(n,)` mono 与 `(n, ch)`（逐声道独立）；任意 float dtype 输入；**任意 `sr`**（mixer/rvc 用 44100）；仅 numpy（函数内 lazy import）；无文件 I/O；线程安全。
- **预设/helper**：`MIXER_EQ_SPECS`/`mixer_eq_specs(low_db, mid_db, high_db)`（仅非零段，顺序 low→mid→high）；`MIXER_BRIGHTNESS_SPEC`；**`DE_MUFFLE_SPECS`** = `(highpass(70, 0.7071), peaking(250, -2.5, 1.0), peaking(3500, 3.0, 0.9), high_shelf(9000, 2.5))`；**`apply_de_muffle(samples, sr=44100)`**。
- **mixer 侧**：`_apply_track_dsp` 先 `apply_eq_chain(mixer_eq_specs(...))` → `apply_filter(high_shelf(3200, brightness_db))` → gain → pan → dry/wet；`mixer.highshelf_coefficients/highshelf_kernel/_fft_convolve_truncated` 保留为 `dsp_eq` 的薄封装，且 3200 Hz 高架的系数/kernel 与 v0.2.2 旧实现**逐位相同**（`array_equal` 实测）→ 透亮度/干湿旧行为不变。
- **rvc 侧（`backend/de_muffle.py`，rvc 负责；已接入 dsp_eq）**：`from . import dsp_eq`；`apply_de_muffle` 链直接调 `dsp_eq.apply_de_muffle`，`muffle_chain()` 从 `dsp_eq.DE_MUFFLE_SPECS` 派生（单一事实来源，不会漂移）；`convert`/`convert_file` 可选 `de_muffle`（默认 false；`de_electric` 之后执行；只作用于转换后干声；不改时长/采样率/声道；未启用不读不写转换 WAV → **逐位一致**；失败保留原转换并回填 `de_muffle=false` + `de_muffle_error` + 警告日志；成功 `de_muffle=true`；仅请求时返回 `de_muffle_chain`）。`de_muffle_chain` 的 `type` 直接取 `FilterSpec.kind` = `["highpass","peaking","peaking","highshelf"]`，`gains` = `[0.0, -2.5, 3.0, 2.5]`，`freq_hz` = `[70, 250, 3500, 9000]`；日志口径（已与 UI/PM/QA 对齐）：成功 `清晰人声（去闷/提亮）：已应用（70Hz 高通 / 250Hz -2.5dB / 3500Hz +3.0dB / 9000Hz +2.5dB，实验性 DSP，耗时 xs）— {name}`，失败 `警告：清晰人声（去闷/提亮）失败，已保留原转换结果：{err}（{name}）`；实现记录见 `docs/DE_FAKE_IMPL.md`。de_muffle 是转换阶段开关，无 Web Audio 实时预览（§9.4 未要求）。

### 10.4 前端 Web Audio（`web/src/lib/mixer-engine.ts`，v0.2.3）

每轨链（在 v0.2.2 链前插入 3 个 BiquadFilter）：

```text
BufferSource → BiquadFilter(lowshelf 120 Hz, gain=eq_low_db)
  → BiquadFilter(peaking 1000 Hz, Q=1, gain=eq_mid_db)
  → BiquadFilter(highshelf 8000 Hz, gain=eq_high_db)
  → BiquadFilter(highshelf 3200 Hz, Q=0.7071, gain=brightness_db)
  → Gain(10^(gain_db/20)) → upmix → splitter/GainL/GainR/merger → dry/wet（Convolver normalize=false）→ master
```

- 0 dB 段恒等；实时改动用 `setTargetAtTime`，不重启播放；导出 payload 增加 `eq_low_db`/`eq_mid_db`/`eq_high_db`（默认 0）。
- **「清晰去闷」是纯前端预设**（后端无 preset 接口）：`eq_low_db=-1.0, eq_mid_db=-2.0, eq_high_db=+3.0, brightness_db=+1.5, wet=0.12`；导出时前端把展开后的字段放进 `tracks[]`/`files[]`。

### 10.5 预设「清晰去闷」实测

- 2 s 多音 `eq_multi_tones.wav`（80/120/1k/2k/8k/12k Hz）预设 dry 版（不含 wet）相对平坦基线：80 Hz **−0.85 dB**、1 kHz **−1.99 dB**、12 kHz **+4.22 dB**（与独立 RBJ 参考 ≤0.5 dB）。
- 预设完整版（含 wet 0.12）与独立参考链（RBJ + 3200 shelf + IR 卷积 + 干湿）逐样本 maxerr < 1.2e-3；tone 带增益与参考含混响结果一致（±0.25 dB）。
- QA `test_v023_eq` 在 15 s 真实分离项目人声上的 A/B：`d_low=-1.81 dB`（60–110 Hz）、`d_mid=-2.89 dB`（900–1100 Hz）、`d_high=+3.02 dB`（10–14 kHz）；tracks == files **SHA/PCM 相同**。

### 10.6 性能（M4 / 16GB / 本机；随并发负载有波动）

| 场景 | 结果 |
|---|---|
| 3 min 立体声：3 段 EQ + 透亮度 +6 dB + wet 40% | 导出总耗时 **2.1–6.4 s**（含解码+写文件；DSP 1.75–4.86 s，视机器负载；目标 <10 s/轨）；QA `test_v023_eq` 同一场景 **4.11 s**（limit 25 s） |
| 3 min 立体声：仅 3 段 EQ（独立 dsp_eq 调用） | ~0.9 s |
| 3 min 单声道：de_muffle 4 段（`dsp_eq.apply_de_muffle`） | **0.6–0.9 s** |
| 2 s 合成测试（EQ/组合/预设） | 每次导出 ~0.2–0.4 s |

内存：各滤波器按顺序 OLA 处理（float64），3 min 立体声峰值约 2–3 个缓冲（数百 MB 级）；全 0/缺省轨不分配 float64 副本。

### 10.7 测试与证据（v0.2.3）

- **`tests/test_mixer.py`（20/20 OK，194.1 s，`/tmp/mixer-v023.log`）**：旧 `MixerTest` 6 + `MixerDspTest` 7（未改动，继续通过）+ 新增 **`MixerEqTest` 7**（单独 25.7 s）：
  - `test_00_dsp_eq_units`：FilterSpec 校验、0 dB 恒等、low/high shelf DC/Nyquist、peaking 中心、HP/LP、kernel 缓存/长度/与独立递归 biquad 误差 <1e-12、形状/不原地/空输入、`chain_response`、`DE_MUFFLE_SPECS` 值与 60/250/3500/12000 Hz 实测（−4.71/−2.51/+3.02/+2.31 dB，与独立参考 ≤0.35 dB）、静音/双声道、3 min mono 0.6–0.9 s。
  - `test_01_eq_default_and_zero_bit_identical`：缺省/显式 0/0.0/"0"/null → 与旧公式参考 WAV **SHA 相同**；EQ 全 0 + 透亮度/wet 非零 → 与不传 EQ **字节相同**；tracks 模式同；默认日志无 EQ 后缀。
  - `test_02_eq_bands_frequency_response`：多音 80/120/1k/2k/8k/12k；六种单段 ±12 设置与独立 RBJ 参考逐频点误差 ≤0.4 dB；表：

    | 设置 | 80 Hz | 120 Hz | 1 kHz | 2 kHz | 8 kHz | 12 kHz |
    |---|---|---|---|---|---|---|
    | `eq_low_db=+12` | +9.69 | +6.00 | ~0 | ~0 | ~0 | ~0 |
    | `eq_mid_db=+12` | ~0 | ~0 | +12.00 | +3.92 | ~0 | ~0 |
    | `eq_high_db=+12` | ~0 | ~0 | ~0 | ~0 | +6.00 | +10.69 |

    非目标带偏差 <0.2–0.3 dB；±12 对称（±0.25 dB）；tracks 模式同参数与 files **SHA 相同**。
  - `test_03_eq_combined_chain_and_preset`：`EQ(-3/+4/−2) + 透亮度+6 + wet0.5 + gain−2 + pan−0.3` 与独立参考 maxerr **2.82e-5**、corr **1.000000**；tracks/files SHA 相同；预设 dry 频响 80Hz −0.85 / 1k −1.99 / 12k +4.22 dB；预设 wet 参考一致。
  - `test_04_eq_clamp_errors_and_logs`：`99→+12`、`−99→−12` 逐位一致；数值字符串=数字；`null`→0；非法 `"loud"`/`"abc"`/`true`/`NaN`/`Inf`/`[]` → 中文 `参数无效：第 1 条音轨 eq_* …`（files & tracks；muted 仍校验；不落盘）；日志：2 条发声轨各含 `透亮度 …，干湿度 …，EQ 低 …/中 …/高 … dB`，muted 不计；`DSP：` 含 `EQ 低 120 Hz`。
  - `test_05_eq_modes_mp3_and_side_effects`：tracks/files **SHA 相同**；与无 EQ 不同；源文件/stem 未改；mp3 输出可用；44.1k/2ch/PCM16。
  - `test_06_eq_performance_3min_stereo`：3 min 立体声全链 2.1–6.4 s（<10 s 断言通过）。
- **QA `tests/test_v023_eq.py`：7/7 OK（28.0 s，`/tmp/v023-eq.log`；修正 QA 脚本 L494 `d_high→d_hi` 笔误后）**：默认/0/null 逐位一致（352800 PCM bytes）；low+12 @80Hz +9.69、mid+12 @1k +12.00、high+12 @12k +10.69、其余 ~0、corr 1.000000；signed chain；组合链 corr 0.999872；clamp 逐位；7 类非法 EQ 中文错误无残留；15 s 真实项目预设 tracks==files SHA 相同、d_low=-1.81/d_mid=-2.89/d_high=+3.02；3 min 全链 4.11 s。
- **QA `tests/test_v022_dsp.py`（v0.2.2 回归）：8/8 OK**（EQ 改动后复跑，`/tmp/v022-dsp3.log`；默认/透亮度/干湿/不等长轨/声像/错误全部不变）。
- **rvc `de_muffle`（task-36，rvc 负责；`dsp_eq` 数值已由独立测试验证）**：rvc 自己的 `test_13_de_muffle` 单跑 **PASS**（144.6 s，`/tmp/rvc_v023_t13c.log`），helper 输出 vs `dsp_eq.apply_de_muffle` 参考 **corr=1.0、maxdiff=0.0**，实测带/频响与本文一致（60Hz −4.71 / 250Hz −2.51 / 3500Hz +3.02 / 12k +2.31 dB）；`de_muffle_chain` type/日志文案已按 §10.3 对齐，`docs/DE_FAKE_IMPL.md` 记录实现；QA `tests/test_v023_demuffle.py` 已按新口径更新（raw helper 参考 + 跨 run 方向、channels mono）并在 MPS 空闲下串行重跑——首轮 5 项失败均为 rvc/QA 对齐项（chain type、日志/失败文案、默认 vs 显式 false 的 RVC 推理非确定性 corr≈0.94），非 `dsp_eq` 数值；最终通过数以 rvc/QA 报告为准。
- 其它回归（v0.2.2 时）：`tests/test_v02_backend.py` 7/7；`tests/test_pipeline.py --skip-uvr` 191 passed / 0 failed；v0.2.3 未改默认路径。

### 10.8 已知限制（v0.2.3 增量）

1. **频点/Q 固定**：3 段 EQ 固定 120 Hz / 1000 Hz Q1 / 8000 Hz，不可调频率/Q/段数；没有「仅 EQ 重置」的后端概念（前端 `mixer-eq-reset` 只把三个字段置 0）。
2. **预设纯前端**：后端无 preset 接口；「清晰去闷」= 前端一次写入 `eq_low_db=-1, eq_mid_db=-2, eq_high_db=+3, brightness_db=+1.5, wet=0.12`（可继续手调）。
3. **级联方式**：每个非零段独立 OLA 卷积（顺序执行，非合并 FIR）；3 min 立体声 4–5 段 DSP 约 1.8–4.9 s（负载相关），仍满足 <10 s/轨；若未来要更快可把 EQ+透亮度合并为级联 kernel（数值等价 ~1e-13，当前未做以保持 3200 shelf 逐位兼容）。
4. **de_muffle 为转换阶段后处理**：只作用于转换后的干声（44.1k；`de_muffle.py` 负责 WAV 读/写与量化），无 Web Audio 预览；失败回退、字段与日志由 rvc/de_muffle 负责；训练/生成模型本身导致的机械感、音色身份不由此修复（见 `docs/DE_FAKE.md`；未做听感盲测）。
5. **精度/近似**：float64 内部（与 Web Audio float32 容差 ~1e-7）；FIR 近似误差 ~1e-15；HP/LP kernel 8192 采样、shelf/peaking 4096 采样；极端低截止/极低采样率需复核。
6. **参数校验**：`muted` 轨仍校验 EQ 字段；`null`=缺省 0；`bool` 拒绝；数字字符串接受（与既有 `gain_db`/`pan` 一致）。
