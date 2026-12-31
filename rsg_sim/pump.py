"""Unit pompa generik (primer JE01 / sekunder PA) dengan keadaan degradasi tersembunyi."""
import math
import numpy as np
from .params import P
from . import physics as ph

CAUSES = ["bearing_pompa", "bearing_motor", "seal_bocor", "head_turun", "getaran_trip"]


class PumpUnit:
    def __init__(self, spec, name, rng):
        self.spec, self.name, self.rng = spec, name, rng
        self.H0 = spec.h_des * spec.shutoff
        self.a = (self.H0 - spec.h_des) / spec.q_des**2
        self.k0 = (spec.h_des - spec.h_static) / spec.q_des**2
        self.generation = 0
        self.renew(first=True)

    # ---------- siklus hidup ----------
    def renew(self, first=False):
        rng = self.rng
        fr = lambda: math.exp(rng.normal(-0.5 * P.sigma_frailty**2, P.sigma_frailty))
        self.fr = dict(bp=fr(), bm=fr(), seal=fr(), wr=fr(), er=fr())
        self.v0u = P.v0 * math.exp(rng.normal(0, P.v0_sigma))
        self.S = dict(b_pump=0.0, b_motor=0.0, w=0.0, e=0.0, s=0.0, loose=0.0)
        self.loose_on = None
        self.op_h = 0.0
        self.starts = 0
        self.alarm_due = None        # jam kalender saat penggantian terjadwal
        self.alarm_seen = False
        if not first:
            self.generation += 1

    # ---------- fisika ----------
    @property
    def head_loss(self):
        return 0.15 * self.S["w"] + P.dh_erosion * self.S["e"]

    def flow(self, hx_f, cav=0.0, share=None):
        sp = self.spec
        share = P.hx_share if share is None else share
        k = self.k0 * (1 + share * P.hx_dp_gain * hx_f)
        h0 = self.H0 * (1 - self.head_loss - P.dh_cav * cav)
        q = math.sqrt(max(h0 - sp.h_static, 1.0) / (self.a + k))
        h = h0 - self.a * q * q
        return q, h, k

    def efficiency(self, q):
        x = q / self.spec.q_des - 1.0
        f = 1 - 0.0863 * self.S["w"] - 0.10 * self.S["e"]
        return max(0.2, self.spec.eta_des * (1 - P.eta_flat * x * x) * f)

    def npshr(self, q):
        return self.spec.npshr_des * (q / self.spec.q_des) ** 2 * (1 + 0.5 * self.S["e"] + 0.4 * self.S["w"])

    def cavitation(self, npsha, npshr):
        thr = self.spec.cav_thr
        m = npsha - npshr
        return min(1.0, max(0.0, (thr - m) / (thr + 1.0))), m

    def power(self, q, h, t_water, cav):
        rho = ph.rho_water(t_water)
        p_hyd = rho * P.g * (q / 3600.0) * h / 1000.0
        p_sh = p_hyd / self.efficiency(q) + P.fric_kw * (self.S["b_pump"] + self.S["b_motor"]) + 2.0 * cav
        p_el = p_sh / P.motor_eff
        i = p_el * 1000.0 / (math.sqrt(3) * P.motor_v * P.motor_pf)
        return p_hyd, p_sh, p_el, i

    # ---------- sinyal kondisi ----------
    def condition_signals(self, t_db, cav):
        S, sp = self.S, self.spec
        vp = math.sqrt(self.v0u**2 + (P.v_brg_gain * S["b_pump"] ** P.v_brg_exp) ** 2
                       + (2.2 * cav) ** 2 + (0.5 * P.v_loose * S["loose"]) ** 2)
        vm = math.sqrt((0.9 * self.v0u) ** 2 + (0.8 * P.v_brg_gain * S["b_motor"] ** P.v_brg_exp) ** 2
                       + (P.v_loose * S["loose"]) ** 2)
        crest = 3.0 + 3.5 * S["b_pump"] ** 2 + 0.6 * S["loose"]
        kurt = 3.0 + 7.0 * S["b_pump"] ** 2 + 1.5 * S["loose"] + 1.2 * cav
        tbp = t_db + 2.0 + P.dT_brg * S["b_pump"] ** 1.5
        tbm = t_db + 3.5 + 0.85 * P.dT_brg * S["b_motor"] ** 1.5
        leak = 2.0 + (P.seal_leak_fail - 2.0) * S["s"] ** 2
        return dict(v_pump=vp, v_motor=vm, crest=crest, kurt=kurt, t_brg_pump=tbp,
                    t_brg_motor=tbm, seal_leak_lph=leak)

    def failure_cause(self, cs):
        S = self.S
        if S["b_pump"] >= 1.0: return CAUSES[0]
        if S["b_motor"] >= 1.0: return CAUSES[1]
        if cs["seal_leak_lph"] >= P.seal_leak_fail: return CAUSES[2]
        if 1 - self.head_loss <= P.fh_fail: return CAUSES[3]
        if cs["v_pump"] >= P.v_fail or cs["v_motor"] >= P.v_fail: return CAUSES[4]
        return None

    # ---------- degradasi ----------
    def _g(self, m):
        if m <= 0:
            return 0.0
        return self.rng.gamma(m / P.gamma_theta, P.gamma_theta)

    def start(self):
        S, fr = self.S, self.fr
        self.starts += 1
        S["b_pump"] += P.start_shock_bearing * fr["bp"]
        S["b_motor"] += P.start_shock_bearing * fr["bm"]
        S["s"] += P.start_shock_seal * fr["seal"]

    def degrade(self, dt, cav, t_db):
        S, fr, sp = self.S, self.fr, self.spec
        accel_T = 1.0 + 0.02 * (t_db - 30.0)
        la = 1.0 + 0.4 * S["loose"]
        S["b_pump"] += self._g(dt / sp.life_bp * fr["bp"] * accel_T * la * (1 + 0.5 * cav))
        S["b_motor"] += self._g(dt / sp.life_bm * fr["bm"] * accel_T * la)
        S["s"] += self._g(dt / sp.life_seal * fr["seal"] * (1 + 1.5 * S["b_pump"] ** 2) * (1 + 2.0 * cav))
        S["w"] += self._g(dt / sp.life_wr * fr["wr"] * (1 + 2.0 * S["b_pump"] ** 2) * (1 + 3.0 * cav))
        S["e"] += self._g(dt / sp.life_er * fr["er"] * (1 + 8.0 * cav))
        if self.loose_on is None and self.rng.random() < P.loose_rate * dt:
            self.loose_on = self.op_h
        if self.loose_on is not None:
            S["loose"] = min(1.0, (self.op_h - self.loose_on) / 300.0 + 0.1)
        self.op_h += dt
