"""Transien cepat satu jalur pompa: start Y-Delta dan trip/coastdown (langkah 20 ms).

Persamaan:
  rotor     : J dw/dt = T_motor(slip, hubungan) - T_hidrolik - T_gesek(keausan)
  kolom air : I_h dQ/dt = H_pompa(Q, w) - H_sistem(Q)         (check valve: Q >= 0)
  H_pompa   = H0 (1 - d) (w/w_n)^2 - a Q^2                      (hukum afinitas)
  T_motor   : rumus Kloss, T_max = 2,4 T_nom, slip kritis 0,10 ; hubungan Y: torsi dan arus 1/3
  arus      : (I/I_nom)^2 = I_nl^2 + 35,88 slip^0,9066          (6x I_nom pada rotor terkunci)
Tidak ada water hammer (gelombang tekanan) pada v0.2; lihat SPEC.md.
Parameter [ASM]: J, tau_f, T_max, slip kritis, I_nl, gesek dasar.
"""
import math
import numpy as np
import pandas as pd
from .params import P

W_SYNC = 2 * math.pi * 1500 / 60
W_NOM = 2 * math.pi * 1475 / 60
TAU_F = {"SEC": 8.0, "PRI": 4.0}       # s, konstanta waktu respons aliran [ASM]
T_MAX, S_K, I_NL = 2.4, 0.07, 0.35
T_LR_EXTRA = 1.0     # komponen sangkar-start (torsi tambahan ~ slip^2, x T_nom) [ASM]


def run_transient(spec, S, kind="start", hx_f=0.3, share=None, t_end=90.0, dt=0.02,
                  dt_rec=0.1, seed=0, t_trip=8.0):
    rng = np.random.default_rng(seed)
    share = P.hx_share if share is None else share
    H0 = spec.h_des * spec.shutoff
    a = (H0 - spec.h_des) / spec.q_des ** 2
    k = (spec.h_des - spec.h_static) / spec.q_des ** 2 * (1 + share * P.hx_dp_gain * hx_f)
    d_head = 0.15 * S["w"] + P.dh_erosion * S["e"]
    rho, g = 995.0, P.g
    q_des_s = spec.q_des / 3600.0
    i_h = TAU_F[spec.loop] * spec.h_des / q_des_s
    t_nom = spec.motor_kw * 1000.0 / W_NOM
    i_nom = spec.motor_kw * 1000.0 / (math.sqrt(3) * P.motor_v * P.motor_eff * P.motor_pf)
    j_rot = spec.j_rotor
    fric0 = 0.012 * t_nom * (1 + 6 * S["b_pump"] + 4 * S["b_motor"] + 1.5 * S["s"])
    eta = spec.eta_des * (1 - 0.0863 * S["w"] - 0.10 * S["e"])

    def hp(q_s, w):
        s = w / W_NOM
        return H0 * (1 - d_head) * s * s - a * (q_s * 3600.0) ** 2

    def hs(q_s):
        return spec.h_static + k * (q_s * 3600.0) ** 2

    # ---- kondisi awal ----
    if kind == "start":
        w, q, motor, t_on = 0.0, 0.0, "Y", 0.0
    else:                                      # trip dari keadaan tunak
        w = W_NOM
        h0 = H0 * (1 - d_head)
        qh = math.sqrt(max(h0 - spec.h_static, 1.0) / (a + k))
        q, motor, t_on = qh / 3600.0, "D", -1.0
    rows = []
    t, next_rec, y_end = 0.0, 0.0, None
    while t < t_end:
        s = w / W_NOM
        h_p = hp(q, w)
        h_s = hs(q)
        if q <= 0.0 and h_p <= h_s:
            dq = 0.0
            q = 0.0
        else:
            dq = (h_p - h_s) / i_h
        # torsi hidrolik (+ resirkulasi/gesek cakram saat q kecil)
        w_eff = max(w, 0.05 * W_NOM)
        t_h = rho * g * q * max(h_p, 0.0) / (eta * w_eff) + 0.10 * t_nom * s * s * max(0.0, 1.0 - q / q_des_s) ** 2
        t_f = fric0 * (s ** 1.5 if s > 0 else 0.0)
        # motor
        on = (kind == "start") or (t < t_trip)
        slip = (W_SYNC - w) / W_SYNC
        if on:
            if motor == "Y" and (slip < 0.08 or t > spec.t_start_s * 1.6):
                motor = "D"
                y_end = t
            sl = min(max(slip, 1e-4), 1.0)
            tm = 2 * T_MAX * t_nom / (sl / S_K + S_K / sl) + T_LR_EXTRA * t_nom * sl * sl
            i_rel = math.sqrt(I_NL ** 2 + 35.88 * sl ** 0.9066)
            if motor == "Y":
                tm /= 3.0
                i_rel /= 3.0
            i_m = i_nom * i_rel
        else:
            tm, i_m = 0.0, 0.0
        dw = (tm - t_h - t_f) / j_rot
        if t >= next_rec:
            qh = q * 3600.0
            p_suc = 0.30 - 0.1 * (qh / spec.q_des) ** 2 - 0.005 * (1 - s * s)
            rows.append(dict(t_s=round(t, 3), rpm=w * 60 / (2 * math.pi), q_m3h=qh,
                             h_pump_m=h_p, h_sys_m=h_s, p_suc_bar=p_suc,
                             p_disc_bar=p_suc + max(h_p, 0.0) * rho * g / 1e5,
                             i_motor_a=i_m * (1 + rng.normal(0, 0.004)),
                             torque_motor_nm=tm, torque_load_nm=t_h + t_f,
                             connection=motor if on else "off"))
            next_rec += dt_rec
        q = max(0.0, q + dq * dt)
        w = max(0.0, w + dw * dt)
        t += dt
    df = pd.DataFrame(rows)
    df.attrs["y_delta_switch_s"] = y_end
    return df
