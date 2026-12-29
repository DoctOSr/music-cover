"""Shared RBJ biquad / EQ chain utilities (numpy-only, OLA FFT convolution).

Stable, dependency-free DSP toolkit shared by:

- ``backend/mixer.py`` — per-track **10-band graphic EQ** (``eq_bands_db``: RBJ peaking
  at 32/64/125/250/500/1k/2k/4k/8k/16k Hz, Q=1.41) and 透亮度 high-shelf 3200 Hz
  (CONTRACT_V2 §8.2 / §9.3, v0.2.3b);
- ``backend/de_muffle.py`` / ``backend/rvc.py`` — 「清晰人声」de_muffle chain
  (highpass 70 Hz Q=0.7071 -> peaking 250 Hz -2.5 dB Q=1.0 -> peaking 3500 Hz +3.0 dB
  Q=0.9 -> high-shelf 9000 Hz +2.5 dB) (CONTRACT_V2 §9.4).

Design
------
Every filter is a standard RBJ Audio-EQ-Cookbook biquad with ``a0`` normalised to 1.
To stay numpy-only (bridge env has no scipy) and fast on long audio, a biquad is applied
as its causal impulse response (a short FIR kernel; poles have decayed far below float32
precision long before the end of the kernel) via overlap-add FFT convolution.  The
kernel length adapts to the pole radius (low peaking bands such as 32 Hz +12 dB need
32768 samples; higher bands use 4096; highpass/lowpass use 8192).  Cascades can be
applied stage-by-stage (:func:`apply_eq_chain`) or as one merged cached FIR kernel
(:func:`cascade_fir` / :func:`apply_cascade`, used by mixer for EQ + 透亮度).
All arithmetic is float64; callers cast/quantise as needed.

Public API (stable; mixer + rvc/de_muffle rely on it)
----------------------------------------------------
- :class:`FilterSpec` — frozen dataclass ``(kind, freq, gain_db=0.0, q=None, label="")``;
  ``kind`` in ``("lowshelf", "highshelf", "peaking", "highpass", "lowpass")``.
  Shelf filters use slope ``S=1`` (equivalent to Q=0.7071 the Web Audio form) and ignore
  ``q``.  Default ``q``: peaking 1.0, highpass/lowpass 0.7071.
- constructors: :func:`low_shelf`, :func:`high_shelf`, :func:`peaking`, :func:`highpass`,
  :func:`lowpass` (each returns a :class:`FilterSpec`).
- :func:`coefficients` — ``((b0, b1, b2), (1.0, a1, a2))`` for one spec at a sample rate.
- :func:`design_fir` — cached 1-D float64 impulse response (kernel) of one spec.
- :func:`apply_filter` — filter ``(n,)`` mono or ``(n, ch)`` samples; returns a new
  float64 array of the same shape/length (input is never modified; no tail).
- :func:`apply_eq_chain` — apply a sequence of specs in order (same shape/length).
- :func:`cascade_fir` / :func:`apply_cascade` — merged cascade FIR kernel / single-OLA
  cascade application (identical result to sequential stages within ~1e-11 truncation).
- :func:`chain_response` — complex frequency response ``H(e^{jw})`` (product of stages)
  at given frequencies, for verification/tests.
- :func:`fft_convolve_truncated` — OLA FFT linear convolution, zero-padded to ``n_out``
  (also used by mixer's reverb).
- presets: :data:`GRAPHIC_EQ_FREQS` / :data:`GRAPHIC_EQ_LABELS` / :func:`graphic_eq_specs`,
  :data:`DE_MUFFLE_SPECS` / :func:`apply_de_muffle`.

Only numpy is required (imported lazily inside functions, so importing this module is
free).  No scipy / librosa / torch; no file or I/O side effects.  Sample rate is a
parameter (any ``sr`` > 2*freq); mixer/rvc use 44100.

Thread safety: kernel cache is guarded by a lock and returned arrays are read-only.
"""
from __future__ import annotations

import math
import threading
from dataclasses import dataclass

DEFAULT_SR = 44100

KINDS = ("lowshelf", "highshelf", "peaking", "highpass", "lowpass")
SHELF_KINDS = ("lowshelf", "highshelf")
GAIN_KINDS = ("lowshelf", "highshelf", "peaking")

#: RBJ shelf slope for lowshelf/highshelf.  S=1 <=> alpha = sin(w0)/sqrt(2) <=> Q=0.7071.
SHELF_SLOPE = 1.0
Q_SHELF = 0.7071  # informational only; shelves use S=1 exactly (alpha = sin(w0)/sqrt(2))
Q_BUTTERWORTH = 0.7071  # default Q for highpass/lowpass
Q_PEAKING_DEFAULT = 1.0

#: FIR kernel lengths (samples).  Shelves and mid/high peaking bands decay below 1e-200
#: within 4096 samples; highpass/lowpass use 8192; low peaking bands (32-125 Hz) extend
#: automatically so the truncated tail stays below KERNEL_TAIL_TARGET (10^-11).
KERNEL_LEN_GAIN = 4096
KERNEL_LEN_IIR = 8192
KERNEL_TAIL_TARGET = 1e-11
KERNEL_LEN_MAX = 65536
KERNEL_LEN_ROUND = 1024

_CONV_BLOCK = 1 << 17  # OLA block size (same as backend/mixer.py)
_KERNEL_CACHE: dict[tuple, object] = {}
_CASCADE_CACHE: dict[tuple, object] = {}
_CACHE_LOCK = threading.Lock()

# --------------------------------------------------------------------------- presets
# 10-band graphic EQ (CONTRACT_V2 §9.3, v0.2.3b): peaking filters, Q=1.41 (~1 octave).
GRAPHIC_EQ_FREQS = (32.0, 64.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0)
GRAPHIC_EQ_LABELS = ("32Hz", "64Hz", "125Hz", "250Hz", "500Hz", "1kHz", "2kHz", "4kHz", "8kHz", "16kHz")
GRAPHIC_EQ_Q = 1.41
GRAPHIC_EQ_BANDS = len(GRAPHIC_EQ_FREQS)
GRAPHIC_EQ_LIMIT_DB = (-12.0, 12.0)
#: 透亮度 shelf (CONTRACT_V2 §8.2).
MIXER_BRIGHTNESS_FREQ = 3200.0

# rvc / de_muffle 「清晰人声」 chain (CONTRACT_V2 §9.4).
DE_MUFFLE_HP_FREQ = 70.0
DE_MUFFLE_HP_Q = 0.7071
DE_MUFFLE_HP_GAIN = 0.0
DE_MUFFLE_CUT_FREQ = 250.0
DE_MUFFLE_CUT_DB = -2.5
DE_MUFFLE_CUT_Q = 1.0
DE_MUFFLE_PRESENCE_FREQ = 3500.0
DE_MUFFLE_PRESENCE_DB = 3.0
DE_MUFFLE_PRESENCE_Q = 0.9
DE_MUFFLE_AIR_FREQ = 9000.0
DE_MUFFLE_AIR_DB = 2.5


# --------------------------------------------------------------------------- FilterSpec
@dataclass(frozen=True)
class FilterSpec:
    """Declarative description of one RBJ biquad stage.

    ``kind``: ``lowshelf`` | ``highshelf`` | ``peaking`` | ``highpass`` | ``lowpass``.
    ``freq``: Hz (> 0 and < sr/2).
    ``gain_db``: shelf / peaking gain in dB (ignored for highpass/lowpass).
    ``q``: peaking / highpass / lowpass Q; ``None`` -> kind default (peaking 1.0,
    highpass/lowpass 0.7071).  Shelves always use shelf slope S=1 and ignore ``q``.
    ``label``: optional human-readable name (e.g. "EQ 低" / "临场感").
    """

    kind: str
    freq: float
    gain_db: float = 0.0
    q: float | None = None
    label: str = ""

    def __post_init__(self) -> None:
        kind = str(self.kind or "").strip().lower()
        if kind not in KINDS:
            raise ValueError(f"未知的滤波器类型：{self.kind!r}（可选 {', '.join(KINDS)}）")
        object.__setattr__(self, "kind", kind)
        try:
            freq = float(self.freq)
        except (TypeError, ValueError):
            raise ValueError(f"滤波器频率无效：{self.freq!r}") from None
        if not math.isfinite(freq) or freq <= 0.0:
            raise ValueError(f"滤波器频率必须为正数：{self.freq!r}")
        object.__setattr__(self, "freq", freq)
        try:
            gain_db = float(self.gain_db)
        except (TypeError, ValueError):
            raise ValueError(f"滤波器增益无效：{self.gain_db!r}") from None
        if not math.isfinite(gain_db):
            raise ValueError(f"滤波器增益必须为有限值：{self.gain_db!r}")
        object.__setattr__(self, "gain_db", gain_db)
        if self.q is not None:
            try:
                q = float(self.q)
            except (TypeError, ValueError):
                raise ValueError(f"滤波器 Q 无效：{self.q!r}") from None
            if not math.isfinite(q) or q <= 0.0:
                raise ValueError(f"滤波器 Q 必须为正数：{self.q!r}")
            object.__setattr__(self, "q", q)
        object.__setattr__(self, "label", str(self.label or ""))

    @property
    def effective_q(self) -> float:
        """Q actually used (for shelves this is informational; shelves use S=1)."""
        if self.kind in SHELF_KINDS:
            return Q_SHELF
        if self.q is not None:
            return self.q
        return Q_PEAKING_DEFAULT if self.kind == "peaking" else Q_BUTTERWORTH

    @property
    def is_identity(self) -> bool:
        """True for 0 dB shelf/peaking stages (exact identity; skipped by the chain)."""
        return self.kind in GAIN_KINDS and abs(self.gain_db) < 1e-12

    def describe(self) -> str:
        if self.kind in SHELF_KINDS:
            return f"{self.kind}({self.freq:g}Hz, {self.gain_db:+.1f}dB, S=1)"
        if self.kind == "peaking":
            return f"peaking({self.freq:g}Hz, {self.gain_db:+.1f}dB, Q={self.effective_q:g})"
        return f"{self.kind}({self.freq:g}Hz, Q={self.effective_q:g})"


def low_shelf(freq: float, gain_db: float, *, label: str = "") -> FilterSpec:
    """Low-shelf (S=1) at ``freq`` Hz with ``gain_db``."""
    return FilterSpec("lowshelf", freq, gain_db, None, label)


def high_shelf(freq: float, gain_db: float, *, label: str = "") -> FilterSpec:
    """High-shelf (S=1) at ``freq`` Hz with ``gain_db``."""
    return FilterSpec("highshelf", freq, gain_db, None, label)


def peaking(freq: float, gain_db: float, q: float = Q_PEAKING_DEFAULT, *, label: str = "") -> FilterSpec:
    """Peaking EQ at ``freq`` Hz with ``gain_db`` and ``q`` (default 1.0)."""
    return FilterSpec("peaking", freq, gain_db, q, label)


def highpass(freq: float, q: float = Q_BUTTERWORTH, *, label: str = "") -> FilterSpec:
    """2nd-order highpass at ``freq`` Hz (default Q 0.7071)."""
    return FilterSpec("highpass", freq, 0.0, q, label)


def lowpass(freq: float, q: float = Q_BUTTERWORTH, *, label: str = "") -> FilterSpec:
    """2nd-order lowpass at ``freq`` Hz (default Q 0.7071)."""
    return FilterSpec("lowpass", freq, 0.0, q, label)


def _as_spec(spec) -> FilterSpec:
    if isinstance(spec, FilterSpec):
        return spec
    raise TypeError(f"需要 FilterSpec，收到 {type(spec).__name__}")


# --------------------------------------------------------------------------- coefficients
def coefficients(spec: FilterSpec, sr: float = DEFAULT_SR) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """RBJ biquad coefficients for ``spec`` at sample rate ``sr``, normalised so a0 = 1.

    Returns ``((b0, b1, b2), (1.0, a1, a2))``.  At 0 dB shelf/peaking stages the result
    is the identity (``b == a``).
    """
    spec = _as_spec(spec)
    try:
        sr = float(sr)
    except (TypeError, ValueError):
        raise ValueError(f"采样率无效：{sr!r}") from None
    if not math.isfinite(sr) or sr <= 0.0:
        raise ValueError(f"采样率必须为正数：{sr!r}")
    if spec.freq >= sr / 2.0:
        raise ValueError(f"滤波器频率 {spec.freq:g} Hz 必须小于 Nyquist（{sr / 2.0:g} Hz）")

    w0 = 2.0 * math.pi * spec.freq / sr
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)
    kind = spec.kind

    if kind in SHELF_KINDS:
        # RBJ shelf: A = 10^(dB/40); alpha = sin(w0)/2 * sqrt((A + 1/A)*(1/S - 1) + 2)
        # with S = 1 -> alpha = sin(w0)/sqrt(2)  (== Q 0.7071 form).
        a_lin = 10.0 ** (spec.gain_db / 40.0)
        alpha = sin_w0 / math.sqrt(2.0)
        sqrt_a = math.sqrt(a_lin)
        if kind == "highshelf":
            b0 = a_lin * ((a_lin + 1.0) + (a_lin - 1.0) * cos_w0 + 2.0 * sqrt_a * alpha)
            b1 = -2.0 * a_lin * ((a_lin - 1.0) + (a_lin + 1.0) * cos_w0)
            b2 = a_lin * ((a_lin + 1.0) + (a_lin - 1.0) * cos_w0 - 2.0 * sqrt_a * alpha)
            a0 = (a_lin + 1.0) - (a_lin - 1.0) * cos_w0 + 2.0 * sqrt_a * alpha
            a1 = 2.0 * ((a_lin - 1.0) - (a_lin + 1.0) * cos_w0)
            a2 = (a_lin + 1.0) - (a_lin - 1.0) * cos_w0 - 2.0 * sqrt_a * alpha
        else:  # lowshelf
            b0 = a_lin * ((a_lin + 1.0) - (a_lin - 1.0) * cos_w0 + 2.0 * sqrt_a * alpha)
            b1 = 2.0 * a_lin * ((a_lin - 1.0) - (a_lin + 1.0) * cos_w0)
            b2 = a_lin * ((a_lin + 1.0) - (a_lin - 1.0) * cos_w0 - 2.0 * sqrt_a * alpha)
            a0 = (a_lin + 1.0) + (a_lin - 1.0) * cos_w0 + 2.0 * sqrt_a * alpha
            a1 = -2.0 * ((a_lin - 1.0) + (a_lin + 1.0) * cos_w0)
            a2 = (a_lin + 1.0) + (a_lin - 1.0) * cos_w0 - 2.0 * sqrt_a * alpha
        return (b0 / a0, b1 / a0, b2 / a0), (1.0, a1 / a0, a2 / a0)

    if kind == "peaking":
        a_lin = 10.0 ** (spec.gain_db / 40.0)
        alpha = sin_w0 / (2.0 * spec.effective_q)
        b0 = 1.0 + alpha * a_lin
        b1 = -2.0 * cos_w0
        b2 = 1.0 - alpha * a_lin
        a0 = 1.0 + alpha / a_lin
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha / a_lin
        return (b0 / a0, b1 / a0, b2 / a0), (1.0, a1 / a0, a2 / a0)

    alpha = sin_w0 / (2.0 * spec.effective_q)
    if kind == "highpass":
        b0 = (1.0 + cos_w0) / 2.0
        b1 = -(1.0 + cos_w0)
        b2 = (1.0 + cos_w0) / 2.0
    else:  # lowpass
        b0 = (1.0 - cos_w0) / 2.0
        b1 = 1.0 - cos_w0
        b2 = (1.0 - cos_w0) / 2.0
    a0 = 1.0 + alpha
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha
    return (b0 / a0, b1 / a0, b2 / a0), (1.0, a1 / a0, a2 / a0)


def _biquad_impulse_response(
    b: tuple[float, float, float], a: tuple[float, float, float], length: int
):
    """Time-domain DF2T biquad impulse response (unit impulse at n=0), ``length`` samples."""
    import numpy as np

    b0, b1, b2 = b
    _, a1, a2 = a
    out = np.empty(int(length), dtype=np.float64)
    s1 = 0.0
    s2 = 0.0
    for n in range(int(length)):
        xn = 1.0 if n == 0 else 0.0
        yn = b0 * xn + s1
        s1 = b1 * xn - a1 * yn + s2
        s2 = b2 * xn - a2 * yn
        out[n] = yn
    return out


def _pole_radius(a: tuple[float, float, float]) -> float:
    """Spectral radius (max |pole|) of a normalised biquad denominator."""
    a1, a2 = a[1], a[2]
    disc = a1 * a1 - 4.0 * a2
    if disc >= 0.0:
        r = math.sqrt(disc)
        return max(abs((-a1 + r) / 2.0), abs((-a1 - r) / 2.0))
    return math.sqrt(max(0.0, a2))


def default_kernel_length(spec: FilterSpec, sr: float = DEFAULT_SR) -> int:
    """Kernel length used when ``design_fir`` gets no explicit ``length``.

    Base is 4096 samples for shelf/peaking stages and 8192 for highpass/lowpass.  When
    the poles decay slowly (e.g. low peaking bands near 32 Hz), the length is extended
    (rounded up to 1024, capped at 65536) so the truncated impulse-response tail stays
    below :data:`KERNEL_TAIL_TARGET` (1e-11).  For 44.1 kHz:

    - 32 Hz +12 dB peaking Q=1.41 -> 31744; 64 Hz +12 -> 16384; 125 Hz +12 -> 8192;
      32 Hz -12 -> 8192; bands >= 250 Hz -> 4096;
    - 3200 Hz high-shelf / de_muffle stages -> 4096; 70 Hz highpass -> 8192
      (unchanged from the v0.2.2/v0.2.3 recipes).
    """
    spec = _as_spec(spec)
    base = KERNEL_LEN_GAIN if spec.kind in GAIN_KINDS else KERNEL_LEN_IIR
    _, a = coefficients(spec, sr)
    radius = _pole_radius(a)
    if radius <= 0.0:
        return base
    if radius >= 1.0:
        return KERNEL_LEN_MAX
    need = int(math.ceil(math.log(KERNEL_TAIL_TARGET) / math.log(radius)))
    if need <= base:
        return base
    n = int(math.ceil(need / KERNEL_LEN_ROUND)) * KERNEL_LEN_ROUND
    return int(min(max(n, base), KERNEL_LEN_MAX))


def design_fir(spec: FilterSpec, sr: float = DEFAULT_SR, length: int | None = None):
    """Cached causal FIR kernel (float64, read-only) for one :class:`FilterSpec`.

    The default length is :func:`default_kernel_length` (4096 shelf/peaking, 8192
    highpass/lowpass; extended for slow low-frequency peaking poles so the truncated tail
    stays below 1e-11).  Convolving with this kernel is numerically identical to running
    the recursive biquad (max error ~1e-15) while allowing FFT/OLA processing.
    """
    import numpy as np

    spec = _as_spec(spec)
    sr_f = float(sr)
    n = default_kernel_length(spec, sr_f) if length is None else int(length)
    if n <= 0:
        raise ValueError(f"kernel 长度必须为正整数：{length!r}")
    q_key = spec.effective_q if spec.kind in ("peaking", "highpass", "lowpass") else None
    key = (spec.kind, spec.freq, spec.gain_db, q_key, sr_f, n)
    with _CACHE_LOCK:
        cached = _KERNEL_CACHE.get(key)
        if cached is not None:
            return cached
        b, a = coefficients(spec, sr)
        kernel = _biquad_impulse_response(b, a, n)
        kernel.setflags(write=False)
        _KERNEL_CACHE[key] = kernel
        return kernel


# --------------------------------------------------------------------------- convolution
def fft_convolve_truncated(x, ir, n_out: int):
    """OLA FFT linear convolution of 1-D ``x`` with ``ir``; returns ``n_out`` samples.

    numpy-only (no scipy).  Works on float64; the linear convolution is truncated to
    ``n_out`` and zero-padded when ``n_out`` exceeds ``len(x) + len(ir) - 1`` (so callers
    can ask for the whole mix duration even for short tracks).  Large signals are
    processed in overlap-add blocks of 2^17 samples.
    """
    import numpy as np

    x = np.asarray(x, dtype=np.float64)
    ir = np.asarray(ir, dtype=np.float64)
    n = int(x.size)
    m = int(ir.size)
    n_out = int(n_out)
    if n_out <= 0 or n == 0 or m == 0:
        return np.zeros(max(0, n_out), dtype=np.float64)
    conv_len = min(n_out, n + m - 1)
    block = _CONV_BLOCK
    if n <= block:
        size = 1 << int(math.ceil(math.log2(max(2, n + m - 1))))
        conv = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)
        out = np.zeros(n_out, dtype=np.float64)
        out[:conv_len] = conv[:conv_len]
        return out
    size = 1 << int(math.ceil(math.log2(block + m - 1)))
    ir_f = np.fft.rfft(ir, size)
    out = np.zeros(n_out, dtype=np.float64)
    for start in range(0, n, block):
        seg = x[start:start + block]
        conv = np.fft.irfft(np.fft.rfft(seg, size) * ir_f, size)
        end = min(start + size, conv_len)
        if end <= start:
            break
        out[start:end] += conv[:end - start]
    return out


# --------------------------------------------------------------------------- cascade
def _biquad_filter_inplace(x, b: tuple[float, float, float], a: tuple[float, float, float]):
    """Run a DF2T biquad recurrence over ``x`` in place (float64 array), returning ``x``."""
    b0, b1, b2 = b
    _, a1, a2 = a
    s1 = 0.0
    s2 = 0.0
    for n in range(x.size):
        xn = float(x[n])
        yn = b0 * xn + s1
        s1 = b1 * xn - a1 * yn + s2
        s2 = b2 * xn - a2 * yn
        x[n] = yn
    return x


def cascade_fir(specs, sr: float = DEFAULT_SR, length: int | None = None):
    """Cached causal FIR kernel of the cascade of ``specs`` (applied in order).

    Built by running a unit impulse through the biquad recurrences sequentially, so the
    result is the exact combined impulse response truncated to ``length``.  The default
    length is ``max(default_kernel_length(spec, sr))`` across the non-identity stages
    (truncation tail < ~1e-11 for every chain used by mixer).  Identity (0 dB) stages are
    skipped.  Returns a read-only float64 array; an empty/identity chain returns ``[1.0]``.
    """
    import numpy as np

    if isinstance(specs, FilterSpec):
        specs = [specs]
    stages = [s for s in (_as_spec(x) for x in (specs or ())) if not s.is_identity]
    if not stages:
        kernel = np.ones(1, dtype=np.float64)
        kernel.setflags(write=False)
        return kernel
    sr_f = float(sr)
    n = int(length) if length is not None else max(default_kernel_length(s, sr_f) for s in stages)
    if n <= 0:
        raise ValueError(f"kernel 长度必须为正整数：{length!r}")
    sig_key = tuple(
        (
            s.kind,
            s.freq,
            s.gain_db,
            s.effective_q if s.kind in ("peaking", "highpass", "lowpass") else None,
        )
        for s in stages
    )
    key = (sig_key, sr_f, n)
    with _CACHE_LOCK:
        cached = _CASCADE_CACHE.get(key)
        if cached is not None:
            return cached
    kernel = np.zeros(n, dtype=np.float64)
    kernel[0] = 1.0
    for spec in stages:
        b, a = coefficients(spec, sr_f)
        _biquad_filter_inplace(kernel, b, a)
    kernel.setflags(write=False)
    with _CACHE_LOCK:
        _CASCADE_CACHE[key] = kernel
    return kernel


def apply_cascade(samples, specs, sr: float = DEFAULT_SR):
    """Apply a chain of specs in ONE OLA convolution using :func:`cascade_fir`.

    Equivalent to :func:`apply_eq_chain` (sequential stages) within the kernel truncation
    error (~1e-11); used by mixer to apply the 10-band EQ + 透亮度 with a single FFT
    convolution per channel.  Returns a new float64 array of the same shape/length
    (input untouched, no tail).  Identity stages are skipped.
    """
    import numpy as np

    x, empty = _check_samples(samples)
    x64 = np.array(x, dtype=np.float64, copy=True)
    if empty:
        return x64
    if isinstance(specs, FilterSpec):
        specs = [specs]
    stages = [s for s in (_as_spec(s) for s in (specs or ())) if not s.is_identity]
    if not stages:
        return x64
    kernel = cascade_fir(stages, sr)
    n = int(x64.shape[0])
    if x64.ndim == 1:
        return fft_convolve_truncated(x64, kernel, n)
    out = np.empty_like(x64)
    for c in range(x64.shape[1]):
        out[:, c] = fft_convolve_truncated(x64[:, c], kernel, n)
    return out


# --------------------------------------------------------------------------- apply
def _check_samples(samples):
    import numpy as np

    x = np.asarray(samples)
    if x.ndim not in (1, 2):
        raise ValueError("samples 必须是一维 (n,) 或二维 (n, ch) 数组")
    if x.shape[0] == 0:
        return np.array(x, dtype=np.float64, copy=True), True
    return x, False


def _apply_owned(x64, spec: FilterSpec, sr: float):
    """Apply one stage to a float64 array we own (may reuse the same buffer when safe)."""
    import numpy as np

    n = int(x64.shape[0])
    if n == 0 or spec.is_identity:
        return x64
    kernel = design_fir(spec, sr)
    if x64.ndim == 1:
        return fft_convolve_truncated(x64, kernel, n)
    out = np.empty_like(x64)
    for c in range(x64.shape[1]):
        out[:, c] = fft_convolve_truncated(x64[:, c], kernel, n)
    return out


def apply_filter(samples, spec: FilterSpec, sr: float = DEFAULT_SR):
    """Apply one :class:`FilterSpec` to mono ``(n,)`` or multi-channel ``(n, ch)`` samples.

    Returns a **new** float64 array of the same shape and length (input is never modified;
    no filter tail is appended).  Identity stages (0 dB shelf/peaking) return a copy.
    """
    import numpy as np

    spec = _as_spec(spec)
    x, empty = _check_samples(samples)
    x64 = np.array(x, dtype=np.float64, copy=True)
    if empty:
        return x64
    return _apply_owned(x64, spec, sr)


def apply_eq_chain(samples, specs, sr: float = DEFAULT_SR):
    """Apply a sequence of :class:`FilterSpec` stages in order (same shape/length).

    Returns a new float64 array; the input is not modified.  Identity (0 dB) stages are
    skipped.  This is the entry point used by mixer (3-band EQ) and de_muffle.
    """
    import numpy as np

    x, empty = _check_samples(samples)
    x64 = np.array(x, dtype=np.float64, copy=True)
    if empty:
        return x64
    if specs is None:
        return x64
    if isinstance(specs, FilterSpec):
        specs = [specs]
    for spec in specs:
        spec = _as_spec(spec)
        if spec.is_identity:
            continue
        x64 = _apply_owned(x64, spec, sr)
    return x64


# --------------------------------------------------------------------------- response
def chain_response(specs, freqs, sr: float = DEFAULT_SR):
    """Complex frequency response ``H(e^{jw})`` of a filter chain at ``freqs`` (Hz).

    Returns a 1-D complex128 numpy array (product of each stage's RBJ transfer function).
    Useful for tests / docs / matching Web Audio BiquadFilter responses.
    """
    import numpy as np

    if isinstance(specs, FilterSpec):
        specs = [specs]
    f = np.asarray(freqs, dtype=np.float64)
    scalar = f.ndim == 0
    f = np.atleast_1d(f)
    sr_f = float(sr)
    z = np.exp(-1j * 2.0 * np.pi * f / sr_f)
    z2 = z * z
    total = np.ones(f.shape, dtype=np.complex128)
    for spec in specs or ():
        spec = _as_spec(spec)
        b, a = coefficients(spec, sr_f)
        total = total * (b[0] + b[1] * z + b[2] * z2) / (1.0 + a[1] * z + a[2] * z2)
    return complex(total[0]) if scalar else total


def clear_cache() -> None:
    """Drop cached FIR kernels (tests/maintenance only)."""
    with _CACHE_LOCK:
        _KERNEL_CACHE.clear()
        _CASCADE_CACHE.clear()


# --------------------------------------------------------------------------- presets / helpers
#: 透亮度 high-shelf (3200 Hz, S=1) template — set ``gain_db`` per track.
MIXER_BRIGHTNESS_SPEC = high_shelf(MIXER_BRIGHTNESS_FREQ, 0.0, label="透亮度")

#: 「清晰人声」de_muffle chain (CONTRACT_V2 §9.4):
#: highpass 70 Hz Q=0.7071 -> peaking 250 Hz -2.5 dB Q=1.0 -> peaking 3500 Hz +3.0 dB
#: Q=0.9 -> high-shelf 9000 Hz +2.5 dB (S=1).
DE_MUFFLE_SPECS = (
    highpass(DE_MUFFLE_HP_FREQ, DE_MUFFLE_HP_Q, label="高通透"),
    peaking(DE_MUFFLE_CUT_FREQ, DE_MUFFLE_CUT_DB, DE_MUFFLE_CUT_Q, label="去浑浊"),
    peaking(DE_MUFFLE_PRESENCE_FREQ, DE_MUFFLE_PRESENCE_DB, DE_MUFFLE_PRESENCE_Q, label="临场感"),
    high_shelf(DE_MUFFLE_AIR_FREQ, DE_MUFFLE_AIR_DB, label="空气感"),
)


def graphic_eq_specs(bands_db) -> list[FilterSpec]:
    """Build the 10-band graphic EQ chain (non-zero peaking stages) in contract order.

    ``bands_db``: sequence of 10 gains in dB for :data:`GRAPHIC_EQ_FREQS` (``None`` ->
    empty chain); each entry is clamped to [-12, 12] (idempotent if the caller already
    clamped) and 0 dB bands are omitted (identity).  Band *i* is a RBJ peaking filter at
    ``GRAPHIC_EQ_FREQS[i]`` Hz with ``Q = GRAPHIC_EQ_Q`` (1.41).  Raises ``ValueError``
    for a wrong length or a non-numeric / bool / non-finite entry (mixer validates the
    payload first with Chinese ``RuntimeError`` messages).
    """
    if bands_db is None:
        return []
    if isinstance(bands_db, (str, bytes)) or isinstance(bands_db, dict):
        raise ValueError("eq_bands_db 必须是长度为 10 的数组")
    try:
        vals = list(bands_db)
    except TypeError:
        raise ValueError("eq_bands_db 必须是长度为 10 的数组") from None
    if len(vals) != GRAPHIC_EQ_BANDS:
        raise ValueError(f"eq_bands_db 必须是长度为 10 的数组（收到 {len(vals)} 项）")
    out: list[FilterSpec] = []
    for i, (freq, label, raw) in enumerate(zip(GRAPHIC_EQ_FREQS, GRAPHIC_EQ_LABELS, vals)):
        if isinstance(raw, bool) or isinstance(raw, (list, tuple, dict)):
            raise ValueError(f"eq_bands_db 第 {i + 1} 项必须是数字（收到 {raw!r}）")
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"eq_bands_db 第 {i + 1} 项必须是数字（收到 {raw!r}）") from None
        if not math.isfinite(value):
            raise ValueError(f"eq_bands_db 第 {i + 1} 项必须是有限数字")
        value = max(GRAPHIC_EQ_LIMIT_DB[0], min(GRAPHIC_EQ_LIMIT_DB[1], value))
        if value != 0.0:
            out.append(peaking(freq, value, GRAPHIC_EQ_Q, label=f"EQ {label}"))
    return out


def apply_de_muffle(samples, sr: float = DEFAULT_SR):
    """Apply the deterministic 「清晰人声」 de_muffle chain (CONTRACT_V2 §9.4).

    Input: mono ``(n,)`` or multi-channel ``(n, ch)`` float samples (same sample rate as
    ``sr``).  Returns a new float64 array of the same shape/length (no resampling, no
    tail, no normalisation/clipping).  Caller quantises back to PCM16.
    """
    return apply_eq_chain(samples, DE_MUFFLE_SPECS, sr)
