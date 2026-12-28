# 混音台 DSP：透亮度（高架）与干湿度（卷积混响）

> 版本：v0.2.2（CONTRACT_V2 §8.2）· 实现：`backend/mixer.py` · 测试：`tests/test_mixer.py::MixerDspTest`、`tests/test_v022_dsp.py`（QA）
> 本文是前后端共用的**唯一实现配方**：前端 Web Audio 实时预览与后端 `export_mix` 导出按同一组系数、同一个 IR、同一处理顺序实现。
> 结论：Web Audio 预览与 Python 导出在**高架滤镜 / 卷积混响 / 干湿 / 声像律 / 处理顺序**上逐项实测一致（见 §7），差异仅来自 float32 vs float64 的舍入（约 1e-7 量级）。
> 前端实现：`web/src/lib/mixer-engine.ts`（`buildReverbIR`、`panGains`、`MONO_UPGAIN = Math.SQRT1_2`）；声像已按 lead 裁决改为 `upmix → ChannelSplitter(2) → GainL/GainR → ChannelMerger(2)`，**不再使用 StereoPannerNode**，与后端 `_pan_gains` 完全同律（见 §4/§7-B）。

## 1. 参数（`tracks[]` 与 `files[]` 每项均可选）

| 字段 | 类型 | 范围 | 默认 | 含义 |
|---|---|---|---|---|
| `brightness_db` | number | clamp 到 **[-12, 12]** | `0` | 透亮度：3200 Hz 高架滤波增益（dB）。正=更亮/更透，负=更闷。 |
| `wet` | number | clamp 到 **[0, 1]** | `0` | 干湿度：混响送入量；`dry = 1 - wet`，`wet = wet`，线性混合。 |

- **缺省 / `null` / 数值 0** → 默认 0，**完全不进入 DSP**；一轨 `brightness_db == 0` 且 `wet == 0` 时走 v0.1/v0.2 原始代码路径，输出与旧版**逐位一致**（同一 WAV 字节）。`wet == 0` 时不做卷积；`brightness_db == 0` 时不做高架。
- **超范围数字 → clamp（不报错）**，DSP 与日志使用 clamp 后的有效值（如 `20 → +12.0`、`-99 → -12.0`、`wet=1.7 → 100%`、`wet=-0.2 → 0%`）。
- **数值字符串**（`"6"`、`"0.5"`）按 `float()` 解析，与既有 `gain_db`/`pan` 的 `_num` 口径一致；**非数字字符串 / `bool` / `NaN` / `±Inf` / 数组等 → 中文可读错误**（`参数无效：第 N 条音轨 brightness_db 必须是数字（收到 'loud'）` / `…必须是有限数字`）。
- `muted` 轨整轨跳过（不做 DSP、不参与混音、不计长度、不打印单轨日志），但其参数仍会校验（与 `gain_db`/`pan` 一致）。
- `master_gain_db` 语义不变（所有轨求和后再乘）；**Master 没有**透亮度/干湿度；`export_mix` 返回结构仍为 `{rel, path, duration}`。
- 日志（每条**参与混音**的轨一行，追加在既有行尾）：
  `[混音] 音轨「{label}」：{dur:.2f}s，增益 {gain:+.1f} dB，声像 {pan:+.2f}，透亮度 {brightness_db:+.1f} dB，干湿度 {round(wet*100)}%`
  例：`…，透亮度 +6.0 dB，干湿度 50%`、`…，透亮度 +0.0 dB，干湿度 0%`、`…，透亮度 +12.0 dB，干湿度 100%`（默认也会打印，按 clamp 后有效值）。另在任一轨启用 DSP 时打印一条 `[混音] DSP：…` 汇总；每条 DSP 轨打印 `[混音] DSP 音轨「label」用时 x.xxs`。

## 2. 处理顺序（每轨）

```
decode(44.1k stereo float32)
  → 高架 RBJ high-shelf（仅 brightness_db ≠ 0）
  → 推子 gain = 10^(gain_db/20)
  → 等功率 pan（与 v0.1 完全同一公式 `_pan_gains`）
  → 干湿混合：out = (1-wet)*sig + wet*conv(sig, IR)   （仅 wet > 0）
  → 加入 mix 求和（float32）
全部轨求和 → master_gain_db → 削波 [-1,1] → PCM16 WAV / MP3
```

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

- `tests/test_mixer.py`：**13/13 OK**（原有 `MixerTest` 6 项 + 新增 `MixerDspTest` 7 项，38.9 s）。
- `tests/test_v022_dsp.py`（QA 独立参考链，含不等长轨尾部、pan/level law）：**8/8 OK**（19.3 s）；`tests/test_v02_backend.py`（export_mix files 旧行为等）：**7/7 OK**（185.8 s）；`tests/test_pipeline.py --skip-uvr`：191 passed / 0 failed。
- devmgr 独立 DSP 复核：**32/32 PASS**（独立 RBJ/IR/FFT 参考；T7.2 短轨尾 1–2 s rms=0.0318 与按总时长卷积参考一致；`MixerDspTest` 独立跑 7/7 OK 17.8 s）。

## 8. 已知限制（非缺陷）

1. **数值精度**：Python 内部 float64、Web Audio float32；跨端对比按容差（实测 ~1e-7 相对），不要求逐位相同；Python 自身对同一输入确定性逐位可复现。
2. **高架 FIR 近似**：kernel 截断到 4096 采样；对 |dB|≤12、3200 Hz/44.1 kHz 误差 < 1e-15；若未来改 fc 极低/采样率极低需复核 kernel 长度。
3. **声像律**：后端 `_pan_gains` **未改动**（沿用 v0.1 等功率 balance：中心 1/1、硬左 1/0、硬右 0/1；`pan=-0.6 → 1.0/0.437`），故缺省/旧参数导出仍逐位一致。v0.2.2 前端已按 lead 裁决改为同一律：`upmix(mono ×0.7071；stereo ×1) → ChannelSplitter(2) → GainL(gl)/GainR(gr) → ChannelMerger(2)`（不再用 StereoPannerNode）；mono→stereo 与 ffmpeg `-ac 2` 的 ×0.7071 一致。旧 StereoPanner 立体声中心 −3.01 dB 的差异已消除，前后端声像/电平已对齐（仍属 float32 vs float64 容差）。
4. **混响 IR 固定**：1.2 s、固定种子、无预延迟/hold 可调；不做立体声宽度、高通（湿声含低频）、LFE 处理；不做自动增益/限幅（峰值 >0 dBFS 仍按旧规则削波并警告，混响可能使峰值升高，日志会提示）。
5. **性能**：O(N log N)；3 min 1 轨 ~0.7 s DSP；10 min 级仍线性增长；多轨顺序处理，内存峰值约 2–3 个 3 min 立体声 float 数组（数百 MB 级）。`_apply_track_dsp` 仅在该轨 `brightness_db≠0` 或 `wet>0` 时分配 float64 副本；0/0 轨不额外分配。
6. **参数校验**：`muted` 轨也校验新字段；`null` 视为缺省 0；`bool` 拒绝；数字字符串接受（与既有 `gain_db`/`pan` 口径一致）。
7. **仅 tracks/files 项级参数**：不支持整段/主输出透亮度/干湿度；`wet` 为线性干湿比（非等功率），与合同一致（`dry=1-wet`）。
8. **混响尾部与 Web Audio**：短轨混响按总时长截断（与 `ConvolverNode` 自然行为一致）；若未来前端改成按轨停止 Convolver，需要同步调整后端（当前不需要）。

## 9. 参考公式速查

- 高架（S=1）：`alpha = sin(w0)/sqrt(2)`；`A = 10^(dB/40)`；`w0 = 2π·3200/sr`；系数见 §3。
- 声像：`gl = min(1, √2·cos((pan+1)·π/4))`、`gr = min(1, √2·sin((pan+1)·π/4))`；mono 源先 `L=R=0.7071·mono`（ffmpeg `-ac 2`；前端 `upmix ×0.7071`），再 `L*=gl, R*=gr`。
- 干湿：`out[n] = (1-wet)·sig[n] + wet·Σ_k sig[n-k]·ir[k]`，`ir` 每声道单位能量，`sig` 为高架+增益+声像之后信号。
- IR：`total=52920, pre=882, N=52038`（44.1 kHz）；`ir[pre+k] = LPF(noise_k · e^{-6.9078k/N} · min(1, k/220.5))`，再按 `sum(ir²)=1` 归一化；L/R 种子 `0x4D435631`/`0x4D435632`。
