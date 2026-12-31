"""Mesin simulasi RSG-GAS: atur parameter di satu berkas, jalankan dari terminal.

  mesin parameter [kata]      daftar semua parameter + nilai + asal ([PUB]/[LIT]/[ASM])
  mesin baru NAMA             buat berkas pengaturan pengaturan/NAMA.json
  mesin cek NAMA              periksa pengaturan tanpa menjalankan
  mesin jalankan NAMA         jalankan simulasi; bila terputus, perintah yang sama melanjutkannya
  mesin kalibrasi NAMA        bandingkan hasil dengan angka publik RSG-GAS
  mesin tes                   periksa pemasangan (di bawah 1 menit)
"""
import dataclasses, json, os, re, subprocess, sys

AKAR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AKAR)
os.environ.pop("RSG_SIM_OVERRIDE", None)      # nilai bawaan harus murni di proses ini
for _s in (sys.stdout, sys.stderr): _s.reconfigure(encoding="utf-8", errors="replace")
from rsg_sim.params import P
from rsg_sim.spec import F, PRI, SEC
from rsg_sim.override import UMUR, nilai

ATUR, HASIL = os.path.join(AKAR, "pengaturan"), os.path.join(AKAR, "hasil_simulasi")
JALAN = {   # nama di berkas -> (argumen run_facility, nilai awal)
    "jumlah_run": ("--runs", 4), "tahun": ("--years", 8.0), "kebijakan": ("--policy", "mixed"),
    "porsi_rtf": ("--rtf-fraction", 0.75), "seed": ("--seed", 20270101), "pekerja_cpu": ("--workers", "otomatis"),
    "simpan_tiap_jam": ("--stride", 8), "transien_maks": ("--max-transients", 40), "run_id_awal": ("--run-id-offset", 0)}


# sisa model v0.1: diuji satu per satu, tidak mengubah keluaran mesin fasilitas -> ditolak agar tidak menyesatkan
MATI = {k: "" for k in ("n_rpm p_shaft_des rho_ref tower_derate elev_suction_m t_s_out_des t_p_cold_des t_wb_des tower_exp_load "
        "tower_exp_flow approach_min c0_mm dh_per_mm deta_per_mm shutdown_mw shut_days_range cbm_lead_weeks policy").split()}
MATI.update(motor_kw="SEC.motor_kw atau PRI.motor_kw", clean_interval_h="strainer_clean_h", clean_miss_prob="strainer_miss",
            hx_clean_interval_h="hx_clean_h", manual_every_steps="n_manual_every_h",
            shut_days_range="shut_days", cbm_lead_weeks="cbm_lead_days", policy="\"kebijakan\" di bagian jalankan")
MATI.update({"SEC.n_rpm": "", "PRI.n_rpm": "", "SEC.tag": "", "PRI.tag": "", "SEC.loop": "", "PRI.loop": ""})


def keterangan():
    out = {}
    for fn in ("params.py", "spec.py"):
        bagian = ""
        for ln in open(os.path.join(AKAR, "rsg_sim", fn), encoding="utf-8"):
            h = re.match(r"\s+# -+ (.*?) -+\s*$", ln)
            if h: bagian = h.group(1)
            m = re.match(r"\s+(\w+)\s*:\s*\w+\s*=\s*[^#]*(?:#\s*(.*))?$", ln)
            if m and not out.get(m.group(1)):
                k = (m.group(2) or "").strip()
                out[m.group(1)] = k if "[" in k or "[ASM]" not in bagian else (k + " [ASM]").strip()
    for sp in ("SEC", "PRI"): out.update({f"{sp}.{f.name}": "pompa sekunder" if sp == "SEC" else "pompa primer" for f in dataclasses.fields(SEC)})
    return out


def semua():
    d = dataclasses.asdict(P); d.update(dataclasses.asdict(F))   # nama kembar: mesin fasilitas membaca Facility
    for sp in (SEC, PRI): d.update({f"{sp.loop}.{k}": v for k, v in dataclasses.asdict(sp).items()})
    return d


def ram_gb():
    try:
        if os.name == "nt":
            import ctypes
            class M(ctypes.Structure):
                _fields_ = [("n", ctypes.c_ulong), ("beban", ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in "abcdefg"]
            m = M(); m.n = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.a / 2**30
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2**30
    except (OSError, ValueError, AttributeError): return 8.0


def pekerja_aman(n, tahun):
    """Separuh inti, dan sisakan 4 GB untuk sistem; terukur 1,6 GB per pekerja untuk 8 tahun."""
    return max(1, min(n, (os.cpu_count() or 2) // 2, int((ram_gb() - 4) / (0.2 * tahun + 0.1))))


def angka(v): return isinstance(v, (int, float)) and not isinstance(v, bool)


def salah_nilai(k, awal, v):
    if isinstance(awal, tuple):
        if not (isinstance(v, list) and len(v) == len(awal) and all(map(angka, v))): return f"{k} harus daftar {len(awal)} angka, mis. {list(awal)}"
        if k == "power_probs" and abs(sum(v) - 1) > 1e-6: return "power_probs harus berjumlah 1"
        return
    if not angka(awal): return f"{k} bukan angka, tidak bisa diubah di sini"
    try: x = nilai(awal, v)
    except (ValueError, TypeError): x = None
    if not angka(x): return f'nilai {k} = {v!r} harus angka, atau teks "x1.2" untuk mengalikan'
    if x < 0 <= awal: return f"{k} = {x} tidak boleh negatif"
    if re.match(r"life_|(SEC|PRI)\.life_", k) and x <= 0: return f"{k} harus lebih dari 0"


def jalur(nama):
    return nama if nama.endswith(".json") else os.path.join(ATUR, nama + ".json")


def muat(nama):
    p = jalur(nama)
    if not os.path.exists(p): sys.exit(f"Tidak ada berkas {p}. Buat dulu: mesin baru {nama}")
    try: c = json.load(open(p, encoding="utf-8-sig"))
    except json.JSONDecodeError as e: sys.exit(f"Berkas {p} salah tulis (baris {e.lineno}): {e.msg}")
    salah, d = [], semua()
    j = c.get("jalankan", {})
    salah += [f"pengaturan 'jalankan' tidak dikenal: {k}" for k in j if k not in JALAN]
    if j.get("kebijakan", "mixed") not in ("rtf", "cbm", "mixed"): salah.append("kebijakan harus rtf, cbm, atau mixed")
    for k, v in c.get("parameter", {}).items():
        if k not in d: salah.append(f"parameter tidak dikenal: {k} (lihat: mesin parameter)"); continue
        if k in MATI: salah.append(f"{k} tidak dipakai mesin ini" + (f"; pakai {MATI[k]}" if MATI[k] else "")); continue
        e = salah_nilai(k, d[k], v)
        if e: salah.append(e)
    if j.get("pekerja_cpu", "otomatis") == "otomatis": j["pekerja_cpu"] = pekerja_aman(*[int(j.get(k, v)) if angka(j.get(k, v)) else 1 for k, v in (("jumlah_run", 4), ("tahun", 8))])
    for k in ("jumlah_run", "pekerja_cpu", "simpan_tiap_jam", "seed", "run_id_awal", "transien_maks"):
        if k in j and type(j[k]) is not int: salah.append(f"{k} harus bilangan bulat")
    if angka(j.get("porsi_rtf", 0)) and not 0 <= j.get("porsi_rtf", 0) <= 1: salah.append("porsi_rtf harus 0 sampai 1")
    for k in ("jumlah_run", "pekerja_cpu", "tahun", "simpan_tiap_jam"):
        if k in j and not (angka(j[k]) and j[k] > 0): salah.append(f"{k} harus angka lebih dari 0")
    if salah: sys.exit("Pengaturan belum benar:\n  - " + "\n  - ".join(salah))
    return c, j, c.get("parameter", {})


def tampil(nama):
    c, j, par = muat(nama); d = semua(); ket = keterangan()
    print(f"Pengaturan: {jalur(nama)}")
    for k, (_, v0) in JALAN.items(): print(f"  {k:16} {j.get(k, v0)}")
    print(f"Parameter yang diubah: {len(par) or 'tidak ada (nilai bawaan)'}")
    for k, v in par.items():
        print(f"  {k:22} {d[k]} -> {nilai(d[k], v)}   {ket.get(k, '')}")
        if k in UMUR: print(f"  {'':22} (primer: {d['PRI.' + UMUR[k]]} -> {nilai(d['PRI.' + UMUR[k]], v)})")
        if "[PUB" in ket.get(k, ""): print("     PERHATIAN: parameter ini dari sumber publik RSG-GAS, bukan asumsi")
    n, w = j.get("jumlah_run", 4), j["pekerja_cpu"]
    mnt = -(-n // min(n, w)) * j.get("tahun", 8.0) / 60
    print(f"Perkiraan lama: {max(1, round(mnt * 10))} sampai {max(1, round(mnt * 20)) + 1} menit di laptop 8 inti; ruang disk sekitar {max(1, round(n * j.get('tahun', 8.0) * 3.5))} MB")
    return j, par


def tes(catat=False):
    """Jalankan satu simulasi kecil dan bandingkan ringkasannya dengan nilai acuan yang dikirim bersama kode."""
    import time
    import run_facility as R
    print("Menjalankan simulasi kecil...", flush=True); t0 = time.time()
    r = R.one_run((0, 12345, 0.25, "cbm", 8, 4)); dt = time.time() - t0
    kini = {f"{n}.{c}": float(v) for n in ("plant", "plantsig", "ideal", "lab", "target", "utama", "vib")
            for c, v in r[n].select_dtypes("number").mean().dropna().items()}
    kini.update({f"baris.{n}": len(r[n]) for n in ("plant", "plantsig", "ideal", "lab", "target", "utama", "vib", "events", "lives")})
    f = os.path.join(AKAR, "acuan_tes.json")
    if catat: json.dump(kini, open(f, "w", encoding="utf-8"), indent=1); print("acuan ditulis"); return
    acuan = json.load(open(f, encoding="utf-8"))
    beda = [k for k in sorted(set(acuan) | set(kini)) if k not in acuan or k not in kini or
            abs(kini[k] - acuan[k]) > 1e-6 * max(1.0, abs(acuan[k]))]
    if beda: sys.exit(f"BEDA pada {len(beda)} dari {len(acuan)} nilai, mis. " + ", ".join(beda[:5]) + "\nPeriksa versi pustaka atau perubahan kode.")
    print(f"PEMASANGAN BENAR: {len(acuan)} nilai cocok dengan acuan ({dt:.0f} detik).")


def main():
    a = sys.argv[1:]
    if a[:1] == ["tes"]: return tes("--catat" in a)
    if not a or a[0] not in ("parameter", "baru", "cek", "jalankan", "kalibrasi") or (a[0] != "parameter" and len(a) < 2):
        sys.exit(__doc__)
    if a[0] == "parameter":
        cari = a[1].lower() if len(a) > 1 else ""; ket = keterangan()
        for k, v in semua().items():
            if k not in MATI and (angka(v) or isinstance(v, tuple)) and cari in (k + " " + ket.get(k, "")).lower(): print(f"{k:24} {str(v):12} {ket.get(k, '')}")
        return
    nama = a[1]
    if not re.fullmatch(r"[\w-]+", os.path.splitext(os.path.basename(nama))[0]): sys.exit("NAMA hanya boleh huruf, angka, - dan _")
    if a[0] == "kalibrasi":
        out = os.path.join(HASIL, nama); m = os.path.join(out, "metadata.json")
        if not os.path.exists(m): sys.exit(f"Belum ada hasil selesai di {out}")
        env = dict(os.environ, RSG_SIM_OVERRIDE=json.dumps(json.load(open(m, encoding="utf-8"))["overrides"]))
        sys.exit(subprocess.run([sys.executable, "calibrate2.py", out, os.path.join(out, "KALIBRASI.md")], cwd=AKAR, env=env).returncode)
    if a[0] == "baru":
        p = jalur(nama); os.makedirs(ATUR, exist_ok=True)
        if os.path.exists(p): sys.exit(f"{p} sudah ada; tidak ditimpa")
        json.dump({"catatan": "Tulis sumber informasi parameter di sini",
                   "jalankan": {k: v for k, (_, v) in JALAN.items()}, "parameter": {}},
                  open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print(f"Dibuat: {p}\nIsi bagian \"parameter\", lalu: mesin cek {nama}"); return
    j, par = tampil(nama)
    if a[0] == "cek": print("Pengaturan benar."); return
    judul = os.path.splitext(os.path.basename(jalur(nama)))[0]; out = os.path.join(HASIL, judul)
    if os.path.exists(os.path.join(out, "metadata.json")): sys.exit(f"{out} sudah ada; pakai nama lain atau pindahkan dulu (hasil lama tidak ditimpa)")
    cmd = [sys.executable, "run_facility.py", "--world", judul, "--out", out, "--override", json.dumps(par)]
    for k, (arg, v0) in JALAN.items(): cmd += [arg, str(j.get(k, v0))]
    print("\nMenjalankan simulasi (Ctrl+C untuk berhenti)...", flush=True)
    try: kode = subprocess.run(cmd, cwd=AKAR).returncode
    except KeyboardInterrupt: sys.exit("Dihentikan. Untuk melanjutkan, jalankan perintah yang sama lagi")
    if kode == 130: sys.exit("Untuk melanjutkan, jalankan perintah yang sama lagi")
    if kode: sys.exit("Simulasi gagal; lihat pesan di atas. Run yang sudah selesai tetap tersimpan")
    print("\nSebaran umur (Weibull):", flush=True)
    subprocess.run([sys.executable, "weibull_umur.py", out], cwd=AKAR)
    print(f"\nSelesai. Data: {out}")


if __name__ == "__main__":
    main()
