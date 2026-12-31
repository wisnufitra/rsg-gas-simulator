"""Cek kalibrasi tingkat FASILITAS terhadap data publik RSG-GAS.

Jalankan: mesin kalibrasi NAMA   (atau: python calibrate2.py FOLDER BERKAS_KELUARAN)
"""
import os, sys
import numpy as np, pandas as pd
base = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, base)
from rsg_sim.spec import PRI, SEC
from rsg_sim.transient import run_transient

folder = sys.argv[1] if len(sys.argv) > 1 else "dataset_v0.2"
D = os.path.join(base, folder)
pl = pd.read_csv(os.path.join(D, "plant_log.csv.gz"))
si = pd.read_csv(os.path.join(D, "signals_ideal.csv.gz"))
lb = pd.read_csv(os.path.join(D, "labels_groundtruth.csv.gz"))
ev = pd.read_csv(os.path.join(D, "events.csv.gz"))
lv = pd.read_csv(os.path.join(D, "lives.csv.gz"))
rows = []


def chk(name, sim, ref, tol, src, note=""):
    rows.append((name, round(float(sim), 3), ref, tol, "TANPA DATA" if sim != sim else "OK" if abs(sim - ref) <= tol else "BEDA", src, note))


# ---- neraca energi (hukum kekekalan; harus sangat dekat) ----
op = pl[(pl["mode"] == "OP") & (pl.n_pri == 2) & (pl.n_sec == 2)].copy()
op["q_hx"] = op.q_hx0_kw + op.q_hx1_kw
# pada keadaan tunak (daya stabil, setelah 6 jam) Q_hx ~ Q_core
op["lvl"] = op.power_mw.round(-1) / 1.0
ok = op.groupby("run_id").apply(lambda g: g.iloc[6:])
rel = (ok.q_hx / (ok.power_mw * 1000) - 1).abs()
chk("Neraca energi: median |Q_hx/Q_core - 1|", rel.median(), 0.0, 0.03, "kekekalan energi (model)")

# ---- 15 MW sehat ----
h = si.merge(lb, on=["run_id", "pump_id", "generation", "t_cal_h"])
h15 = h[(h.power_mw.between(14, 16)) & (h.gt_b_pump < 0.15) & (h.gt_w < 0.15) & (h.gt_cav < 0.05)]
pr = h15[h15["loop"] == "PRI"]
sc = h15[h15["loop"] == "SEC"]
pl15 = pl[(pl["mode"] == "OP") & pl.power_mw.between(14, 16) & (pl.n_pri == 2) & (pl.n_sec == 2)]
chk("15 MW: T masuk teras / kolam (C)", pl15.t_pool.median(), 36.0, 2.5, "KnE 2015", "bergantung bola basah & menara [ASM]")
chk("15 MW: T keluar teras (C)", pl15.t_core_out.median(), 41.0, 2.5, "KnE 2015")
chk("15 MW: dT teras (K)", (pl15.t_core_out - pl15.t_pool).median(), 5.0, 1.0, "KnE 2015 (36->41)")
chk("15 MW: aliran primer per pompa (m3/jam)", pr.q_m3h.median(), 1575, 60, "KnE 2015 (1550/1600)")
chk("15 MW: tekanan buang primer (bar g)", pr.p_disc_bar.median(), 2.62, 0.15, "KnE 2015 (2,60/2,65)")
chk("15 MW: tekanan hisap primer (bar g)", pr.p_suc_bar.median(), 0.175, 0.08, "KnE 2015 (0,15/0,20)")
chk("15 MW: NPSHA primer (m)", pl15.npsha_pri_m.median(), 8.471, 0.8, "OSTI 21101791 (8,471 m)",
    "kalibrasi c_head,k_loss ke Hnet Setiyanto 1995")
chk("15 MW: aliran sekunder per jalur (m3/jam)", sc.q_m3h.median(), 1950, 120, "KnE 2015; Busono 2017",
    "turun akibat fouling HX/aus (rata-rata umur)")
chk("15 MW: tekanan buang sekunder (bar g)", sc.p_disc_bar.median(), 2.95, 0.25, "KnE 2015")
chk("15 MW: daya poros primer (kW)", pr.p_shaft_kw.median(), 141, 25, "turunan (eta 0,75 [ASM])", "tidak ada data publik")

# ---- 30 MW ----
pl30 = pl[(pl["mode"] == "OP") & pl.power_mw.between(29, 31) & (pl.n_pri == 2) & (pl.n_sec == 2)]
if len(pl30) > 24:
    chk("30 MW: T masuk teras (C)", pl30.t_pool.median(), 40.2, 2.5, "Sukarno 2019 (40,2)")
    chk("30 MW: T keluar teras (C)", pl30.t_core_out.median(), 48.9, 2.5, "Sukarno 2019 (48,9)")
    chk("30 MW: NPSHA primer (m)", pl30.npsha_pri_m.median(), 7.5, 1.0, "Setiyanto 1995 (NPSHr 7,5; pembatas)")

# ---- transien ----
S0 = dict(b_pump=0.0, b_motor=0.0, w=0.0, e=0.0, s=0.0, loose=0.0)
st = run_transient(SEC, S0, "start", hx_f=0.2, t_end=60)
i_nom = st.i_motor_a.iloc[-1]
chk("Start Y-D: arus puncak / arus tunak", st.i_motor_a.max() / i_nom, 4.5, 2.0, "praktik motor induksi 4-7x [LIT]")
chk("Start Y-D: waktu mencapai 95% rpm (s)", st[st.rpm > 0.95 * 1475].t_s.min(), 12.0, 6.0, "[ASM] waktu timer Y-D")
S1 = dict(S0, b_pump=0.8, b_motor=0.6, s=0.6)
tr0 = run_transient(SEC, S0, "trip", t_end=80)
tr1 = run_transient(SEC, S1, "trip", t_end=80)
r0 = tr0[(tr0.t_s > 8) & (tr0.rpm < 0.5 * 1475)].t_s.min() - 8
r1 = tr1[(tr1.t_s > 8) & (tr1.rpm < 0.5 * 1475)].t_s.min() - 8
d = r0 - r1
rows.append(("Coastdown ke 50% rpm: pompa aus harus lebih cepat (selisih s > 0,2)", round(float(d), 3), ">0,2", "-",
             "OK" if d > 0.2 else "BEDA", "arah efek gesek bearing (kualitatif, tanpa data riil)",
             f"baru {r0:.1f} s, aus {r1:.1f} s"))

# ---- frekuensi scram ----
yrs = pl.run_id.nunique() * (pl.t_h.max() / 8766)
n_s = (ev.type == "SCRAM").sum()
n_pump_s = ev[(ev.type == "SCRAM")].detail.str.contains("pompa|aliran primer").sum()
rate = n_pump_s / yrs
chk("Scram terkait pompa/aliran per tahun-reaktor", rate, 3.9, 3.0, "Santoso 2019: 39 scram pompa / 10 th",
    f"total scram sim {n_s} dalam {yrs:.0f} tahun-reaktor")

df = pd.DataFrame(rows, columns=["Uji", "Simulator", "Acuan", "Toleransi", "Status", "Sumber", "Catatan"])
n_ok = (df.Status == "OK").sum()
print(df.to_string(index=False))
life = lv[lv.event == 1].groupby("loop").end_op_h.agg(["count", "mean", "min", "max"]).round(0)
print(f"\n{n_ok}/{len(df)} OK\nUmur sampai gagal per loop (jam operasi):\n{life}")
print("\nPenyebab kegagalan:\n", lv[lv.event == 1].groupby(["loop", "cause"]).size())
keluar = sys.argv[2] if len(sys.argv) > 2 else os.path.join(base, "CALIBRATION_" + ("v0.4" if "0.4" in folder else "v0.2") + ".md")
with open(keluar, "w", encoding="utf-8") as f:
    f.write(f"# Hasil cek kalibrasi fasilitas (otomatis dari calibrate2.py)\n\nDataset: `{os.path.basename(folder)}`. {n_ok}/{len(df)} uji OK.\n\n")
    f.write("| Uji | Simulator | Acuan | Tol. | Status | Sumber | Catatan |\n|---|---|---|---|---|---|---|\n")
    for r in rows:
        f.write("| " + " | ".join(str(x) for x in r) + " |\n")
    f.write("\n## Umur sampai gagal (jam operasi in-service)\n\n" + life.to_markdown() + "\n" if False else "")
    f.write("\n## Umur sampai gagal per loop (jam operasi in-service)\n\n```\n" + life.to_string() + "\n```\n")
