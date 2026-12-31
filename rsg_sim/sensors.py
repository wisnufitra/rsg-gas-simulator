"""Model instrumentasi: mengubah keadaan fisik 'benar' menjadi pembacaan yang diterima analis.

Dua profil keluaran:
  ideal : semua kanal padat, derau kecil, tanpa kuantisasi (batas atas kualitas data).
  plant : meniru praktik RSG-GAS -- proses (tekanan/suhu/aliran/arus) kontinu dengan resolusi
          indikator; getaran, suhu bearing, kebocoran seal DIUKUR MANUAL berkala (Fluke 810/566).
Dasar resolusi: pembacaan nyata di makalah KnE 2015 (kelipatan 0,05 bar, suhu bulat) dan Busono 2017.
"""
import numpy as np
import pandas as pd
from .params import P

CONT = ["power_mw", "t_wb", "t_db", "q_m3h", "p_suc_bar", "p_disc_bar", "p_hxout_bar",
        "t_s_in", "t_s_out", "t_p_hot", "t_p_cold", "i_motor_a"]
MANUAL = ["v_pump", "v_motor", "crest", "kurt", "t_brg_pump", "t_brg_motor", "seal_leak_lph"]
# kanal tambahan (tipe pompa pendingin reaktor daya); kemungkinan TIDAK terpasang di pompa PA/JE RSG-GAS
IDEAL_ONLY = ["t_stator", "t_seal", "t_bleed", "p_seal_bar", "p_pulse_kpa"]
MANUAL_NDE = ["t_brg_pump_nde", "t_brg_motor_nde"]
CALC_ONLY = ["h_m", "p_shaft_kw", "p_elec_kw", "npsh_a", "npsh_r"]   # tidak terukur langsung


def _q(x, res):
    return np.round(x / res) * res


def apply(df, profile, rng, manual_every=None):
    """df: baris satu episode (kolom dari sim). Mengembalikan DataFrame sinyal."""
    n = len(df)
    out = pd.DataFrame({"t_cal_h": df["t_cal_h"].values})
    if profile == "ideal":
        for c in CONT + MANUAL + CALC_ONLY:
            out[c] = df[c].values
        out["q_m3h"] *= 1 + rng.normal(0, 0.002, n)
        for c in ("p_suc_bar", "p_disc_bar", "p_hxout_bar"):
            out[c] += rng.normal(0, 0.005, n)
        for c in ("t_s_in", "t_s_out", "t_p_hot", "t_p_cold", "t_brg_pump", "t_brg_motor"):
            out[c] += rng.normal(0, 0.05, n)
        out["i_motor_a"] *= 1 + rng.normal(0, 0.002, n)
        for c in ("v_pump", "v_motor", "crest", "kurt"):
            out[c] *= np.exp(rng.normal(0, 0.03, n))
        out["seal_leak_lph"] *= np.exp(rng.normal(0, 0.03, n))
        for c in IDEAL_ONLY + MANUAL_NDE:
            if c in df.columns:
                out[c] = df[c].values
        for c in ("t_stator", "t_seal", "t_bleed", "t_brg_pump_nde", "t_brg_motor_nde"):
            if c in out: out[c] += rng.normal(0, 0.05, n)
        for c in ("p_seal_bar",):
            if c in out: out[c] += rng.normal(0, 0.005, n)
        if "p_pulse_kpa" in out: out["p_pulse_kpa"] *= np.exp(rng.normal(0, 0.05, n))
        return out.round(4)

    # --- profil plant ---
    # Cacat instrumen yang lazim pada pabrik nyata (v0.4): bias kalibrasi per unit, penyimpangan lambat,
    # pencilan sesekali, dan data hilang (titik tunggal atau padam beberapa jam). Semua [ASM].
    def _bias(sd):
        return rng.normal(0, sd)

    def _drift(sd_step):
        return np.cumsum(rng.normal(0, sd_step, n))

    def _outl(x, sd):
        k = rng.random(n) < P.sens_outlier_p
        return x + k * rng.choice([-1.0, 1.0], n) * rng.uniform(5, 12, n) * sd

    out["power_mw"] = _q(df["power_mw"].values + rng.normal(0, 0.2, n), 0.5)
    out["t_wb"] = _q(df["t_wb"].values + rng.normal(0, 0.3, n), 0.1)
    out["t_db"] = _q(df["t_db"].values + rng.normal(0, 0.3, n), 0.1)
    q = df["q_m3h"].values * (1 + _bias(0.006) + rng.normal(0, 0.01, n) + _drift(0.00004))
    out["q_m3h"] = _q(q, P.res_flow)
    for c in ("p_suc_bar", "p_disc_bar", "p_hxout_bar"):
        x = df[c].values + _bias(0.03) + _drift(0.0002) + rng.normal(0, 0.02, n)
        out[c] = _q(_outl(x, 0.02), P.res_p_bar)
    for c in ("t_s_in", "t_s_out", "t_p_hot", "t_p_cold"):
        x = df[c].values + _bias(0.4) + _drift(0.003) + rng.normal(0, 0.25, n)
        out[c] = _q(_outl(x, 0.25), P.res_t_proc)
    x = df["i_motor_a"].values * (1 + _bias(0.006) + rng.normal(0, 0.008, n))
    out["i_motor_a"] = _q(x, 1.0)
    # data hilang: titik tunggal + padam beberapa jam
    cont = [c for c in out.columns if c not in ("t_cal_h",)]
    for c in cont:
        out.loc[rng.random(n) < P.sens_missing_p, c] = np.nan
    n_out = rng.poisson(n * P.sens_outage_rate)
    for st in rng.integers(0, max(n, 1), n_out):
        out.loc[st:st + int(rng.integers(6, 60)), cont] = np.nan
    # pengukuran manual: sekitar tiap manual_every jam, dengan jitter hari dan sebagian terlewat
    every = manual_every or P.manual_every_steps
    mask = np.zeros(n, dtype=bool)
    k = 0
    while k < n:
        if rng.random() > P.manual_skip_p:
            mask[min(n - 1, max(0, k))] = True
        k += int(every + rng.integers(-24, 25)) if every > 48 else every
    for c, rel in (("v_pump", 0.08), ("v_motor", 0.08), ("crest", 0.06), ("kurt", 0.10)):
        v = df[c].values * np.exp(rng.normal(0, rel, n))
        out[c] = np.where(mask, np.round(v, 2), np.nan)
    b_t = _bias(0.5)                       # bias termometer IR per pengukur
    for c in ("t_brg_pump", "t_brg_motor"):
        v = _q(df[c].values + b_t + rng.normal(0, 0.35, n), P.res_t_brg)
        out[c] = np.where(mask, v, np.nan)
    v = np.round(df["seal_leak_lph"].values * np.exp(rng.normal(0, 0.12, n)))
    out["seal_leak_lph"] = np.where(mask, v, np.nan)
    for c in MANUAL_NDE:
        if c in df.columns:
            out[c] = np.where(mask, _q(df[c].values + b_t + rng.normal(0, 0.35, n), P.res_t_brg), np.nan)
    for c in IDEAL_ONLY:
        if c in df.columns:
            out[c] = np.nan            # tidak terinstrumentasi pada pompa PA/JE (asumsi; lihat SPEC_v0.3)
    return out.round(4)
