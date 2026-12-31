"""Mesin fasilitas v0.2: loop primer + kolam + HX + loop sekunder + menara, 6 pompa.

Termal dinamis (langkah 15 menit, integrasi eksponensial), hidrolika kuasi-tunak per jalur,
degradasi per jam. Peristiwa: rotasi pompa, kegagalan, standby otomatis, scram, perbaikan, CBM.
Transien cepat (start/trip) ada di transient.py.
"""
import math
import numpy as np
import pandas as pd
from .params import P
from .spec import SEC, PRI, F
from . import physics as ph
from .pump import PumpUnit
from . import channels

CP = P.cp


def decay_fraction(t_s, t_op_s=1.2e6):
    """Panas peluruhan relatif (Way-Wigner)."""
    t_s = max(t_s, 10.0)
    return max(0.0, 0.066 * (t_s ** -0.2 - (t_s + t_op_s) ** -0.2))


class FacilitySim:
    def __init__(self, seed, years=10.0, policy=None):
        self.rng = np.random.default_rng(seed)
        r = self.rng
        self.seed, self.years = seed, years
        self.policy = policy or F.policy
        self.pumps = ([PumpUnit(PRI, f"JE01AP0{i+1}", r) for i in range(3)]
                      + [PumpUnit(SEC, f"PA0{i+1}AP01", r) for i in range(3)])
        self.status = ["ok"] * 6              # ok | repair
        self.repair_end = [0.0] * 6
        self.x = [0.0] * 6                    # strainer (hanya pompa sekunder dipakai)
        self.clog_fr = [math.exp(r.normal(-0.045, 0.3)) for _ in range(6)]
        self.line = {"PRI": [], "SEC": []}    # indeks pompa yang sedang jalan
        self.last_manual = [0.0] * 6
        self.life_start = [0.0] * 6
        # termal
        self.T_pool = 30.0
        self.T_hot_prev = 33.0
        self.T_si = [30.0, 30.0]
        self.f_s = [float(r.uniform(0.0, 0.3)) for _ in range(2)]
        self.f_p = [float(r.uniform(0.0, 0.15)) for _ in range(2)]
        self.tower_age = [0.0, 0.0]
        self.last_hx_clean = [float(r.uniform(0, F.hx_clean_h)) * -1.0 for _ in range(2)]
        self.ar = 0.0
        # reaktor
        self.mode = "OFF"
        self.power_level = 15.0
        self.mode_t0 = 0.0
        self.next_start = 0.0
        self.op_end = 0.0
        self.decay_end = 0.0
        self.t_shut = 0.0
        self.plant_op_h = 0.0
        self.last_clean_plant = 0.0
        # keluaran
        self.plant_rows, self.pump_rows, self.events, self.lives = [], [], [], []
        self.snaps = []                       # snapshot keadaan pompa saat start/trip (untuk transien)
        self.t = 0.0

    # ---------------------------------------------------------------- util
    def ev(self, typ, pid=None, detail=""):
        self.events.append(dict(t_h=round(self.t, 2), type=typ,
                                pump=None if pid is None else self.pumps[pid].name, detail=detail))

    def snap(self, pid, kind, why=""):
        p = self.pumps[pid]
        j = 0
        hx_f = self.f_s[j] if p.spec.loop == "SEC" else self.f_p[j]
        self.snaps.append(dict(t_h=round(self.t, 2), pump_id=pid, pump=p.name, loop=p.spec.loop,
                               generation=p.generation, kind=kind, why=why, hx_f=hx_f, S=dict(p.S)))

    def avail(self, loop):
        ids = range(0, 3) if loop == "PRI" else range(3, 6)
        return [i for i in ids if self.status[i] == "ok"]

    def start_pump(self, pid):
        p = self.pumps[pid]
        p.start()
        self.snap(pid, "start")
        self.line[p.spec.loop].append(pid)
        self.last_manual[pid] = self.t - self.rng.uniform(0, F.n_manual_every_h)

    # ---------------------------------------------------------------- siklus reaktor
    def try_start_cycle(self):
        for loop in ("PRI", "SEC"):
            if len(self.avail(loop)) < 2:
                self.next_start = self.t + 24.0
                return
        self.line = {"PRI": [], "SEC": []}
        for loop in ("PRI", "SEC"):
            ids = self.avail(loop)
            pick = list(self.rng.choice(ids, size=2, replace=False))
            for pid in pick:
                self.start_pump(int(pid))
        self.power_level = float(self.rng.choice(F.power_levels, p=F.power_probs))
        self.mode, self.mode_t0 = "OP", self.t
        self.op_end = self.t + max(72.0, self.rng.normal(F.op_days, 1.5) * 24)
        self.ev("REAKTOR_START", None, f"{self.power_level} MW")

    def corrective_after_lowflow(self, cand):
        """Tanggapan operator setelah scram aliran primer rendah (v0.4): periksa penyebab, jangan start ulang tanpa tindakan.
        Pompa primer yang paling aus diganti bila head hilang >= ambang (kegagalan fungsional: cause head_turun);
        selain itu penukar panas dibersihkan. Tanpa ini reaktor start-scram berulang ratusan kali per run (tidak realistis)."""
        hl = {pid: self.pumps[pid].head_loss for pid in cand if self.status[pid] == "ok"}
        if hl:
            w = max(hl, key=hl.get)
            if hl[w] >= F.lowflow_replace_hl:
                self.handle_failure(w, "head_turun")
                return
        for j in range(2):
            self.f_s[j] *= 0.15; self.f_p[j] *= 0.15
            self.last_hx_clean[j] = self.t
        self.ev("HX_BERSIH_KOREKTIF", None, "pembersihan setelah scram aliran rendah")

    def to_decay(self, reason, scram=False):
        cand = list(self.line["PRI"])
        self.mode, self.t_shut = "DECAY", self.t
        self.decay_end = self.t + F.decay_pump_run_h
        for loop in ("PRI", "SEC"):
            for pid in self.line[loop][1:]:
                self.snap(pid, "trip", reason)
            self.line[loop] = self.line[loop][:1]
        delay = (self.rng.uniform(*F.restart_after_scram_h) if scram
                 else self.rng.uniform(*F.shut_days) * 24)
        self.next_start = self.t + delay
        self.ev("SCRAM" if scram else "REAKTOR_PADAM", None, reason)
        if scram and reason.startswith("aliran primer rendah"):
            self.corrective_after_lowflow(cand)

    def to_off(self):
        for loop in ("PRI", "SEC"):
            for pid in self.line[loop]:
                self.snap(pid, "trip", "pompa berhenti setelah decay")
        self.line = {"PRI": [], "SEC": []}
        self.mode = "OFF"

    # ---------------------------------------------------------------- kegagalan & pemeliharaan
    def handle_failure(self, pid, cause):
        p = self.pumps[pid]
        loop = p.spec.loop
        self.ev("PUMP_GAGAL", pid, cause)
        self.snap(pid, "trip", "gagal:" + cause)
        self.close_life(pid, event=1, cause=cause)
        self.status[pid] = "repair"
        self.repair_end[pid] = self.t + self.rng.uniform(*F.repair_days) * 24
        if pid in self.line[loop]:
            self.line[loop].remove(pid)
        if self.mode == "OP":
            standby = [i for i in self.avail(loop) if i not in self.line[loop]]
            if standby and self.rng.random() > F.p_standby_fail:
                sp = int(self.rng.choice(standby))
                self.start_pump(sp)
                self.ev("STANDBY_START", sp, f"gantikan {p.name}")
            else:
                self.to_decay(f"pompa {p.name} gagal ({cause}), standby tidak tersedia/gagal", scram=True)

    def close_life(self, pid, event, cause):
        p = self.pumps[pid]
        self.lives.append(dict(pump_id=pid, pump=p.name, loop=p.spec.loop, generation=p.generation,
                               t_start_h=self.life_start[pid], t_end_h=self.t,
                               end_op_h=p.op_h, event=event, cause=cause, starts=p.starts))

    def check_cbm(self, pid, cs, head_loss):
        p = self.pumps[pid]
        if self.policy != "cbm" or p.alarm_due is not None:
            return
        if self.t - self.last_manual[pid] < F.n_manual_every_h:
            return
        self.last_manual[pid] = self.t
        r = self.rng
        v = max(cs["v_pump"], cs["v_motor"]) * math.exp(r.normal(0, 0.08))
        tb = max(cs["t_brg_pump"], cs["t_brg_motor"]) + r.normal(0, 0.3)
        lk = cs["seal_leak_lph"] * math.exp(r.normal(0, 0.1))
        bad = v >= P.v_alert or tb >= P.t_brg_alert or lk >= P.seal_leak_alert \
            or (1 - head_loss) <= P.fh_alert
        if bad and r.random() < F.cbm_detect_prob:
            p.alarm_due = self.t + r.uniform(*F.cbm_lead_days) * 24
            self.ev("ALARM_CBM", pid, f"v={v:.2f} Tb={tb:.1f} leak={lk:.0f}")

    def maintenance(self):
        for pid, p in enumerate(self.pumps):
            if self.status[pid] == "repair" and self.t >= self.repair_end[pid]:
                p.renew()
                self.status[pid] = "ok"
                self.x[pid] = 0.0
                self.life_start[pid] = self.t
                self.last_manual[pid] = self.t
                self.ev("PUMP_KEMBALI", pid, "perbaikan selesai (komponen baru)")
            elif (p.alarm_due is not None and self.t >= p.alarm_due and self.status[pid] == "ok"
                  and pid not in self.line[p.spec.loop] and self.mode != "OP"):
                self.close_life(pid, event=0, cause="diganti_preventif")
                p.renew()
                self.x[pid] = 0.0
                self.life_start[pid] = self.t
                self.last_manual[pid] = self.t
                self.ev("PM_GANTI", pid, "penggantian preventif berbasis kondisi")

    # ---------------------------------------------------------------- satu langkah
    def step(self, hour_tick):
        dt = F.dt_h
        t = self.t
        r = self.rng
        # cuaca
        phi = 0.97 ** (dt / 6.0)
        self.ar = phi * self.ar + r.normal(0, F.wb_ar_sd * math.sqrt(1 - phi * phi))
        t_wb = (F.wb_mean + F.wb_season * math.sin(2 * math.pi * (t / 8766 - 0.08))
                + F.wb_diurnal * math.sin(2 * math.pi * ((t % 24) - 9) / 24) + self.ar)
        t_db = t_wb + F.db_minus_wb + 1.2 * math.sin(2 * math.pi * ((t % 24) - 9) / 24)
        # fouling & menara (kalender)
        for j in range(2):
            self.f_s[j] += (P.hx_f_inf - self.f_s[j]) * dt / P.hx_tau_h
            self.f_p[j] += (F.primary_hx_f_inf - self.f_p[j]) * dt / P.hx_tau_h
            self.tower_age[j] += P.tower_aging_per_year * dt / 8766.0
            if t - self.last_hx_clean[j] >= F.hx_clean_h:
                self.f_s[j] *= 0.15; self.f_p[j] *= 0.15
                self.last_hx_clean[j] = t
        # daya reaktor
        power = 0.0
        if self.mode == "OP":
            power = self.power_level * (1 + r.normal(0, 0.012))
        elif self.mode == "DECAY":
            power = self.power_level * decay_fraction((t - self.t_shut) * 3600.0)
        q_core = power * 1000.0

        pri, sec = self.line["PRI"], self.line["SEC"]
        rec = None
        if not pri or not sec:
            # tanpa sirkulasi: relaksasi pasif
            ua_loss = F.pool_ua_kw_k + 20.0 + 1.0
            tau = F.m_pool_t * 1000 * CP / ua_loss / 3600.0
            self.T_pool = F.t_room + q_core / ua_loss + (self.T_pool - F.t_room - q_core / ua_loss) * math.exp(-dt / tau)
            for j in range(2):
                self.T_si[j] = t_wb + 1.5 + (self.T_si[j] - t_wb - 1.5) * math.exp(-dt / 12.0)
            self.T_hot_prev = self.T_pool
        else:
            rec = self.run_thermal(dt, t_wb, t_db, q_core, pri, sec)

        # ---- keadaan degradasi tiap jam (pompa yang jalan) ----
        if rec is not None and hour_tick:
            self.hourly(rec, t_wb, t_db, power)
        if self.mode == "OP" or self.mode == "DECAY":
            self.plant_op_h += dt if self.mode == "OP" else 0.0
            for pid in range(3, 6):                    # strainer tumbuh bila ada sirkulasi sekunder
                if self.line["SEC"]:
                    self.x[pid] = min(1.0, self.x[pid] + dt / (P.clog_hours_full * self.clog_fr[pid])
                                      * (1 + 0.5 * r.random()))
            if self.plant_op_h - self.last_clean_plant >= F.strainer_clean_h:
                self.last_clean_plant = self.plant_op_h
                for pid in range(3, 6):
                    if r.random() > F.strainer_miss:
                        self.x[pid] = 0.0
        if rec is not None and hour_tick:
            plant = dict(t_h=round(t, 2), mode=self.mode, power_mw=round(power, 3), t_wb=t_wb, t_db=t_db, **rec["plant"])
            self.plant_rows.append(plant)
        self._cached = (t_wb, t_db)

    # ---------------------------------------------------------------- termal-hidrolik
    def run_thermal(self, dt, t_wb, t_db, q_core, pri, sec):
        P_, S_ = pri, sec
        rho_p = ph.rho_water(self.T_hot_prev)
        # ---- aliran primer ----
        qp = {}
        for pid in P_:
            qp[pid] = self.pumps[pid].flow(self.f_p[P_.index(pid)], 0.0, F.pri_hx_share)[0]
        qtot = sum(qp.values())
        npsha = (F.npsha_c_head - F.npsha_k_loss * (qtot / F.q_ref_pri_tot) ** 2
                 - ph.p_vap_bar(self.T_hot_prev) * 1e5 / (rho_p * P.g) + F.npsha_offset)
        cav_p = {}
        hp = {}
        for i, pid in enumerate(P_):
            pu = self.pumps[pid]
            cav, mrg = pu.cavitation(npsha, pu.npshr(qp[pid]))
            cav_p[pid] = cav
            q_, h_, k_ = pu.flow(self.f_p[i], cav, F.pri_hx_share)
            qp[pid], hp[pid] = q_, h_
        qtot = sum(qp.values())
        m_p = {pid: qp[pid] * rho_p / 3600.0 for pid in P_}
        m_ptot = sum(m_p.values())
        d_tc = q_core / (m_ptot * CP) if m_ptot > 0 else 0.0
        # ---- aliran sekunder ----
        qs, hs, cav_s, nps = {}, {}, {}, {}
        for j, pid in enumerate(S_):
            pu = self.pumps[pid]
            psuc = P.p_suc_des - P.clog_dp * self.x[pid] ** 2
            q_, h_, k_ = pu.flow(self.f_s[j])
            npa = (psuc + P.p_atm_bar - ph.p_vap_bar(self.T_si[j])) * 1e5 / (ph.rho_water(self.T_si[j]) * P.g)
            cav, mrg = pu.cavitation(npa, pu.npshr(q_))
            if cav > 0:
                q_, h_, k_ = pu.flow(self.f_s[j], cav)
            qs[pid], hs[pid], cav_s[pid] = q_, h_, cav
            nps[pid] = (psuc, npa, pu.npshr(q_))
        m_s = {pid: qs[pid] * ph.rho_water(35.0) / 3600.0 for pid in S_}
        # ---- HX per jalur (jalur i: primer P_[i] <-> sekunder S_[i]) ----
        g_list, tsi_list, ua_data = [], [], []
        for i in range(min(len(P_), len(S_))):
            cpp, cs = m_p[P_[i]] * CP, m_s[S_[i]] * CP
            cmin, cmax = min(cpp, cs), max(cpp, cs)
            ua = ph.UA_DES * P.ua_clean_ratio * (1 - P.hx_ua_foul * self.f_s[i] - 0.2 * self.f_p[i])
            eps = ph._eps_ntu(ua / cmin, cmin / cmax)
            g_list.append(eps * cmin)
            tsi_list.append(self.T_si[i])
        ua_loss = F.pool_ua_kw_k
        gsum = sum(g_list)
        num = q_core + ua_loss * F.t_room - sum(g * (d_tc - ts) for g, ts in zip(g_list, tsi_list))
        t_eq = num / (gsum + ua_loss)
        tau = F.m_pool_t * 1000 * CP / (gsum + ua_loss) / 3600.0
        self.T_pool = t_eq + (self.T_pool - t_eq) * math.exp(-dt / tau)
        t_hot = self.T_pool + d_tc
        self.T_hot_prev = t_hot
        # ---- menara & keluaran HX ----
        q_hx, t_so, t_pc = [0.0, 0.0], [self.T_si[0], self.T_si[1]], [self.T_pool, self.T_pool]
        for i, g in enumerate(g_list):
            qh = g * (t_hot - self.T_si[i])
            q_hx[i] = qh
            ms = m_s[S_[i]]
            t_so[i] = self.T_si[i] + qh / (ms * CP)
            t_pc[i] = t_hot - qh / (m_p[P_[i]] * CP)
            eps_t = (F.tower_eff0 * (ms / ph.M_S_DES) ** F.tower_eff_flow_exp
                     * max(0.3, 1 - self.tower_age[i]))
            tgt = t_so[i] - min(eps_t, 0.95) * (t_so[i] - t_wb)
            tau_b = F.m_basin_t * 1000.0 / ms / 3600.0
            self.T_si[i] = tgt + (self.T_si[i] - tgt) * math.exp(-dt / tau_b)
        # ---- trip proteksi ----
        if self.mode == "OP":
            if m_ptot < 800.0:
                self.to_decay(f"aliran primer rendah {m_ptot:.0f} kg/s < 800", scram=True)
            elif t_hot > 55.0:
                self.to_decay(f"suhu keluar teras tinggi {t_hot:.1f} C", scram=True)
        plant = dict(t_pool=self.T_pool, t_core_out=t_hot, m_primary_kgs=m_ptot,
                     npsha_pri_m=npsha, q_hx0_kw=q_hx[0], q_hx1_kw=q_hx[1],
                     hx_f_s0=self.f_s[0], hx_f_s1=self.f_s[1], tower_age0=self.tower_age[0],
                     n_pri=len(P_), n_sec=len(S_))
        return dict(plant=plant, qp=qp, hp=hp, cav_p=cav_p, m_p=m_p, qs=qs, hs=hs, cav_s=cav_s,
                    nps=nps, t_hot=t_hot, t_so=t_so, t_pc=t_pc, npsha=npsha, qtot=qtot, P_=P_, S_=S_)

    # ---------------------------------------------------------------- jam: sinyal & degradasi
    def hourly(self, rec, t_wb, t_db, power):
        r = self.rng
        P_, S_ = rec["P_"], rec["S_"]
        todo = []
        for i, pid in enumerate(P_):
            todo.append((pid, i))
        for j, pid in enumerate(S_):
            todo.append((pid, j))
        failed = []
        for pid, i in todo:
            pu = self.pumps[pid]
            if pid in P_:
                q, h, cav = rec["qp"][pid], rec["hp"][pid], rec["cav_p"][pid]
                tw = rec["t_hot"]
                psuc = ph.rho_water(tw) * P.g * (F.p_suc_pri_h0 - F.p_suc_pri_k * rec["qtot"] ** 2) / 1e5
                p_disc = psuc + h * ph.rho_water(tw) * P.g / 1e5
                p_hxo = (pu.k0 * P.k_down_frac * q * q) * ph.rho_water(tw) * P.g / 1e5
                npa, npr = rec["npsha"], pu.npshr(q)
            else:
                q, h, cav = rec["qs"][pid], rec["hs"][pid], rec["cav_s"][pid]
                psuc, npa, npr = rec["nps"][pid]
                tw = self.T_si[i]
                p_disc = psuc + h * ph.rho_water(tw) * P.g / 1e5
                p_hxo = (P.h_static + ph.K0 * P.k_down_frac * q * q) * ph.rho_water(tw) * P.g / 1e5
            p_hyd, p_sh, p_el, i_m = pu.power(q, h, tw, cav)
            cs = pu.condition_signals(t_db, cav)
            ex = channels.extra(pu, t_db, tw, psuc, p_disc, p_el, cav)
            gt = dict(pu.S)
            gt.update(head_ratio=1 - pu.head_loss, cav=cav, v0u=pu.v0u,
                      strainer=self.x[pid] if pid >= 3 else float("nan"))
            self.pump_rows.append(dict(
                t_cal_h=round(self.t, 2), pump_id=pid, pump=pu.name, loop=pu.spec.loop,
                generation=pu.generation, op_h=pu.op_h, starts=pu.starts, power_mw=power,
                t_wb=t_wb, t_db=t_db, q_m3h=q, h_m=h, p_suc_bar=psuc, p_disc_bar=p_disc,
                p_hxout_bar=p_hxo, t_s_in=self.T_si[i], t_s_out=rec["t_so"][i],
                t_p_hot=rec["t_hot"], t_p_cold=rec["t_pc"][i], p_shaft_kw=p_sh, p_elec_kw=p_el,
                i_motor_a=i_m, npsh_a=npa, npsh_r=npr, **cs, **ex,
                **{f"gt_{k}": v for k, v in gt.items()}))
            self.check_cbm(pid, cs, pu.head_loss)
            pu.degrade(1.0, cav, t_db)
            cause = pu.failure_cause(cs)
            if cause:
                failed.append((pid, cause))
        for pid, cause in failed:
            self.handle_failure(pid, cause)

    # ---------------------------------------------------------------- loop utama
    def run(self):
        end = self.years * 8766.0
        n = 0
        self.next_start = 0.0
        while self.t < end:
            if self.mode == "OFF" and self.t >= self.next_start:
                self.try_start_cycle()
            if self.mode == "OP" and self.t >= self.op_end:
                self.to_decay("siklus teras selesai")
            if self.mode == "DECAY" and self.t >= self.decay_end:
                self.to_off()
            if n % 4 == 0:
                self.maintenance()
            self.step(hour_tick=(n % 4 == 3))
            self.t += F.dt_h
            n += 1
        for pid, p in enumerate(self.pumps):
            if self.status[pid] != "repair":     # pompa yang sedang diperbaiki sudah ditutup umurnya (gagal/diganti)
                self.close_life(pid, event=0, cause="akhir_simulasi")
        return self

    def frames(self):
        return (pd.DataFrame(self.plant_rows), pd.DataFrame(self.pump_rows),
                pd.DataFrame(self.events), pd.DataFrame(self.lives))
