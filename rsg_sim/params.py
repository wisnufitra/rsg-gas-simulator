"""Parameter simulator loop pendingin SEKUNDER RSG-GAS (v0.1).

Setiap parameter diberi label asal:
  [PUB]  = dari dokumen publik (lihat MODEL.md, nama sumber di komentar)
  [LIT]  = dari literatur umum pompa/perpindahan panas (bukan khusus RSG-GAS)
  [ASM]  = ASUMSI penulis simulator; harus dikalibrasi bila data riil tersedia
Mengubah nilai [ASM] adalah cara resmi untuk menyetel simulator.
"""
from dataclasses import dataclass
from .override import terapkan


@dataclass(frozen=True)
class Params:
    # ---------------- fluida ----------------
    cp: float = 4.18            # kJ/kg.K  [LIT]
    g: float = 9.81             # m/s2
    p_atm_bar: float = 1.013    # bar abs  [LIT]

    # ---------------- pompa sekunder PA01/02/03-AP01 ----------------
    q_des: float = 1950.0       # m3/jam   [PUB: Busono 2017; Sukarno 2019]
    h_des: float = 28.0         # m        [PUB: Busono 2017]
    n_rpm: float = 1475.0       # rpm      [PUB: motor Schorch, Busono 2017]
    p_shaft_des: float = 200.0  # kW       [PUB: Busono 2017, "P = 200 kW"]
    motor_kw: float = 220.0     # kW       [PUB]
    motor_v: float = 380.0      # V        [PUB]
    motor_eff: float = 0.945    # [ASM]
    motor_pf: float = 0.87      # [ASM]
    rho_ref: float = 995.0      # kg/m3 untuk kalibrasi efisiensi
    shutoff_ratio: float = 1.20  # H0 / H_des, bentuk kurva [ASM]
    h_static: float = 8.0       # m head statis sistem [ASM]
    hx_share: float = 0.35      # porsi koefisien rugi sistem yang ada di penukar panas [ASM]
    k_down_frac: float = 0.265  # porsi rugi gesek HILIR keluaran HX; kalibrasi ke 1,3 bar teoritis [ASM; PUB KnE 2015]
    ua_clean_ratio: float = 1.10  # UA bersih / UA desain (ada margin fouling desain) [ASM]
    tower_derate: float = 2.0   # pengali approach menara (kinerja riil < desain) [ASM; lihat calibrate.py]
    wb_mean: float = 26.0       # C bola basah rata-rata Serpong [ASM]
    wb_season: float = 0.7      # C amplitudo musiman [ASM]
    wb_diurnal: float = 1.3     # C amplitudo harian [ASM]
    wb_ar_sd: float = 0.8       # C simpangan baku cuaca AR(1) [ASM]
    db_minus_wb: float = 3.5    # C selisih bola kering-basah [ASM]
    elev_suction_m: float = 0.0 # m [ASM]
    t_brg_alert: float = 60.0   # C [ASM]
    eta_flat: float = 0.8       # lebar kurva efisiensi terhadap Q [ASM]
    npshr_des: float = 5.5      # m NPSHr sekunder pada Q desain  [ASM]. (primer 7,5 m [PUB])
    cav_margin: float = 1.5     # m, kavitasi mulai bila NPSHa-NPSHr < nilai ini [ASM]

    # ---------------- tekanan hisap ----------------
    p_suc_des: float = 0.20     # bar(g) pada kondisi baik  [PUB: KnE 2015 Tabel 2 (0,15-0,20)]
    clog_dp: float = 0.90       # bar penurunan tekanan hisap saat strainer tersumbat 100% [ASM]

    # ---------------- sisi panas (penukar panas & menara) ----------------
    q_line_des_kw: float = 16200.0   # kW per jalur [PUB: 32.400 kW / 2 jalur, Sukarno 2019]
    t_s_in_des: float = 32.02        # C air dingin ke HX  [PUB: Sukarno 2019 Tabel 3]
    t_s_out_des: float = 39.2        # C air panas ke menara [PUB]
    t_p_hot_des: float = 48.9        # C primer keluar teras [PUB]
    t_p_cold_des: float = 40.2       # C primer masuk teras  [PUB]
    m_p_line: float = 430.0          # kg/s primer per jalur (860 kg/s total) [PUB]
    t_wb_des: float = 28.0           # C bola basah desain menara [ASM: "udara luar 28 C" PUB, jenisnya tidak jelas]
    tower_exp_load: float = 0.7      # eksponen beban pada approach [ASM]
    tower_exp_flow: float = 0.4      # [ASM]
    approach_min: float = 1.0        # K [ASM]
    hx_dp_gain: float = 1.0          # kenaikan rugi head HX per satuan fouling [ASM]
    hx_ua_foul: float = 0.35         # penurunan UA per satuan fouling [ASM]

    # ---------------- pengaruh keausan pada kinerja (literatur) ----------------
    c0_mm: float = 0.25              # celah wear ring baru, mm [LIT: Ma 2025 (0,2-0,5 mm)]
    dh_per_mm: float = 0.40          # head turun per mm celah [LIT: Ma 2025: 12% untuk 0,3 mm]
    deta_per_mm: float = 0.23        # efisiensi relatif turun per mm [LIT: ~4,7% per 0,2 mm]
    dh_erosion: float = 0.12         # head turun pada erosi impeler e=1 [ASM]
    dh_cav: float = 0.25             # head turun pada kavitasi penuh [ASM]
    fric_kw: float = 3.0             # kW rugi gesek tambahan per satuan keausan bearing [ASM]

    # ---------------- bearing, suhu, getaran (dikalibrasi ke Busono 2014, 2017) ----------------
    dT_brg: float = 35.0       # K kenaikan suhu bearing pada b=1 [PUB: sebelum 47-57 C vs sesudah 27-36 C pada b~0,6]
    v0: float = 0.90           # mm/s median getaran dasar sehat [PUB: 0,55-1,82 mm/s "Low", Busono 2014]
    v0_sigma: float = 0.33     # sebaran lognormal antar-unit/titik ukur [ASM, dikalibrasi ke rentang tsb]
    v_brg_gain: float = 6.0    # mm/s pada b=1 [ASM, kalibrasi ke "serious"= 51-75/100]
    v_brg_exp: float = 1.6
    v_loose: float = 1.9       # mm/s tambahan akibat kelonggaran baseplate [ASM; kasus PA-02 2021]
    v_fail: float = 7.1        # mm/s, trip getaran tinggi [ASM; verifikasi terhadap ISO 20816]
    v_alert: float = 4.5       # mm/s [ASM]

    # ---------------- proses degradasi (laju rata-rata, semua [ASM]) ----------------
    # jam operasi rata-rata menuju keadaan 1 (pada beban nominal), SEBELUM frailty & percepatan:
    life_bearing_pump: float = 24000.0
    life_bearing_motor: float = 36000.0
    life_wear_ring: float = 60000.0       # menuju head turun 15% (c = c0 + 0,375 mm)
    life_seal: float = 44000.0
    life_erosion: float = 150000.0        # tanpa kavitasi
    clog_hours_full: float = 2500.0       # jam menuju strainer tersumbat 100% bila tidak dibersihkan
    clean_interval_h: float = 1000.0      # interval pembersihan strainer (jam jalan) [ASM]
    clean_miss_prob: float = 0.12         # peluang pembersihan terlewat [ASM; Santoso 2019: kegagalan perawatan filter]
    loose_rate: float = 1.0 / 80000.0     # onset kelonggaran per jam [ASM]
    gamma_theta: float = 0.02             # skala proses gamma (variabilitas dalam-lintasan) [v0.4: 0.01 -> 0.02]
    sigma_frailty: float = 0.90           # variasi antar-unit (lognormal) [v0.4: 0.30 -> 0.90; sebaran umur lapangan jauh lebih lebar, Weibull beta ~1-3]
    start_shock_bearing: float = 0.0006   # kenaikan b per start [ASM]
    start_shock_seal: float = 0.0010      # [ASM]
    seal_leak_fail: float = 48.0          # L/jam (800 ml/menit, kasus Kartini) [PUB: Nugroho & Sutarto 2012]
    seal_leak_alert: float = 20.0         # L/jam [ASM]
    fh_fail: float = 0.85                 # head terhadap kurva baru [ASM; dari Ma 2025 / praktik]
    fh_alert: float = 0.92                # [ASM]

    # ---------------- penukar panas / menara (kalender) ----------------
    hx_f_inf: float = 0.8
    hx_tau_h: float = 8000.0
    hx_clean_interval_h: float = 17000.0
    tower_aging_per_year: float = 0.02    # [ASM]

    # ---------------- jadwal operasi reaktor ----------------
    op_days: float = 14.0                 # [ASM]
    shut_days_range: tuple = (5.0, 9.0)   # [ASM]
    power_levels: tuple = (15.0, 25.0, 30.0)   # MWth
    power_probs: tuple = (0.85, 0.05, 0.10)    # [PUB: KnE 2015 "biasanya 15 MW"; Sukarno 2019 uji 30 MW]
    shutdown_mw: float = 0.5              # MW beban panas kolam saat padam [ASM]
    dt_h: float = 6.0                     # langkah simulasi (jam)

    # ---------------- instrumen (resolusi dari pembacaan nyata) ----------------
    res_p_bar: float = 0.05    # [PUB: KnE 2015 tabel kelipatan 0,05 bar]
    res_t_proc: float = 1.0    # C indikator proses [PUB: KnE 2015 tabel bilangan bulat]
    res_flow: float = 10.0     # m3/jam [ASM]
    res_t_brg: float = 0.1     # C termometer IR Fluke [PUB: Busono 2017]
    manual_every_steps: int = 28   # 7 hari: pengukuran manual getaran & suhu bearing [ASM]
    cbm_detect_prob: float = 0.5   # peluang alarm terdeteksi per sampel manual saat ambang terlewati [ASM]
    cbm_lead_weeks: tuple = (2, 36)  # jeda alarm -> penggantian (minggu in-service) [ASM]
    # cacat instrumen profil `plant` (v0.4) [ASM]
    sens_outlier_p: float = 0.002    # peluang pencilan per pembacaan kontinu
    sens_missing_p: float = 0.003    # peluang data hilang titik tunggal
    sens_outage_rate: float = 0.0002 # laju padam instrumen per jam (6-60 jam)
    manual_skip_p: float = 0.08      # peluang pengukuran manual terlewat


P = terapkan(Params())
