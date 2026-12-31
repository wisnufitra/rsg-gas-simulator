"""Spesifikasi pompa dan parameter fasilitas untuk mesin fasilitas v0.2.

Label: [PUB] dokumen publik (MODEL.md), [LIT] literatur umum, [ASM] asumsi penulis.
Nilai pompa sekunder mengikuti rsg_sim/params.py (v0.1).
"""
from dataclasses import dataclass, replace
from .params import P
from .override import terapkan, terapkan_pompa


@dataclass(frozen=True)
class PumpSpec:
    loop: str                  # 'PRI' atau 'SEC'
    tag: str
    q_des: float               # m3/jam per pompa
    h_des: float               # m
    shutoff: float             # H0/H_des [ASM]
    h_static: float            # m [ASM]
    eta_des: float             # efisiensi poros desain
    motor_kw: float
    npshr_des: float           # m
    cav_thr: float             # m margin NPSH di bawah mana kavitasi mulai [ASM]
    life_bp: float             # jam operasi nominal [ASM]
    life_bm: float
    life_wr: float
    life_seal: float
    life_er: float
    j_rotor: float             # kg m2 inersia pompa+motor+kopling [ASM]
    n_rpm: float = 1475.0
    t_start_s: float = 6.0     # lama start Y-Delta sampai putaran nominal [ASM]

    @property
    def p_shaft_des(self):
        return 995.0 * P.g * (self.q_des / 3600) * self.h_des / 1000.0 / self.eta_des


# --- Sekunder: titik desain [PUB], ... lainnya [ASM] (lihat params.py) ---
SEC = PumpSpec(loop="SEC", tag="PA", q_des=P.q_des, h_des=P.h_des, shutoff=P.shutoff_ratio,
               h_static=P.h_static, eta_des=0.74, motor_kw=220.0, npshr_des=P.npshr_des,
               cav_thr=P.cav_margin, life_bp=P.life_bearing_pump, life_bm=P.life_bearing_motor,
               life_wr=P.life_wear_ring, life_seal=P.life_seal, life_er=P.life_erosion,
               j_rotor=45.0)

# --- Primer: Q 1570-1600 m3/jam [PUB], dP 2,4 bar -> ~24,7 m [PUB turunan, KnE 2015],
#     NPSHr 7,5 m [PUB Setiyanto 1995]. Efisiensi, daya motor, inersia, umur komponen = [ASM] ---
PRI = PumpSpec(loop="PRI", tag="JE", q_des=1575.0, h_des=24.7, shutoff=1.20, h_static=0.0,
               eta_des=0.75, motor_kw=160.0, npshr_des=7.5, cav_thr=0.5,
               life_bp=26000.0, life_bm=38000.0, life_wr=60000.0, life_seal=46000.0,
               life_er=150000.0, j_rotor=30.0)

SEC, PRI = terapkan_pompa(SEC, umur_polos=False), terapkan_pompa(PRI, umur_polos=True)


@dataclass(frozen=True)
class Facility:
    dt_h: float = 0.25                   # langkah termal (jam)
    # --- massa termal [ASM] (volume kolam tidak ada di sumber publik) ---
    m_pool_t: float = 1500.0             # ton air efektif kolam+tangki primer
    m_basin_t: float = 250.0             # ton air bak menara per blok
    pool_ua_kw_k: float = 12.0           # kW/K rugi kolam ke lingkungan [ASM]
    t_room: float = 30.0                 # C
    # --- menara: efektivitas pelepasan (menggantikan tower_derate v0.1) [ASM] ---
    tower_eff0: float = 0.50
    tower_eff_flow_exp: float = -0.4
    # --- NPSH primer: dikalibrasi ke Setiyanto 1995 (Hnet 7,44 m @25 C dan 3200 m3/jam) ---
    npsha_c_head: float = 21.7           # m = 10 (atm) + 12,5 (muka air) - 0,8 (elevasi) [PUB]
    npsha_k_loss: float = 13.94          # m pada 3200 m3/jam (menyetel Hnet = 7,44 pada 25 C) [PUB turunan]
    npsha_offset: float = 0.0            # m koreksi terhadap OSTI 21101791 (8,471 m @15 MW); lihat calibrate2
    q_ref_pri_tot: float = 3200.0
    # tekanan hisap primer terukur (KnE 2015) -> model: p_suc = rho g (h0 - k Q_tot^2)
    p_suc_pri_h0: float = 11.7           # m
    p_suc_pri_k: float = 9.9 / 3150.0**2 # m/(m3/jam)^2 menghasilkan 0,175 bar @3150 [PUB turunan]
    # --- peristiwa ---
    p_standby_fail: float = 0.12         # peluang standby gagal start otomatis -> scram [ASM; Santoso 2019]
    repair_days: tuple = (10.0, 45.0)    # lama perbaikan pompa gagal [ASM]
    restart_after_scram_h: tuple = (18.0, 72.0)   # [ASM]
    lowflow_replace_hl: float = 0.04     # head hilang pompa primer terburuk yang memicu penggantian setelah scram aliran rendah [ASM, v0.4]
    decay_pump_run_h: float = 8.0        # jam satu pompa tiap loop tetap jalan setelah padam [ASM]
    n_manual_every_h: float = 168.0      # pengukuran manual getaran/suhu bearing [ASM]
    # --- penjadwalan reaktor ---
    op_days: float = 14.0
    shut_days: tuple = (5.0, 9.0)
    power_levels: tuple = (15.0, 25.0, 30.0)
    power_probs: tuple = (0.85, 0.05, 0.10)
    # --- cuaca [ASM] ---
    wb_mean: float = 26.0
    wb_season: float = 0.7
    wb_diurnal: float = 1.3
    wb_ar_sd: float = 0.8
    db_minus_wb: float = 3.5
    # --- pemeliharaan ---
    policy: str = "cbm"                  # 'rtf' (tunggu gagal) | 'cbm' (ganti berdasar alarm)
    cbm_detect_prob: float = 0.5
    cbm_lead_days: tuple = (14.0, 250.0)
    strainer_clean_h: float = 1000.0
    strainer_miss: float = 0.12
    hx_clean_h: float = 17000.0
    primary_hx_f_inf: float = 0.5        # fouling sisi primer lebih ringan [ASM]
    pri_hx_share: float = 0.12           # porsi rugi sistem primer yang peka terhadap fouling HX [ASM]


F = terapkan(Facility())
