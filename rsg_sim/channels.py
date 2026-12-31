"""Kanal skalar tambahan (suhu seal, bleed-off, stator, tekanan seal).

Semua rumus = [ASM] (tidak ada pembanding publik untuk pompa PA/JE RSG-GAS); bentuk fisisnya:
  - suhu belitan stator ~ suhu ruang + kenaikan I^2 R (kuadratik terhadap beban motor)
  - suhu seal & bleed-off naik dengan keausan seal (gesekan muka seal) dan keausan bearing
  - tekanan seal = tekanan hisap + porsi selisih tekan, turun saat seal aus (bocor)
  - pulsasi tekanan buang naik dengan kavitasi, keausan wear ring, erosi impeler, kelonggaran
"""
import math


def extra(pu, t_db, t_water, p_suc, p_disc, p_elec_kw, cav):
    S, sp = pu.S, pu.spec
    from .params import P
    load = min(1.3, p_elec_kw * P.motor_eff / sp.motor_kw)           # fraksi beban poros motor
    t_stator = t_db + 6.0 + 58.0 * load ** 2 + 6.0 * S["b_motor"] ** 2
    t_bp_nde = t_db + 1.5 + 0.8 * P.dT_brg * S["b_pump"] ** 1.5
    t_bm_nde = t_db + 2.5 + 0.8 * 0.85 * P.dT_brg * S["b_motor"] ** 1.5
    t_seal = t_water + 5.0 + 22.0 * S["s"] ** 1.4 + 8.0 * S["b_pump"] ** 2
    t_bleed = t_water + 2.0 + 14.0 * S["s"] ** 1.2
    p_seal = p_suc + 0.45 * (p_disc - p_suc) * (1.0 - 0.6 * S["s"] ** 2)
    p_pulse = 3.0 + 25.0 * cav + 10.0 * S["w"] + 4.0 * S["e"] + 6.0 * S["loose"]
    return dict(t_stator=t_stator, t_brg_pump_nde=t_bp_nde, t_brg_motor_nde=t_bm_nde,
                t_seal=t_seal, t_bleed=t_bleed, p_seal_bar=p_seal, p_pulse_kpa=p_pulse)
