# Implementation Task Breakdown (`tasks.md`)
## Aplikasi e-TPP ASN Pemerintah Kota Salatiga

---

## Phase 1: Inisialisasi Proyek, Docker AlmaLinux, & Fondasi Design System (`design.md`)
- [x] **1.1** Buat struktur monorepo (`/backend`, `/frontend`, `/docker`, `.env.example`, `docker-compose.yml` untuk FastAPI dan Nginx+Vite build di AlmaLinux yang terhubung ke database eksternal non-Docker).
- [x] **1.2** Inisialisasi proyek Frontend (React + Vite + TypeScript + Tailwind CSS + TanStack Table + React Query + `react-i18next` + Lucide React + Firebase SDK).
- [x] **1.3** Konfigurasi font **Inter** dan **JetBrains Mono** (`tabular-nums`), serta definisikan seluruh CSS Variables Light Mode & Dark Mode persis sesuai `design.md` (termasuk script anti-FOUC di `index.html`).
- [x] **1.4** Bangun komponen dasar bergaya Impeccable high-density ledger: `LedgerPanel`, `DockedToolbar`, `CompactDataGrid` (sticky header, frozen columns, baris `32px`, footer summary, serta pagination wajib di setiap tabel), `SelectionDataGrid` (checkbox Select All/Partial + sticky live summary bar + pagination), `Badge`, dan `SkeletonTable`.
- [x] **1.5** Bangun App Shell wajib: **Collapsible Sidebar** (desktop icon-only + mobile drawer), **Top Navbar** dengan selector **ID/EN**, **Dark/Light Toggle**, dan **Google User Profile Dropdown** (foto Google, nama, email, About App, tombol **Sign Out** paling bawah).
- [x] **1.6** Bangun **About App Modal** (versi, build, regulasi, kredit: Teguh Prasetyo, `teguhe@gmail.com`, `@teguhe`), **Floating Toast Notification System**, dan **Destructive Confirmation Modal** (tombol merah).
- [x] **1.7** Siapkan stylesheet **`@media print` khusus F4 (`215mm × 330mm`)** sesuai `design.md`.

### Changelog & Handoff — Phase 1 ✅
**Status:** Selesai & terverifikasi — `tsc --noEmit` 0 error, `vite build` sukses, `vitest` 2/2 lulus, `eslint` 0 error, `docker compose config` valid, sintaks backend Python OK.

**Struktur yang dibuat:**
- `frontend/` — React 18 + Vite 6 + TypeScript 5.6 + Tailwind 3.4 + TanStack Table 8 / Query 5 + i18next + Firebase SDK.
- `backend/` — skeleton FastAPI (`GET /api/v1/health`) + konfigurasi `pydantic-settings` (`app/core/config.py`).
- `docker/` — `Dockerfile.backend` (multi-stage, non-root), `Dockerfile.frontend` (Vite build → Nginx), `nginx.conf` (SPA fallback + proxy `/api`).
- `docker-compose.yml` — layanan `backend` + `frontend`, PostgreSQL eksternal (non-Docker), healthcheck kedua layanan.
- `.env.example` — seluruh variabel (DB, Firebase, API Penerima TPP, Telegram, backup, `VITE_*`).
- `frontend/src/styles/` — `tokens.css` (Salatiga Civic Ledger), `global.css`, `print.css` (F4 215mm × 330mm).
- `frontend/src/components/ledger/` — `LedgerPanel`, `DockedToolbar`, `Pagination`, `CompactDataGrid`, `SelectionDataGrid`.
- `frontend/src/components/ui/` — `Badge`, `SkeletonTable`, `Modal`, `DestructiveConfirmModal`, `AboutAppModal`.
- `frontend/src/layout/` — `AppShell`, `Sidebar` (collapsible + drawer mobile), `TopUtilityBar`, `LanguageSwitcher`, `ThemeToggle`, `UserProfileDropdown`.
- `frontend/src/context/` — `ThemeContext` (anti-FOUC), `AuthContext` (mock, Phase 3), `ToastContext` (auto-dismiss 4.5s + pause hover).
- `frontend/src/i18n/` — `id.json` & `en.json` lengkap.

**Keputusan desain terkonfirmasi:** palet Salatiga Civic Ledger dengan aksen teal gelap (Light `#0B4646`, Dark `#218377`); baris grid **28px** (ultra-compact, token `--grid-row-height`); tipografi **Plus Jakarta Sans** + fallback **Inter** + **JetBrains Mono** `tabular-nums`.

**Kontrak endpoint sementara:** `GET /api/v1/health` → `{ status, app, version, build, environment, timestamp }`.

**Catatan untuk Phase 2:** koneksi `DATABASE_URL` (asyncpg) serta inisialisasi engine/seeder disiapkan di `app/main.py::lifespan`. Firebase SDK belum diimpor (chunk `vendor-firebase` dihapus sampai Phase 3). Setiap teks UI baru wajib ditambahkan sinkron ke `id.json` & `en.json`.

## Phase 2: Skema Database PostgreSQL, Migrasi Alembic, & Seeding Regulasi
- [x] **2.1** Inisialisasi proyek Backend FastAPI (struktur modular: `core/`, `models/`, `schemas/`, `services/`, `api/v1/`).
- [x] **2.2** Buat seluruh model SQLAlchemy 2.0 dan migrasi Alembic sesuai DDL di `prd.md` (`users`, `system_settings`, `calculation_parameters`, `master_opd`, `master_tpp_tariffs`, master bulanan, `ptkp_annual_locks`, `master_ptkp_annual`, `master_special_final_tpp`, `pengajuan_master`, `pengajuan_detail`, `api_keys`, `api_access_logs`, `activity_logs`, `backup_logs`).
- [x] **2.3** Buat seeder data regulasi 2026:
  - Tabel tarif **TER PPh 21** (Kategori A, B, C — PP 58/2023) & bracket Pasal 17 UU HPP.
  - Tarif **Basic & Besaran TPP 2026** dari SK Wali Kota No. 800.1.12/491/2025 (Lampiran I PNS, Lampiran II PPPK Penuh Waktu, Lampiran III TPP Tambahan — gunakan nominal `besaran_tpp` tetap agar bebas typo baris Inspektorat).
  - Setting default awal (`max_period = '2027-12'`, `maintenance_mode = false`) & parameter default SE TPP 2026.
- [x] **2.4** Implementasikan skema multi-riwayat pengajuan (`batch_no`, `jenis_pengajuan` pada `pengajuan_master`) serta tabel **`pencairan_approvals`** dan **`pencairan_approval_items`** lengkap dengan partial unique index `uq_active_pencairan_periode_nip`.

### Changelog & Handoff — Phase 2 ✅
**Status:** Selesai & terverifikasi — `ruff check` 0 error, `compileall` bersih, `alembic upgrade head --sql` sukses (26 tabel + 1 partial index), paritas metadata ↔ SQL migrasi **OK**, seeder `--dry-run` berjalan.

**Struktur backend yang dibuat:**
- `app/core/config.py` (pydantic-settings), `app/core/database.py` (engine async + `get_db`).
- `app/models/` — 25 model SQLAlchemy 2.0: `base` (konvensi penamaan), `user`, `system`, `master_data`, `ptkp`, `pengajuan`, `pencairan`, `api_key`, `audit`. Seluruh kolom moneter/persentase memakai `Numeric`/`Decimal` (larangan `float`).
- `alembic/` — `env.py` (async, URL dari env/`.env`), 3 revisi: `0001_core` → `0002_master` → `0003_pengajuan`.
- `app/seeds/` — `defaults.py` (setting & parameter SE 2026), `pph17.py`, `ter.py`, `seed.py` (CLI `--dry-run`, `--with-ter`, `--with-sample-opd`), dataset `data/*.json`.
- `backend/README.md` — panduan setup, perintah, dan catatan dataset TER.

**Kontrak data kunci:**
- `pengajuan_master` mendukung multi-riwayat via `(periode, unit_id, batch_no)` + `jenis_pengajuan` (`INDUK`/`SUSULAN`/`REVISI`).
- `uq_active_pencairan_periode_nip` — partial unique index `(periode, nip) WHERE is_active_approved = TRUE` (anti-pencairan ganda per NIP per periode).
- Seeder default: 8 `system_settings`, 14 `calculation_parameters` (12 bulan + periode 13 & 14), 5 bracket Pasal 17 UU HPP.

**⚠️ Status data regulasi:**
1. ✅ **Dataset TER PP 58/2023 Kategori A/B/C — SELESAI.** Diterima dari pengguna (`ter_pp58_2023-v2.json`) dan diintegrasikan ke `app/seeds/data/ter_pp58_2023.json` dengan `verified: true` — **125 bracket** (A=44, B=40, C=41; tarif 0%–34%). Integritas dijaga `tests/test_ter_dataset.py` (kontinuitas lapisan, jumlah bracket, monotonisitas tarif). Seeder memuatnya via `--with-ter`.
2. ⏳ **Nominal Basic & Besaran TPP SK 491/2025** (Lampiran I/II/III) masih ditunggu; tabel `master_tpp_tariffs` siap menerima data.

**Catatan untuk Phase 3:** `app/main.py::lifespan` menjadi tempat inisialisasi/penutupan engine; dependency `get_db` sudah tersedia untuk RBAC & Auth Firebase.

## Phase 3: Autentikasi Firebase, RBAC, Audit Trail, & Core Settings Backend
- [x] **3.1** Implementasi endpoint `/auth/google-login` dengan verifikasi Firebase Admin SDK, sinkronisasi `photo_url`, dan aturan otomatis `teguhe@gmail.com` → `super_admin` aktif.
- [x] **3.2** Implementasi dependency RBAC (`require_roles`, `require_permission` untuk custom menu Admin Kota, validasi kepemilikan `unit_id` untuk Admin OPD), guard **Maintenance Mode**, dan guard **Periode Maksimal**.
- [x] **3.3** Implementasi service **Activity Logger (Audit Trail)** & endpoint `/audit/activity-logs`.
- [x] **3.4** Implementasi endpoint Setting:
  - `Periode Maksimal` (**Super Admin only**).
  - `Notifikasi Telegram` (**Super Admin only**, enkripsi bot token, helper async kirim alert, endpoint test send).
  - `Master Pengguna` (ubah role, `unit_id`, checklist akses menu, aktif/nonaktif).
  - `Parameter Perhitungan` per periode (TL1–TL4, PSW1–PSW4, TMK, Hukdis 1–3, Cuti Sakit %, NRB % + toggle, Tanggal Aktif ASN, Batas Atas BPJS, kebijakan THR/13).
- [x] **3.5** Implementasi **Outbound API Key Management** (generate hash SHA-256, terikat `owner_email`, `expires_at`, scopes `tpp:read` & `pencairan:read`, revoke) dan middleware validasi `X-API-Key` + pencatatan `api_access_logs`.
- [x] **3.6** Implementasi **Encrypted Backup (`pg_dump` + ZIP + AES-256-GCM)**, **Restore Database**, dan **Maintenance Mode** (khusus `super_admin` & `admin_utama`).

### Changelog & Handoff — Phase 3 ✅
**Status:** Selesai & terverifikasi — **59 test pytest lulus**, `ruff check` 0 error, `compileall` bersih, OpenAPI memuat 17 endpoint Phase 3.

**Endpoint yang dibuat:**
| Method | Endpoint | Akses |
| :--- | :--- | :--- |
| POST | `/api/v1/auth/google-login` | Public (Firebase ID token) |
| GET | `/api/v1/auth/me` | Authenticated |
| GET/PUT | `/api/v1/settings/max-period` | **Super Admin only** |
| GET/PUT | `/api/v1/settings/maintenance` | Super Admin & Admin Utama |
| GET/PUT | `/api/v1/settings/telegram` | **Super Admin only** |
| POST | `/api/v1/settings/telegram/test` | **Super Admin only** |
| GET | `/api/v1/settings/parameters` | Authenticated |
| GET/PUT | `/api/v1/settings/parameters/{periode}` | Baca: Authenticated · Ubah: Super Admin & Admin Utama |
| GET/PATCH | `/api/v1/settings/users[/{id}]` | Super Admin & Admin Utama |
| GET | `/api/v1/audit/activity-logs` | Super Admin, Admin Utama, Admin Kota, Audit |
| GET/POST | `/api/v1/settings/api-keys` | Baca: +Admin Kota/Audit · Buat: Super Admin & Admin Utama |
| GET | `/api/v1/settings/api-keys/logs` | Super Admin, Admin Utama, Admin Kota, Audit |
| POST | `/api/v1/settings/api-keys/{id}/revoke` | Super Admin & Admin Utama |
| POST | `/api/v1/settings/backup` | Super Admin & Admin Utama |
| GET | `/api/v1/settings/backup/history` | Super Admin & Admin Utama |
| POST | `/api/v1/settings/restore` | Super Admin & Admin Utama (konfirmasi `RESTORE`) |

**Modul & aturan keamanan:**
- `app/core/security.py` — JWT HS256 (issuer + expiry), generate/hash API key SHA-256, `compare_digest`, masking rahasia.
- `app/services/encryption.py` — AES-256-GCM (kunci turunan SHA-256 dari `APP_MASTER_ENCRYPTION_KEY`), varian bytes untuk backup.
- `app/api/deps.py` — `get_current_user`, `require_roles`, `require_permission` (checklist Admin Kota), `require_unit_scope` (Admin OPD), `maintenance_guard`, `ensure_period_within_max`, `require_api_key(scope)`.
- `app/services/audit.py` — `log_activity()` append-only; semua aksi krusial tercatat.
- `app/services/backup.py` — `pg_dump` → ZIP → AES-GCM (`*.zip.enc`) + checksum SHA-256; restore via `psql` dengan konfirmasi.
- Global exception handler: `{ "detail": ..., "code": ... }` konsisten.
- Guard produksi: `FIREBASE_MOCK_MODE=true` + `APP_ENV=production` → **aplikasi menolak start**.

**Perubahan konfigurasi (`.env.example`):** `FIREBASE_MOCK_MODE`, `MOCK_USER_*`, `JWT_ALGORITHM`, `JWT_ISSUER`, `APP_MASTER_ENCRYPTION_KEY`, `MAX_PERIOD_DEFAULT`, `MAINTENANCE_MODE_DEFAULT`, `BACKUP_RETENTION_DAYS`, `PG_RESTORE_PATH`.

**Catatan untuk Phase 4:** gunakan `require_api_key("pencairan:read")` untuk endpoint `/api/v1/external/pencairan/*`; `log_api_access()` sudah tersedia. Calculation Engine cukup memanggil `ensure_period_within_max()` + cek Hard-Lock PTKP (`ptkp_annual_locks`).

## Phase 4: Master Data Backend, Calculation Engine, Penetapan Pencairan, & Export/Print Engine

> **Progres awal (sebagian 4.2):** template Excel `master_tpp_tariffs` sudah dibuat — `backend/templates/master_tpp_tariffs_template.xlsx` (13 kolom, 5 baris contoh, dropdown validasi, sheet Petunjuk & Referensi) + generator `python -m scripts.generate_templates` + parser/validator `read_master_tpp_tariffs_rows()` + 12 test. Siap diisi data resmi SK 491/2025.
>
> **Master Besaran TPP (permintaan pengguna):** form besaran TPP **bulanan** per OPD/unit/jabatan sudah dibuat — tabel `master_tpp_besaran` + migrasi `0004_besaran`, API `/api/v1/masters/tpp-besaran` (list, summary, create, update, bulk upsert, delete), dan halaman frontend `/master/besaran-tpp` (tab Struktural/Fungsional/Pelaksana, inline edit 8 komponen, simpan massal, ringkasan total, RBAC + audit trail). Backend 15 test + frontend 15 test.
>
> **Calculation Engine (4.4) — SELESAI (inti):** `app/services/tax_engine.py` (PTKP, kategori TER, lookup TER PP 58/2023, PPh 17 UU HPP, pembulatan) + `app/services/calculation_engine.py` (pagu 4 kriteria + tambahan, 80% & proteksi PPPK ganda, cuti sakit, selisih jaspel BLUD, KPT-PRK 70%/KPT-DK 30% termasuk kehadiran < 50% hanya DK, NRB, hukdis, PPh 21 TER/Pasal 17 + kelebihan bayar, PPh Final Jaspel, BPJS 1%/4% + plafon, periode 13/14 PPPK `n/12` + PPh DTP). **35 test baru** (total 177 test backend lulus), `ruff` 0 error.
>
> **Connector API Penerima TPP (4.1) & PTKP Hard-Lock (4.3) — SELESAI:** `external_tpp_api.py` (mode mock/live, kontrak `prd.md` §5.1) + `POST /api/v1/masters/recipients/sync-api` (upsert `master_tpp_recipients`); `ptkp_service.py` + endpoint `/api/v1/masters/ptkp` (list, template `.xlsx`, import, lock **wajib pernyataan Coretax**, Insert-Only ASN baru, update/delete ditolak pasca-lock) + gatekeeper `ensure_ptkp_locked()` untuk Generate/Proses Hitung. **24 test baru** (total **201 test backend lulus**), `ruff` 0 error.
>
> **Generate Data & Proses Hitung (4.6) — SELESAI:** `pengajuan_service.py` — Generate multi-batch (`INDUK`/`SUSULAN`/`REVISI`, nomor batch otomatis, filter ASN Dikecualikan + Tanggal Aktif ASN, gatekeeper PTKP), daftar/detail dengan agregat nominal, Lock/Unlock (+ notifikasi Telegram best-effort), simpan input OPD (ditolak saat terkunci), dan **Proses Hitung** yang menjalankan Calculation Engine per baris NIP (resolusi besaran TPP bulanan, agregat tahunan Pasal 17, cek lock periode sebelumnya: Admin OPD diblokir & Super/Admin Utama `force`), menyimpan snapshot immutable. Endpoint `/api/v1/pengajuan/*`. **47 test baru** (total **248 test backend lulus**), `ruff` 0 error.
>
> **Penetapan Pencairan TPP & Outbound API (4.9) — SELESAI:** `pencairan_service.py` — alur 2 tahap (`/pencairan/history-options` → `/pencairan/approve` Select All/Partial + pernyataan Admin OPD), **anti-pencairan ganda** per NIP/periode (partial unique index), snapshot immutable 4 kriteria + nomor penetapan otomatis (`CAIR/YYYY-MM/OPD/001`), **auto-lock** pengajuan, riwayat & detail penetapan, **revoke** (Super Admin/Admin Utama + notifikasi Telegram). Outbound REST API `/api/v1/external/pencairan/summary` & `/items` **wajib `X-API-Key`** (`pencairan:read`), **hanya membaca `is_active_approved = TRUE`**, dan mencatat `api_access_logs`. **21 test baru** (total **269 test backend lulus**), `ruff` 0 error.
>
> **PDF F4 & Excel Exporter (4.7) — SELESAI:** `report_renderer.py` — dokumen HTML print-ready F4 (landscape **330×215mm** untuk Lampiran B.1–B.3 & C.1; portrait **215×330mm** untuk B.4–B.6, Bukti Penetapan, Disiplin) dengan kop, tabel, total, blok tanda tangan PA/Bendahara, escape HTML; dirender ke PDF via **WeasyPrint** (dependency produksi, lazy import + fallback `?format=html`). `excel_export.py` — pemindahbukuan bank, TPP bruto (4 kriteria + potongan + netto), dan disiplin kinerja. Endpoint: `GET /pengajuan/{id}/export/pdf?lampiran=B1..B6`, `/pengajuan/{id}/export/bank-xlsx`, `/pencairan/{id}/bukti`, `/exports/bruto-xlsx`, `/exports/disiplin?format=xlsx|pdf`, `/exports/special-final` (C.1). **14 test baru** (total **283 test backend lulus**), `ruff` 0 error.
>
> **Dashboard Summary & Monitoring (4.8) — SELESAI:** `dashboard_service.py` — `GET /api/v1/dashboard/summary` (Executive Context: user/periode/PTKP lock/maintenance + 4 KPI sistem: user, periode awal/akhir, statistik TPP/PPh 21/BPJS + progres pengajuan & pencairan per OPD), serta `GET /api/v1/monitoring/tpp`, `/monitoring/pph21`, `/monitoring/bpjs` (agregasi per OPD). Admin OPD otomatis dibatasi `unit_id` miliknya; seluruh nominal `Decimal`. **13 test baru** (total **296 test backend lulus**), `ruff` 0 error.
>
> **Master Khusus PPh Final (4.5) & Importer Master Bulanan (4.2) — SELESAI:** `special_final_service.py` + endpoint `/api/v1/masters/special-final-tpp` (list, create/update/delete, **hitung otomatis**: PPh Final = Tarif% × TPP Kriteria, TPP Diterima = Kriteria − NRB − PPh Final, default PLT/Plh/Pj 20%, TUBEL 50% Basic Kelas 7, template `.xlsx` + import massal). `master_import.py` — framework importer generik untuk **6 modul** (`salaries`, `performance`, `leaves`, `disciplinary`, `nrb`, `period-flags`): template `.xlsx` + validasi baris + upsert by key, endpoint `GET /api/v1/masters/{module}/template` & `POST /api/v1/masters/{module}/import`. Generator: `python -m scripts.generate_templates` (9 template). **27 test baru** (total **323 test backend lulus**), `ruff` 0 error.
- [ ] **4.1** Implementasi connector placeholder **API Penerima TPP** (`.env` configurable + mock mode untuk pengujian lokal).
- [ ] **4.2** Implementasi **Template Generator & Bulk Importer** (`.xlsx`/`.xls` dengan header & baris contoh) untuk seluruh Master Data bulanan, PTKP, dan Master Khusus PPh 21 Final (Penerima TPP tetap via Pull API), lengkap dengan validasi baris & pesan error detail.
- [ ] **4.3** Implementasi backend **PTKP Tahunan**: Import Excel, endpoint `Lock PTKP` (wajib `statement_accepted = true`), penolakan update/delete pasca-lock, endpoint `Insert-Only` ASN baru, serta gatekeeper di proses Generate & Hitung.
- [ ] **4.4** Implementasi **Calculation Engine** presisi `Decimal` (per baris `NIP` untuk campuran TER Bulanan & Akhir Periode Pajak dalam satu pengajuan, plus cek *lock* periode sebelumnya ketat untuk Admin OPD dan *bypass* peringatan untuk Super Admin/Admin Utama):
  - Pagu TPP 4 kriteria + Tambahan SK 491 + proteksi 80% ganda PPPK + Cuti Sakit + selisih Jasa Pelayanan BLUD.
  - KPT-PRK (70%) & KPT-DK (30%) berbasis parameter periode, termasuk potongan kehadiran < 50% hari kerja (misal 40% → 10%, 30% → 20%) yang hanya memotong komponen Disiplin Kerja.
  - PPh 21 TER Bulanan, Rekonsiliasi Akhir Periode Pasal 17 (agregasi Jan–bulan akhir + Kelebihan Bayar), dan PPh 21 Final Jasa Pelayanan.
  - BPJS Kesehatan 1% PPU & 4% APBD dengan plafon batas atas dan pengurangan basis gaji.
  - Mode khusus periode `13` (TPP THR — acuan Feb) & `14` (TPP 13 — acuan Mei): proporsional `n/12` PPPK, bebas BPJS, PPh 21 DTP.
- [ ] **4.5** Implementasi modul terpisah **Master Khusus PPh 21 Final** (`Plt./Plh./Penjabat 20%`, `Tugas Belajar Beasiswa`, `PNS Penugasan`) + kalkulasi PPh Final + cetak PDF F4 **Lampiran C.1**.
- [ ] **4.6** Implementasi Proses **Generate Data** (`pengajuan_master` multi-batch & `pengajuan_detail`), Lock/Unlock pengajuan (dengan trigger notifikasi Telegram), simpan input detail Admin OPD, dan eksekusi hitung + snapshot.
- [ ] **4.7** Implementasi **PDF F4 Generator** (Lampiran B.1–B.6, C.1, Bukti Penetapan Pencairan, dan Export Disiplin) dan **Excel Exporter** (Pemindahbukuan Bank, Nominal TPP Bruto, dan Disiplin Kinerja).
- [ ] **4.8** Implementasi endpoint **Dashboard Summary** dan **Monitoring** (TPP per bulan, PPh 21, BPJS Kesehatan).
- [ ] **4.9** Implementasi Modul **Penetapan Pencairan TPP** (`/pencairan/history-options`, `/pencairan/approve` dengan validasi anti-ganda + snapshot immutable + auto-lock, `/pencairan/approvals`, `/pencairan/{id}/revoke` + Telegram alert) dan **Outbound REST API** (`/api/v1/external/pencairan/summary` & `/api/v1/external/pencairan/items`, strictly reading `is_active_approved = TRUE`).

## Phase 5: Implementasi Halaman Frontend (Sesuai `design.md`)
- [x] **5.1** Halaman **Login Google** & layar **Maintenance Mode** + layar **Menunggu Aktivasi Akun**.
- [x] **5.2** Halaman **Dashboard** dengan **Executive Context Header Strip** (sapaan personal + deskripsi aplikasi), 4 KPI Sistem (Jumlah User, Jumlah Periode, Periode Awal, Periode Akhir), statistik TPP/Pajak/BPJS, dan progres pengajuan & pencairan OPD.
- [x] **5.3** Seluruh halaman **Master Data Bulanan** (otomatis pilih periode berjalan, tombol Sync API Penerima TPP, Unduh Template `.xlsx`, dan Import Modal dengan preview error).
- [x] **5.4** Halaman **PTKP Tahunan** dengan status lock banner, **Modal Pernyataan Kesiapan Coretax** untuk Hard-Lock, dan modal **Tambah ASN Baru (Insert-Only)**.
- [x] **5.5** Halaman **Master Khusus PPh 21 Final** (3 tab: Plt./Plh./Pj. 20%, Tubel Beasiswa, PNS Penugasan) + cetak F4 Lampiran C.1.
- [x] **5.6** Halaman **Generate Data**, **Form Pengajuan TPP (Master)**, dan **Form Pengajuan TPP Detail** (ExtJS Compact Grid dengan frozen columns, inline edit TL1–TMK/Jaspel/Zakat, tombol Proses Data, dropdown Cetak PDF F4 B.1–B.6, dan Export Excel Bank).
- [x] **5.7** Halaman **Monitoring** (TPP, PPh 21, BPJS), **Form Export Data** (TPP Bruto `.xlsx`, Disiplin Kinerja `.xlsx` & `.pdf` F4 dengan filter global/OPD), dan **Log Aktivitas User**.
- [x] **5.8** Halaman **Setting**:
  - Tab `Periode Maksimal` & `Notifikasi Telegram` (hanya dirender & diakses `super_admin`).
  - Tab `Parameter Perhitungan`, `Setting Umum`, `Master Pengguna` (checklist custom menu Admin Kota + toggle aktif).
  - Tab `Manajemen API Key Outbound` (by email + expired + scopes `tpp:read`/`pencairan:read` + modal reveal key sekali + tabel Log Akses API).
  - Tab `Backup Terenkripsi, Restore & Maintenance Mode` (Super Admin & Admin Utama, dengan Destructive Modal).
- [x] **5.9** Lengkapi seluruh kunci bahasa di `locales/id.json` dan `locales/en.json`.
- [x] **5.10** Bangun halaman **Penetapan Pencairan TPP (Admin OPD)** sesuai `design.md`: dropdown **Pilih Riwayat Pengajuan**, `SelectionDataGrid` (Select All / Partial checkbox, badge hijau `Ditetapkan Cair` & disable untuk NIP sudah approved), sticky live summary bar, **Modal Pernyataan Persetujuan Admin OPD**, tab Riwayat Penetapan (badge `Tersedia di Outbound API` + cetak bukti F4), serta aksi **Batalkan (`Revoke`)** dengan Destructive Modal merah bagi Super Admin/Admin Utama.

### Progres Frontend (Phase 5)
- ✅ **5.2 Dashboard** — halaman `/dashboard` terhubung ke `GET /api/v1/dashboard/summary`: Executive Context Strip (sapaan personal, role/OPD, pill periode, status PTKP lock, quick actions), 4 KPI sistem, 4 kartu statistik (TPP bruto/netto, PPh 21, BPJS), tabel progres OPD (search, pagination, footer total), skeleton & error state, i18n ID/EN.
- ✅ **5.6 Pengajuan TPP** — `/proses/pengajuan` (filter periode/OPD/status, Generate Data modal, daftar master dengan badge Draft/Terkunci, aksi Detail & Lock/Unlock) dan `/proses/pengajuan/:id` (grid inline edit TL1–TMK, hari kerja/hadir, kehadiran %, jasa pelayanan, zakat; **Simpan Input** bulk; **Proses Hitung** + **Hitung (Force)** untuk Super/Admin Utama; dropdown **Cetak PDF B.1–B.6**; **Export Bank .xlsx**; Lock/Unlock; ringkasan total & badge kelebihan bayar).
- ✅ Form **Master Besaran TPP** (`/master/besaran-tpp`) — 3 tab jenis jabatan, inline edit 8 komponen, simpan massal, audit.
- ✅ **5.10 Penetapan Pencairan** — `/proses/pencairan`: Tab **Penetapan** (Tahap 1 pilih riwayat pengajuan → Tahap 2 `SelectionDataGrid` Select All/Partial dengan baris APPROVED disabled + badge *Ditetapkan Cair* + sticky summary bar bruto/diterima → Modal Pernyataan Admin OPD wajib centang) dan Tab **Riwayat Penetapan** (badge *Tersedia di Outbound API*, cetak **Bukti Penetapan F4**, **Revoke** dengan alasan untuk Super Admin/Admin Utama). Endpoint bantu baru `GET /api/v1/pencairan/approved-nips`.
- ✅ **5.3 Master Data Bulanan** — `/master/bulanan`: hub import 6 modul (gaji, kinerja, cuti, hukdis, NRB, flag khusus) dengan **unduh template** + upload + ringkasan hasil/error baris, serta kartu **Sync API Penerima TPP** (periode & OPD).
- ✅ **5.4 PTKP Tahunan** — `/master/ptkp`: filter tahun, banner status lock, tabel (kategori TER A/B/C + badge ASN Baru), CRUD, import template, **Modal Pernyataan Hard-Lock Coretax**, dan **Tambah ASN Baru (Insert-Only)** pasca-lock.
- ✅ **5.5 Master Khusus PPh 21 Final** — `/master/khusus-pph-final`: filter periode/OPD/kategori, tabel + total, modal CRUD 17 kolom, import template, **Hitung Otomatis**, dan **Cetak Lampiran C.1**.
- ✅ **5.7 Monitoring, Export & Log Aktivitas** — `/monitoring` (tab TPP/PPh 21/BPJS, filter periode/OPD, kartu total, export TPP Bruto & Disiplin), `/monitoring/log-aktivitas` (filter modul/aksi/email/rentang tanggal, pagination server-side, badge aksi), dan `/export` (kartu unduhan TPP Bruto `.xlsx`, Disiplin `.xlsx`/`.pdf` F4, Lampiran C.1).
- ✅ **5.8 Setting** — `/setting` dengan tab sesuai role: **Umum** (Periode Maksimal khusus Super Admin + Maintenance Mode), **Telegram** (khusus Super Admin: enabled/chat_id/token + kirim uji), **Parameter Perhitungan** (bobot TL/PSW/TMK, hukdis, cuti sakit, NRB, plafon BPJS, THR, toggle kebijakan), **Master Pengguna** (role/OPD/permission kustom/status aktif), **API Key Outbound** (buat + modal reveal key sekali + cabut + tabel log akses), dan **Backup & Restore** (backup AES-256-GCM + riwayat + modal Restore destruktif ketik `RESTORE`).
- ✅ **5.1 Auth & Guard** — `/login` (Google Sign-In Firebase live + tombol mock mode, panel brand, error handling), `/pending` (Menunggu Aktivasi Akun + Periksa Kembali + Keluar), `/maintenance` (Maintenance Mode + bypass Super Admin), serta `RequireAuth` guard (inisialisasi sesi, redirect login, cek `is_active`, maintenance non-Super Admin). `AuthProvider` mendukung token JWT + `/auth/me` dan Firebase popup dinamis.
- ✅ **5.9 i18n** — paritas kunci `id.json` dan `en.json` **694/694** tanpa selisih, mencakup seluruh halaman Phase 5.
- Frontend **37 test lulus**, `tsc` 0 error, `vite build` sukses.

## Phase 6: Pengujian, Verifikasi Regulasi, & Persiapan Deployment AlmaLinux
- [ ] **6.1** Tulis & jalankan unit test Pytest untuk seluruh skenario Calculation Engine (reguler, potongan maksimal 70%/30%, BLUD Jaspel, rekonsiliasi Desember, kelebihan bayar, THR/13 PPPK `n/12`, dan Plt 20% PPh Final).
- [x] **6.2** Tulis test integrasi keamanan RBAC, **Penetapan Pencairan** (Select All/Partial, blokir double-approve 1 NIP/periode, revoke & re-approve, isolasi Outbound REST API hanya baca `APPROVED`), Periode Maksimal, PTKP Hard-Lock, Super Admin exclusive routes, dan Outbound API Key expiry + logging.
- [x] **6.3** Uji cetak visual (`@media print` & PDF download) ukuran kertas **F4 (`215mm × 330mm`)** untuk Lampiran B.1–B.6, C.1, Bukti Penetapan Pencairan, dan Disiplin Kinerja.
- [x] **6.4** Uji `docker compose up --build` (multi-stage build, healthcheck FastAPI/Nginx & koneksi ke database eksternal) dan tulis panduan deployment `README-DEPLOY.md` khusus VPS AlmaLinux (termasuk firewalld, akses host database eksternal, & SELinux volume flags `:Z`).

### Progres Phase 6 (QA & Deployment)
- ✅ **CI GitHub Actions** (`.github/workflows/ci.yml`): job backend (`compileall`, `ruff`, `pytest`, `alembic upgrade head --sql`) dan frontend (`tsc --noEmit`, `eslint`, `vitest`, `vite build` + artefak `dist`).
- ✅ **`README-DEPLOY.md`** lengkap: prasyarat AlmaLinux, instalasi Docker + firewalld, PostgreSQL eksternal (`pg_hba`, uji koneksi), konfigurasi `.env` produksi (SECRET_KEY, Firebase service account, `VITE_ENABLE_MOCK_AUTH=false`), build & migrasi & seed, reverse proxy TLS (Caddy/Nginx, `client_max_body_size`), verifikasi pasca-deploy, backup terjadwal + offsite, prosedur update/rollback, troubleshooting, dan checklist keamanan.
- ✅ **Validasi `docker compose config`** (backend + frontend, healthcheck, `extra_hosts: host.docker.internal:host-gateway`, volume backup `:Z`) menggunakan `.env.example`; default `VITE_APP_BUILD` diperbarui ke `2026.12.12-phase5`.
- ✅ **Test guard QA** (`tests/test_guards.py`): dependency `require_roles`, `require_permission`, `ensure_unit_access`, konsistensi matriks permission — total backend **341 test lulus**, `ruff` 0 error.
- ✅ **PostgreSQL 16.16 lokal (Windows, tanpa Administrator)** — binari portable + `scripts/local-postgres.ps1` (init/start/stop/status/reset) + `scripts/bootstrap_local_db.py` (pg8000, karena embedded binari tanpa `psql`). Migrasi 4 revisi Alembic + seed sukses (8 settings, 14 parameter, 5 PPh 17, 125 TER, 5 OPD contoh); smoke API nyata `/healthz`, `/api/v1/health`, `/auth/me`, `/dashboard/summary`, `/masters/ptkp` **200 OK**.
- ✅ **2 bug produksi ditemukan lewat DB nyata & diperbaiki**: `get_session_factory()` gagal `NameError: AsyncSession` (impor hanya TYPE_CHECKING) dan `app/seeds/seed.py` mengimpor `SessionLocal` yang tidak ada → `get_session_factory()`. Regression test `tests/test_database.py`. Total backend **344 test lulus**.
- ✅ **Test integrasi PostgreSQL 6.2** — `tests/integration/` (marker `integration`, opt-in via `TPP_TEST_DATABASE_URL`, transaksi di-rollback): approve pencairan (snapshot immutable + auto-lock + nomor penetapan), **anti double-approve** 1 NIP/periode, tolak baris belum dihitung, **revoke** menarik data dari Outbound + **re-approve** setelah revoke (partial unique index), guard Periode Maksimal dari setting DB, **PTKP Hard-Lock** (ubah/hapus ditolak pasca-lock, Insert-Only ASN baru, lock ganda ditolak), **RBAC isolasi unit** (Admin OPD ditolak menulis OPD lain, diizinkan unit sendiri), serta **Outbound API**: API key wajib/scope/expired/revoked, summary & items **hanya APPROVED**, revoke langsung menghilangkan data, dan `api_access_logs` tercatat — **17 test integrasi lulus**.
- ✅ **Bug nyata ketiga diperbaiki** (ditemukan test integrasi): `create_special_final` gagal `TypeError: multiple values for keyword argument 'tarif_pph_final'` karena `model_dump()` masih memuat field tersebut → `data.pop("tarif_pph_final")`.
- ✅ **CI job `integration`** — service `postgres:16`, `alembic upgrade head`, seed, lalu `pytest tests/integration`.
- ✅ **Verifikasi cetak F4 (6.3)** — `backend/scripts/verify_print.py`: render 9 dokumen (B.1–B.6, C.1, Bukti Penetapan, Disiplin) via **Chromium Playwright** yang menghormati CSS `@page`, lalu validasi ukuran PDF dengan `pypdf` **dan** kata kunci teks (judul, NIP/nama, TOTAL, nomor penetapan). Hasil: **9/9 OK** — landscape **329,9 × 214,9 mm** (target 330 × 215), portrait **214,9 × 329,9 mm** (target 215 × 330). Artefak HTML/PDF/PNG di `backend/artifacts/print-preview/` (gitignored). Selain itu **WeasyPrint di container produksi** menghasilkan PDF F4 **330,0 × 215,0 mm** dengan konten lengkap.
- ✅ **Docker Compose up --build terverifikasi (6.4)** — build multi-stage backend & frontend sukses; `docker compose ps` **backend + frontend healthy**; Nginx `/healthz` & proxy `/api/v1/health` 200; backend↔PostgreSQL eksternal via `host.docker.internal` (query nyata pada `/dashboard/summary` & `/masters/ptkp`); log SQL tampil. Dua konflik dependensi produksi ditemukan & diperbaiki: `python-dotenv 1.0.1 → 1.2.2` (dibutuhkan pydantic-settings 2.16.4) dan `httpx 0.29.0 → 0.28.1` (dibutuhkan firebase-admin 7.8.0). Konfigurasi lokal (`.env` → 127.0.0.1, PostgreSQL `localhost` only) dipulihkan setelah uji.
- ✅ **Phase 6 SELESAI** — seluruh item 6.1–6.4 terpenuhi; sisa pekerjaan hanyalah data operasional (nominal SK 491/2025, Firebase service account) dan deployment ke VPS.
- ✅ **Bonus — E2E UI Smoke** — `scripts/seed_demo_data.py` (data demo 2 ASN: PTKP+lock, penerima, besaran, gaji, kinerja → Generate + Proses Hitung) dan `scripts/ui_smoke.py` (Playwright): **5/5 halaman OK** — Dashboard, daftar Pengajuan, detail Pengajuan (inline edit & total), Monitoring, PTKP — dengan data nyata **TPP bruto Rp 18.000.000**, BPJS **Rp 148.000 + Rp 592.000**, netto **Rp 17.852.000**. Screenshot tersimpan di `backend/artifacts/ui-preview/` (gitignored).
- ✅ **Bonus — Go-Live Readiness** — `scripts/check_go_live.py` memeriksa **19 item** (migrasi, OPD, parameter, TER/PPh17, tarif & besaran, penerima, PTKP+lock, Super Admin, max period, maintenance, API key, backup, APP_ENV, SECRET_KEY, Firebase mock, encryption key, DEBUG) dengan exit code; laporan lokal: **0 FAIL / 5 WARN** (sesuai lingkungan dev) + dokumen [`GO-LIVE.md`](GO-LIVE.md) (checklist rilis, urutan input master, 12 skenario uji, rollback, monitoring, sign-off).
- ✅ **Bonus — Template Import Besaran TPP** — `xlsx_besaran.py` + endpoint `GET /masters/tpp-besaran/template` & `POST /masters/tpp-besaran/import` (upsert per periode+OPD+unit+jabatan+jenis, validasi baris, audit), panel import di halaman **Master Besaran TPP**, generated template `master_tpp_besaran_template.xlsx` (13 kolom, 2 baris contoh) — siap diisi nominal **SK 491/2025**. **8 test baru** (total backend **352 test**).
- ✅ **Bonus — Dry-Run Go-Live otomatis** — `scripts/dry_run_go_live.py` menjalankan **11 langkah** gladi bersih pada OPD `DRY-RUN`: parameter → OPD → PTKP+lock → data pendukung → Generate → Hitung (bruto Rp 18.000.000) → Lock → Penetapan `CAIR/2026-12/DRY-RUN/001` → Outbound API (2 record) → Revoke (hilang dari API) → Cetak F4. **11/11 PASS**, lalu seluruh data uji dibersihkan otomatis (audit trail tetap tersimpan; verifikasi DB: 0 residu `DRY-RUN`, data demo utuh).
- ✅ **Revisi Master Besaran TPP — tiga form terpisah + struktur induk/unit (permintaan pengguna)** — migrasi `0005_besaran_induk`: `kode_opd/kode_unit/kode_jabatan` → **`induk_id`/`unit_id`/`jabatan_id`** + label **`nama_unit`/`nama_jabatan`**, tabel baru **`master_unit`** (hierarki induk OPD → unit posisi). **Tiga form & template terpisah**: Struktural (pilih induk+unit, `jabatan_id` otomatis = `unit_id`, nama unit/jabatan terisi otomatis dari `master_unit`), Fungsional, dan Pelaksana (jabatan_id + nama jabatan manual). Import menerima `.xlsx` per jenis **atau `.csv`** (pemisah `;`/`,`, alias kolom data sumber `opd_id`/`kode_opd`/`beban_kerja_tambahan`, nominal `1.500.000`) dan otomatis mengisi `master_unit`. Endpoint baru `GET /masters/units`, `?jenis=` pada template/import. Pencocokan besaran diperbaiki: prioritas `jabatan_id` (raw payload) → `nama_jabatan` → `unit_id` → `jabatan_id` == `unit_id` (struktural). Verifikasi impor **sample 593 baris struktural: 593 OK / 0 error**, `master_unit` 593 baris, rollback bersih. Backend **365 unit test + 18 integrasi lulus**, frontend **42 test**, `ruff`/`tsc`/`eslint` bersih, build sukses.

- ✅ **Fix input nominal grid (permintaan pengguna)** — `CompactDataGrid` merender isi sel lewat `renderCellContent()` (panggil renderer sebagai fungsi, bukan `React.createElement` dari `flexRender`) karena `@tanstack/react-table` v8.20 menganggap semua fungsi `cell` sebagai komponen; identitas fungsi yang berubah tiap kolom dibangun ulang memaksa React mengganti DOM input → fokus hilang dan hanya 1 digit yang tersimpan. Kini **MoneyInput & CountInput dapat diisi hingga 8+ digit** (verified Playwright: besaran grid `87654321`, pengajuan detail `18000000`, fokus tetap). Regresi test baru `compactDataGrid.test.tsx` (43 test frontend).
- ✅ **PDF F4 lokal tanpa WeasyPrint (permintaan pengguna)** — `render_pdf()` kini memakai pemilihan mesin otomatis (`PDF_RENDERER=auto`): **WeasyPrint** bila pustaka GTK tersedia (Docker produksi), jika tidak **fallback Chromium/Playwright** (thread terpisah, `prefer_css_page_size` agar tetap F4). Verifikasi endpoint nyata: `GET /pengajuan/46/export/pdf?lampiran=B1&format=pdf` → **PDF 329,9 × 214,9 mm** dan `B4` → **214,9 × 329,9 mm** (pypdf), `?format=html` tetap 200. 6 test baru `test_pdf_renderer.py`.
