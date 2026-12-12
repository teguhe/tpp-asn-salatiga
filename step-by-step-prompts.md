# Step-by-Step Execution Prompts (Phase 1 – Phase 6 — Impeccable Integrated)

Gunakan prompt berikut secara berurutan di **Google Antigravity IDE** setelah fase sebelumnya selesai diverifikasi.

---

## Prompt Phase 1 — Fondasi Monorepo, Custom Design Tokens, & `/teach-impeccable`

```markdown
Lanjutkan ke **Phase 1 (`1.1` s.d. `1.7`)** pada `tasks.md`.
Merujuk ketat pada `design.md` (Impeccable Custom Enterprise Ledger Theme — **tanpa boilerplate UI generik dan tanpa Executive Context Header Strip**), `prd.md`, dan `agents.md`:
1. Inisialisasi struktur monorepo (`/backend`, `/frontend`, `/docker`, `.env.example`, `docker-compose.yml` untuk FastAPI & Nginx/Vite di AlmaLinux yang terhubung ke database eksternal non-Docker).
2. Jalankan perintah/tahapan **`/teach-impeccable`** untuk menginternalisasi konteks proyek e-TPP ASN Pemkot Salatiga dan mengunci palet kustom *Salatiga Civic Ledger* (`#F3F2EE` / `#0F5C5C` Light Mode, `#111315` / `#2A9D8F` Dark Mode, font **Plus Jakarta Sans** + **JetBrains Mono `tabular-nums`**) agar tidak jatuh ke default template generik. **Sebelum menulis kode UI atau mengunci token visual secara permanen, ajukan terlebih dahulu ringkasan pertanyaan konfirmasi singkat (3–5 poin) via alur `/teach-impeccable` kepada saya untuk memastikan preferensi gaya visual, kepadatan grid, dan arah komponen, lalu tunggu konfirmasi saya sebelum lanjut.**
3. Bangun komponen dasar grid berdensitas tinggi (`LedgerPanel`, `DockedToolbar`, `CompactDataGrid` dengan baris `32px`, sticky header, frozen columns, pinned footer, & pagination wajib, `SelectionDataGrid`, `Badge`, `SkeletonTable`), App Shell (Collapsible Sidebar, Top Utility Bar, Google User Profile Dropdown dengan tombol Sign Out di paling bawah, Dark/Light Toggle tanpa FOUC, About App Modal dengan kredit Teguh Prasetyo / `teguhe@gmail.com` / `@teguhe`, Floating Toast, Destructive Confirmation Modal merah), i18n (`id.json`/`en.json`), dan `@media print` khusus F4 (`215mm × 330mm`).
Verifikasi `npm run build` dan `tsc --noEmit` nol error, lalu perbarui `tasks.md`.
```

---

## Prompt Phase 2 — Database PostgreSQL, Alembic, & Seeder Regulasi

```markdown
Lanjutkan ke **Phase 2 (`2.1` s.d. `2.4`)** pada `tasks.md`.
Merujuk ketat pada skema DDL di `prd.md` dan aturan `agents.md`:
1. Bangun kerangka FastAPI modular (`/backend/app/...`) dengan SQLAlchemy 2.0 async + Alembic untuk database eksternal PostgreSQL 16.
2. Buat seluruh model tabel dan skrip migrasi awal menggunakan tipe `NUMERIC` (dilarang `FLOAT`) untuk seluruh kolom moneter dan persentase, termasuk multi-batch `pengajuan_master` (`batch_no`, `jenis_pengajuan`), `pencairan_approvals`, `pencairan_approval_items`, dan partial unique index `uq_active_pencairan_periode_nip`.
3. Buat seeder otomatis untuk:
   - Bracket TER PPh 21 Kategori A, B, C (PP 58/2023) & Pasal 17 UU HPP.
   - Tabel Basic & Besaran TPP 2026 (Lampiran I PNS, Lampiran II PPPK Penuh Waktu, Lampiran III TPP Tambahan) sesuai `prd.md` dengan menyimpan nominal rupiah tetap.
   - Setting default (`max_period = '2027-12'`, `maintenance_mode = false`) & parameter potongan default SE TPP 2026 (termasuk tier potongan kehadiran < 50% khusus komponen DK).
Verifikasi migrasi & seeder berjalan bersih, perbarui checkbox Phase 2 di `tasks.md`, lalu laporkan ringkasan file yang dibuat.
```

---

## Prompt Phase 3 — Firebase Auth, RBAC, Telegram, Outbound API Keys, & Backup Terenkripsi

```markdown
Lanjutkan ke **Phase 3 (`3.1` s.d. `3.6`)** pada `tasks.md`.
Merujuk ketat pada `prd.md` dan `agents.md`:
1. Implementasikan verifikasi Firebase JWT (`/auth/google-login`), auto-assign `teguhe@gmail.com` ke `super_admin` aktif, serta dependency RBAC 5 role (termasuk custom checklist permission `admin_kota` dan isolasi `unit_id` untuk `admin_opd`).
2. Terapkan middleware/guard global untuk **Periode Maksimal** dan **Maintenance Mode** (bypass hanya Super Admin & Admin Utama).
3. Bangun service **Activity Logger (Audit Trail)** dan **Telegram Notifier** (khusus `super_admin`, bot token terenkripsi).
4. Bangun modul **Setting**: Periode Maksimal (`super_admin` only), Telegram (`super_admin` only), Master Pengguna (termasuk toggle aktif/nonaktif), Parameter Perhitungan per periode (TL1–TL4, PSW1–PSW4, TMK, Hukdis 1–3, Cuti Sakit %, NRB % + toggle, aturan potongan kehadiran < 50% khusus DK, Tanggal Aktif ASN, Batas Atas BPJS, kebijakan THR/13).
5. Bangun **Manajemen API Key Outbound** (terikat `owner_email`, `expires_at`, scopes `tpp:read` & `pencairan:read`, hash SHA-256, dan pencatatan `api_access_logs`).
6. Bangun fitur **Backup Database Terenkripsi (`pg_dump` + ZIP + AES-256-GCM)** dan **Restore** khusus `super_admin` & `admin_utama`.
Jalankan lint/test dasar, perbarui `tasks.md`, dan laporkan kontrak endpoint yang siap dipakai frontend.
```

---

## Prompt Phase 4 — Master Importer, PTKP Hard-Lock, Calculation Engine, Penetapan Pencairan, & PDF F4

```markdown
Lanjutkan ke **Phase 4 (`4.1` s.d. `4.9`)** pada `tasks.md`.
Merujuk ketat pada rumus di `prd.md` (bagian 5.3–5.4) dan larangan `float` di `agents.md`:
1. Buat service placeholder sinkronisasi **API Penerima TPP** via `.env` (sediakan mode mock untuk dev).
2. Buat generator **Template `.xlsx`** (beserta baris contoh dummy) dan bulk importer (`openpyxl`) untuk semua Master Data bulanan, PTKP, dan Master Khusus PPh 21 Final (Penerima TPP tetap via Pull API).
3. Implementasikan **PTKP Tahunan** dengan mekanisme **Hard-Lock Coretax** (`statement_accepted = true`), proteksi read-only pasca-lock, mode **Insert-Only** untuk ASN baru, dan gatekeeper sebelum Generate/Hitung.
4. Bangun **Calculation Engine** (`Decimal`) lengkap (dievaluasi per baris `NIP` agar mendukung campuran `TER Bulanan` & `Akhir Periode Pajak` dalam satu pengajuan):
   - Pagu 4 kriteria + Tambahan SK 491 + proteksi 80% ganda PPPK + Cuti Sakit + selisih Jasa Pelayanan BLUD.
   - KPT-PRK (70%) & KPT-DK (30%) berbasis parameter periode aktif, termasuk potongan kehadiran `< 50%` hari kerja (misal 40% → 10%, 30% → 20%) yang **hanya memotong komponen Disiplin Kerja (DK)**.
   - PPh 21 TER Bulanan, Rekonsiliasi Akhir Periode Pasal 17 (Jan–bulan berkenaan + Kelebihan Bayar + validasi lock periode sebelumnya ketat untuk Admin OPD & bypass peringatan untuk Super Admin/Admin Utama), dan PPh 21 Final Jasa Pelayanan.
   - BPJS Kesehatan 1% PPU & 4% APBD dengan plafon batas atas.
   - Mode khusus periode `13` (TPP THR acuan Feb) & `14` (TPP 13 acuan Mei): PPPK proporsional `n/12`, bebas BPJS, PPh 21 DTP.
5. Bangun modul terpisah **Master Khusus PPh 21 Final** (`Plt./Plh./Penjabat 20%`, `Tugas Belajar Beasiswa`, `PNS Penugasan`) + template import massal + cetak Lampiran C.1.
6. Bangun proses **Generate Data** (`pengajuan_master` multi-batch & `pengajuan_detail`), Lock/Unlock + trigger Telegram, simpan input OPD, kalkulasi + snapshot, **PDF Generator ukuran F4 (`215mm × 330mm`)** untuk Lampiran B.1–B.6, C.1, Bukti Penetapan Pencairan, serta **Excel Exporter** (Pemindahbukuan Bank, TPP Bruto, dan Disiplin Kinerja).
7. Bangun modul **Penetapan Pencairan TPP** (`/pencairan/history-options`, `/approve` dengan validasi anti-ganda + snapshot immutable + auto-lock, `/approvals`, `/revoke` + Telegram alert) serta **Outbound REST API** (`/api/v1/external/pencairan/summary` & `/api/v1/external/pencairan/items` yang strictly hanya membaca `is_active_approved = TRUE`).
8. Bangun endpoint **Dashboard Summary** dan **Monitoring** (TPP, PPh 21, BPJS).
Perbarui `tasks.md` setelah selesai.
```

---

## Prompt Phase 5 — Frontend Modules (`/frontend-design` & `/polish` Impeccable Workflow)

```markdown
Lanjutkan ke **Phase 5 (`5.1` s.d. `5.10`)** pada `tasks.md`.
Gunakan workflow skill Impeccable (**`/frontend-design`** untuk membangun setiap layar secara kustom tanpa boilerplate generik/Executive Context Header Strip, lalu jalankan **`/polish`** di akhir fase untuk menyelaraskan spasi, kontras, alignment angka tabular, state interaktif, dan kepatuhan token `design.md`):

### Tahap 5A — Eksekusi `/frontend-design` pada Seluruh Halaman
1. Bangun halaman Login Google, layar Maintenance Mode, dan layar Pending Activation.
2. Bangun halaman **Dashboard** dengan **Executive Context Header Strip** yang ringkas dan tajam (**tanpa Executive Context Header Strip gradien**), 4 metrik sistem (Jumlah User, Jumlah Periode, Periode Awal, Periode Akhir), dan statistik TPP/Pajak/BPJS/Pencairan.
3. Bangun seluruh halaman **Master Data Bulanan** (otomatis buka periode bulan berjalan, tombol Unduh Template `.xlsx` bercontoh & Import Excel, serta pagination di seluruh tabel), halaman **PTKP Tahunan** (beserta **Modal Pernyataan Kesiapan Coretax** & form Insert-Only ASN baru), dan halaman **Master Khusus PPh 21 Final** (3 tab + template import massal + cetak F4 Lampiran C.1).
4. Bangun halaman **Generate Data**, **Form Pengajuan TPP (Master)**, dan **Form Pengajuan TPP Detail** dengan `CompactDataGrid` (frozen `No/NIP/Nama`, badge metode pajak per baris `TER` vs `Akhir Periode`, inline edit `TL1–TL4, PSW1–PSW4, TMK, Kehadiran %, Jasa Pelayanan, Zakat`, tombol Proses Data, cetak PDF F4 B.1–B.6, dan Export Excel Bank).
5. Bangun halaman **Penetapan Pencairan TPP (Admin OPD)** sesuai `design.md`: dropdown Pilih Riwayat Pengajuan, `SelectionDataGrid` (Select All / Partial checkbox, badge hijau `Ditetapkan Cair` & disable untuk NIP sudah approved), sticky live summary bar, Modal Pernyataan Persetujuan Admin OPD, tab Riwayat Penetapan (badge `Tersedia di Outbound API` + cetak bukti F4), dan aksi `Revoke` dengan Destructive Modal merah untuk Super Admin/Admin Utama.
6. Bangun halaman **Monitoring** (TPP, PPh 21, BPJS), **Export Data** (TPP Bruto `.xlsx`, Disiplin Kinerja `.xlsx` & `.pdf` F4 dengan filter global/OPD), **Log Aktivitas User**, dan seluruh tab **Setting** (pastikan `Periode Maksimal` & `Notifikasi Telegram` 100% tersembunyi untuk selain `super_admin`; `Backup/Restore/Maintenance` hanya untuk `super_admin` & `admin_utama`).
7. Lengkapi seluruh translasi `locales/id.json` & `locales/en.json` tanpa teks hardcoded.

### Tahap 5B — Final Pass `/polish`
8. Jalankan **`/polish`** di seluruh komponen & halaman frontend untuk memverifikasi:
   - Nol elemen Executive Context Header Strip atau kartu dekoratif berlebihan.
   - Seluruh kolom angka, NIP, rekening, dan persentase memakai `JetBrains Mono` + `tabular-nums` rata kanan/presisi.
   - Seluruh tabel memakai pagination konsisten (dan terbuka penuh saat `@media print` F4).
   - Kontras Light/Dark Mode (*Salatiga Civic Ledger*), fokus keyboard, hover state, dan responsivitas layout bersih tanpa *overflow*.
9. Jalankan `npm run build` dan `tsc --noEmit` hingga nol error, lalu perbarui `tasks.md`.
```

---

## Prompt Phase 6 — Automated Testing, Audit Kepatuhan, & Docker Deployment AlmaLinux

```markdown
Lanjutkan ke **Phase 6 (`6.1` s.d. `6.4`)** pada `tasks.md`.
Jalankan peran **QA & Reviewer Agent** sesuai `agents.md`:
1. Tulis & jalankan suite `pytest` yang menguji secara matematis dan fungsional:
   - Tarif SK 491/2025 (termasuk proteksi anti-80% ganda PPPK & nominal tetap Inspektorat).
   - Potongan PRK 70% & DK 30% (termasuk batas floor 0% dan potongan kehadiran < 50% hari kerja yang hanya memotong DK), BLUD Jasa Pelayanan selisih bayar, dan Cuti Sakit.
   - PPh 21 TER Bulanan, campuran TER & Rekonsiliasi Akhir Periode Pasal 17 per baris NIP dalam satu pengajuan (termasuk skenario Kelebihan Bayar dan cek lock periode sebelumnya), serta PPh 21 Final.
   - BPJS Kesehatan 1% & 4% saat bruto di bawah maupun melebihi plafon batas atas.
   - Periode TPP THR (13) & TPP 13 (14): proporsional PPPK `n/12`, PPPK `< 1 bulan = 0`, PPh 21 DTP, dan BPJS = 0.
   - Penetapan Pencairan TPP: Select All/Partial, blokir penetapan ganda 1 NIP per periode, revoke + re-approve, dan jaminan Outbound REST API `/api/v1/external/pencairan/*` hanya mengembalikan data `APPROVED`.
   - Keamanan RBAC (blokir Periode Maksimal, blokir edit PTKP pasca-lock, blokir non-SuperAdmin ke Telegram/Max-Period, dan Outbound API Key expiry + logging).
2. Audit seluruh komponen UI wajib dari `design.md` (pastikan bebas Executive Context Header Strip/boilerplate generik, pagination aktif di seluruh tabel) dan verifikasi layout cetak F4 (`215mm × 330mm`) agar tidak ada kolom terpotong.
3. Finalisasi `docker-compose.yml`, `Dockerfile` (backend & frontend Nginx), healthcheck untuk koneksi ke database eksternal non-Docker, dan buat `README-DEPLOY.md` lengkap langkah deployment di VPS AlmaLinux (termasuk konfigurasi SELinux `:Z`, firewalld, akses host database eksternal, dan rotasi backup terenkripsi).
Tandai seluruh checkbox di `tasks.md` dan berikan laporan akhir QA.
```
