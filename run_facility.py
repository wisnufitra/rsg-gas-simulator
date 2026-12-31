"""Pembuat dataset FASILITAS (6 pompa primer+sekunder, loop termal terkopel, transien).

Contoh:
  uv run --python 3.12 --with numpy --with pandas python run_facility.py --runs 4 --years 8 --seed 1 --out dataset_coba
Keluaran (folder out):
  plant_log.csv               log fasilitas per jam (suhu kolam, aliran, NPSH, beban kalor, fouling, ...)
  signals_plant.csv           sinyal pompa gaya instrumentasi RSG-GAS (proses kontinu; getaran/suhu bearing manual)
  signals_ideal.csv           sinyal pompa padat, derau kecil
  labels_groundtruth.csv      keadaan tersembunyi + RUL (jam operasi) + event
  lives.csv                   satu baris per umur pompa (generasi): event gagal / tersensor, penyebab
  events.csv                  log peristiwa fasilitas (start, scram, gagal, standby, alarm, perbaikan)
  transients/                 deret cepat (start Y-Delta, trip) untuk sampel peristiwa + transients_index.csv
  tabel_ml.csv.gz             sinyal gaya instrumentasi + label RUL, siap untuk ML
  tabel_rul.csv.gz            tabel utama RUL tiap 24 jam operasi: getaran 3 arah, suhu, tekanan, aliran (semua sensor terpasang) + label
  target_ml.csv.gz            target ML selain RUL (gagal dalam N jam, penyebab, keausan, performa); baris sama dengan tabel_ml
  metadata.json               semua nilai parameter; ditulis terakhir
Tiap run disimpan di out/_bagian/ begitu selesai; menjalankan perintah yang sama melanjutkan yang belum.
"""
import argparse, concurrent.futures as cf, dataclasses, glob, gzip, hashlib, json, os, shutil, sys, time
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if __name__ == "__main__":       # harus sebelum rsg_sim dimuat; proses pekerja mewarisinya
    _p = argparse.ArgumentParser(add_help=False); _p.add_argument("--override", default="")
    os.environ["RSG_SIM_OVERRIDE"] = _p.parse_known_args()[0].override
from rsg_sim.params import P
from rsg_sim.override import UMUR
from rsg_sim.spec import F, SEC, PRI
from rsg_sim.facility import FacilitySim
from rsg_sim import sensors, vibration
from rsg_sim.physics import rho_water
from rsg_sim.transient import run_transient

VERSION = "0.6.0"
VIB_EVERY = 24      # jam in-service antar snapshot getaran


def periksa_override(ov):
    for k in ov:
        if k[:4] in ("PRI.", "SEC."): ok = hasattr(PRI, UMUR.get(k[4:], k[4:]))
        else: ok = hasattr(P, k) or hasattr(F, k)
        if not ok: raise SystemExit(f"parameter tidak dikenal: {k}")


RUL_SINYAL = ["q_m3h", "p_seal_bar", "p_suc_bar", "p_disc_bar", "t_seal", "t_bleed", "t_stator", "t_brg_pump", "t_brg_motor",
              "t_brg_pump_nde", "t_brg_motor_nde", "i_motor_a", "power_mw"]
RUL_GETARAN = [f"{l}_{a}_{f}" for l in vibration.LOCS for a in vibration.AXES for f in ("rms", "std", "crest", "skew", "kurt")]
HORIZON = (168, 720, 2160)      # jam operasi


def target_ml(g):
    """Target ML per baris, dihitung dari keadaan sebenarnya (tanpa derau). Jangan dipakai sebagai fitur."""
    o = g[["pump_id", "generation", "t_cal_h", "rul_op_h", "event"]].copy()
    sisa = g["end_op_h"] - g["op_h"]                 # jam operasi yang masih teramati, gagal maupun tersensor
    for h in HORIZON:                                # tersensor sebelum horizon: tidak diketahui -> kosong
        o[f"gagal_{h}h"] = np.where(g["event"] == 1, (sisa <= h) * 1.0, np.where(sisa >= h, 0.0, np.nan))
    o["penyebab_nanti"] = g["cause"].where(g["event"] == 1)
    aus = pd.DataFrame({"bearing_pompa": g["gt_b_pump"], "bearing_motor": g["gt_b_motor"], "seal": g["gt_s"],
                        "impeler": (1 - g["gt_head_ratio"]) / (1 - P.fh_fail)}).clip(0, 1)
    for k in aus: o["aus_" + k] = aus[k]
    o["kesehatan"] = 1 - aus.max(axis=1)
    o["komponen_teraus"] = aus.idxmax(axis=1)
    o["saringan_tersumbat"] = g["gt_strainer"]
    o["head_turun_pct"] = 100 * (1 - g["gt_head_ratio"])
    tw = np.where(g["loop"] == "PRI", g["t_p_hot"], g["t_s_in"])
    o["efisiensi_pct"] = 100 * rho_water(tw) * P.g * g["q_m3h"] / 3600 * g["h_m"] / 1000 / g["p_shaft_kw"]
    o["daya_listrik_kw"] = g["p_elec_kw"]
    return o.round(4)


def one_run(args):
    run_id, seed, years, policy, stride, max_tr = args
    sim = FacilitySim(seed, years, policy).run()
    plant, pumps, events, lives = sim.frames()
    rng = np.random.default_rng(seed + 1)
    # ---- label RUL ----
    key = ["pump_id", "generation"]
    pumps = pumps.merge(lives[key + ["end_op_h", "event", "cause"]], on=key, how="left")
    pumps["rul_op_h"] = np.where(pumps["event"] == 1, pumps["end_op_h"] - pumps["op_h"], np.nan)
    # ---- sinyal berinstrumen ----
    pumps = pumps.sort_values(["pump_id", "generation", "t_cal_h"]).reset_index(drop=True)
    ideal, plantsig, vibs, utama = [], [], [], []
    for (pid, gen), g in pumps.groupby(key, sort=False):
        g = g.reset_index(drop=True)
        for prof, bucket in (("ideal", ideal), ("plant", plantsig)):
            s = sensors.apply(g, prof, rng, manual_every=int(F.n_manual_every_h))
            s.insert(0, "generation", gen); s.insert(0, "pump", g.pump.iloc[0])
            s.insert(0, "loop", g["loop"].iloc[0]); s.insert(0, "pump_id", pid)
            s.insert(0, "run_id", run_id)
            if prof == "plant" and stride > 1:      # pengukuran manual di antara dua baris tersimpan dicatat di baris tersimpan berikutnya
                man = [c for c in sensors.MANUAL + sensors.MANUAL_NDE if c in s]
                s[man] = s[man].ffill(limit=stride - 1)
            if prof == "ideal": padat = s[RUL_SINYAL].iloc[::VIB_EVERY].reset_index(drop=True)
            bucket.append(s.iloc[::stride])
        # ---- fitur getaran dari gelombang sintetis (tiap 24 jam in-service) ----
        sel = g.iloc[::VIB_EVERY]
        stt = dict(b_pump=sel.gt_b_pump.values, b_motor=sel.gt_b_motor.values, loose=sel.gt_loose.values,
                   cav=sel.gt_cav.values, e=sel.gt_e.values, w=sel.gt_w.values, v0u=sel.gt_v0u.values)
        vf = vibration.feature_table(stt, rng)
        meta_v = pd.DataFrame(dict(run_id=run_id, pump_id=pid, loop=g["loop"].iloc[0], pump=g.pump.iloc[0],
                                   generation=gen, t_cal_h=sel.t_cal_h.values,
                                   plant_sampled=(np.arange(0, len(g), VIB_EVERY) % int(F.n_manual_every_h)) == 0,
                                   label_rul_op_h=sel.rul_op_h.values, label_event=sel.event.values))
        vibs.append(pd.concat([meta_v, vf], axis=1))
        utama.append(pd.concat([meta_v[["run_id", "pump_id", "loop", "pump", "generation", "t_cal_h"]], padat, vf[RUL_GETARAN],
                                sel[["rul_op_h", "event", "cause"]].reset_index(drop=True)], axis=1))
    labcols = ["pump_id", "generation", "t_cal_h", "op_h", "starts", "rul_op_h", "event", "cause"] \
        + [c for c in pumps.columns if c.startswith("gt_")]
    lab = pumps[labcols].iloc[::1].copy()
    lab.insert(0, "run_id", run_id)
    # sejajarkan indeks stride: simpan label hanya baris yang sama dengan sinyal
    lab = pd.concat([g.iloc[::stride] for _, g in lab.groupby(key, sort=False)])
    target = target_ml(pd.concat([g.iloc[::stride] for _, g in pumps.groupby(key, sort=False)]))
    target.insert(0, "run_id", run_id)
    plant.insert(0, "run_id", run_id)
    events.insert(0, "run_id", run_id)
    lives.insert(0, "run_id", run_id)
    # ---- transien terpilih ----
    snaps = pd.DataFrame(sim.snaps)
    tr_idx, tr_data = [], []
    if len(snaps):
        fail = snaps[snaps.why.str.startswith("gagal")]
        rest = snaps[~snaps.why.str.startswith("gagal")]
        pick = pd.concat([fail, rest.sample(n=min(len(rest), max(0, max_tr - len(fail))),
                                            random_state=seed % 2**31)])
        for k, (_, r) in enumerate(pick.iterrows()):
            spec = PRI if r["loop"] == "PRI" else SEC
            share = F.pri_hx_share if r["loop"] == "PRI" else None
            df = run_transient(spec, r["S"], r["kind"], hx_f=r["hx_f"], share=share,
                               t_end=70.0, seed=seed + k)
            tid = f"r{run_id}_{k:03d}"
            df.insert(0, "transient_id", tid)
            tr_data.append(df)
            tr_idx.append(dict(transient_id=tid, run_id=run_id, t_h=r["t_h"], pump=r["pump"],
                               loop=r["loop"], generation=r["generation"], kind=r["kind"],
                               why=r["why"], hx_f=round(r["hx_f"], 3),
                               **{f"gt_{a}": round(b, 4) for a, b in r["S"].items()}))
    return dict(plant=plant, ideal=pd.concat(ideal), plantsig=pd.concat(plantsig), lab=lab, target=target, utama=pd.concat(utama), vib=pd.concat(vibs),
                events=events, lives=lives, tr_idx=tr_idx, tr_data=tr_data)


BESAR = ("plant_log.csv.gz", "signals_ideal.csv.gz", "signals_plant.csv.gz", "labels_groundtruth.csv.gz",
         "vibration_features.csv.gz", "tabel_ml.csv.gz", "target_ml.csv.gz", "tabel_rul.csv.gz")
KUNCI = ["run_id", "pump_id", "generation", "t_cal_h"]


def folder_run(bag, run_id):
    return os.path.join(bag, f"run_{run_id:05d}")


def sidik_kode():
    """Sidik kode simulator, agar run dari versi berbeda tidak tercampur saat melanjutkan."""
    h, akar = hashlib.md5(), os.path.dirname(os.path.abspath(__file__))
    for f in [os.path.join(akar, "run_facility.py")] + sorted(glob.glob(os.path.join(akar, "rsg_sim", "*.py"))):
        h.update(open(f, encoding="utf-8").read().encode())          # mode teks: CRLF dan LF dianggap sama
    return h.hexdigest()


def simpan_run(job, bag, world):
    """Hitung satu run lalu simpan langsung ke disk. Folder diganti nama di akhir, jadi folder run yang ada pasti utuh."""
    r = one_run(job)
    akhir = folder_run(bag, job[0]); d = akhir + ".tmp"
    shutil.rmtree(d, ignore_errors=True); os.makedirs(os.path.join(d, "transients"))
    p = lambda n: os.path.join(d, n)
    r["plant"].round(4).to_csv(p("plant_log.csv.gz"), index=False)
    r["ideal"].to_csv(p("signals_ideal.csv.gz"), index=False)
    r["plantsig"].to_csv(p("signals_plant.csv.gz"), index=False)
    r["lab"].round(5).to_csv(p("labels_groundtruth.csv.gz"), index=False)
    r["vib"].to_csv(p("vibration_features.csv.gz"), index=False, float_format="%.7g")
    r["plantsig"].merge(r["lab"][KUNCI + ["rul_op_h", "event", "cause"]].round(5), on=KUNCI, how="left",
                        validate="one_to_one").to_csv(p("tabel_ml.csv.gz"), index=False)
    r["utama"].to_csv(p("tabel_rul.csv.gz"), index=False, float_format="%.8g")
    r["target"].to_csv(p("target_ml.csv.gz"), index=False)
    r["events"].to_csv(p("events.csv.gz"), index=False)
    r["lives"].assign(policy=job[3], world=world).round(2).to_csv(p("lives.csv.gz"), index=False)
    if r["tr_idx"]: pd.DataFrame(r["tr_idx"]).to_csv(p("transients_index.csv"), index=False)
    for df in r["tr_data"]:
        df.round(4).to_csv(p(os.path.join("transients", df.transient_id.iloc[0] + ".csv")), index=False)
    os.replace(d, akhir)
    return job[0]


def gabung_gz(dirs, nama, tujuan):
    """Gabung CSV per run secara mengalir (memori kecil); judul kolom hanya dari run pertama dan harus sama."""
    judul = None
    with gzip.open(tujuan, "wb", compresslevel=6) as out:
        for d in dirs:
            with gzip.open(os.path.join(d, nama), "rb") as f:
                h = f.readline()
                if judul is None: judul = h; out.write(h)
                elif h != judul: raise RuntimeError(f"kolom {nama} berbeda di {d}")
                shutil.copyfileobj(f, out, 1 << 20)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=4)
    ap.add_argument("--years", type=float, default=8.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--policy", default="mixed", choices=["cbm", "rtf", "mixed"])
    ap.add_argument("--rtf-fraction", type=float, default=0.75, help="porsi run run-to-failure pada policy mixed")
    ap.add_argument("--stride", type=int, default=8, help="simpan tiap n jam pada berkas sinyal")
    ap.add_argument("--max-transients", type=int, default=40)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default="dataset_coba")
    ap.add_argument("--run-id-offset", type=int, default=0, help="run_id pertama (agar dunia berbeda tidak bertabrakan)")
    ap.add_argument("--world", default="A", help="nama dunia asumsi")
    ap.add_argument("--override", default="", help='JSON parameter [ASM] yang diubah, mis. {"life_seal":"x0.8"}')
    a = ap.parse_args()
    ov = json.loads(a.override) if a.override else {}
    periksa_override(ov)
    ss = np.random.SeedSequence(a.seed)
    seeds = [int(c.generate_state(1)[0]) % 2**31 for c in ss.spawn(a.runs)]
    n_rtf = int(round(a.runs * a.rtf_fraction))
    pol = [(a.policy if a.policy != "mixed" else ("rtf" if i < n_rtf else "cbm")) for i in range(a.runs)]
    konfig = dict(version=VERSION, kode=sidik_kode(), world=a.world, overrides=ov, run_id_offset=a.run_id_offset, master_seed=a.seed,
                  run_seeds=seeds, policies=pol, years=a.years, stride_h=a.stride, max_transients=a.max_transients)
    bag = os.path.join(a.out, "_bagian"); os.makedirs(bag, exist_ok=True)
    kf = os.path.join(bag, "konfig.json")
    if os.path.exists(kf):
        if json.load(open(kf, encoding="utf-8")) != json.loads(json.dumps(konfig)):
            raise SystemExit(f"{a.out} berisi simulasi yang belum selesai dengan pengaturan atau kode berbeda. "
                             "Pakai nama lain, atau hapus folder itu bila tidak diperlukan.")
    else:
        with open(kf, "w", encoding="utf-8") as f: json.dump(konfig, f)
    jobs = [(a.run_id_offset + i, seeds[i], a.years, pol[i], a.stride, a.max_transients) for i in range(a.runs)]
    sisa_job = [j for j in jobs if not os.path.isdir(folder_run(bag, j[0]))]
    if len(sisa_job) < len(jobs):
        print(f"melanjutkan: {len(jobs) - len(sisa_job)} dari {len(jobs)} run sudah tersimpan", flush=True)
    t0 = time.time()
    if sisa_job:
        w = max(1, min(a.workers, len(sisa_job))); kel = lambda m: -(-m // w)      # run selesai per kelompok sebanyak pekerja
        ex = cf.ProcessPoolExecutor(max_workers=w)
        try:
            futs = [ex.submit(simpan_run, j, bag, a.world) for j in sisa_job]
            for n, f in enumerate(cf.as_completed(futs), 1):
                rid = f.result(); el = time.time() - t0
                sisa = max(0.0, el / kel(n) * kel(len(sisa_job)) - el)
                print(f"[{len(jobs) - len(sisa_job) + n}/{len(jobs)}] run {rid} selesai dan tersimpan | {el / 60:.1f} menit berlalu | "
                      f"sisa kira-kira {sisa / 60:.1f} menit", flush=True)
        except KeyboardInterrupt:
            for pr in list((ex._processes or {}).values()): pr.terminate()
            print("\ndihentikan; run yang sudah selesai tetap tersimpan", flush=True)
            os._exit(130)
        ex.shutdown()
    print("menggabungkan berkas...", flush=True)
    dirs = [folder_run(bag, j[0]) for j in jobs]
    for nama in BESAR: gabung_gz(dirs, nama, os.path.join(a.out, nama))
    baca = lambda n: pd.concat([d for d in (pd.read_csv(os.path.join(x, n)) for x in dirs) if len(d)] or
                               [pd.read_csv(os.path.join(dirs[0], n))], ignore_index=True)
    lives, events = baca("lives.csv.gz"), baca("events.csv.gz")
    lives.to_csv(os.path.join(a.out, "lives.csv.gz"), index=False)
    events.to_csv(os.path.join(a.out, "events.csv.gz"), index=False)
    ada = [os.path.join(x, "transients_index.csv") for x in dirs if os.path.exists(os.path.join(x, "transients_index.csv"))]
    if ada: pd.concat([pd.read_csv(x) for x in ada]).to_csv(os.path.join(a.out, "transients_index.csv"), index=False)
    os.makedirs(os.path.join(a.out, "transients"), exist_ok=True)
    for x in dirs:
        for f in os.listdir(os.path.join(x, "transients")):
            shutil.copy(os.path.join(x, "transients", f), os.path.join(a.out, "transients", f))
    meta = dict(konfig, params_secondary=dataclasses.asdict(P), facility=dataclasses.asdict(F),
                spec_sec=dataclasses.asdict(SEC), spec_pri=dataclasses.asdict(PRI),
                pustaka=dict(python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__),
                note="Data SINTETIS dari simulator fasilitas; bukan data operasi RSG-GAS.",
                sitasi=f"Rachman, W. F. (2026). Simulator Pompa Pendingin RSG-GAS (versi {VERSION}). ORCID 0009-0002-8913-8120")
    with open(os.path.join(a.out, "metadata.json"), "w", encoding="utf-8") as f:      # ditulis terakhir: penanda selesai
        json.dump(meta, f, indent=1, default=str)
    shutil.rmtree(bag, ignore_errors=True)
    print(f"selesai {(time.time() - t0) / 60:.1f} menit")
    print(lives.groupby(["policy", "loop"]).agg(umur_pompa=("pump", "count"), gagal=("event", "sum"),
          rata2_jam_operasi=("end_op_h", "mean")).round(0).to_string())
    print(events.groupby("type").size().rename("jumlah peristiwa").to_string())


if __name__ == "__main__":
    main()
