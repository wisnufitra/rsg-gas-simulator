# Model, sumber, dan batas

Label asal parameter, juga tampil di `mesin parameter`:

- `[PUB]` angka dari dokumen publik RSG-GAS atau reaktor riset lain.
- `[LIT]` literatur umum pompa dan perpindahan panas.
- `[ASM]` asumsi. **Semua laju keausan termasuk golongan ini.**

## 1. Yang dimodelkan

```
 teras + kolam ── pompa primer JE01 (2 dari 3) ── penukar panas ── kolam
                                                       │
 menara pendingin ── pompa sekunder PA (2 dari 3) ─────┘
```

Enam pompa bergiliran mengikuti siklus reaktor (sekitar 14 hari operasi, 5–9 hari padam; 15 MW 85%, 25 MW 5%, 30 MW 10%).

| Bagian | Model |
|---|---|
| Pompa | `H = H0(1−d) − aQ²`; sistem `H = H_stat + kQ²`; `k` naik saat penukar panas kotor |
| Titik desain sekunder | 1950 m³/jam, 28 m, 1475 rpm, motor 220 kW `[PUB: 5]` |
| Titik desain primer | 1575 m³/jam `[PUB: 2]`; 24,7 m diturunkan dari selisih tekanan `[PUB turunan: 2]` |
| NPSH primer | `21,7 − 13,94 (Q/3200)² − H_uap(T)` m, disesuaikan ke `[PUB: 1]`; NPSHr 7,5 m `[PUB: 1]` |
| Kolam | satu massa air 1500 ton `[ASM]`, langkah 15 menit |
| Penukar panas | metode ε-NTU, UA dari kondisi 30 MW `[PUB: 4]` |
| Menara | efektivitas terhadap suhu bola basah `[ASM]`; cuaca harian, musiman, dan acak `[ASM]` |
| Start dan trip | rotor, kolom air, dan motor induksi start Y-Δ; langkah 20 ms |

**Proteksi.** Reaktor scram bila aliran primer di bawah 800 kg/s `[PUB]`, suhu keluar teras di atas 55 °C `[ASM]`, atau pompa gagal tanpa cadangan.

## 2. Keausan dan kegagalan

Lima indikator per pompa (bantalan pompa, bantalan motor, seal, wear ring, erosi impeler) naik mengikuti proses gamma. Rata-rata kenaikannya `dt / umur × faktor unit × percepatan`. Faktor unit acak lognormal, sehingga dua pompa yang sama bisa berbeda umur. Percepatan berasal dari suhu, kavitasi, kelonggaran dudukan, dan keausan bantalan. Setiap start menambah sedikit keausan.

Pompa gagal bila salah satu tercapai: bantalan aus penuh, kebocoran seal 48 L/jam `[PUB: kasus reaktor Kartini]`, head turun 15%, atau getaran 7,1 mm/s `[ASM]`.

Setelah scram karena aliran primer rendah, pompa primer dengan head hilang 4% atau lebih diganti dan dicatat gagal `head_turun`. Bila tidak ada, penukar panas dibersihkan. **Aturan ini buatan penulis simulator dan menjadi penyebab terbesar kegagalan pompa primer.**

## 3. Kecocokan dengan angka publik

Dengan nilai bawaan (50 run × 8 tahun), 17 dari 18 pemeriksaan masuk toleransi. Toleransinya ditentukan penulis simulator, dan sebagian angka juga dipakai saat menyetel model. Jadi ini **kalibrasi, bukan validasi independen**.

| Besaran | Simulator | Acuan |
|---|---|---|
| Aliran primer per pompa, 15 MW | 1546 m³/jam | 1575 `[2]` |
| Tekanan buang primer, 15 MW | 2,63 bar | 2,62 `[2]` |
| Suhu masuk teras, 15 MW | 34,1 °C | 36 `[2]` |
| Suhu keluar teras, 15 MW (**di luar toleransi**) | 38,4 °C | 41 `[2]` |
| NPSHA primer, 15 MW | 8,03 m | 8,47 `[8]` |
| Suhu masuk / keluar teras, 30 MW | 41,6 / 50,4 °C | 40,2 / 48,9 `[4]` |
| Scram terkait pompa atau aliran per tahun | 2,6 | 3,9 `[7]` |

Setelah mengubah parameter, jalankan `mesin kalibrasi NAMA` untuk mengulang pemeriksaan ini.

## 4. Batas

1. Laju keausan, dan karena itu umur pompa, tidak dapat diperiksa tanpa data nyata. Tidak ditemukan laju keausan pompa RSG-GAS di sumber publik.
2. Hubungan keausan dengan getaran, suhu, dan kebocoran ditetapkan lewat rumus. Model ML yang dilatih di sini mempelajari rumus tersebut.
3. Kurva pompa pabrikan, geometri bantalan, spesifikasi penukar panas, dan volume kolam tidak tersedia publik, sehingga diasumsikan.
4. Tidak dimodelkan: water hammer, kimia air dan korosi, ganti oli, dan aliran silang antar-jalur.
5. Susunan fasilitas tetap. Simulator ini bukan untuk reaktor lain.
6. Bukan alat analisis keselamatan.

## 5. Sumber publik

1. Setiyanto & Utojo (1995). Analisis Gangguan Penurunan Tekanan dan Penentuan Debit Optimum Sistem Primer RSG-GAS. https://karya.brin.go.id/id/eprint/3578/1/0599.pdf
2. Dibyo, Irianto & Santosa (2015). Evaluation of Operating Performance of the Reactor Coolant System of RSG-GAS Using ChemCAD 6.1.4. KnE Energy & Physics. DOI 10.18502/ken.v1i1.460
3. Dibyo (1998/1999). Simulasi Transien Terproteksi pada Pendingin Primer RSG-GAS. https://karya.brin.go.id/1336/1/Sukamto.pdf
4. Sukarno Sigit dkk. (2019). Evaluasi Kemampuan Sistem Pendingin Reaktor Setelah Revitalisasi Menara Pendingin. Buletin Pengelolaan Reaktor Nuklir XVI(1), 31–41.
5. Busono, Pujiarta & Said (2017). Pemantauan Kondisi Bearing Pompa dan Motor Pendingin Sekunder PA01 AP01 dan PA03 AP01 Setelah Dilakukan Penggantian. https://karya.brin.go.id/1201/1/pranto.pdf
6. Busono, Syafrul & Catur (2014). Analisis Gejala Kerusakan Bearing Pompa Pendingin Sekunder PA01 AP003. https://karya.brin.go.id/1575/1/3_pranto.pdf
7. Santoso dkk. (2019). Reactor Operational Experience Review and Analysis Based on Un-intended Reactor Trip Data. Tri Dasa Mega 21(2), 71–78. DOI 10.17146/tdm.2019.21.2.5300
8. Review of NPSHA of JE01 AP01 and JE01 AP02 at Reactor Power 15 MW (abstrak). https://www.osti.gov/etdeweb/biblio/21101791
