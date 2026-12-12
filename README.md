# e-TPP ASN Pemerintah Kota Salatiga

Aplikasi web enterprise untuk **menghitung, memverifikasi, menetapkan pencairan, memantau, mencetak, dan mengekspor** Tambahan Penghasilan Pegawai (TPP) bulanan, TPP THR, dan TPP Gaji ke-13 bagi PNS, CPNS, serta PPPK Penuh Waktu di lingkungan Pemerintah Kota Salatiga.

Sistem mencakup kalkulasi potongan Produktivitas Kerja (PRK 70%), Disiplin Kerja (DK 30%), Jasa Pelayanan BLUD, Zakat, PPh 21 (TER Bulanan, Rekonsiliasi Akhir Periode Pasal 17, PPh 21 Final, dan PPh 21 DTP), Iuran BPJS Kesehatan (1% PPU dan 4% APBD), serta layanan **Outbound REST API** berbasis data pencairan resmi yang telah ditetapkan oleh Admin OPD.

> **Status:** **Phase 1–6 SELESAI** — monorepo FastAPI + React, Docker Compose (PostgreSQL eksternal), design system *Salatiga Civic Ledger*, App Shell 7 fitur wajib, i18n ID/EN, stylesheet cetak F4, migrasi Alembic berantai, RBAC 5 role + guard backend, Calculation Engine (PRK/DK, TER PP 58/2023, Pasal 17, PPh Final, BPJS, THR/Gaji-13), Generate/Hitung/Lock pengajuan, Penetapan Pencairan + Outbound REST API, PDF F4 (WeasyPrint di produksi + fallback Chromium/Playwright di lokal), backup terenkripsi, audit trail, serta **Master Besaran TPP tiga form terpisah** (Struktural/Fungsional/Pelaksana) dengan import `.xlsx`/`.csv`.
>
> **Verifikasi terkini (2026-12-13):** backend **365 unit test + 19 test integrasi PostgreSQL** lulus, `ruff` 0 error; frontend **42 test**, `tsc --noEmit` 0 error, `vite build` sukses. **Docker Compose `up --build` terverifikasi** (backend + frontend healthy, Nginx proxy, PostgreSQL eksternal, WeasyPrint PDF F4 330×215 mm). **Dry-run go-live 11/11 PASS**. **Import data sumber `sample_besaran.csv`: 593 baris struktural + 593 `master_unit`, 0 error.** CI: [`.github/workflows/ci.yml`](.github/workflows/ci.yml).
>
> ✅ **Data regulasi terintegrasi:** dataset resmi **TER PPh 21 PP 58/2023 Kategori A/B/C** (125 bracket, tarif 0%–34%) di [`backend/app/seeds/data/ter_pp58_2023.json`](backend/app/seeds/data/ter_pp58_2023.json) + bracket progresif **PPh 17 UU HPP**.
>
> ⏳ **Masih ditunggu (operasional):** nominal **SK Wali Kota 491/2025** untuk diisi pada Master Besaran TPP (grid inline atau import), serta **Firebase service account** produksi (`FIREBASE_MOCK_MODE=false`).

---

## Dasar Regulasi

| Regulasi | Keterangan |
| :--- | :--- |
| Peraturan Wali Kota Salatiga No. 1 Tahun 2025 | Pemberian TPP ASN |
| Keputusan Wali Kota No. 800.1.12/491/2025 | Basic dan Besaran TPP ASN Tahun 2026 |
| Surat Edaran Wali Kota No. 800.1.10.3/1274 | Teknis Pelaksanaan Pemberian TPP ASN Tahun 2026 |
| Peraturan Pemerintah No. 9 Tahun 2026 | Pemberian THR dan Gaji Ketiga Belas Tahun 2026 |

---

## Tech Stack

| Lapisan | Teknologi |
| :--- | :--- |
| **Frontend** | React 18 + TypeScript, Vite, Tailwind CSS, TanStack Table v8, React Query, Lucide Icons, `react-i18next` |
| **Backend** | Python 3.12, FastAPI, SQLAlchemy 2.0 (Async), Alembic, Pydantic v2 |
| **Database** | PostgreSQL 16 (eksternal, non-Docker) |
| **Autentikasi** | Google Sign-In + Firebase Authentication (`firebase-admin`) |
| **Import/Export & Cetak** | `openpyxl`, PDF server (**WeasyPrint** produksi / **Chromium Playwright** fallback lokal, `PDF_RENDERER=auto`), `@media print` F4 (215mm × 330mm) |
| **Enkripsi Backup** | `cryptography` (AES-256-GCM) |
| **Deployment** | Docker & Docker Compose pada VPS AlmaLinux |

---

## Struktur Monorepo

```text
tpp-asn-salatiga/
├── backend/            # FastAPI + SQLAlchemy + Alembic
│   ├── app/
│   │   ├── core/       # config, security, dependencies
│   │   ├── models/     # model SQLAlchemy 2.0
│   │   ├── schemas/    # Pydantic v2
│   │   ├── services/   # calculation engine, PDF, backup, dll.
│   │   └── api/v1/     # router REST
│   └── tests/
├── frontend/           # React + Vite + TypeScript + Tailwind
│   └── src/
├── docker/             # Dockerfile backend & frontend (Nginx)
├── docker-compose.yml
├── .env.example
├── prd.md              # Product Requirements Document
├── design.md           # Design system & UI/UX
├── agents.md           # Aturan peran & engineering rules
└── tasks.md            # Task breakdown Phase 1–6
```

---

## Master Besaran TPP (Tiga Form Terpisah)

Besaran TPP bulanan dikelola pada satu tabel `master_tpp_besaran` dengan
identitas mengikuti data sumber (e-SIMPEG/SIPD):

| Field | Keterangan |
| :--- | :--- |
| `induk_id` | Kode induk/OPD (mis. `117`) |
| `unit_id` | Kode unit kerja/posisi (mis. `120` Subbagian Umum) |
| `jabatan_id` | Kode jabatan — **untuk STRUKTURAL sama dengan `unit_id`** |
| `nama_unit` / `nama_jabatan` | Label deskriptif untuk verifikasi di layar |

Tiga form terpisah (satu tabel, alur input berbeda):

1. **Struktural** — pilih **Induk OPD → Unit**; nama unit & nama jabatan terisi otomatis, `jabatan_id = unit_id`.
2. **Fungsional** — kode jabatan terpisah dari unit kerja.
3. **Pelaksana** — kode jabatan terpisah dari unit kerja.

Ketersediaan data pendukung:

- Template `.xlsx` per jenis: `master_tpp_besaran_struktural_template.xlsx`, `master_tpp_besaran_fungsional_template.xlsx`, `master_tpp_besaran_pelaksana_template.xlsx`.
- Import menerima **`.xlsx`** maupun **`.csv`** (pemisah `;`/`,`) dengan alias kolom data sumber (`opd_id`/`kode_opd`, `beban_kerja_tambahan`, nominal `1.500.000`), lalu otomatis mengisi tabel **`master_unit`** (hierarki induk → unit) untuk dropdown form.
- Pencocokan besaran pada Proses Hitung berlapis: `jabatan_id` (raw payload) → `nama_jabatan` → `unit_id` → `jabatan_id == unit_id` (struktural).
- Endpoint: `GET/POST/PUT/PATCH/DELETE /api/v1/masters/tpp-besaran*`, `GET /api/v1/masters/tpp-besaran/template?jenis=…`, `POST /api/v1/masters/tpp-besaran/import?jenis=…`, `GET /api/v1/masters/units`.

---

## Menjalankan Aplikasi (Lokal)

```powershell
# 0) PostgreSQL portable harus aktif (lihat bagian sebelumnya)

# 1) Backend: migrasi + seed regulasi & OPD contoh
cd backend
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m app.seeds.seed --with-ter --with-sample-opd

# 2) Terminal A — backend FastAPI
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3) Terminal B — frontend Vite
cd ..\frontend
npm run dev
```

| Layanan | URL |
| :--- | :--- |
| Frontend | <http://localhost:5173> |
| Backend API | <http://127.0.0.1:8000> |
| Swagger / OpenAPI | <http://127.0.0.1:8000/api/docs> |
| Health check | <http://127.0.0.1:8000/healthz> |

Dengan `FIREBASE_MOCK_MODE=true` (default dev), aplikasi **langsung masuk sebagai
Super Admin** tanpa Google Sign-In. Data demo pengajuan dapat dibuat lewat
`python -m scripts.seed_demo_data --periode 2026-12 --unit DINKES --reset`.

---

## Dokumentasi

| Dokumen | Isi |
| :--- | :--- |
| [`prd.md`](prd.md) | Spesifikasi bisnis, RBAC, calculation engine, skema database, kontrak API |
| [`design.md`](design.md) | Design tokens, tipografi, komponen UI wajib, print F4 |
| [`agents.md`](agents.md) | Peran agen, aturan non-negotiable, protokol handoff |
| [`tasks.md`](tasks.md) | Urutan pekerjaan Phase 1–6 |
| [`README-DEPLOY.md`](README-DEPLOY.md) | Panduan deployment VPS AlmaLinux: Docker Compose, PostgreSQL eksternal, TLS, backup, update, troubleshooting |
| [`GO-LIVE.md`](GO-LIVE.md) | Checklist rilis produksi: prasyarat, urutan input master, skenario uji, rilis, rollback, monitoring, sign-off |
| [`step-by-step-prompts.md`](step-by-step-prompts.md) | Prompt eksekusi per fase |
| [`initial-prompt.md`](initial-prompt.md) | Prompt bootstrapping sesi pertama |

---

## Prasyarat

- Git 2.40+
- Node.js 20+ & npm/pnpm
- Python 3.12+
- Docker & Docker Compose
- Akses ke database PostgreSQL 16 eksternal

---

## PostgreSQL Lokal (Windows, Tanpa Admin)

Bila tidak ingin memasang PostgreSQL sebagai service (butuh Administrator),
gunakan **binari portable** + skrip repo:

```powershell
# 1. Siapkan binari PostgreSQL 16 Windows x64 -> D:\Project\tools\pgsql16\pgsql
#    (ZIP EDB, atau ekstrak jar Maven io.zonky.test.postgres embedded-postgres-binaries-windows-amd64)

# 2. Driver Python di venv backend (sekali saja)
cd backend
.\.venv\Scripts\python -m pip install asyncpg pg8000 uvicorn

# 3. Inisialisasi data directory & jalankan server (port 5432, lokal saja)
pwsh -File ..\scripts\local-postgres.ps1 -Action init
pwsh -File ..\scripts\local-postgres.ps1 -Action start

# 4. Siapkan .env di root repo (lihat .env.example) lalu sesuaikan:
#    DATABASE_URL=postgresql+asyncpg://tpp_app:tpp_dev_password@127.0.0.1:5432/tpp_asn_salatiga
#    FIREBASE_MOCK_MODE=true

# 5. Migrasi + seed data regulasi & contoh OPD
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m app.seeds.seed --with-ter --with-sample-opd

# 6. Jalankan API
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

Hentikan server: `pwsh -File scripts\local-postgres.ps1 -Action stop`
(atau `-Action status` untuk cek status). Kredensial default dev:
`postgres/postgres_dev_password` (superuser) dan `tpp_app/tpp_dev_password` (aplikasi).

Verifikasi cepat: `curl http://127.0.0.1:8000/healthz` dan
`curl http://127.0.0.1:8000/api/v1/dashboard/summary?periode=2026-12`
(mode mock langsung menjadi Super Admin).

### Verifikasi Cetak F4 (lokal)

```powershell
cd backend
.\.venv\Scripts\python -m pip install playwright pypdf
.\.venv\Scripts\python -m playwright install chromium

.\.venv\Scripts\python -m scripts.verify_print --out artifacts/print-preview
```

Perintah di atas merender **Lampiran B.1–B.6, C.1, Bukti Penetapan, dan Disiplin
Kinerja** menjadi PDF, lalu memverifikasi ukuran F4 (330×215 mm landscape /
215×330 mm portrait) + kata kunci teks. Output HTML/PDF tersimpan di
`backend/artifacts/print-preview/`.

Endpoint export PDF (`?format=pdf`) memilih mesin otomatis (`PDF_RENDERER=auto`):
**WeasyPrint** bila pustaka GTK tersedia (image Docker produksi), jika tidak
**fallback Chromium/Playwright** — instal sekali dengan
`python -m playwright install chromium`. Pratinjau tanpa PDF: `?format=html`.

### Smoke Test UI (End-to-End)

```powershell
# 1) Seed data demo (2 ASN) + Generate + Proses Hitung
cd backend
.\.venv\Scripts\python -m scripts.seed_demo_data --periode 2026-12 --unit DINKES --reset

# 2) Jalankan backend & frontend (masing-masing di terminal sendiri)
.\.venv\Scripts\python -m uvicorn app.main:app --reload
cd ..\frontend ; npm run dev

# 3) Playwright: buka halaman, asersi teks, simpan screenshot
cd ..\backend
.\.venv\Scripts\python -m scripts.ui_smoke --out artifacts/ui-preview
```

Smoke test memeriksa **Dashboard, daftar Pengajuan, detail Pengajuan (input & total),
Monitoring, dan PTKP**, lalu menyimpan screenshot di `backend/artifacts/ui-preview/`.

### Dry-Run Go-Live

```powershell
cd backend
.\.venv\Scripts\python -m scripts.dry_run_go_live --periode 2026-12
```

Mensimulasikan 11 langkah go-live (master → PTKP → generate → hitung → lock →
penetapan → outbound → revoke → cetak F4) pada OPD uji `DRY-RUN`, lalu
membersihkan seluruh data uji. Detail prosedur rilis ada di [`GO-LIVE.md`](GO-LIVE.md).

---

## Alur Kerja Git

- Branch pengembangan utama: **`dev`** (seluruh riwayat fitur).
- Branch **`master`** = **rilis stabil** (mirror dari `dev`; dipakai untuk deploy produksi).
- **Setiap perubahan kode WAJIB di-commit dan di-push ke branch `dev`:**

```bash
git checkout dev
git add -A
git commit -m "feat: deskripsi perubahan"
git push origin dev
```

- **Sinkronkan rilis ke `master`** (fast-forward, tanpa commit tambahan):

```bash
git checkout master
git merge --ff-only dev
git push origin master
git checkout dev
```

- Repository lokal dikonfigurasi dengan `push.default = current`, sehingga `git push` dari branch `dev` otomatis menuju `origin/dev`.
- **Auto-push:** hook `.githooks/post-commit` mengirim setiap commit pada branch `dev` ke `origin/dev` secara otomatis. Aktifkan sekali per clone dengan:

```bash
git config core.hooksPath .githooks
```

- Menonaktifkan hook sementara untuk satu commit: `git -c core.hooksPath=/dev/null commit -m "..."`.

---

## Lisensi

Lihat [`LICENSE`](LICENSE).
