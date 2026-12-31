# Simulator Pompa Pendingin RSG-GAS

Simulator komputasi untuk membangkitkan data pompa pendingin primer dan sekunder reaktor riset RSG-GAS: aliran, tekanan, suhu, arus, getaran, keausan, kegagalan, dan label sisa umur pakai (*remaining useful life*, RUL). Berjalan di laptop biasa lewat terminal, tanpa internet setelah terpasang.

> **Semua keluaran adalah data sintetis, bukan data operasi RSG-GAS.** Laju keausan pompa adalah asumsi. Jangan memakainya untuk menilai umur, keandalan, atau keselamatan pompa yang sebenarnya.

![Contoh keluaran: kebocoran seal, getaran, dan RUL satu pompa sampai gagal](docs/gambar/contoh_umur_pompa.png)

## Kegunaan

- Melatih dan menguji *machine learning* untuk **RUL** ketika data nyata belum tersedia. Ini kegunaan utamanya.
- Target lain untuk pemeliharaan prediktif: gagal dalam waktu tertentu, penyebab kegagalan, komponen yang paling aus, kesehatan pompa, dan performa.
- Membuat data dengan parameter sendiri, misalnya jadwal operasi atau umur komponen.
- Mencoba pengaruh jadwal dan kebijakan penggantian pompa di dalam model.

## Mulai cepat

Butuh Windows, Mac, atau Linux 64-bit dan [Python](https://www.python.org/downloads/) 3.12, 3.13, atau 3.14.

1. Klik **Code → Download ZIP** di halaman ini, lalu ekstrak.
2. Buka terminal di folder hasil ekstrak (Windows: klik kanan di dalam folder → **Open in Terminal**).
3. Jalankan:

| Windows | Mac / Linux | Guna |
|---|---|---|
| `.\mesin tes` | `sh mesin.sh tes` | memasang otomatis, lalu memeriksa pemasangan |
| `.\mesin jalankan contoh` | `sh mesin.sh jalankan contoh` | membuat data contoh, sekitar 1 menit |

Datanya ada di `hasil_simulasi/contoh/`. Untuk RUL, mulailah dari `tabel_rul.csv.gz`:

```python
import pandas as pd
d = pd.read_csv("hasil_simulasi/contoh/tabel_rul.csv.gz")   # sensor + label rul_op_h
```

## Dokumen

| Dokumen | Isi |
|---|---|
| [Panduan penggunaan](docs/PANDUAN.md) | langkah lengkap: memasang, mengatur parameter, menjalankan, membaca hasil, melatih ML |
| [Panduan versi PDF](docs/Panduan-Simulator-RSG-GAS.pdf) | semua dokumen dalam satu berkas untuk dibagikan atau dicetak |
| [Kamus data](docs/KAMUS_DATA.md) | arti setiap berkas dan kolom |
| [Model dan batasnya](docs/MODEL.md) | persamaan, sumber publik, asumsi, dan kecocokan dengan angka publik |
| [Catatan perubahan](CHANGELOG.md) | perubahan tiap versi |

## Isi folder

| Lokasi | Isi |
|---|---|
| `mesin.bat`, `mesin.sh`, `mesin.py` | perintah utama |
| `pengaturan/` | satu berkas pengaturan per percobaan |
| `hasil_simulasi/` | data keluaran; dibuat saat simulasi dijalankan |
| `contoh/latih_model.py` | contoh melatih model RUL dan target lain |
| `rsg_sim/` | kode model fisika, keausan, dan sensor |

## Lapor masalah

Buka tab **Issues**. Sertakan sistem operasi, versi Python, perintah yang dijalankan, dan pesan yang muncul.

## Pembuat, lisensi, dan sitasi

**Wisnu Fitra Rachman**, Independent Researcher, ORCID [0009-0002-8913-8120](https://orcid.org/0009-0002-8913-8120)

- Kode: [lisensi MIT](LICENSE).
- Data: [CC BY 4.0](LISENSI_DATA.md).
- Sitasi:

> Rachman, W. F. (2026). *Simulator Pompa Pendingin RSG-GAS* (versi 0.6.0) [Perangkat lunak].

Proyek ini independen dan hanya memakai sumber publik. Ini bukan produk resmi BRIN atau pengelola RSG-GAS.

## English summary

A simulator that generates **synthetic** run-to-failure data for the primary and secondary cooling pumps of the RSG-GAS research reactor in Indonesia: process signals, vibration features, failures, and remaining-useful-life labels. Wear rates are assumptions, so the data must not be used to judge the real pumps. Run `.\mesin tes` (Windows) or `sh mesin.sh tes` (Mac/Linux) to install and verify. The documentation is in Indonesian. This is an independent project based on public sources, not an official product of BRIN or the RSG-GAS operator.
