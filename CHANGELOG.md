# Catatan perubahan

## 0.6.0 (31 Desember 2026)

- **Perbaikan data:** pengukuran manual (getaran, suhu bantalan, kebocoran seal) di `signals_plant` dan `tabel_ml` sebelumnya sebagian besar hilang saat baris dijarangkan, sehingga hanya ada sekitar satu per 1.300 jam operasi. Sekarang semuanya tersimpan, sekitar satu per 180 jam. Kolom lain tidak berubah. Data dari versi sebelumnya sebaiknya dibuat ulang.
- Berkas baru `tabel_rul`: semua sensor dan label RUL dalam satu tabel.
- Berkas baru `target_ml`: target selain RUL.
- Pengaturan `latihan_ml` dan skrip `contoh/latih_model.py`.
- Panduan penggunaan baru, termasuk versi PDF.
- Pemeriksaan otomatis di Windows, Mac, dan Linux lewat GitHub Actions.

## 0.5.1 (31 Desember 2026)

- Nama pembuat, lisensi, dan sitasi.

## 0.5.0 (30 Desember 2026)

- Rilis pertama: pengaturan per berkas, kemajuan di terminal, melanjutkan simulasi yang terputus, dan pemasangan otomatis.
