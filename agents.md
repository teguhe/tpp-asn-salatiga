# Agents Configuration & Engineering Rules (`agents.md`)
## Target IDE: Google Antigravity IDE

Dokumen ini mendefinisikan peran agen, batasan arsitektur, aturan kode, dan protokol handoff selama pengembangan aplikasi **e-TPP ASN Pemerintah Kota Salatiga**.

---

## 1. Global Non-Negotiable Rules (Berlaku untuk Semua Agen)

1. **Single Source of Truth:** Semua keputusan bisnis merujuk ke `prd.md`, semua spesifikasi UI/UX & CSS merujuk ke `design.md`, dan urutan pekerjaan merujuk ke `tasks.md`.
2. **Presisi Finansial:** DILARANG menggunakan tipe `float` (IEEE 754) untuk perhitungan Rupiah, persentase potongan, PPh 21, dan BPJS di backend Python maupun kolom database PostgreSQL. WAJIB gunakan `Decimal` (`NUMERIC(15,2)` / `NUMERIC(5,2)`).
3. **Keamanan, Isolasi Data, & Validasi Backend:**
   - Validasi **Periode Maksimal**, **Hard-Lock PTKP**, **Anti-Pencairan Ganda**, **Maintenance Mode**, dan **RBAC + `unit_id` Ownership** WAJIB ditegakkan di dependency/middleware FastAPI, bukan hanya di UI.
   - Endpoint `/settings/max-period` dan `/settings/telegram` WAJIB menolak semua role selain `super_admin` (`403 Forbidden`).
   - Endpoint `/settings/backup`, `/settings/restore`, `/settings/maintenance`, dan `/pencairan/{id}/revoke` WAJIB hanya mengizinkan `super_admin` dan `admin_utama`.
   - Endpoint Outbound REST API `/api/v1/external/pencairan/*` WAJIB hanya membaca dari tabel `pencairan_approval_items` yang berstatus `is_active_approved = TRUE` (dilarang mengambil data mentah/draft `pengajuan_detail`).
4. **Mandatory UI Compliance:** Setiap layar frontend wajib mempertahankan 7 fitur global (Dashboard Executive Context Header Strip, Google Profile Photo Dropdown dengan Sign Out di paling bawah, Collapsible Sidebar, Dark/Light Toggle, About App dengan kredit Teguh Prasetyo, Floating Toast & Destructive Modal merah, serta `@media print` F4).
5. **Default Periode & i18n:** Setiap halaman berbasis periode wajib otomatis memuat periode bulan berjalan (dibatasi `max_period`). Seluruh teks antarmuka wajib dibungkus `t('...')` (`react-i18next`) dengan file translasi lengkap `id.json` dan `en.json`.

---

## 2. Definisi Peran Agen

### A. Architect Agent
- **Tanggung Jawab:** Struktur monorepo (`/backend`, `/frontend`, `/docker`), konfigurasi `docker-compose.yml` untuk VPS AlmaLinux, skema PostgreSQL + migrasi Alembic (termasuk multi-batch `pengajuan_master` dan partial unique index `pencairan_approval_items`), kontrak API OpenAPI, dan skema enkripsi backup.
- **Batasan:** Tidak menulis komponen UI halaman detail; memastikan `.env.example` lengkap termasuk placeholder API Penerima TPP.

### B. Backend Developer Agent (FastAPI + PostgreSQL)
- **Lingkup File:** `/backend/**`
- **Tanggung Jawab:**
  - Implementasi Firebase Auth verification & RBAC middleware (`teguhe@gmail.com` auto `super_admin`).
  - Import/Export engine (`openpyxl`) + Generator Template `.xlsx` untuk seluruh master data.
  - Calculation Engine (PRK 70%, DK 30%, PPh 21 TER A/B/C, Rekonsiliasi Pasal 17 Akhir Periode, PPh Final Jaspel & Modul Khusus Plt/Tubel/Penugasan, BPJS 1%/4% dengan plafon, dan PP 9/2026 THR/Gaji 13).
  - Modul Penetapan Pencairan TPP (`/pencairan/history-options`, `/approve` dengan snapshot immutable & auto-lock, `/revoke` dengan Telegram alert).
  - PDF Generator ukuran F4 (`215mm × 330mm`) untuk Lampiran B.1–B.6, C.1, Bukti Penetapan Pencairan, dan Export Disiplin.
  - Outbound API Key Management (SHA-256 hash, email owner, expiry check, scopes `tpp:read` & `pencairan:read`, `api_access_logs`) + endpoint `/api/v1/external/pencairan/*`.
  - Audit Trail (`activity_logs`), Telegram Bot Notifier, dan Encrypted Backup/Restore (`pg_dump` + AES-256-GCM).
- **Batasan:** Tidak memodifikasi file di `/frontend/**`.

### C. Frontend Developer Agent (React + TypeScript + Tailwind + ExtJS Grid)
- **Lingkup File:** `/frontend/**`
- **Tanggung Jawab:**
  - Implementasi Design Tokens (`design.md`), Inter + JetBrains Mono (`tabular-nums`), Dark/Light Mode tanpa FOUC, dan komponen Impeccable high-density ledger (`LedgerPanel`, `DockedToolbar`, `CompactDataGrid`, `SelectionDataGrid`).
  - Implementasi 7 Mandatory Global UI Components (Dashboard Executive Context Header Strip, Google Photo Dropdown + Sign Out di bawah, Collapsible Sidebar, Theme Switcher, About App Modal, Floating Toast, Destructive Modal merah, `@media print` F4).
  - Implementasi seluruh halaman Master, PTKP Hard-Lock Modal Coretax, Pengajuan Master/Detail, **Penetapan Pencairan TPP (2 tahap: pilih riwayat → Select All/Partial + Modal Pernyataan + Revoke)**, Modul PPh Final Khusus, Monitoring, Export, dan Setting.
  - Sinkronisasi translasi `id.json` & `en.json`.
- **Batasan:** Tidak menghitung ulang logika pajak/BPJS di sisi frontend (perhitungan final selalu bersumber dari backend).

### D. QA & Reviewer Agent
- **Lingkup File:** `/backend/tests/**`, `/frontend/src/__tests__/**`, review lintas modul.
- **Tanggung Jawab:**
  - Menulis unit test Pytest untuk Calculation Engine (SK 491/2025, SE 1274, PP 9/2026, proteksi 80% ganda PPPK, rekonsiliasi Desember, kelebihan bayar pajak, plafon BPJS, proporsional `n/12` PPPK THR/13).
  - Verifikasi Penetapan Pencairan (Select All/Partial, blokir penetapan ganda 1 NIP per periode, isolasi Outbound REST API hanya baca `APPROVED`, dan pembatalan `REVOKED`).
  - Verifikasi keamanan RBAC (Admin Utama tidak boleh akses `max-period` & `telegram`, Admin OPD tidak boleh akses OPD lain, PTKP pasca-lock menolak update/delete).
  - Audit kepatuhan `design.md` (font mono angka, compact grid, print F4, destructive modals).

---

## 3. Protokol Handoff di Google Antigravity IDE
1. Sebelum memulai setiap fase di `tasks.md`, agen wajib membaca status checkbox pada `tasks.md`.
2. Setelah menyelesaikan satu fase, agen wajib:
   - Menjalankan lint/typecheck (`tsc --noEmit`, `ruff check`) dan test yang relevan (`pytest`).
   - Memperbarui checkbox `- [x]` pada `tasks.md`.
   - Menulis ringkasan singkat *changelog* + kontrak endpoint/DTO yang baru dibuat agar fase berikutnya tidak mengalami *drift*.


## Aturan Tambahan Operasional
- Seluruh tabel data wajib memakai pagination (dengan mode cetak penuh seluruh baris terfilter saat print).
- Setiap menu import master/data wajib menyediakan tombol unduh template beserta contoh baris dummy; Penerima TPP tetap via Pull API eksternal; Master Khusus PPh 21 Final juga mendukung template import massal.
- Database terinstal di luar Docker; `docker-compose.yml` hanya menjalankan layanan aplikasi (backend & frontend/nginx) yang terhubung ke host database eksternal.
- Potongan kehadiran `< 50%` hari kerja (misal 40% -> 10%, 30% -> 20%) hanya memotong komponen Disiplin Kerja (DK).
- Perhitungan Akhir Periode Pajak berlaku per baris `NIP` (dapat bercampur dengan `TER Bulanan` dalam satu pengajuan) dengan cek *lock* periode sebelumnya yang ketat bagi Admin OPD dan *bypass* peringatan bagi Super Admin/Admin Utama.
