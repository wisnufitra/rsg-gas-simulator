"""Ukur sebaran umur pompa pada sebuah dataset: CV, bentuk Weibull (beta) dan skala (eta) dengan data tersensor.

Pemakaian: python weibull_umur.py <folder_dataset_atau_lives.csv> [...]
Pembanding lapangan (lihat catatan di SPEC_v0.4.md): beta seal pompa proses ~0,8-1,4; MTBF pompa proses 1,5-10 tahun.
"""
import sys, os
import numpy as np, pandas as pd
from scipy.optimize import minimize


def weibull_mle(t, event):
    t = np.asarray(t, float); d = np.asarray(event, float)
    def nll(p):
        b, e = np.exp(p)
        z = (t / e) ** b
        return -(d * (np.log(b) - np.log(e) + (b - 1) * (np.log(t) - np.log(e))) - z).sum()
    r = minimize(nll, [np.log(2.0), np.log(t.mean())], method="Nelder-Mead")
    return np.exp(r.x)


def report(lives, label):
    l = lives[lives.end_op_h > 0]
    print(f"== {label}: {len(l)} umur, {int(l.event.sum())} gagal")
    for name, g in [("semua", l)] + [(k, g) for k, g in l.groupby("loop")]:
        f = g[g.event == 1].end_op_h
        if len(f) < 5:
            print(f"  {name:6s} baru {len(f)} kegagalan; perlu minimal 5 untuk Weibull (tambah jumlah_run atau tahun)")
            continue
        b, e = weibull_mle(g.end_op_h, g.event)
        print(f"  {name:6s} Weibull beta={b:.2f} eta={e:,.0f} jam | gagal: n={len(f)} rata2={f.mean():,.0f} CV={f.std()/f.mean():.2f} "
              f"min={f.min():,.0f} p10={f.quantile(.1):,.0f} p90={f.quantile(.9):,.0f}")
    f = l[l.event == 1]
    if len(f):
        print("  per penyebab:", {c: (len(g), int(g.end_op_h.mean())) for c, g in f.groupby("cause")})


if __name__ == "__main__":
    for a in sys.argv[1:]:
        p = a if a.endswith(".csv") or a.endswith(".gz") else os.path.join(a, "lives.csv.gz")
        report(pd.read_csv(p), a)
