# GO-LIVE Checklist — e-TPP ASN Pemerintah Kota Salatiga

Dokumen ini adalah panduan rilis produksi. Jalankan berurutan; jangan
melompati fase. Setiap fase ditutup dengan **verifikasi** dan **paraf**.

- Deployment teknis: [`README-DEPLOY.md`](README-DEPLOY.md)
- Kesiapan otomatis: `backend/scripts/check_go_live.py`
- Status pekerjaan: [`tasks.md`](tasks.md)

---

## 0. Kriteria Go-Live

Rilis dinyatakan siap bila **seluruh** kondisi berikut terpenuhi:

- [ ] `python -m scripts.check_go_live --periode YYYY-MM` → **0 FAIL** (WARN ditinjau).
- [ ] Siklus penuh berhasil: **Generate → Proses Hitung → Lock → Penetapan Pencairan → Outbound API → Revoke**.
- [ ] Cetak PDF F4 (B.1–B.6, C.1, Bukti Penetapan) sesuai ukuran & tanda tangan.
- [ ] Super Admin, Admin Utama, Admin Kota, Admin OPD, dan Audit teruji sesuai RBAC.
- [ ] Backup terenkripsi sukses + prosedur restore diuji di staging.
- [ ] Firebase produksi aktif (`FIREBASE_MOCK_MODE=false`), login Google berhasil.
- [ ] Surat/pernyataan kesiapan data TPP dari OPD terkait diterima.

---

## 1. Prasyarat Infrastruktur & Legal

| Item | PIC | Bukti |
| :--- | :--- | :--- |
| VPS **AlmaLinux 9** (≥2 vCPU, 4 GB RAM, 40 GB disk) | Tim IT | akses SSH |
| **PostgreSQL 16** eksternal + user `tpp_app` | DBA | uji `psql` dari VPS |
| Domain + TLS (mis. `tpp.salatiga.go.id`) | Tim IT | sertifikat aktif |
| Proyek **Firebase** + OAuth consent (domain internal) | Tim IT | `FIREBASE_*` |
| **SK Wali Kota 491/2025** (Basic & Besaran TPP) | BKPSDM | salinan resmi |
| Data penerima TPP & gaji dari SIMPEG/SIPD | BKPSDM | hasil Pull API |
| Daftar OPD + nama PA & Bendahara | Setda | surat keputusan |

---

## 2. Fase Deploy Teknis

Ikuti [`README-DEPLOY.md`](README-DEPLOY.md) bagian 2–7. Ringkas:

```bash
git clone https://github.com/teguhe/tpp-asn-salatiga.git && cd tpp-asn-salatiga
git checkout master   # setelah rilis ditandai
cp .env.example .env  # isi nilai produksi
docker compose build
docker compose up -d
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.seeds.seed --with-ter
```

Verifikasi cepat:

```bash
docker compose ps                       # semua healthy
curl -fsS https://tpp.salatiga.go.id/healthz
curl -fsS https://tpp.salatiga.go.id/api/v1/health
```

---

## 3. Konfigurasi Produksi (Matrix)

| Variabel | Nilai produksi | Catatan |
| :--- | :--- | :--- |
| `APP_ENV` | `production` | memblokir mock |
| `DEBUG` | `false` | |
| `SECRET_KEY` | ≥64 karakter acak | `openssl rand -hex 32` |
| `APP_MASTER_ENCRYPTION_KEY` | ≥64 karakter acak | kunci backup/Telegram |
| `DATABASE_URL` | `postgresql+asyncpg://...` | DB eksternal |
| `FIREBASE_MOCK_MODE` | `false` | wajib |
| `FIREBASE_PROJECT_ID` / `CLIENT_EMAIL` / `PRIVATE_KEY` | kredensial service account | |
| `VITE_API_BASE_URL` | `/api/v1` | lewat Nginx |
| `VITE_ENABLE_MOCK_AUTH` | `false` | |
| `CORS_ORIGINS` | `https://tpp.salatiga.go.id` | tanpa wildcard |
| `MAX_PERIOD_DEFAULT` | periode berjalan (mis. `2027-12`) | |
| `TELEGRAM_ENABLED` | `true` + token/chat id | untuk alert revoke |
| `TZ` | `Asia/Jakarta` | |

---

## 4. Input Data Master (Urutan Wajib)

| # | Data | Cara | Syarat selesai |
| :--- | :--- | :--- | :--- |
| 1 | **Master OPD** | Seeder contoh / import | Semua OPD + PA & Bendahara terisi |
| 2 | **Parameter Perhitungan** | `/setting` → tab Parameter | Periode target tersedia |
| 3 | **Master Tarif TPP (SK 491)** | `/master/bulanan`? → template tarif | Nominal Basic/Besaran terisi |
| 4 | **Master Besaran TPP** | `/master/besaran-tpp` — 3 form terpisah (Struktural / Fungsional / Pelaksana), import `.xlsx` per jenis atau `.csv` | Per periode/induk/unit/jabatan lengkap; `jabatan_id = unit_id` untuk struktural |
| 5 | **PTKP Tahunan** | `/master/ptkp` + import | Semua NIP + **Hard-Lock** |
| 6 | **Penerima TPP** | `/master/bulanan` → Sync API | Jumlah NIP = jumlah ASN |
| 7 | **Gaji, Kinerja, Cuti, Hukdis, NRB, Flag** | `/master/bulanan` import | Data periode lengkap |
| 8 | **Master Khusus PPh Final** | `/master/khusus-pph-final` | Diisi bila ada Plt/Tubel/Penugasan |
| 9 | **Pengguna** | `/setting` → Master Pengguna | 1 Super Admin; Admin Utama/Kota/OPD; audit |
| 10 | **API Key mitra** | `/setting` → API Key | Owner email, scope, masa berlaku |

> **Penting:** PTKP **wajib dikunci sebelum** Generate Data. Nomor 3–4 dan 6–8
> dapat dilakukan paralel per OPD setelah parameter tersedia.

---

## 5. Verifikasi Pra-Rilis

### 5.1 Pemeriksaan otomatis

```bash
docker compose exec backend python -m scripts.check_go_live --periode 2026-12 \
  --json /app/artifacts/go-live-report.json
```

Target: **0 FAIL**; seluruh WARN ditinjau & didokumentasikan.

### 5.2 Skenario uji manual (staging dengan data uji)

| # | Skenario | Langkah | Ekspektasi |
| :--- | :--- | :--- | :--- |
| 1 | Login Google | Buka `/login`, masuk akun | Role sesuai, dashboard tampil |
| 2 | Pending activation | Akun baru belum aktif | Diarahkan `/pending` |
| 3 | Generate | `/proses/pengajuan` → Generate Data | Baris sesuai penerima |
| 4 | Proses Hitung | Detail → Proses Hitung | Total bruto/PPh/BPJS/netto terisi |
| 5 | Lock | Klik Kunci | Edit/hitung nonaktif |
| 6 | Penetapan | `/proses/pencairan` Select All + pernyataan | Nomor `CAIR/YYYY-MM/OPD/001` |
| 7 | Outbound API | `GET /external/pencairan/summary` + `X-API-Key` | Hanya data APPROVED |
| 8 | Revoke | Super Admin revoke + alasan | Data hilang dari API |
| 9 | Cetak F4 | B.1–B.6, C.1, Bukti Penetapan | Ukuran 330×215 / 215×330 mm |
| 10 | RBAC | Admin OPD akses OPD lain | 403 |
| 11 | Maintenance | Aktifkan maintenance | Operasi tulis ditolak |
| 12 | Backup | Setting → Buat Backup | File `.zip.enc` + checksum |

### 5.3 Dry-run otomatis (gladi bersih)

```bash
docker compose exec backend python -m scripts.dry_run_go_live --periode 2026-12
```

Skrip membuat OPD uji `DRY-RUN`, menjalankan **11 langkah**: parameter periode →
master OPD → PTKP + Hard-Lock → data pendukung → Generate → Proses Hitung →
Lock → Penetapan Pencairan → Outbound API → Revoke → Cetak F4, lalu
**membersihkan seluruh data uji** (audit trail tetap tersimpan).

Target: **11 langkah PASS, 0 gagal**. Jalankan minimal sekali di staging
sebelum rilis produksi.

---

## 6. Rilis

- [ ] Umumkan **freeze input** (mis. H-1 pukul 17.00 WIB).
- [ ] Backup terenkripsi terakhir sukses + salinan offsite.
- [ ] Deploy image final (`git tag v1.0.0` → `docker compose build && up -d`).
- [ ] `alembic upgrade head` dijalankan; catat revisi.
- [ ] `check_go_live` → 0 FAIL.
- [ ] Maintenance Mode **nonaktif**.
- [ ] Smoke test publik: login, dashboard, satu PDF.
- [ ] Umumkan go-live + kanal bantuan.

---

## 7. Rollback

1. `docker compose down`.
2. `git checkout <tag sebelumnya>` → `docker compose build && up -d`.
3. Bila migrasi tidak kompatibel mundur: restore backup terenkripsi
   (Setting → Restore / `POST /settings/restore` dengan konfirmasi `RESTORE`).
4. Verifikasi `check_go_live` + smoke test.
5. Catat insiden di log operasional.

---

## 8. Monitoring Pasca-Rilis

| Frekuensi | Aktivitas | PIC |
| :--- | :--- | :--- |
| Harian | Cek `/healthz`, backup sukses, error log backend | Tim IT |
| Harian | Audit Trail (`/monitoring/log-aktivitas`) untuk revoke/hapus | Admin Utama |
| Mingguan | API access log mitra, API key kedaluwarsa | Admin Utama |
| Bulanan | Review user aktif/nonaktif, rotasi API key | Super Admin |
| Bulanan | Uji restore backup di staging | DBA |

Ambang eskalasi: error rate > 1% (15 menit), kegagalan backup 2× berturut,
atau revoke pencairan tanpa tiket → eskalasi ke Super Admin & BKPSDM.

---

## 9. Sign-Off

| Peran | Nama | Tanggal | Paraf |
| :--- | :--- | :--- | :--- |
| Kepala BKPSDM | | | |
| Kepala Diskominfo | | | |
| Super Admin aplikasi | Teguh Prasetyo | | |
| DBA / Tim IT | | | |

---

## 10. Kontak Darurat

| Kebutuhan | Kontak |
| :--- | :--- |
| Pengembang aplikasi | Teguh Prasetyo — teguhe@gmail.com / @teguhe |
| Tim IT / server | |
| DBA PostgreSQL | |
| BKPSDM (kebijakan TPP) | |
