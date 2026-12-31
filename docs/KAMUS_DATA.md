# Kamus data

Setiap simulasi terdiri atas beberapa **run**. Satu run adalah satu fasilitas yang dioperasikan selama beberapa tahun dengan 6 pompa.

**Kunci umur pompa:** `run_id`, `pump_id`, `generation`. `pump_id` 0–2 adalah pompa primer JE01 AP01–03, dan 3–5 adalah pompa sekunder PA01–03 AP01. `generation` bertambah setiap pompa diganti atau diperbaiki.

## Berkas

| Berkas | Isi | Jarak baris |
|---|---|---|
| `tabel_rul.csv.gz` | tabel utama untuk RUL: semua sensor terpasang, ditambah label | 24 jam operasi |
| `target_ml.csv.gz` | target selain RUL | sama dengan `tabel_ml` |
| `tabel_ml.csv.gz` | `signals_plant` ditambah label RUL | `simpan_tiap_jam` (bawaan 8 jam) saat pompa berjalan |
| `signals_plant.csv.gz` | sinyal dengan resolusi dan cacat instrumen | sama |
| `signals_ideal.csv.gz` | sinyal dengan derau kecil dan kanal tambahan | sama |
| `vibration_features.csv.gz` | fitur getaran dari gelombang sintetis | 24 jam operasi |
| `labels_groundtruth.csv.gz` | RUL dan keadaan aus tersembunyi (`gt_*`) | sama dengan sinyal |
| `lives.csv.gz` | satu baris per umur pompa | – |
| `events.csv.gz` | start, padam, scram, kegagalan, alarm, penggantian | per peristiwa |
| `plant_log.csv.gz` | keadaan fasilitas | 1 jam |
| `transients/`, `transients_index.csv` | rekaman cepat saat start dan trip | 0,1 detik |
| `metadata.json` | semua nilai parameter dan versi pustaka | – |

## `tabel_rul`: masukan dan label RUL

| Kelompok | Kolom |
|---|---|
| Getaran, mm/s | `{LOKASI}_{ARAH}_{rms, std, crest, skew, kurt}`: tiga arah pada bantalan pompa, bantalan motor, dan dudukan (45 kolom) |
| Suhu, °C | `t_seal`, `t_bleed` (*controlled bleed-off*), `t_stator`, `t_brg_pump`, `t_brg_motor`, dan versi `_nde` |
| Tekanan, bar | `p_seal_bar`, `p_suc_bar`, `p_disc_bar` |
| Laju aliran, m³/jam | `q_m3h` |
| Pendukung | `i_motor_a` (arus motor, A), `power_mw` (daya reaktor, MW) |
| Label | `rul_op_h` (jam operasi), `event`, `cause` |

Tabel ini menggambarkan keadaan ketika semua sensor terpasang, dengan derau kecil dan tanpa data hilang. Tidak ada bukti publik bahwa pompa RSG-GAS memiliki sensor suhu seal, *bleed-off*, stator, dan tekanan seal. Untuk kondisi instrumen yang lebih sederhana dan lebih kotor, pakai `tabel_ml`. Untuk pompa primer saja, saring `loop == "PRI"`.

## `target_ml`: target selain RUL

| Kolom | Arti |
|---|---|
| `gagal_168h`, `gagal_720h`, `gagal_2160h` | 1 bila pompa gagal dalam sekian jam operasi, 0 bila tidak; kosong bila tidak diketahui (tersensor) |
| `penyebab_nanti` | penyebab kegagalan umur ini; kosong bila tersensor |
| `aus_bearing_pompa`, `aus_bearing_motor`, `aus_seal`, `aus_impeler` | keausan, 0 baru sampai 1 batas gagal; `aus_impeler` dihitung dari penurunan head |
| `komponen_teraus` | komponen dengan keausan terbesar saat itu; pada kegagalan `head_turun` bisa berbeda dari penyebabnya, karena pompa primer dapat diganti sejak head turun 4% |
| `kesehatan` | 1 dikurangi keausan terbesar |
| `saringan_tersumbat` | 0 bersih sampai 1 tersumbat; hanya pompa sekunder |
| `head_turun_pct`, `efisiensi_pct`, `daya_listrik_kw` | performa pompa |

Nilainya diambil dari keadaan sebenarnya di dalam simulator, tanpa derau. Semuanya target, **bukan fitur**. Di pompa nyata, keausan seperti ini tidak dapat dibaca langsung.

## Kolom sinyal

| Kolom | Satuan | Arti |
|---|---|---|
| `t_cal_h` | jam | jam kalender sejak awal run |
| `power_mw` | MW | daya reaktor |
| `t_wb`, `t_db` | °C | suhu bola basah dan bola kering udara luar |
| `q_m3h` | m³/jam | aliran pompa |
| `p_suc_bar`, `p_disc_bar`, `p_hxout_bar` | bar(g) | tekanan hisap, buang, dan keluar penukar panas |
| `t_s_in`, `t_s_out` | °C | air sekunder masuk dan keluar penukar panas |
| `t_p_hot`, `t_p_cold` | °C | air primer masuk dan keluar penukar panas |
| `i_motor_a` | A | arus motor |
| `v_pump`, `v_motor` | mm/s rms | getaran keseluruhan (manual) |
| `crest`, `kurt` | – | crest factor dan kurtosis getaran (manual) |
| `t_brg_pump`, `t_brg_motor`, dan versi `_nde` | °C | suhu bantalan sisi penggerak dan non-penggerak (manual) |
| `seal_leak_lph` | L/jam | kebocoran seal; gagal pada 48 L/jam (manual) |
| `t_stator`, `t_seal`, `t_bleed`, `p_seal_bar`, `p_pulse_kpa` | °C, °C, °C, bar, kPa | hanya terisi di `signals_ideal` |
| `h_m`, `p_shaft_kw`, `p_elec_kw`, `npsh_a`, `npsh_r` | m, kW, kW, m, m | hanya di `signals_ideal`; besaran hitungan |

Kolom bertanda *manual* di `signals_plant` dan `tabel_ml` hanya terisi kira-kira tiap 168 jam operasi, dicatat pada baris tersimpan berikutnya. Sel kosong di antaranya memang disengaja, meniru pengukuran berkala.

## Cacat instrumen di `signals_plant`

Bias tetap per umur pompa, penyimpangan lambat, pencilan (0,2% pembacaan), titik hilang (0,3%), alat padam 6–60 jam, dan pengukuran manual yang kadang terlambat atau terlewat (8%).

## Label

- `rul_op_h`: sisa jam **operasi** sampai gagal. Kosong bila pompa tidak sampai gagal.
- `event`: 1 = gagal, 0 = tersensor (diganti lebih dulu atau simulasi berakhir). Tersensor **bukan** berarti RUL nol.
- `cause`: `bearing_pompa`, `bearing_motor`, `seal_bocor`, `head_turun`, `getaran_trip`, `diganti_preventif`, `akhir_simulasi`.

## Fitur getaran

Nama kolom `{LOKASI}_{ARAH}_{fitur}`. Lokasi: `PDE` bantalan pompa, `MDE` bantalan motor, `BASE` dudukan. Arah: `R` radial, `T` tangensial, `A` aksial.

- Domain waktu: `rms, std, peak, p2p, skew, kurt, crest, shape, impulse, clearance`.
- Spektrum: `a1x, a2x, a3x, ahalf` (amplitudo di 1×, 2×, 3×, 0,5× putaran), `avpf` (vane-pass), `hf_rms` (di atas 1 kHz), `centroid`, `env_bpfo`, `env_bpfi` (frekuensi cacat bantalan).
- `plant_sampled = True`: snapshot yang tersedia bila getaran hanya diukur mingguan.
- `label_rul_op_h` dan `label_event` adalah label, bukan fitur.

## Aturan untuk machine learning

1. Bagi data latih dan uji **per `run_id`**, bukan per baris. Baris dalam satu umur pompa sangat mirip.
2. Jangan jadikan `t_cal_h`, `run_id`, `pump_id`, `generation`, `op_h`, `starts`, `gt_*`, atau kolom `target_ml` sebagai fitur.
3. Hitung normalisasi hanya dari data latih, dan jendela waktu hanya dari masa lalu.
4. Umur tersensor tidak punya RUL. Keluarkan dari regresi, atau pakai analisis survival.
5. Untuk data lebih banyak, tambah `jumlah_run`, bukan hanya `tahun`.
