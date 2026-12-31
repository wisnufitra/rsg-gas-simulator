"""Fisika kuasi-tunak loop sekunder RSG-GAS: pompa, sistem pipa, HX, menara, NPSH.

Satu "jalur" = pompa PA0x-AP01 -> HX (primer/sekunder) -> blok menara pendingin.
Reaktor memakai 2 dari 3 jalur (2 x 50 %).
"""
import math
from .params import P


def rho_water(T):
    """Massa jenis air (kg/m3), rumus Kell, T dalam C."""
    return (999.83952 + 16.945176 * T - 7.9870401e-3 * T**2 - 46.170461e-6 * T**3
            + 105.56302e-9 * T**4 - 280.54253e-12 * T**5) / (1 + 16.897850e-3 * T)


def p_vap_bar(T):
    """Tekanan uap jenuh (bar), Antoine (1-100 C)."""
    mmhg = 10 ** (8.07131 - 1730.63 / (233.426 + T))
    return mmhg * 0.00133322


# ---------- konstanta turunan dari desain (dihitung sekali) ----------
M_S_DES = P.q_des * rho_water(35.0) / 3600.0              # kg/s per jalur
ETA_DES = (P.rho_ref * P.g * (P.q_des / 3600.0) * P.h_des / 1000.0) / P.p_shaft_des
H0 = P.h_des * P.shutoff_ratio
A_PUMP = (H0 - P.h_des) / P.q_des**2                      # m per (m3/h)^2
K0 = (P.h_des - P.h_static) / P.q_des**2                  # koefisien rugi sistem desain
APPROACH_DES = P.t_s_in_des - P.t_wb_des                  # K


def _eps_ntu(ntu, cr):
    """Efektivitas HX aliran lawan-arah."""
    if abs(1 - cr) < 1e-9:
        return ntu / (1 + ntu)
    e = math.exp(-ntu * (1 - cr))
    return (1 - e) / (1 - cr * e)


def _solve_ntu(eps, cr):
    lo, hi = 1e-6, 50.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _eps_ntu(mid, cr) < eps:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _ua_design():
    cp_p = P.m_p_line * P.cp
    cs = M_S_DES * P.cp
    cmin, cmax = min(cp_p, cs), max(cp_p, cs)
    eps = P.q_line_des_kw / (cmin * (P.t_p_hot_des - P.t_s_in_des))
    return _solve_ntu(eps, cmin / cmax) * cmin


UA_DES = _ua_design()


def solve_flow(head_loss_frac, hx_f):
    """Titik operasi pompa (Q m3/jam, H m).

    head_loss_frac : pengurangan head kurva pompa (aus wear ring, erosi, kavitasi)
    hx_f           : tingkat fouling HX (0..hx_f_inf) -> menaikkan koefisien rugi sistem
    """
    k = K0 * (1 + P.hx_share * P.hx_dp_gain * hx_f)
    h0 = H0 * (1 - head_loss_frac)
    q = math.sqrt(max(h0 - P.h_static, 1.0) / (A_PUMP + k))
    h = h0 - A_PUMP * q * q
    return q, h, k


def pump_efficiency(q, eta_factor):
    x = q / P.q_des - 1.0
    return max(0.2, ETA_DES * (1 - P.eta_flat * x * x) * eta_factor)


def npsh(q, p_suc_bar_g, t_water, wear_frac, erosion):
    """NPSH tersedia & diperlukan (m)."""
    rho = rho_water(t_water)
    pa = (p_suc_bar_g + P.p_atm_bar - p_vap_bar(t_water)) * 1e5 / (rho * P.g) + P.elev_suction_m
    pr = P.npshr_des * (q / P.q_des) ** 2 * (1 + 0.5 * erosion + 0.4 * wear_frac)
    return pa, pr


def cavitation(npsh_a, npsh_r):
    m = npsh_a - npsh_r
    return min(1.0, max(0.0, (P.cav_margin - m) / (P.cav_margin + 1.0))), m


def tower_cold(t_wb, q_line_kw, m_s, aging):
    """Suhu air dingin keluar menara."""
    load = max(q_line_kw, 100.0) / P.q_line_des_kw
    flow = max(m_s, 50.0) / M_S_DES
    app = (APPROACH_DES * P.tower_derate * load ** P.tower_exp_load
           * flow ** (-P.tower_exp_flow) * (1 + aging))
    return t_wb + max(app, P.approach_min)


def heat_balance(q_line_kw, t_s_in, m_s, hx_f):
    """Suhu sekunder keluar, serta suhu primer panas/dingin pada HX."""
    t_s_out = t_s_in + q_line_kw / (m_s * P.cp)
    cp_p, cs = P.m_p_line * P.cp, m_s * P.cp
    cmin, cmax = min(cp_p, cs), max(cp_p, cs)
    ua = UA_DES * P.ua_clean_ratio * (1 - P.hx_ua_foul * hx_f)
    eps = _eps_ntu(ua / cmin, cmin / cmax)
    t_p_hot = t_s_in + q_line_kw / (eps * cmin)
    t_p_cold = t_p_hot - q_line_kw / cp_p
    return t_s_out, t_p_hot, t_p_cold


def pressures(q, h, t_water, p_suc_bar_g, k, hx_f):
    """Tekanan buang pompa dan tekanan keluar HX (bar g)."""
    rho = rho_water(t_water)
    bar_per_m = rho * P.g / 1e5
    p_disc = p_suc_bar_g + h * bar_per_m
    # head hilir HX: statis + porsi gesek hilir (tidak terpengaruh fouling HX)
    k_down = K0 * P.k_down_frac * 1.0
    p_hx_out = (P.h_static + k_down * q * q) * bar_per_m
    return p_disc, p_hx_out
