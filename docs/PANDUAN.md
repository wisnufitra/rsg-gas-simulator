# Panduan penggunaan

Panduan ini membawa Anda dari memasang simulator sampai melatih model RUL pertama. Tidak perlu bisa memprogram untuk membuat data; bagian 6 memerlukan sedikit Python.

Semua perintah ditulis untuk Windows. **Di Mac atau Linux, ganti `.\mesin` dengan `sh mesin.sh`.**

## 1. Yang perlu diketahui dulu

Simulator meniru enam pompa pendingin RSG-GAS, tiga primer dan tiga sekunder, yang beroperasi bertahun-tahun, aus, lalu gagal atau diganti. Hasilnya tabel pembacaan sensor beserta jawaban yang biasanya tidak diketahui di lapangan: berapa jam lagi pompa itu gagal (RUL).

| Bisa dipakai untuk | Tidak bisa dipakai untuk |
|---|---|
| belajar dan membandingkan metode ML | menyimpulkan umur pompa RSG-GAS yang sebenarnya |
| menguji alur pengolahan data sebelum data nyata tersedia | keputusan perawatan atau keselamatan |
| melihat pengaruh asumsi terhadap hasil model | menggantikan data lapangan |

Alasannya: laju keausan pompa RSG-GAS tidak ditemukan di sumber publik, jadi nilainya diasumsikan. Penjelasannya ada di dokumen *Model, sumber, dan batas*.

## 2. Memasang

**Kebutuhan**

- Windows, Mac, atau Linux 64-bit. RAM 8 GB cukup; 16 GB lebih cepat.
- Python 3.12, 3.13, atau 3.14 dari https://www.python.org/downloads/. Di Windows, centang **Add python.exe to PATH** saat memasang.
- Internet, hanya untuk pemasangan pertama.

**Langkah**

1. Unduh simulator: di halaman GitHub klik **Code → Download ZIP**. Bila Anda menerima berkas zip langsung, pakai berkas itu.
2. Ekstrak ke folder biasa, misalnya `Documents`. Jangan menjalankannya dari dalam zip.
3. Buka folder hasil ekstrak sampai terlihat berkas `mesin.bat`.
4. Klik kanan di ruang kosong, lalu pilih **Open in Terminal**. Di Mac atau Linux, buka Terminal dan masuk ke folder itu dengan `cd`.
5. Ketik:

```
.\mesin tes
```

Perintah pertama memasang pustaka ke folder `.venv` di dalam folder simulator. Python lain di laptop Anda tidak berubah. Pemasangan berhasil bila muncul:

```
PEMASANGAN BENAR: 357 nilai cocok dengan acuan
```

## 3. Menjalankan contoh

```
.\mesin jalankan contoh
```

Simulasi kecil ini selesai sekitar 1 menit. Layar menampilkan kemajuan tiap run:

```
[1/2] run 0 selesai dan tersimpan | 0.6 menit berlalu | sisa kira-kira 0.0 menit
```

Hasilnya ada di `hasil_simulasi/contoh/`.

## 4. Membuat percobaan sendiri

### Langkah 1: buat berkas pengaturan

```
.\mesin baru percobaan1
```

Berkas `pengaturan/percobaan1.json` terbentuk. Nama hanya boleh memakai huruf, angka, `-`, dan `_`.

### Langkah 2: isi pengaturannya

Buka berkas itu dengan Notepad atau VS Code. Contoh isi:

```json
{
  "catatan": "Sumber angka: ...",
  "jalankan": {
    "jumlah_run": 6,
    "tahun": 8.0,
    "kebijakan": "mixed",
    "porsi_rtf": 0.75,
    "seed": 1,
    "pekerja_cpu": "otomatis"
  },
  "parameter": {
    "op_days": 12,
    "shut_days": [5, 9],
    "life_seal": "x0.8"
  }
}
```

**Bagian `jalankan`** mengatur ukuran simulasi:

| Nama | Arti | Saran |
|---|---|---|
| `jumlah_run` | banyaknya fasilitas tiruan yang disimulasikan | 6 untuk belajar, 30 atau lebih untuk penelitian |
| `tahun` | lama operasi tiap run | 8 |
| `kebijakan` | `rtf`: dibiarkan sampai gagal; `cbm`: diganti bila alarm; `mixed`: campuran | `mixed` |
| `porsi_rtf` | bagian run yang memakai `rtf` pada `mixed` | 0.75 |
| `seed` | nomor acak; nomor dan pengaturan yang sama menghasilkan data yang sama | bebas |
| `pekerja_cpu` | berapa run dihitung bersamaan; tidak mengubah hasil | `"otomatis"` |
| `simpan_tiap_jam` | jarak antarbaris data sinyal | 8 |
| `transien_maks` | jumlah rekaman cepat start dan trip per run | 40 |
| `run_id_awal` | nomor run pertama; ubah bila ingin menggabungkan beberapa percobaan | 0 |

**Bagian `parameter`** mengubah modelnya. Parameter yang tidak ditulis memakai nilai bawaan.

| Cara menulis | Arti |
|---|---|
| `"op_days": 12` | nilainya menjadi 12 |
| `"life_seal": "x0.8"` | nilai bawaan dikali 0,8 |
| `"shut_days": [5, 9]` | parameter berupa rentang atau daftar |
| `"PRI.life_seal": 40000` | hanya pompa primer (`SEC.` untuk pompa sekunder) |

Parameter yang paling sering diubah:

| Parameter | Arti | Bawaan |
|---|---|---|
| `op_days` | lama reaktor beroperasi tiap siklus, hari | 14 |
| `shut_days` | lama padam antarsiklus, hari | 5 sampai 9 |
| `power_probs` | peluang daya 15, 25, dan 30 MW; jumlahnya harus 1 | 0,85; 0,05; 0,10 |
| `life_bearing_pump` | umur acuan bantalan pompa, jam | sekunder 24.000; primer 26.000 |
| `life_bearing_motor` | umur acuan bantalan motor, jam | sekunder 36.000; primer 38.000 |
| `life_seal` | umur acuan seal, jam | sekunder 44.000; primer 46.000 |
| `sigma_frailty` | besar perbedaan umur antarpompa | 0,9 |
| `hx_clean_h` | jarak pembersihan penukar panas, jam | 17.000 |
| `strainer_clean_h` | jarak pembersihan saringan, jam | 1.000 |
| `n_manual_every_h` | jarak pengukuran manual getaran dan suhu bantalan, jam | 168 |

Tanpa awalan `PRI.` atau `SEC.`, `life_*` berlaku untuk kedua jenis pompa. Karena nilai bawaannya berbeda, pakai bentuk pengali seperti `"x0.8"` agar perbandingan keduanya tetap.

Lihat semua parameter, atau cari dengan kata:

```
.\mesin parameter
.\mesin parameter seal
```

Tanda di belakangnya menunjukkan asal angka: `[PUB]` dokumen publik, `[LIT]` literatur umum, `[ASM]` asumsi. Mengubah `[PUB]` menjauhkan simulator dari angka publik RSG-GAS.

### Langkah 3: periksa

```
.\mesin cek percobaan1
```

Perintah ini menunjukkan parameter yang berubah, perkiraan lama, dan ruang disk. Salah ketik dijelaskan di sini, sebelum simulasi berjalan.

### Langkah 4: jalankan

```
.\mesin jalankan percobaan1
```

Sebagai gambaran, 6 run × 8 tahun selesai dalam 3 sampai 5 menit dan memakai sekitar 90 MB di laptop yang menjalankan 4 run sekaligus. Satu run 8 tahun memakai sekitar 1,6 GB memori.

Tekan **Ctrl+C** untuk berhenti. Jalankan perintah yang sama untuk melanjutkan; run yang sudah selesai tidak diulang. Hasil yang sudah lengkap tidak akan ditimpa, jadi pakai nama baru untuk percobaan berikutnya.

### Langkah 5: periksa kewajarannya

```
.\mesin kalibrasi percobaan1
```

Perintah ini membandingkan hasil dengan angka publik RSG-GAS. Dengan nilai bawaan, 17 dari 18 pemeriksaan masuk toleransi; suhu keluar teras pada 15 MW sedikit terlalu rendah. Bila setelah mengubah parameter lebih banyak yang keluar toleransi, simulasinya makin jauh dari kondisi publik RSG-GAS.

## 5. Membaca hasil

Semua berkas ada di `hasil_simulasi/NAMA/`. Berkas `.csv.gz` langsung bisa dibaca pandas tanpa diekstrak. Untuk Excel, ekstrak dulu dengan 7-Zip; tabel besar bisa melebihi batas baris Excel (1.048.576).

| Berkas | Pakai untuk |
|---|---|
| `tabel_rul.csv.gz` | **tabel utama untuk RUL**: getaran tiga arah, suhu, tekanan, laju aliran, dan label RUL; satu baris tiap 24 jam operasi |
| `tabel_ml.csv.gz` | sinyal seperti instrumen pabrik, dengan derau, data hilang, dan pengukuran manual berkala; juga berlabel RUL |
| `target_ml.csv.gz` | target selain RUL; barisnya sama dengan `tabel_ml` |
| `lives.csv.gz` | satu baris per umur pompa: berapa jam bertahan dan penyebab gagal |
| `vibration_features.csv.gz` | semua 171 fitur getaran |
| `events.csv.gz` | riwayat start, scram, kegagalan, dan penggantian |
| `metadata.json` | semua nilai parameter yang dipakai; simpan bersama datanya |

Arti setiap kolom ada di *Kamus data*. Tiga hal yang sering membingungkan:

- **Sel getaran dan suhu bantalan di `tabel_ml` banyak yang kosong.** Itu disengaja, karena meniru pengukuran manual sekitar tiap 168 jam operasi. Di `tabel_rul` semuanya terisi.
- **RUL kosong bukan berarti nol.** Pompa itu diganti sebelum gagal atau simulasinya berakhir, sehingga waktu gagalnya tidak diketahui (tersensor).
- **RUL dan waktu kegagalan saling berhubungan.** Waktu gagal = jam operasi sekarang + RUL. Satuannya jam operasi pompa, bukan jam kalender.

## 6. Melatih model pertama

Buat data berukuran wajar untuk belajar, sekitar 3 sampai 5 menit:

```
.\mesin jalankan latihan_ml
```

Pasang pustaka ML di Python Anda, lalu jalankan contohnya. Di Mac atau Linux, ganti `python` dengan `python3`.

```
python -m pip install pandas scikit-learn
python contoh/latih_model.py latihan_ml
```

Skrip itu melatih *Random Forest* untuk tiap target, menguji setiap run dengan model yang tidak pernah melihat run tersebut, lalu membandingkannya dengan tebakan dasar. Tanpa tambahan, skrip hanya mengerjakan RUL. Untuk target lain, tambahkan namanya, misalnya `python contoh/latih_model.py latihan_ml gagal`, atau `semua` untuk seluruhnya (sekitar 3 menit).

### Target yang tersedia

| Yang ingin diperkirakan | Kolom | Berkas |
|---|---|---|
| **Sisa umur pakai (RUL)**, jam operasi | `rul_op_h` | `tabel_rul`, `tabel_ml` |
| Waktu kegagalan | jam operasi sekarang + `rul_op_h` | sama |
| Pompa akan gagal dalam 168, 720, atau 2160 jam operasi | `gagal_168h`, `gagal_720h`, `gagal_2160h` | `target_ml` |
| Kerusakan yang akan menghentikan pompa | `penyebab_nanti` | `target_ml` |
| Komponen yang perlu diperiksa atau diperbaiki lebih dulu | `komponen_teraus`, `aus_*` | `target_ml` |
| Kesehatan pompa, 1 baik sampai 0 rusak | `kesehatan` | `target_ml` |
| Performa pompa | `head_turun_pct`, `efisiensi_pct`, `daya_listrik_kw` | `target_ml` |
| Kebutuhan membersihkan saringan (pompa sekunder) | `saringan_tersumbat` | `target_ml` |

Yang **tidak** bisa dipelajari dari data ini: lama perbaikan, karena di simulator nilainya acak dan tidak bergantung pada kerusakannya, dan kebutuhan ganti oli, karena belum dimodelkan.

### Hasil contoh

Data `latihan_ml`: 6 run, 57 pompa sampai gagal.

| Target | Ukuran | Tebakan dasar | Random Forest |
|---|---|---|---|
| **RUL, semua sensor terpasang** (`rul`) | MAE, jam | 1.349 | **859** (RMSE 1.192; R² 0,42) |
| RUL, instrumen pabrik saja (`rul_pabrik`) | MAE, jam | 1.347 | 911 (RMSE 1.218; R² 0,39) |
| Gagal dalam 720 jam operasi (`gagal`) | AUC | 0,50 | 0,89 |
| Penyebab gagal, pada 2.160 jam terakhir (`penyebab`) | akurasi seimbang | 0,25 | 0,85 |
| Komponen yang paling aus (`komponen`) | akurasi seimbang | 0,25 | 0,65 |
| Kesehatan pompa (`kesehatan`) | MAE | 0,22 | 0,06 |
| Penurunan head (`head`) | MAE, % | 1,75 | 1,02 |
| Efisiensi pompa (`efisiensi`) | MAE, % | 1,50 | 0,53 |
| Sumbatan saringan (`saringan`) | MAE | 0,21 | 0,05 |

Ini contoh awal tanpa penyetelan, dari sedikit kegagalan, jadi angkanya bisa berubah cukup besar pada `seed` lain. Angka ini menunjukkan bahwa target dapat dipelajari di dalam simulator, bukan kinerja pada pompa nyata.

Cara membacanya: **MAE** adalah rata-rata selisih tebakan dari nilai sebenarnya, makin kecil makin baik. **R²** mendekati 1 berarti makin baik. **AUC** 0,5 berarti sama dengan menebak acak, dan 1 berarti sempurna. **Akurasi seimbang** adalah rata-rata akurasi tiap kelas.

RUL di atas 5.000 jam dihitung sebagai 5.000 jam, karena pada pompa yang masih baru tanda ausnya belum terlihat.

**Aturan agar hasil ML tidak menipu**

1. Bagi data latih dan uji **per `run_id`**, bukan mengacak baris. Baris yang berdekatan hampir sama, sehingga pengacakan membuat hasil tampak jauh lebih baik.
2. Jangan jadikan `t_cal_h`, `op_h`, `run_id`, `pump_id`, `generation`, `event`, `cause`, `gt_*`, atau kolom `target_ml` sebagai masukan model.
3. Hitung rata-rata bergerak hanya dari data masa lalu.
4. Untuk data lebih banyak, tambah `jumlah_run`, bukan hanya `tahun`.

## 7. Membagikan atau menerbitkan hasil

- Sertakan `metadata.json` agar orang lain dapat mengulang simulasi Anda.
- Tulis dengan jelas bahwa datanya **sintetis** dan sebutkan parameter yang Anda ubah.
- Sebutkan versi simulator dan sitasi berikut:

> Rachman, W. F. (2026). *Simulator Pompa Pendingin RSG-GAS* (versi 0.6.0) [Perangkat lunak]. ORCID 0009-0002-8913-8120.

Data yang Anda bangkitkan sendiri adalah milik Anda.

## 8. Bila ada masalah

| Yang terjadi | Yang dilakukan |
|---|---|
| `mesin` tidak dikenali | pastikan terminal terbuka di folder yang berisi `mesin.bat`, dan ketik `.\` di depannya |
| Python belum ada | pasang Python, buka terminal baru, lalu ulangi |
| Pemasangan gagal | periksa internet atau proxy kantor, lalu ulangi |
| Windows memblokir berkas | klik kanan zip → **Properties** → **Unblock**, lalu ekstrak ulang |
| `BEDA pada ... nilai` saat `tes` | kode atau versi pustaka berubah; ekstrak ulang zip aslinya |
| `Pengaturan belum benar` | baca daftar di bawahnya; setiap baris menyebut parameter yang salah |
| `Berkas ... salah tulis (baris ...)` | biasanya koma atau tanda kutip; koma tidak boleh ada setelah isian terakhir |
| Laptop lambat atau memori penuh | ubah `pekerja_cpu` menjadi 1 atau 2 |
| Simulasi terputus | jalankan perintah yang sama untuk melanjutkan |
| `... sudah ada` | pakai nama percobaan lain, atau pindahkan folder hasil lama |

## 9. Ringkasan perintah

| Perintah | Guna |
|---|---|
| `.\mesin tes` | memasang bila perlu, lalu memeriksa pemasangan |
| `.\mesin parameter [kata]` | melihat atau mencari parameter |
| `.\mesin baru NAMA` | membuat berkas pengaturan |
| `.\mesin cek NAMA` | memeriksa pengaturan |
| `.\mesin jalankan NAMA` | menjalankan atau melanjutkan simulasi |
| `.\mesin kalibrasi NAMA` | membandingkan hasil dengan angka publik |

## 10. Batas simulator

- Yang bisa diatur adalah angka, bukan susunan fasilitas. Simulator tetap memodelkan RSG-GAS. Untuk reaktor lain, modelnya harus diubah dan dikalibrasi ulang.
- Ganti oli dan pembersihan penukar panas berdasarkan selisih suhu belum dimodelkan.
- Menyesuaikan parameter `[ASM]` dengan keterangan petugas membuat data lebih masuk akal, tetapi tidak membuktikan bahwa data itu sama dengan kondisi nyata.
