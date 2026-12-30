# 混音台 DSP：透亮度（高架）、干湿度（卷积混响）与 10 段图示 EQ

> 版本：v0.2.2（CONTRACT_V2 §8.2）+ **v0.2.3b 增量**（§9.3 **10 段图示 EQ** `eq_bands_db`、§9.4 de_muffle 共享工具；见 **§10**）+ **v0.2.5 增量**（§12 音量滑块 UI `-24…+24 dB` 步 0.5 / 0 dB 居中；后端增益链路验证见 **§11**）· 实现：`backend/mixer.py`、`backend/dsp_eq.py`（共享 RBJ 工具）· 测试：`tests/test_mixer.py::MixerDspTest`/`MixerEqTest`/`MixerGainRangeTest`、`tests/test_v022_dsp.py`、`tests/test_v023_eq.py`（QA，10 段）、`tests/test_v023_demuffle.py`（QA）
> 本文是前后端共用的**唯一实现配方**：前端 Web Audio 实时预览与后端 `export_mix` 导出按同一组系数、同一个 IR、同一处理顺序实现。
> 结论：Web Audio 预览与 Python 导出在**高架滤镜 / 10 段图示 EQ / 卷积混响 / 干湿 / 声像律 / 处理顺序**上逐项实测一致（见 §7、§10），差异仅来自 float32 vs float64 的舍入（约 1e-7 量级）。
> 前端实现：`web/src/lib/mixer-engine.ts`（`buildReverbIR`、`panGains`、`MONO_UPGAIN = Math.SQRT1_2`；v0.2.3b 起 10 段 EQ 为 10 个 `BiquadFilter('peaking', 32..16k, Q=1.41)`，位于 3200 shelf 之前；EQ 按钮 + 弹出面板）；声像已按 lead 裁决改为 `upmix → ChannelSplitter(2) → GainL/GainR → ChannelMerger(2)`，**不再使用 StereoPannerNode**，与后端 `_pan_gains` 完全同律（见 §4/§7-B）。

## 1. 参数（`tracks[]` 与 `files[]` 每项均可选）

| 字段 | 类型 | 范围 | 默认 | 含义 |
|---|---|---|---|---|
| `eq_bands_db` | number[10] | 每项 clamp **[-12, 12]** | 全 `0` | **10 段图示 EQ**：长度必须为 10 的数组，依次对应 `[32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000] Hz`，每段 RBJ **peaking Q=1.41**（≈1 倍频程）增益（dB）。v0.2.3b |
| `brightness_db` | number | clamp 到 **[-12, 12]** | `0` | 透亮度：3200 Hz 高架滤波增益（dB）。正=更亮/更透，负=更闷。 |
| `wet` | number | clamp 到 **[0, 1]** | `0` | 干湿度：混响送入量；`dry = 1 - wet`，`wet = wet`，线性混合。 |

- **旧 3 段字段 `eq_low_db` / `eq_mid_db` / `eq_high_db` 已废弃（v0.2.3b）**：**完全忽略**（不校验、不生效、不打印 EQ 日志）；只传旧字段等同未传 EQ（旧路径逐位一致）；与 `eq_bands_db` 同时传时只用 `eq_bands_db`。
- **`eq_bands_db` 缺省 / `null`（整字段）/ 全 0 数组** → 全 0，**完全不进入 EQ DSP**；一轨 10 段全 0（或缺失）且 `brightness_db == 0`、`wet == 0` 时走 v0.1/v0.2 原始代码路径，输出与旧版**逐位一致**（同一 WAV 字节）。`wet == 0` 时不做卷积；`brightness_db == 0` 时不做 3200 Hz 高架；某段为 0 dB 时该段恒等并被跳过（「只加 `eq_bands_db: [0]*10`」不会改变任何字节）。
- **`eq_bands_db` 校验**：必须是长度为 10 的 JSON 数组（`list`）；缺省/整字段 `null` → 全 0；每项为有限数字或数字字符串（`"3"`、`"-2.5"`）→ clamp [-12, 12]；`bool` / 非数字字符串 / `NaN` / `±Inf` / **元素 `null`** / 元素数组 / 非数组 / 长度≠10 → 中文可读错误，例如：
  - 非数组/长度错：`参数无效：第 N 条音轨 eq_bands_db 必须是长度为 10 的数组（收到 'x'）` / `…（收到 9 项）` / `…（收到 0 项）`
  - 元素错：`参数无效：第 N 条音轨 eq_bands_db 第 K 项必须是数字（收到 'loud' / True / None / [1]）`（K 为 1..10）
  - 非有限：`参数无效：第 N 条音轨 eq_bands_db 第 K 项必须是有限数字`
  - files/tracks 同规则；`muted` 轨仍校验；校验失败不写导出、无残留。`brightness_db`/`wet` 的校验口径不变（`参数无效：第 N 条音轨 brightness_db 必须是数字（收到 'loud'）` / `…必须是有限数字`）。
- **超范围数字 → clamp（不报错）**，DSP 与日志使用 clamp 后的有效值（如 `20 → +12.0`、`-99 → -12.0`、`wet=1.7 → 100%`、`wet=-0.2 → 0%`）。
- `muted` 轨整轨跳过（不做 DSP、不参与混音、不计长度、不打印单轨日志），但其参数仍会校验（与 `gain_db`/`pan` 一致）。
- `master_gain_db` 语义不变（所有轨求和后再乘）；**Master 没有**透亮度/干湿度/EQ；`export_mix` 返回结构仍为 `{rel, path, duration}`。
- 日志（每条**参与混音**的轨一行，追加在既有行尾）：
  `[混音] 音轨「{label}」：{dur:.2f}s，增益 {gain:+.1f} dB，声像 {pan:+.2f}，透亮度 {brightness_db:+.1f} dB，干湿度 {round(wet*100)}%`，任一 EQ 段非零时**再追加** `，EQ 10段 {label} {v:+.1f}/{label} {v:+.1f}… dB`（只列非零段、频率升序、标签 `32Hz/64Hz/125Hz/250Hz/500Hz/1kHz/2kHz/4kHz/8kHz/16kHz`、1 位小数带符号、clamp 后有效值）。
  例：`…，透亮度 +6.0 dB，干湿度 50%`、`…，透亮度 +0.0 dB，干湿度 0%`（默认也会打印，按 clamp 后有效值）；`…，透亮度 +1.5 dB，干湿度 12%，EQ 10段 125Hz -1.0/250Hz -2.0/500Hz -1.5/1kHz -0.5/2kHz +1.0/4kHz +3.0/8kHz +2.5/16kHz +2.0 dB`；单段例：`EQ 10段 32Hz +12.0 dB`、`EQ 10段 16kHz -6.0 dB`。**`透亮度 ±x.x dB，干湿度 n%` 子串始终保留在 EQ 后缀之前**；全 0 不追加 EQ 后缀。另在任一轨启用 DSP 时打印一条 `[混音] DSP：…` 汇总（v0.2.3b 起含 `EQ 10 段 32Hz–16kHz（RBJ peaking Q=1.41，0 dB 段跳过）`）；每条 DSP 轨打印 `[混音] DSP 音轨「label」用时 x.xxs`。

## 2. 处理顺序（每轨）

```
decode(44.1k stereo float32)
  → EQ band0..9：peaking 32/64/125/250/500/1k/2k/4k/8k/16k Hz，Q=1.41（仅非零段，升序）
  → 高架 RBJ high-shelf（仅 brightness_db ≠ 0）
  → 推子 gain = 10^(gain_db/20)
  → 等功率 pan（与 v0.1 完全同一公式 `_pan_gains`）
  → 干湿混合：out = (1-wet)*sig + wet*conv(sig, IR)   （仅 wet > 0）
  → 加入 mix 求和（float32）
全部轨求和 → master_gain_db → 削波 [-1,1] → PCM16 WAV / MP3
```

- **EQ 在透亮度之前**（顺序：EQ band0..9 → 透亮度 3200 shelf → gain → pan → dry/wet）；10 段 EQ 与透亮度均为线性滤波，串联顺序按契约固定（数值上可交换，实现仍按此顺序级联，便于与 Web Audio 对照）。0 dB 的段为恒等并被跳过；`wet` 分支取 pan 之后信号。
- **实现优化（等价）**：非零 EQ 段 + 3200 透亮度被合并为**一个缓存的级联 FIR**（`dsp_eq.cascade_fir`，长度取各段所需最大值；32 Hz +12 dB 时 31744 采样），每声道只做**一次 OLA 卷积**（`dsp_eq.apply_cascade`）；与逐段串联（`apply_eq_chain`）的数值差 ~1e-13 量级（实测 2e-13）。仅透亮度（无 EQ）时仍用 v0.2.2 的 4096 采样高架 kernel，输出逐位不变。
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

- `tests/test_mixer.py`：v0.2.2 时 13/13；v0.2.3（3 段）时 20/20；v0.2.3b（10 段）20/20（66.5 s）；**v0.2.5 增补 `MixerGainRangeTest` 3 项后全文件 23/23 OK（82.0 s，`/tmp/mixer-v025.log`）**——旧 20 项未改动继续通过；`MixerEqTest` 7/7（24.2 s）、`MixerGainRangeTest` 3/3（11.4 s）单独均通过。
- `tests/test_v022_dsp.py`（QA 独立参考链，含不等长轨尾部、pan/level law）：v0.2.2 时 8/8；v0.2.3 时 8/8；**v0.2.3b 后复跑 8/8 OK**（42.9 s，`/tmp/v022-dsp-v023b.log`）——透亮度/干湿/声像/默认逐位均不受 EQ 改动影响。
- `tests/test_v023_eq.py`（QA，已重写为 **10 段独立参考**）：**7/7 OK（26.7 s，`/tmp/v023b-eq.log`）**；`tests/test_v023_demuffle.py`（rvc de_muffle，未受本次改动影响；rvc `test_13_de_muffle` PASS 144.6 s）：见 §10.7。
- `tests/test_v02_backend.py`：v0.2.2 时 7/7（185.8 s）；`tests/test_pipeline.py --skip-uvr`：191 passed / 0 failed（v0.2.2/0.2.3 时；v0.2.3b 未改默认路径）。
- devmgr 独立复核（v0.2.3 3 段）：32/32 PASS；**v0.2.3b 10 段：21/21 PASS**（独立 RBJ peaking Q=1.41 参考；单段 ±12 worst maxdiff 2.9e-5 / 中心 |Δ|≤0.122 dB；组合 preset+brightness+gain+pan+wet+master maxdiff 2.1e-5 / corr 0.99999999；无 EQ 时 v0.2.2 回归 maxdiff 2.2e-5；旧字段忽略、clamp、数字字符串、10 类非法中文错、日志精确、tracks==files 同 SHA、3min 性能、DE_MUFFLE 不变均通过）。

v0.2.3b 增量证据见 **§10.7**（`MixerEqTest` 7/7、10 段频响/组合/预设/日志/错误/性能、`test_v023_eq.py`、devmgr 21/21）。

## 8. 已知限制（非缺陷）

1. **数值精度**：Python 内部 float64、Web Audio float32；跨端对比按容差（实测 ~1e-7 相对），不要求逐位相同；Python 自身对同一输入确定性逐位可复现。
2. **高架 FIR 近似**：kernel 截断到 4096 采样；对 |dB|≤12、3200 Hz/44.1 kHz 误差 < 1e-15；若未来改 fc 极低/采样率极低需复核 kernel 长度。
3. **声像律**：后端 `_pan_gains` **未改动**（沿用 v0.1 等功率 balance：中心 1/1、硬左 1/0、硬右 0/1；`pan=-0.6 → 1.0/0.437`），故缺省/旧参数导出仍逐位一致。v0.2.2 前端已按 lead 裁决改为同一律：`upmix(mono ×0.7071；stereo ×1) → ChannelSplitter(2) → GainL(gl)/GainR(gr) → ChannelMerger(2)`（不再用 StereoPannerNode）；mono→stereo 与 ffmpeg `-ac 2` 的 ×0.7071 一致。旧 StereoPanner 立体声中心 −3.01 dB 的差异已消除，前后端声像/电平已对齐（仍属 float32 vs float64 容差）。
4. **混响 IR 固定**：1.2 s、固定种子、无预延迟/hold 可调；不做立体声宽度、高通（湿声含低频）、LFE 处理；不做自动增益/归一化/限幅器（峰值 >0 dBFS 按旧规则**硬限幅 ±1 + 警告**，混响/大幅增益可能使峰值升高，日志会提示；v0.2.5 ±24 dB 增益/削波细节见 §11）。
5. **性能**：O(N log N)；3 min 1 轨（仅透亮度+干湿）~0.7 s DSP；**3 min 立体声 10 段 EQ（全 10 段非零）+ 透亮度 + 干湿：总导出约 1.0–1.8 s（DSP 0.7–1.4 s；EQ+透亮合并单次级联 FIR/OLA，wet 单独一次）**，远低于 10 s/轨目标；10 min 级仍线性增长；多轨顺序处理，内存峰值约 2–3 个 3 min 立体声 float 数组（数百 MB 级）。`_apply_track_dsp` 仅在该轨 EQ/透亮度/wet 任一非零时分配 float64 副本；全 0 轨不额外分配。
6. **参数校验**：`muted` 轨也校验新字段；`null` 视为缺省 0；`bool` 拒绝；数字字符串接受（与既有 `gain_db`/`pan` 口径一致）。
7. **仅 tracks/files 项级参数**：不支持整段/主输出透亮度/干湿度/EQ；`wet` 为线性干湿比（非等功率），与合同一致（`dry=1-wet`）。
8. **混响尾部与 Web Audio**：短轨混响按总时长截断（与 `ConvolverNode` 自然行为一致）；若未来前端改成按轨停止 Convolver，需要同步调整后端（当前不需要）。
9. **10 段 EQ 为固定频点/固定 Q**：中心 `[32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000] Hz`，每段 peaking Q=1.41；无频率/Q 可调，也不支持段数扩展；EQ 与透亮度/干湿均为线性滤波，串联顺序按契约固定。
10. **dsp_eq 的 FIR/OLA 近似**：每个 biquad 以冲激响应 FIR 施加；kernel 长度按极点衰减自适应（shelf/中高频 peaking 4096、HP/LP 8192；32 Hz +12 dB peaking 31744、64 Hz +12 16384、125 Hz +12 8192），截断尾 <1e-11，与递归 biquad 误差 ~1e-15；若未来极端改变频点/Q 或采样率，需复核长度（上限 65536）。`dsp_eq` 只做滤波（不重采样/不削波/不归一化），量化与文件写回由调用方负责。

## 9. 参考公式速查

- **10 段图示 EQ（v0.2.3b）**：10 个 RBJ peaking（Q=1.41）@ `[32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000] Hz`（非零段按升序）→ 透亮度 high-shelf 3200 Hz（S=1）；RBJ 系数见 §10.2；旧 3 段字段作废。
- 高架（S=1）：`alpha = sin(w0)/sqrt(2)`；`A = 10^(dB/40)`；`w0 = 2π·3200/sr`；系数见 §3。
- 声像：`gl = min(1, √2·cos((pan+1)·π/4))`、`gr = min(1, √2·sin((pan+1)·π/4))`；mono 源先 `L=R=0.7071·mono`（ffmpeg `-ac 2`；前端 `upmix ×0.7071`），再 `L*=gl, R*=gr`。
- 干湿：`out[n] = (1-wet)·sig[n] + wet·Σ_k sig[n-k]·ir[k]`，`ir` 每声道单位能量，`sig` 为高架+增益+声像之后信号。
- IR：`total=52920, pre=882, N=52038`（44.1 kHz）；`ir[pre+k] = LPF(noise_k · e^{-6.9078k/N} · min(1, k/220.5))`，再按 `sum(ir²)=1` 归一化；L/R 种子 `0x4D435631`/`0x4D435632`。
- **de_muffle（§9.4，rvc）**：highpass 70 Hz Q0.7071 → peaking 250 Hz −2.5 dB Q1.0 → peaking 3500 Hz +3.0 dB Q0.9 → high-shelf 9000 Hz +2.5 dB（S=1）；实现为 `dsp_eq.DE_MUFFLE_SPECS` / `dsp_eq.apply_de_muffle(samples, sr)`。

---

## 10. v0.2.3b 增量：每轨 10 段图示 EQ（`eq_bands_db`）与共享 `backend/dsp_eq.py`

> 用户最终口径（CONTRACT_V2 §9.3 重写）：EQ 改为**按钮 + 10 段图示均衡器面板**（替代 3 段内嵌「特效」做法）。旧 3 段字段与 3 段 helper **作废**；de_muffle 链（§9.4）不变。
> 实现：`backend/dsp_eq.py`（共享 RBJ 工具；新增 `GRAPHIC_EQ_FREQS` / `graphic_eq_specs` / `cascade_fir` / `apply_cascade`，移除 `mixer_eq_specs` / `MIXER_EQ_*`）、`backend/mixer.py`（`export_mix` 接入 `eq_bands_db`）；测试：`tests/test_mixer.py::MixerEqTest`（重写为 10 段 7 项）、QA `tests/test_v023_eq.py`（重写为 10 段独立参考）；前端 `web/src/lib/mixer-engine.ts`（10 个 `BiquadFilter('peaking')` + EQ 按钮/面板）。
> 本地候选（**未发布**；不 commit/push/tag/Release）。

### 10.1 参数与行为（`tracks[]` / `files[]` 每项可选）

| 字段 | 类型 | 范围 | 默认 | 说明 |
|---|---|---|---|---|
| `eq_bands_db` | number[10] | 每项 clamp **[-12, 12]** | 全 `0` | 10 段图示 EQ；索引 0..9 ↔ `[32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000] Hz`；每段 RBJ **peaking Q=1.41**（≈1 倍频程）增益（dB） |

- **顺序（§9.3）**：`EQ band0..9（peaking，非零段升序）→ 透亮度 high-shelf 3200 Hz（S=1）→ gain_db → 等功率 pan → dry/wet → 汇总 → master_gain_db → 削波`。EQ/透亮度均在增益/声像之前；wet 分支仍取 pan 之后信号。
- **缺省 / 整字段 `null` / 全 0 数组** → 不进 EQ DSP；一轨 10 段全 0（或缺失）且 `brightness_db == 0`、`wet == 0` 时走旧路径 → **与旧输出逐位一致**（同一 WAV 字节）。0 dB 段恒等跳过（只加 `eq_bands_db: [0]*10` 不改字节，含与其它 DSP 共存时）。
- **旧 3 段字段 `eq_low_db` / `eq_mid_db` / `eq_high_db` 已废弃并完全忽略**：不校验、不生效、不打印 EQ 日志；只传旧字段 = 未传 EQ（旧路径逐位一致）；与 `eq_bands_db` 同传时只用 `eq_bands_db`。
- **`eq_bands_db` 校验**：必须是长度 10 的 JSON 数组（`list`）；每项有限数字或数字字符串（`"3"`、`"-2.5"`）→ clamp [-12, 12]；`bool` / 非数字串 / `NaN` / `±Inf` / **元素 `null`** / 元素数组 / 非数组 / 长度≠10 → 中文可读错误：
  - 非数组 / 长度错：`参数无效：第 N 条音轨 eq_bands_db 必须是长度为 10 的数组（收到 'x'）`、`…（收到 9 项）`、`…（收到 0 项）`
  - 元素错：`参数无效：第 N 条音轨 eq_bands_db 第 K 项必须是数字（收到 'loud' / True / None / [1]）`（K=1..10）
  - 非有限：`参数无效：第 N 条音轨 eq_bands_db 第 K 项必须是有限数字`
  - files/tracks 同规则；`muted` 轨仍校验；失败不落盘（workspace/exports 与项目 exports 均无残留）；第 2 条轨报 `第 2 条音轨`。
- `brightness_db`/`wet`/`gain_db`/`pan` 校验与 clamp 口径不变；`master_gain_db` 与结果结构 `{rel, path, duration}` 不变；tracks/files 输出位置、校验、mp3、源文件只读不变。
- **日志**：保留 `透亮度 ±x.x dB，干湿度 n%` 子串；任一 EQ 段非零时其后追加 `，EQ 10段 {label} {v:+.1f}/{label} {v:+.1f}… dB`（只列非零段、频率升序、`label` ∈ `32Hz/64Hz/125Hz/250Hz/500Hz/1kHz/2kHz/4kHz/8kHz/16kHz`、1 位小数带符号、clamp 后有效值）。例：`…，透亮度 +6.0 dB，干湿度 50%，EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`；预设：`…，透亮度 +1.5 dB，干湿度 12%，EQ 10段 125Hz -1.0/250Hz -2.0/500Hz -1.5/1kHz -0.5/2kHz +1.0/4kHz +3.0/8kHz +2.5/16kHz +2.0 dB`；单段：`EQ 10段 32Hz +12.0 dB`。全 0 不追加。`DSP：` 汇总行含 `EQ 10 段 32Hz–16kHz（RBJ peaking Q=1.41，0 dB 段跳过）`。

### 10.2 RBJ peaking Q=1.41 与频响形状

`w0 = 2π·f/sr`，`A = 10^(dB/40)`，`c = cos w0`，`s = sin w0`，`alpha = s/(2Q)`（**Q=1.41**）：

```
b0 = 1 + alpha*A          a0 = 1 + alpha/A
b1 = -2c                  a1 = -2c
b2 = 1 - alpha*A          a2 = 1 - alpha/A      （系数均除以 a0；0 dB → b == a 恒等）
```

- Q=1.41 ≈ 1 倍频程：**+12 dB 时**中心 **+12.00 dB**、1 倍频程邻段（上一/下一段）≈ **+2.53 dB**、2 倍频程 ≈ **+0.54 dB**；−12 dB 对称。
- 10 段中心 `[32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000] Hz`；每段独立 peaking，多段为各传递函数相乘。
- 透亮度 high-shelf 3200 Hz 仍为 §3 公式（S=1）；de_muffle 链不变。

### 10.3 共享工具 `backend/dsp_eq.py`（v0.2.3b 接口）

- **常量**：`GRAPHIC_EQ_FREQS = (32.0, 64.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0)`；`GRAPHIC_EQ_LABELS = ("32Hz", ..., "16kHz")`；`GRAPHIC_EQ_Q = 1.41`；`GRAPHIC_EQ_BANDS = 10`；`GRAPHIC_EQ_LIMIT_DB = (-12.0, 12.0)`；`MIXER_BRIGHTNESS_FREQ = 3200.0`。
- **`graphic_eq_specs(bands_db) -> list[FilterSpec]`**：`None` → `[]`；长度≠10 / 非数组 / 元素非法 → 中文 `ValueError`；每项 clamp ±12、0 dB 跳过；返回升序 `FilterSpec(kind="peaking", freq=GRAPHIC_EQ_FREQS[i], gain_db=..., q=1.41, label="EQ 32Hz"...)`。
- **保留（兼容 rvc）**：`FilterSpec`、`low_shelf/high_shelf/peaking/highpass/lowpass`、`coefficients`、`design_fir`、`apply_filter`、`apply_eq_chain`、`chain_response`、`fft_convolve_truncated`、`clear_cache`、`DE_MUFFLE_SPECS`、`apply_de_muffle`。
- **移除（旧 3 段）**：`mixer_eq_specs`、`MIXER_EQ_SPECS`、`MIXER_EQ_*_FREQ`（`MixerEqTest` 断言不存在；rvc 未使用）。
- **自适应 FIR kernel 长度**：`default_kernel_length(spec, sr)` 按极点半径选长度使截断尾 < 1e-11（round 1024、上限 65536）。44.1 kHz 实测：32 Hz +12 → **31744**、32 Hz −12 → 8192、64 Hz +12 → 16384、125 Hz +12 → 8192；≥250 Hz 各段 → **4096**；3200 透亮度高架 → 4096、`DE_MUFFLE_SPECS` → `[8192, 4096, 4096, 4096]`（**与 v0.2.2/v0.2.3 完全一致 → 旧输出不变**）。32 Hz +12 kernel 与独立递归 biquad 最大差 <1e-12，末 1000 采样尾 <1e-9。
- **级联 FIR（mixer 用）**：`cascade_fir(specs, sr, length=None)`（缓存只读；默认长度=各非恒等段 `default_kernel_length` 最大值；含 32 Hz +12 时 31744；按顺序把单位冲激跑过各 biquad）；`apply_cascade(samples, specs, sr)`（单次 OLA；返回新 float64 同 shape/长度、不原地、无尾音；空/全恒等链=恒等副本）。与逐段 `apply_eq_chain` 实测最大差 **2.03e-13**；含 32 Hz +12 级联核 31744 与逐段一致。
- **mixer 侧**：`_apply_track_dsp` 构造 `graphic_eq_specs(eq_bands_db)` +（透亮度非 0 时）`high_shelf(3200, brightness_db)` → `apply_cascade` 一次卷积 → gain → pan → dry/wet。仅透亮度（无 EQ）时与 v0.2.2 逐位一致（同 4096 kernel、同 OLA、同通道顺序）。
- **rvc/de_muffle 侧**：`DE_MUFFLE_SPECS`/`apply_de_muffle`/`muffle_chain` 全部不变（`de_muffle_chain` 仍 `["highpass","peaking","peaking","highshelf"]`、gains `[0.0,-2.5,3.0,2.5]`；`docs/DE_FAKE_IMPL.md` 无需改）。

### 10.4 Web Audio（`web/src/lib/mixer-engine.ts`，v0.2.3b 参考 JS）

```js
// EQ 链：在 3200 highshelf 之前串联 10 个 peaking（freqs 固定，Q=1.41）
const GRAPHIC_EQ_FREQS = [32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
const GRAPHIC_EQ_Q = 1.41
const EQ_BANDS = 10
const bands = Array.from({ length: EQ_BANDS }, (_, i) =>
  Math.max(-12, Math.min(12, Number(t.eqBandsDb?.[i] ?? 0) || 0)))
let prev = source
const eqNodes = GRAPHIC_EQ_FREQS.map((freq, i) => {
  const bq = ctx.createBiquadFilter()
  bq.type = 'peaking'
  bq.frequency.value = freq
  bq.Q.value = GRAPHIC_EQ_Q
  bq.gain.value = bands[i]          // 0 dB 段 = 恒等
  prev.connect(bq); prev = bq
  return bq
})
// prev → BiquadFilter('highshelf', 3200, Q=0.7071, gain=brightnessDb)
//      → Gain(10^(gain_db/20)) → upmix → splitter/GainL/GainR/merger → dry/wet → master
// 实时改段（不重启）：eqNodes[i].gain.setTargetAtTime(clamp(v, -12, 12), ctx.currentTime, 0.012)
// 导出 payload（tracks[]/files[] 每项）：{ ..., eq_bands_db: bands }  // 始终 10 元数组，含全 0
// 不再发送旧 eq_low_db / eq_mid_db / eq_high_db
```

- `BiquadFilterNode('peaking')` 的系数即 RBJ peaking（`Q` 即 RBJ Q）；10 个节点与后端 `graphic_eq_specs` 同频点/同 Q；0 dB 段恒等。
- **面板（前端）**：每轨左侧紧凑 **EQ 按钮** `data-testid=mixer-eq-toggle`（`aria-expanded`/`aria-controls`；非默认时小圆点）→ 弹出 `data-testid=mixer-eq-panel`（默认不渲染；同一时间仅一轨；Esc/点外部/完成关闭；Master 无 EQ）；10 根竖直滑块 `mixer-eq-band-0..9` + `mixer-eq-band-<i>-value`（±12/0 标尺、步 0.5）；按钮 `mixer-eq-preset`（清晰去闷）、`mixer-eq-reset`（仅 EQ 归零）、`mixer-eq-close`；实时 `setTargetAtTime` 不重启播放；「特效」面板仅保留声像/透亮度/干湿度。
- **「清晰去闷」预设（纯前端，后端无 preset 接口）**：`eq_bands_db = [0, 0, -1.0, -2.0, -1.5, -0.5, +1.0, +3.0, +2.5, +2.0]`（32→16k）+ 透亮度 `+1.5 dB` + 干湿度 `12%`；声像/响度不变，可继续手调。整轨「重置」清空 响度/声像/透亮度/干湿度/10 段 EQ。
- **payload 回填**：`eq_bands_db` 始终为 10 元数组（含全 0）由前端 `exportTracks`/payload/mock/`__mcLastExport` 负责；后端只消费 `eq_bands_db`，**不回填参数**，结果仍 `{rel, path, duration}`。

### 10.5 预设「清晰去闷」实测

- 2 s 多音（10 段中心）**仅预设 10 段 EQ**（不含透亮度/wet；QA 10 段参考实测）：32 Hz **−0.06**、64 Hz **−0.28**、125 Hz **−1.42**、250 Hz **−2.46**、500 Hz **−1.93**、1 kHz **−0.55**、2 kHz **+1.44**、4 kHz **+3.52**、8 kHz **+3.06**、16 kHz **+2.16** dB（与独立参考 corr 1.000000 / rel 0.00000；逐段 ≤0.8 dB）。
- 预设 **dry 完整版**（10 段 + 透亮度 +1.5，不含 wet）相对平坦基线：32 Hz **−0.06**、64 Hz **−0.28**、125 Hz **−1.42**、250 Hz **−2.46**、500 Hz **−1.93**、1 kHz **−0.54**、2 kHz **+1.63**、4 kHz **+4.60**、8 kHz **+4.53**、16 kHz **+3.66** dB（与上一行的差即 3200 shelf 在各频点的贡献；与独立 RBJ 参考 ≤0.6 dB）。
- 完整预设（+ wet 12%）与独立参考链（10 段 RBJ + 3200 shelf + IR 卷积 + 干湿）逐样本 maxerr < 1.2e-3；各段湿声增益与参考 ≤0.3 dB。
- tracks 与 files 同源同参 **SHA 相同**（含完整预设）。
- QA `tests/test_v023_eq.py`（10 段重写，15 s 真实项目预设 A/B、tracks==files SHA）结果见 §10.7。

### 10.6 性能（本机，随并发负载波动）

| 场景 | 结果 |
|---|---|
| 3 min 立体声：10 段全非零 `[2,-1,1.5,-2,0.5,1,-1.5,2.5,-0.5,3]` + 透亮度 +6 + wet 40% | 总导出 **1.0–1.8 s**（含解码+写文件；DSP 0.7–1.4 s；目标 <10 s/轨） |
| 3 min 立体声：10 段预设 + 透亮度 +6 + wet 12%（QA 场景） | **1.24 s**（QA `test_v023_eq` 实测；limit 25 s） |
| 3 min 单声道：de_muffle 4 段 | 0.6–0.9 s（不变） |

- 实现：非零 EQ 段 + 透亮度合并为**单次级联 FIR/OLA**（一次卷积/声道）；wet 另一次（仅 wet>0）；级联核生成一次并缓存（含 32 Hz +12 时 31744 采样；~0.03 s/段）。
- 内存：约 2–3 个 3 min 立体声 float64 缓冲；全 0 轨无额外分配。

### 10.7 测试与证据（v0.2.3b）

- **`tests/test_mixer.py`：20/20 OK（66.5 s，`/tmp/mixer-v023b.log`）**：旧 `MixerTest` 6 + 旧 `MixerDspTest` 7（未改动，继续通过）+ 重写 `MixerEqTest` 7（单独 7/7 OK，24.2 s，`/tmp/eq10-test3.log`）：
  - `test_00_dsp_eq_units`：10 段常量/`graphic_eq_specs`（顺序/Q=1.41/跳过 0 dB/clamp/数字串/10+ 类非法中文 ValueError/旧 helper 不存在）；系数（peaking 中心 ±12、高架 DC/Nyquist、0 dB 恒等）；自适应 kernel 长度（32+12=31744、64+12=16384、125+12=8192、≥250=4096；3200 shelf=4096、de_muffle=[8192,4096,4096,4096]）；32 Hz +12 kernel vs 独立递归 biquad <1e-12、尾 <1e-9；`cascade_fir`/`apply_cascade` vs 逐段 maxerr **2.03e-13**、缓存/只读/空链恒等；de_muffle 链不变（60/250/3500/12k = −4.71/−2.51/+3.02/+2.31 dB；静音/双声道；3 min mono 0.6 s）。
  - `test_01_eq_default_and_zero_bit_identical`：缺省/`[0]*10`/`[0.0]*10`/`["0"]*10`/`null` 与旧公式参考 WAV **SHA 相同**；旧 `eq_low_db/mid/high` 单独传或与 `eq_bands_db` 同传 → 被忽略（前者=旧字节；后者=仅 `eq_bands_db` 字节）；`eq_bands_db=[0]*10` + 透亮度/wet 非零 == 不传 EQ 字节；tracks 缺省/0 同；默认无 EQ 日志、无 DSP 行。
  - `test_02_eq_bands_frequency_response`：10 段 × ±12（20 次导出）多音 32/64/125/250/500/1k/2k/4k/8k/16k：实测 vs 独立 RBJ peaking Q=1.41 参考全频点误差 ≤0.5 dB；**10 段中心 +12 实测全部 +12.00 dB**；±12 对称；Q=1.41 形状（1 倍频程邻段 ≈ +2.53、2 倍频程 ≈ +0.54 dB）；日志单段后缀精确；tracks/files **SHA 相同**。
  - `test_03_eq_combined_chain_and_preset`：10 段 `[3,-2,0.4,4,1,0,-3,2.5,0,5]` + 透亮度 +6 + wet 0.5 + gain −2 + pan −0.3 → 独立参考 **maxerr 3.15e-5 / corr 1.000000**；tracks/files SHA 相同；预设 dry 增益 32 −0.06/64 −0.28/125 −1.42/250 −2.46/500 −1.93/1k −0.54/2k +1.63/4k +4.60/8k +4.53/16k +3.66 dB（参考 ≤0.6 dB，250/4k/16k/32/64 断言）；预设（wet 12%）与参考 maxerr <1.2e-3、湿声各段 ≤0.3 dB；tracks/files 预设 SHA 相同；日志精确。
  - `test_04_eq_clamp_errors_and_logs`：99→12、−99→−12 逐位一致；数字字符串=数字；`null` 无后缀；**13 类非法 payload × files/tracks**（非数组 str/num/bool/obj、空/9/11 项、元素非数字/bool/null/嵌套、NaN/Inf）→ 中文错误含 `参数无效`/`第 1 条音轨`/`eq_bands_db`/对应关键词，第 2 条轨报 `第 2 条音轨`，muted 仍校验，导出目录无残留；日志非零段精确（`EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`、`EQ 10段 16kHz -6.0 dB`）、muted 不记、DSP 汇总含 `EQ 10 段 32Hz–16kHz`/`Q=1.41`。
  - `test_05_eq_modes_mp3_and_side_effects`：tracks/files SHA 相同；旧字段 tracks 无效果；EQ 改变输出；源文件/stem 未改；mp3 可用；44.1k/2ch/PCM16；结果结构不变。
  - `test_06_eq_performance_3min_stereo`：3 min 立体声全 10 段非零 + 透亮 +6 + wet 40% → 总耗时 **1.0–1.8 s**（<10 s 断言；`/tmp/eq10-test3.log` 1.81 s）。
- **QA `tests/test_v023_eq.py`（10 段独立参考重写）：7/7 OK（26.7 s，`/tmp/v023b-eq.log`）**：默认/`[0]*10`/`null`/`["0"]*10` 逐位一致（352800 PCM bytes）、无 `EQ 10段` 日志；单段 +12：32/125/1k/4k/16k 目标带 **+12.00 dB**（参考 +12.00）、远端带 ≤0.01 dB、corr 1.000000；125/4k −12 → −12.00 dB；预设 10 段多音 corr 1.000000/rel 0.00000（逐段 deltas 见 §10.5）；混合多段 corr 1.000000；组合链（10 段 EQ + 透亮度 + wet + gain + pan + master）corr **0.999812**、rel 0.01937、日志段 `EQ 10段 32Hz +3.0/125Hz -6.0/500Hz +4.0/1kHz -3.0/4kHz +8.0/8kHz -4.0 dB`；clamp ±12 逐位、数字串接受、旧 3 段字段忽略（=默认）、**13 类非法 `eq_bands_db`** 中文错且无残留；15 s 真实项目预设 tracks==files **PCM 逐位相同**（d125 −2.76/d250 −3.11/d1k −1.51/d4k +3.41/d8k +3.29 dB，8 段日志）；3 min 立体声全链 **1.24 s**（limit 25 s）。
- **QA `tests/test_v022_dsp.py`（v0.2.2 回归）：8/8 OK（42.9 s，`/tmp/v022-dsp-v023b.log`）**：默认/透亮度/干湿/不等长轨/声像/错误全部不变。
- **devmgr 独立复核（v0.2.3b）**：**21/21 PASS**（独立 RBJ peaking Q=1.41 参考；单段 ±12 worst maxdiff 2.9e-5 / 中心 |Δ|≤0.122 dB；多段 mixed <0.002；组合 preset+brightness 1.5+gain −3+pan −0.2+wet 0.12+master −1 maxdiff 2.1e-5 / corr 0.99999999；EQ 在干湿前；无 EQ 时 v0.2.2 回归 maxdiff 2.2e-5；旧字段忽略、clamp、数字串、10 类非法中文错无残留、tracks==files 同 SHA、日志精确、3min 性能、DE_MUFFLE 不变、`graphic_eq_specs` 跳过 0 dB 均通过）。
- **rvc `test_13_de_muffle`**：`DE_MUFFLE_SPECS`/kernel 长度/`apply_de_muffle` 未变 → 仍 PASS（v0.2.3 时 144.6 s，`/tmp/rvc_v023_t13c.log`；本任务未改 de_muffle；rvc 的 `de_muffle_chain`/日志口径不变，`docs/DE_FAKE_IMPL.md` 无需改）。**rvc 在 v0.2.3b 工作区只读 sanity 复核**：`de_muffle_chain()` 仍 `[('highpass',70,0.0,Q0.7071),('peaking',250,-2.5,Q1.0),('peaking',3500,3.0,Q0.9),('highshelf',9000,2.5,S1)]`；`DE_MUFFLE_SPECS` kinds 与 kernel 长度 `[8192,4096,4096,4096]` 不变；解析频响 60Hz −4.71 / 250Hz −2.51 / 3500Hz +3.02 / 12kHz +2.31 dB，合成信号 helper 实测 250Hz −2.51 / 3.5k +3.02 dB，`apply_de_muffle` 正常（sr/ch/frames 保持）；`docs/DE_FAKE_IMPL.md` 无需改。

### 10.8 已知限制（v0.2.3b）

1. **固定 10 段频点 / Q=1.41**：`[32,64,125,250,500,1000,2000,4000,8000,16000] Hz`；不支持自定义频点/Q/段数；无后端 preset 接口（「清晰去闷」= 前端写入 10 元数组 + 透亮度/wet）。
2. **实现为级联 FIR/OLA 近似**：自适应 kernel（32 Hz +12 需 31744 采样；上限 65536；截断尾 <1e-11）；与逐段 biquad 差 ~1e-13；float64 内部 vs Web Audio float32 容差 ~1e-7；极端低频/Q/采样率需复核。
3. **旧 3 段遗留**：`eq_low_db/eq_mid_db/eq_high_db` 被忽略（不报错）；`mixer_eq_specs`/`MIXER_EQ_*` 已删除（rvc 未使用）；旧 3 段测试（`test_v023_eq.py` 旧版、`MixerEqTest` 3 段版）已由 10 段版替换；旧 3 段预设 `-1/-2/+3` 作废，新预设见 §10.4。
4. **面板/交互**（EQ 按钮、10 滑块、预设/重置/完成、实时生效、payload/`__mcLastExport`/mock）由前端实现并由 QA Electron 测试覆盖；后端只消费 `eq_bands_db` 并输出日志，不回填参数。
5. **de_muffle 不变**：仍为转换阶段开关（`de_muffle` 默认 false；`de_electric` 之后；未启用不触碰；失败回退；无 Web Audio 预览）；见 §10.3/§9.4 与 `docs/DE_FAKE_IMPL.md`。

---

## 11. v0.2.5 增量：混音台音量范围 -24…+24 dB（0 dB 居中）与后端增益链路

> 背景（CONTRACT_V2 §12.2）：用户反馈原 `-60…+6 dB` 滑块「增大不了很多声音」且 0 dB 不在中间；前端改为**每轨「响度」与 Master「主音量」统一 `-24…+24 dB`、步 0.5、默认 0 dB 居中**（对称中点填充 + 0 dB 中心刻度，T64）。**后端 `GAIN_LIMIT_DB=(-80.0, 24.0)` 与增益/限幅逻辑无需改动**（T69 只做验证 + 测试 + 文档）。
> 实现：`backend/mixer.py`（未改）、`tests/test_mixer.py::MixerGainRangeTest`（新增 3 项）；前端 `web/src/lib/mixer-engine.ts`（`GAIN_MIN=-24/GAIN_MAX=24`、`gainFill=(db+24)/48`）与 `MixWorkbench.vue`（滑块/中点填充/中心刻度）由 T64 负责。

### 11.1 范围、默认与 clamp

| 字段 | 位置 | 后端范围 (`GAIN_LIMIT_DB`) | 前端滑块（v0.2.5） | 默认 | 增益律 |
|---|---|---|---|---|---|
| `gain_db` | `tracks[]`/`files[]` 每项 | clamp **[-80, +24]** | `-24…+24`，步 0.5，0 dB 居中 | 0 | `10^(dB/20)` |
| `master_gain_db` | `export_mix` 顶层 | clamp **[-80, +24]** | `-24…+24`，步 0.5，0 dB 居中 | 0 | `10^(dB/20)` |

- **后端接受 +24**（不变）；**后端范围比 UI 宽**（保留 -80 下界与历史 `-60…+6` payload/旧项目兼容；前端只发 -24…+24）。
- **越界 = clamp（不报错）**：`+30` / `+24.5` / `+100` → **+24**（导出字节与 `+24.0` 完全相同，日志显示有效值 `增益 +24.0 dB` / `主增益 +24.0 dB`）；`-100` / `-81` / `-80.5` → **-80**（字节 == `-80.0`）；`-24` 在范围内不被夹取；数字字符串（`"24"`、`"-12"`）接受；非数字/`bool`/NaN/Inf → 中文错误（既有 `_num` 口径：`参数无效：… 必须是数字/有限数字`）。
- **默认/0 dB 逐位一致**：缺省、`gain_db=0`、`master_gain_db=0`、字符串 `"0"` → 与旧公式参考 WAV **SHA 相同**（0 dB 仍走原始 float32 路径，不额外乘 1.0）。
- tracks/files 同源同参（含 `gain_db=±24` 且 `master_gain_db=±24`）**SHA 相同**。

### 11.2 增益律（实测）

`gain = 10^(dB/20)`，逐轨在 pan 前、master 在汇总后（见 §2）。440 Hz 正弦、2.0 s、stereo、幅度 0.05（不削波）相对 0 dB 的 RMS / 峰值比：

| 设置 | 理论 `10^(dB/20)` | 实测 RMS 比（track / master） | 相对误差 |
|---|---|---|---|
| +24 dB | 15.848932 | **15.848453** | 3.0e-5 |
| +12 dB | 3.981072 | 3.980958 | 2.9e-5 |
| 0 dB | 1.000000 | 1.000000 | 0 |
| -12 dB | 0.251189 | 0.251171 | 7.1e-5 |
| -24 dB | 0.063096 | **0.063080** | 2.5e-4 |

- **+24 ≈ 15.85×；-24 ≈ 0.0631×**（峰值比同理论值；int16 量化导致 ~1e-5–2.5e-4 相对偏差）。
- **轨 +24 与 Master +24 同时**（幅度 0.002 正弦，避免削波）：实测 **251.18×**（= `10^(48/20)` = 251.1886×）→ 两处增益独立相乘。
- 增益实现未改：旧路径 `mix[:n,c] += data[:,c] * np.float32(gain * gl)`，DSP 路径 `_apply_track_dsp` 内 `sig[:,0] *= gain * gl`；master `mix *= np.float32(10^(master/20))`（仅当 ≠1）。

### 11.3 削波：硬限幅 ±1 + 警告（结果无 peak/clipped 字段）

- 混音求和（含 EQ/透亮/干湿/增益/声像/master）后**不做自动归一化/限幅器**；写出 PCM16/MP3 时**硬限幅到 [-1, 1]**（PCM16 满幅 ±32767）；峰值 > 1.0 时**记录警告日志**并继续导出（不报错、不中断、时长/采样率/声道不变）。
- 警告文案（实测，0.5 幅度 440 Hz 正弦 +24 dB）：
  `[混音] 警告：混音峰值 7.924（+17.98 dBFS）超过 0 dBFS，162240 个采样将被削波；建议降低音量或主增益。`
  （峰值 = 乘增益后的理论峰值；采样数 = `|mix| > 1.0` 的样本数，随波形/幅度/时长变化；可用 `\d+ 个采样将被削波` 解析。）
- 不削波时：`[混音] 混音峰值 0.792（-2.02 dBFS）`（0.05 幅度 +24 dB，峰值 = 0.05×15.847 ≈ 0.792，无警告）。
- **结果结构不变**：仍 `{rel, path, duration}`；**不包含 `peak` / `clipped` / `clipped_samples` 字段**（峰值为内部变量，仅出现在日志；需要时从日志解析或对导出音频自行计算）。
- 行为矩阵（实测 0.5 幅度正弦）：
  - track `+24`：理论峰 7.924 → 输出 max ≈ 0.99997（±1 限幅）；与 `clip(base * 10^(24/20), -1, 1)` 最大误差 **4.46e-5**（int16 量化级）；警告 162,240 采样。
  - master `+24`：同上（警告 + 限幅）。
  - track `+24` 且 master `+24`：更深度削波，仍限幅 ±1、仍只一条警告、不崩。
  - track `-24`：峰值 ≈0.0316，无警告；0.05 幅度 `+24`：峰 0.792，无警告；mp3 输出同样先硬限幅再编码。
- 提示：+24 dB 用于很小音量素材时可能正常（0.05 幅度 → 0.79）；正常电平素材大幅提升会削波（硬限幅失真）——UI 会提示可能削波（T64），后端保持硬限幅 + 警告，不自动降增益。

### 11.4 日志格式

- 轨道行（每条发声轨）：`[混音] 音轨「{label}」：{dur:.2f}s，增益 {gain_db:+.1f} dB，声像 {pan:+.2f}，透亮度 {brightness:+.1f} dB，干湿度 {n}%[，EQ 10段 …]`
  - `增益 +24.0 dB` / `增益 -24.0 dB` / `增益 +0.0 dB`（clamp 后有效值；`+30` → `+24.0`、`-100` → `-80.0`）。
- 任务开头汇总：`[混音] {mode}；格式：{fmt}；音轨 N 条（静音跳过 M 条）；主增益 {master_gain_db:+.1f} dB`
  - `主增益 +24.0 dB` / `主增益 -24.0 dB` / `主增益 +0.0 dB`（clamp 后有效值）。
- 削波告警见 §11.3；`DSP：` 汇总行与 `DSP 音轨「label」用时` 不变。

### 11.5 测试与证据（v0.2.5）

- **`tests/test_mixer.py::MixerGainRangeTest`（新增 3 项）：3/3 OK，11.4 s**（`/tmp/gain-test.log`）；全文件 **23/23（旧 20 + 新 3）OK，82.0 s**（`/tmp/mixer-v025.log`，含真实 UVR 25 s 分离；旧 20 项未改动继续通过）。
  - `test_00_gain_law_tracks_and_master`：track/master × {+24,+12,0,-12,-24}（0.05 幅度正弦）RMS/峰值比 == 10^(dB/20)（RMS 容差 0.5%、峰值 0.8%）；+24 ≈15.848×、-24 ≈0.0631×；轨+主 +24 同时 251.18×；日志 `增益 +24.0 dB`/`主增益 +24.0 dB`；tracks/files SHA 相同；结果结构/时长/sr/声道。
  - `test_01_default_zero_and_out_of_range_clamp`：默认、显式 0、整数 0、字符串 `"0"` 与旧公式参考 **SHA 相同**；`+30`/`+24.5`/`+100` == `+24` 字节、日志 `+24.0`；`-100`/`-81`/`-80.5` == `-80` 字节、日志 `-80.0`；`-24` ≠ `-80`；master 同理（`+30`==`+24`、`-100`==`-80`）；tracks 默认 == 旧参考。
  - `test_02_clipping_hard_limit_and_warning`：0.5 幅度 +24（track/master/双 +24）→ 硬限幅 max≤1、与 `clip(base*10^(24/20),-1,1)` 误差 4.46e-5、警告 `混音峰值 7.924（+17.98 dBFS）…个采样将被削波…建议降低音量或主增益`、采样数 >100000；0.05 幅度 +24 → 峰 0.792 无警告；`-24` 无警告；结果结构不变。
- **QA 独立验收（T65）**：`tests/test_v025_gain_indep_qa.py` 按同口径独立验证（增益比、clamp、削波、日志、默认 SHA、tracks/files SHA）；Electron 侧验证滑块 ±24/0 居中/payload/日志/导出。最终数字以 QA §0.3f/交付汇报为准。
- 回归：`tests/test_mixer.py` 其余 20 项（旧 MixerTest 6 + MixerDspTest 7 + MixerEqTest 7）继续通过；未改 `backend/mixer.py`/`dsp_eq.py`/`rvc` 等代码。

### 11.6 说明与限制（v0.2.5）

1. **UI 范围与后端范围不同**：UI `-24…+24`（步 0.5、0 dB 居中、对称中点填充 + 0 dB 中心刻度，T64）；后端 clamp `[-80, +24]`（保留旧 UI `-60…+6` 的 payload/旧项目兼容；负向到 -80 仍可导出）。文档/UI 不再宣传 `-60…+6`。
2. **不自动限幅/归一化**：+24 dB 对正常电平素材会硬削波（±1）并告警；输出是硬限幅后的 PCM16（有削波失真），不是软限幅/压限器；需要避免削波请降低增益或用 -12/-24 dB 档。结果无 `peak`/`clipped` 字段，仅日志。
3. **0 dB 完全不变**：默认/0 dB 走旧路径逐位一致（与 v0.1/v0.2 混音输出相同）；±24 等新增值只影响显式设置。
4. **tracks/files 一致性**：同源同参（含 ±24）输出逐位相同；mp3 同样先硬限幅再编码（有损编码本身不做逐位比较）。
5. 本任务未改 `backend/mixer.py`（既有 `GAIN_LIMIT_DB=(-80, 24)`、clamp、硬限幅、告警、日志已满足 §12.2）；仅新增测试与本文档。
