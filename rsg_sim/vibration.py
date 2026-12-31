"""Sintesis gelombang getaran (kecepatan, mm/s) 3 lokasi x 3 arah dan ekstraksi fitur.

Lokasi : PDE  = bantalan sisi penggerak pompa
         MDE  = bantalan sisi penggerak motor
         BASE = dudukan/baseplate
Arah   : R radial, T tangensial, A aksial
Komponen gelombang (semua [ASM] kecuali frekuensi putar [PUB: 1475 rpm]):
  tonal  : 0,5x, 1x, 2x, 3x, 4x, 5x putaran dan vane-pass (6 sudu [ASM])
  impuls : cacat bantalan pada BPFO/BPFI (geometri nominal [ASM], bukan data SKF 7319 B / 6219 C3)
           menggetarkan resonansi 1,8 kHz
  broadband: derau dasar + derau kavitasi 0,5-2 kHz
RMS tiap komponen dikalibrasi ke formula skalar v_pump / v_motor (rsg_sim/pump.py), sehingga
RMS PDE-radial ~ v_pump. Keluaran akhir: fitur (10 domain waktu + 9 spektral) per kanal.
"""
import math
import numpy as np
import pandas as pd

FS, N = 5120.0, 2048
DF = FS / N
F_R = 1475.0 / 60.0
VPF = 6 * F_R
BP = dict(pump=(132.9, 186.6), motor=(98.2, 147.4))     # BPFO, BPFI [ASM nominal]
LOCS, AXES = ("PDE", "MDE", "BASE"), ("R", "T", "A")
T_AX = np.arange(N) / FS
TONES = np.array([0.5, 1, 2, 3, 4, 5]) * F_R
TONES = np.append(TONES, VPF)
SIN_T = np.sin(2 * np.pi * TONES[:, None] * T_AX[None, :]).astype(np.float32)
COS_T = np.cos(2 * np.pi * TONES[:, None] * T_AX[None, :]).astype(np.float32)
FREQ = np.fft.rfftfreq(N, 1 / FS)
KERNEL_T = (np.exp(-700.0 * T_AX[:128]) * np.sin(2 * np.pi * 1800.0 * T_AX[:128])).astype(np.float32)
K_FFT = np.fft.rfft(KERNEL_T, N)
BAND_CAV = ((FREQ >= 500) & (FREQ <= 2000)).astype(np.float32)
BAND_ENV = ((FREQ >= 1200) & (FREQ <= 2400))
# bobot arah per jenis sumber [ASM]
AXW = dict(unb=(1.0, 0.9, 0.35), mis=(0.7, 0.7, 1.0), imp=(1.0, 0.9, 0.6), cav=(0.8, 0.8, 0.5),
           loo=(1.0, 1.0, 0.5), base=(1.0, 0.9, 0.7))
# bobot lokasi: (sumber pompa, sumber motor)
LOCW = dict(PDE=(1.0, 0.3), MDE=(0.35, 1.0), BASE=(0.5, 0.5))


def _unit(x):
    r = np.sqrt((x ** 2).mean(axis=-1, keepdims=True)) + 1e-12
    return x / r


def _impulse_train(n, bpfo, bpfi, rng, mod):
    """Deret impuls cacat bantalan -> resonansi; rms satuan. mod = kedalaman modulasi 1x (cincin dalam)."""
    x = np.zeros((n, N), np.float32)
    for rate, amp_mod in ((bpfo, 0.0), (bpfi, 1.0)):
        k_max = int(N / FS * rate) + 2
        k = np.arange(k_max)[None, :]
        jitter = rng.normal(0, 0.01, (n, k_max))             # slip rol ~1 %
        pos = ((k + jitter) * FS / rate + rng.uniform(0, FS / rate, (n, 1))).astype(int)
        ok = (pos >= 0) & (pos < N)
        am = 1.0 + amp_mod * mod * np.cos(2 * np.pi * F_R * pos / FS)
        rows = np.repeat(np.arange(n)[:, None], k_max, 1)
        amp = (rate == bpfo) * 1.0 + (rate == bpfi) * 0.7
        np.add.at(x, (rows[ok], pos[ok]), (amp * am * rng.lognormal(0, 0.3, (n, k_max)))[ok].astype(np.float32))
    y = np.fft.irfft(np.fft.rfft(x, axis=1) * K_FFT[None, :], N, axis=1).astype(np.float32)
    return _unit(y)


def waveforms(st, rng):
    """st: dict array(n): b_pump,b_motor,loose,cav,e,w,v0u. Hasil: (n,3,3,N) float32."""
    n = len(st["b_pump"])
    from .params import P
    b_p, b_m, lo, cav, e, w, v0 = (np.asarray(st[k], float) for k in ("b_pump", "b_motor", "loose", "cav", "e", "w", "v0u"))
    r_brg_p = P.v_brg_gain * b_p ** P.v_brg_exp
    r_brg_m = 0.8 * P.v_brg_gain * b_m ** P.v_brg_exp
    r_cav = 2.2 * cav
    r_loo_p = 0.5 * P.v_loose * lo
    r_loo_m = P.v_loose * lo
    imp_p = _impulse_train(n, *BP["pump"], rng, 0.6)
    imp_m = _impulse_train(n, *BP["motor"], rng, 0.6)
    cavn = np.fft.irfft(np.fft.rfft(rng.standard_normal((n, N)).astype(np.float32), axis=1) * BAND_CAV, N, axis=1)
    cavn = _unit(cavn.astype(np.float32))
    out = np.empty((n, 3, 3, N), np.float32)
    ph = rng.uniform(0, 2 * np.pi, (n, 3, 3, len(TONES)))
    for li, loc in enumerate(LOCS):
        wp, wm = LOCW[loc]
        for ai in range(3):
            # ---- amplitudo rms tiap nada (n, K) ----
            ka = np.zeros((n, len(TONES)))
            # sumber pompa
            ka[:, 1] += (0.80 * v0 * AXW["unb"][ai]) ** 2 * wp ** 2 + (0.6 * e * AXW["unb"][ai] * wp) ** 2
            ka[:, 2] += (0.30 * v0 * AXW["mis"][ai]) ** 2 * wp ** 2
            ka[:, 3] += (0.10 * v0 * AXW["unb"][ai] * wp) ** 2
            ka[:, 6] += ((0.12 + 0.4 * w + 0.9 * cav) * wp * AXW["cav"][ai]) ** 2
            # sumber motor (bantalan motor/belitan) ikut ke 1x, 2x
            ka[:, 1] += (0.25 * v0 * wm * AXW["unb"][ai]) ** 2
            # kelonggaran: harmonik berbobot
            for ki, kw in ((0, .3), (1, .5), (2, .55), (3, .45), (4, .35), (5, .25)):
                rl = np.sqrt((r_loo_p * wp) ** 2 + (r_loo_m * wm) ** 2) * AXW["loo"][ai] * kw
                ka[:, ki] += rl ** 2
            ka = np.sqrt(ka) * math.sqrt(2.0)                          # amplitudo puncak
            sin_c = ka * np.sin(ph[:, li, ai, :])
            cos_c = ka * np.cos(ph[:, li, ai, :])
            tone = sin_c.astype(np.float32) @ SIN_T + cos_c.astype(np.float32) @ COS_T
            # ---- broadband dan impuls ----
            noise = rng.standard_normal((n, N)).astype(np.float32) * (0.50 * v0 * AXW["base"][ai] * (0.6 + 0.4 * wp))[:, None].astype(np.float32)
            rb = (r_brg_p * wp * AXW["imp"][ai])[:, None].astype(np.float32)
            rm = (r_brg_m * wm * AXW["imp"][ai])[:, None].astype(np.float32)
            rc = (r_cav * wp * AXW["cav"][ai] + 0.2 * r_cav * wm)[:, None].astype(np.float32)
            out[:, li, ai, :] = tone + noise + rb * imp_p + rm * imp_m + rc * cavn
    return out


def _moments(x):
    m = x.mean(axis=-1, keepdims=True)
    xc = x - m
    var = (xc ** 2).mean(axis=-1)
    sd = np.sqrt(var) + 1e-12
    skew = (xc ** 3).mean(axis=-1) / sd ** 3
    kurt = (xc ** 4).mean(axis=-1) / sd ** 4
    rms = np.sqrt((x ** 2).mean(axis=-1))
    peak = np.abs(x).max(axis=-1)
    p2p = x.max(axis=-1) - x.min(axis=-1)
    mabs = np.abs(x).mean(axis=-1)
    cl = (np.sqrt(np.abs(x)).mean(axis=-1)) ** 2
    return dict(rms=rms, std=sd, peak=peak, p2p=p2p, skew=skew, kurt=kurt, crest=peak / (rms + 1e-12),
                shape=rms / (mabs + 1e-12), impulse=peak / (mabs + 1e-12), clearance=peak / (cl + 1e-12))


def _peak_amp(spec_amp, f0):
    """Amplitudo puncak spektrum di sekitar f0 (+-1 bin)."""
    k = int(round(f0 / DF))
    lo, hi = max(k - 1, 0), min(k + 2, spec_amp.shape[-1])
    return spec_amp[..., lo:hi].max(axis=-1)


def features(w):
    """w: (n,3,3,N). Mengembalikan DataFrame (n, 9 kanal x 19 fitur)."""
    n = w.shape[0]
    x = w.reshape(n * 9, N)
    mom = _moments(x)
    win = np.hanning(N).astype(np.float32)
    S = np.abs(np.fft.rfft(x * win, axis=1)) * 2.0 / (N * 0.5) / 1.0   # amplitudo puncak
    S[:, 0] = 0
    sp = dict(a1x=_peak_amp(S, F_R) / math.sqrt(2), a2x=_peak_amp(S, 2 * F_R) / math.sqrt(2),
              a3x=_peak_amp(S, 3 * F_R) / math.sqrt(2), ahalf=_peak_amp(S, 0.5 * F_R) / math.sqrt(2),
              avpf=_peak_amp(S, VPF) / math.sqrt(2))
    X = np.fft.rfft(x, axis=1)
    P2 = (np.abs(X) ** 2)
    hf = FREQ >= 1000
    sp["hf_rms"] = np.sqrt(2 * P2[:, hf].sum(axis=1)) / N
    sp["centroid"] = (P2[:, 1:] * FREQ[None, 1:]).sum(axis=1) / (P2[:, 1:].sum(axis=1) + 1e-12)
    # envelope pada pita 1,2-2,4 kHz
    A = np.zeros((n * 9, N), np.complex64)
    A[:, : N // 2 + 1] = 2 * X * BAND_ENV[None, :]
    env = np.abs(np.fft.ifft(A, axis=1))
    E = np.abs(np.fft.rfft(env - env.mean(axis=1, keepdims=True), axis=1)) * 2.0 / N
    # frekuensi cacat pompa untuk PDE & BASE, motor untuk MDE
    kind = np.tile(np.repeat(["pump", "motor", "pump"], 3), n)
    bpfo = np.where(kind == "pump", BP["pump"][0], BP["motor"][0])
    bpfi = np.where(kind == "pump", BP["pump"][1], BP["motor"][1])
    def env_at(fv):
        k = np.rint(fv / DF).astype(int)
        idx = np.clip(k[:, None] + np.arange(-1, 2)[None, :], 0, E.shape[1] - 1)
        return np.take_along_axis(E, idx, axis=1).max(axis=1)
    sp["env_bpfo"] = env_at(bpfo)
    sp["env_bpfi"] = env_at(bpfi)
    feats = {**mom, **sp}
    cols = {}
    for fname, arr in feats.items():
        a = arr.reshape(n, 3, 3)
        for li, loc in enumerate(LOCS):
            for ai, ax in enumerate(AXES):
                cols[f"{loc}_{ax}_{fname}"] = a[:, li, ai].astype(np.float32)
    return pd.DataFrame(cols)


def feature_table(states, rng, chunk=400):
    n = len(states["b_pump"])
    parts = []
    for s in range(0, n, chunk):
        sub = {k: np.asarray(v)[s:s + chunk] for k, v in states.items()}
        parts.append(features(waveforms(sub, rng)))
    return pd.concat(parts, ignore_index=True)
