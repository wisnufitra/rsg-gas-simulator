"""Contoh melatih Random Forest untuk berbagai target dari data simulator.

  python -m pip install pandas scikit-learn
  python contoh/latih_model.py latihan_ml            RUL saja
  python contoh/latih_model.py latihan_ml semua      semua target; bisa juga satu nama, misalnya: gagal
"""
import os, sys
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import balanced_accuracy_score, mean_absolute_error, r2_score, roc_auc_score, root_mean_squared_error
from sklearn.model_selection import LeaveOneGroupOut

AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BATAS = 5000      # jam; RUL di atas ini dianggap "masih jauh", karena tanda ausnya belum terlihat
SENSOR = ["power_mw", "t_wb", "q_m3h", "p_suc_bar", "p_disc_bar", "p_hxout_bar", "t_s_in", "t_s_out", "t_p_hot", "t_p_cold",
          "i_motor_a", "v_pump", "v_motor", "crest", "kurt", "t_brg_pump", "t_brg_motor", "seal_leak_lph"]
# nama -> (kolom target, jenis, arti)
TARGET = {
    "rul": ("rul_op_h", "angka", "RUL, semua sensor terpasang, jam"),
    "rul_pabrik": ("rul_op_h", "angka", "RUL, instrumen pabrik saja, jam"),
    "gagal": ("gagal_720h", "ya/tidak", "gagal dalam 720 jam operasi"),
    "penyebab": ("penyebab_nanti", "kelas", "penyebab gagal, 2160 jam terakhir"),
    "komponen": ("komponen_teraus", "kelas", "komponen yang paling aus"),
    "kesehatan": ("kesehatan", "angka", "kesehatan pompa, 0 sampai 1"),
    "head": ("head_turun_pct", "angka", "penurunan head, %"),
    "efisiensi": ("efisiensi_pct", "angka", "efisiensi pompa, %"),
    "saringan": ("saringan_tersumbat", "angka", "sumbatan saringan, 0 sampai 1"),
}


def fitur_lengkap(d, umur):
    """tabel_rul: nilai kini dan rata-rata 10 baris terakhir dari semua sensor."""
    kolom = [c for c in d.columns if c not in umur + ["t_cal_h", "loop", "pump", "rul_op_h", "event", "cause"]]
    rata = d.groupby(umur)[kolom].rolling(10, min_periods=1).mean().reset_index(drop=True)
    return pd.concat([d[kolom], rata.add_suffix("_rata"), (d["loop"] == "PRI").astype(int).rename("primer")], axis=1)


def fitur(d, umur):
    """Nilai terakhir yang diketahui dan rata-rata 30 baris terakhir, hanya dari masa lalu pompa yang sama."""
    kini = d.groupby(umur)[SENSOR].ffill()
    rata = kini.groupby([d[k] for k in umur]).rolling(30, min_periods=1).mean().reset_index(drop=True)
    X = pd.concat([kini, rata.add_suffix("_rata")], axis=1)
    X["primer"] = (d["loop"] == "PRI").astype(int)
    return X


def nilai(jenis, X, y, run):
    """Setiap run ditebak oleh model yang tidak pernah melihat run itu."""
    tebak = np.empty(len(y), dtype=float if jenis != "kelas" else object); dasar = tebak.copy()
    M = RandomForestRegressor if jenis == "angka" else RandomForestClassifier
    for latih, uji in LeaveOneGroupOut().split(X, y, run):
        lebih = {} if jenis == "angka" else {"class_weight": "balanced_subsample"}
        m = M(n_estimators=100, min_samples_leaf=50, max_features=0.33, random_state=0, n_jobs=-1, **lebih).fit(X.iloc[latih], y.iloc[latih])
        tebak[uji] = m.predict_proba(X.iloc[uji])[:, 1] if jenis == "ya/tidak" else m.predict(X.iloc[uji])
        dasar[uji] = y.iloc[latih].mode()[0] if jenis == "kelas" else y.iloc[latih].mean()
    if jenis == "angka":
        return "MAE", mean_absolute_error(y, dasar), mean_absolute_error(y, tebak), f"RMSE {root_mean_squared_error(y, tebak):,.4g}, R2 {r2_score(y, tebak):.2f}"
    if jenis == "ya/tidak": return "AUC", 0.5, roc_auc_score(y, tebak), ""
    return "akurasi seimbang", balanced_accuracy_score(y, dasar), balanced_accuracy_score(y, tebak), ""


def main():
    nama = sys.argv[1] if len(sys.argv) > 1 else "latihan_ml"
    pilih = list(TARGET) if "semua" in sys.argv[2:] else sys.argv[2:] or ["rul"]
    if set(pilih) - set(TARGET): sys.exit("Target yang tersedia: semua, " + ", ".join(TARGET))
    folder = os.path.join(AKAR, "hasil_simulasi", nama)
    if not os.path.exists(os.path.join(folder, "metadata.json")): sys.exit(f"Belum ada data. Jalankan dulu: mesin jalankan {nama}")
    umur = ["run_id", "pump_id", "generation"]; kunci = umur + ["t_cal_h"]
    d = pd.read_csv(os.path.join(folder, "tabel_ml.csv.gz")).drop(columns=["rul_op_h", "event", "cause"])
    t = pd.read_csv(os.path.join(folder, "target_ml.csv.gz"))
    d = d.merge(t, on=kunci, validate="one_to_one").sort_values(kunci).reset_index(drop=True)
    X = fitur(d, umur)
    u = pd.read_csv(os.path.join(folder, "tabel_rul.csv.gz")).sort_values(kunci).reset_index(drop=True)
    print(f"{'target':36} {'ukuran':17} {'tebakan dasar':>14} {'Random Forest':>14}")
    for n in pilih:
        kolom, jenis, arti = TARGET[n]
        if n == "rul":                                    # tabel_rul: satu baris tiap 24 jam operasi
            a = u["event"] == 1
            hasil = nilai(jenis, fitur_lengkap(u, umur)[a], u.loc[a, kolom].clip(upper=BATAS), u.loc[a, "run_id"])
            print(f"{arti:36} {hasil[0]:17} {hasil[1]:>14,.0f} {hasil[2]:>14,.0f}   {hasil[3]}", flush=True); continue
        pakai = d[kolom].notna().to_numpy() & (np.arange(len(d)) % 10 == 0)     # tiap 10 baris agar cepat
        if n == "penyebab": pakai &= (d["rul_op_h"] <= 2160).to_numpy()
        y, run = d.loc[pakai, kolom], d.loc[pakai, "run_id"]
        if n == "rul_pabrik": y = y.clip(upper=BATAS)
        if jenis == "ya/tidak": y = y.astype(int)
        if run.nunique() < 2 or y.nunique() < 2: print(f"{arti:36} data terlalu sedikit; tambah jumlah_run"); continue
        ukuran, a, b, lain = nilai(jenis, X[pakai], y, run)
        f = ",.0f" if n == "rul_pabrik" else ".2f"
        print(f"{arti:36} {ukuran:17} {format(a, f):>14} {format(b, f):>14}   {lain}", flush=True)


if __name__ == "__main__":
    main()
