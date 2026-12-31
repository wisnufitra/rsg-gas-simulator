"""Override parameter, diterapkan SEKALI saat rsg_sim dimuat (lewat variabel lingkungan RSG_SIM_OVERRIDE, JSON).

Harus terjadi saat impor: SEC dan konstanta physics.py diturunkan dari P ketika modul dimuat, sehingga
mengubah P sesudahnya tidak sampai ke pompa. Proses pekerja mewarisi variabel lingkungan yang sama.
  "nama": 1.5       ganti nilai        "nama": "x1.5"   kalikan nilai bawaan
  "PRI.life_seal"   hanya pompa primer "SEC.life_seal"  hanya pompa sekunder
Nama polos berlaku di Params dan Facility bila ada di keduanya; umur komponen (life_*) berlaku untuk primer DAN sekunder.
"""
import dataclasses, json, os

UMUR = {"life_bearing_pump": "life_bp", "life_bearing_motor": "life_bm", "life_wear_ring": "life_wr",
        "life_seal": "life_seal", "life_erosion": "life_er"}


def baca():
    return json.loads(os.environ.get("RSG_SIM_OVERRIDE") or "{}")


def nilai(awal, v):
    if isinstance(v, str):
        if not v.startswith("x"): raise ValueError(f"nilai override harus angka atau 'x1.2': {v!r}")
        v = awal * float(v[1:])
    if isinstance(awal, int) and not isinstance(awal, bool): v = int(round(v))
    return tuple(v) if isinstance(awal, tuple) else v


def terapkan(obj):
    """Params / Facility: kunci polos yang namanya ada di objek."""
    return dataclasses.replace(obj, **{k: nilai(getattr(obj, k), v) for k, v in baca().items() if hasattr(obj, k)})


def terapkan_pompa(spec, umur_polos):
    """PumpSpec. umur_polos=True bila umur spec ditulis sendiri (primer), tidak diturunkan dari Params."""
    ov, ganti = baca(), {}
    if umur_polos:
        ganti = {f: nilai(getattr(spec, f), ov[k]) for k, f in UMUR.items() if k in ov}
    spec = dataclasses.replace(spec, **ganti)
    ganti = {}
    for k, v in ov.items():
        if k.startswith(spec.loop + "."):
            f = UMUR.get(k[4:], k[4:]); ganti[f] = nilai(getattr(spec, f), v)
    return dataclasses.replace(spec, **ganti)
