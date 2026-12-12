# Backend — e-TPP ASN Pemerintah Kota Salatiga

FastAPI + SQLAlchemy 2.0 (async) + Alembic + Firebase Admin. Database
**PostgreSQL 16 eksternal** (bukan container) sesuai `agents.md`.

## Struktur

```text
backend/
├── app/
│   ├── core/          # config, database (engine lazy), security (JWT/API key), exceptions
│   ├── models/        # model SQLAlchemy 2.0 (25 tabel)
│   ├── schemas/       # DTO Pydantic v2 (auth, settings, api_key, audit, common)
│   ├── services/      # firebase, encryption, audit, settings, telegram, api_key, backup, user
│   ├── api/
│   │   ├── deps.py    # RBAC, guard maintenance/periode, X-API-Key
│   │   └── v1/        # router: health, auth, settings, users, audit, api_keys, backup
│   ├── seeds/         # seeder regulasi 2026 + dataset JSON
│   └── main.py        # entry point FastAPI + exception handler global
├── alembic/           # migrasi (3 revisi)
├── tests/             # pytest (59 test)
├── alembic.ini
├── pyproject.toml     # konfigurasi ruff & pytest
├── requirements.txt
└── requirements-dev.txt
```

## Prasyarat

- Python 3.12 (sesuai image `python:3.12-slim`)
- PostgreSQL 16 eksternal + `pg_dump`/`psql`
- Variabel `.env` root (lihat `../.env.example`)

## Setup Lokal

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -r requirements-dev.txt

# Salin environment root lalu sesuaikan DATABASE_URL & SECRET_KEY
cp ../.env.example ../.env

alembic upgrade head
python -m app.seeds.seed --dry-run
python -m app.seeds.seed

uvicorn app.main:app --reload --port 8000
```

Dokumentasi interaktif: `http://localhost:8000/api/docs`

## Perintah Penting

| Perintah | Fungsi |
| :--- | :--- |
| `alembic upgrade head` | Terapkan seluruh migrasi |
| `alembic upgrade head --sql` | Hasilkan SQL migrasi (review/offline) |
| `alembic downgrade -1` | Rollback satu revisi |
| `alembic revision --autogenerate -m "pesan"` | Buat revisi baru dari perubahan model |
| `python -m app.seeds.seed --dry-run` | Pratinjau seeding |
| `pytest -q` | Jalankan seluruh unit test |
| `ruff check app tests alembic` | Lint |
| `ruff format app tests alembic` | Format |

## Template Import Excel

Template siap-isi untuk master data tersedia di [`templates/`](templates):

| Template | Sheet | Isi |
| :--- | :--- | :--- |
| `master_tpp_tariffs_template.xlsx` | `master_tpp_tariffs`, `Petunjuk`, `Referensi` | 13 kolom tarif Basic & Besaran TPP + 5 baris contoh + dropdown validasi |
| `master_ptkp_annual_template.xlsx` | `master_ptkp_annual`, `Petunjuk` | 5 kolom PTKP tahunan + 4 baris contoh (kategori TER diturunkan otomatis) |
| `master_special_final_tpp_template.xlsx` | `master_special_final_tpp`, `Petunjuk` | 17 kolom PPh Final (Plt/Tubel/Penugasan) |
| `master_tpp_besaran_struktural_template.xlsx` | `besaran_struktural`, `Petunjuk` | 13 kolom: periode, induk, unit, nama unit/jabatan, 8 komponen — `jabatan_id` otomatis = `unit_id` |
| `master_tpp_besaran_fungsional_template.xlsx` | `besaran_fungsional`, `Petunjuk` | 14 kolom: identitas induk + unit + **jabatan_id** + nama, 8 komponen |
| `master_tpp_besaran_pelaksana_template.xlsx` | `besaran_pelaksana`, `Petunjuk` | 14 kolom: identitas induk + unit + **jabatan_id** + nama, 8 komponen |
| `master_salaries_template.xlsx` | `master_salaries`, `Petunjuk` | Gaji ASN (gaji pokok, tunjangan, bruto, PPh 21, BPJS) |
| `master_performance_template.xlsx` | `master_performance_scores`, `Petunjuk` | Nilai kinerja 1–5 |
| `master_leaves_template.xlsx` | `master_leaves`, `Petunjuk` | Cuti (CT/CS/CAP/CB/CM/CLTN) |
| `master_disciplinary_template.xlsx` | `master_disciplinary_actions`, `Petunjuk` | Hukuman disiplin 1–3 |
| `master_nrb_template.xlsx` | `master_nrb`, `Petunjuk` | Nilai Rataan Bulanan (%) |
| `master_period_flags_template.xlsx` | `master_period_flags`, `Petunjuk` | 6 flag khusus ASN |

**Master Besaran TPP — tiga form terpisah** (satu tabel `master_tpp_besaran`):
- **Struktural** — pilih induk OPD lalu unit posisi; `jabatan_id = unit_id`, nama unit/jabatan terisi otomatis.
- **Fungsional** & **Pelaksana** — isi `jabatan_id` + nama jabatan (kode jabatan tidak sama dengan unit).
- Import menerima `.xlsx` template per jenis **atau** `.csv` (pemisah `;`/`,`) dengan alias kolom data sumber (`opd_id`, `kode_opd`, `beban_kerja_tambahan`, dst.) dan otomatis mengisi `master_unit`.

**Modul import master:** `salaries`, `performance`, `leaves`, `disciplinary`, `nrb`, `period-flags` — endpoint `GET /api/v1/masters/{module}/template` & `POST /api/v1/masters/{module}/import` (upsert per key, validasi baris dengan pesan error detail).

Buat ulang template (idempotent):

```bash
python -m scripts.generate_templates --out templates
```

Kolom template `master_tpp_tariffs`: `tahun`, `kategori_opd` (SETDA/INSPEKTORAT/PD_LAINNYA),
`unit_id` (opsional), `jenis_asn` (PNS/PPPK), `jenis_jabatan`, `nama_jabatan_khusus`
(opsional), `kelas_jabatan` (1–99), `basic_tpp`, `beban_kerja`, `prestasi_kerja`,
`kondisi_kerja`, `kelangkaan_profesi`, `is_tambahan` (YA/TIDAK).

Validasi & parsing tersedia lewat `app.services.xlsx_templates.read_master_tpp_tariffs_rows()`
(mengembalikan baris valid + daftar error per baris/kolom) — dipakai importer Phase 4.
Integritas dijaga `tests/test_xlsx_template.py` (12 test).

> **Catatan:** baris 2–6 pada template adalah **CONTOH** — wajib dihapus/ditimpa
> dengan data resmi **SK Wali Kota No. 800.1.12/491/2025** sebelum diimpor.

## Endpoint (Phase 3)

| Method | Endpoint | Akses |
| :--- | :--- | :--- |
| GET | `/healthz` | Container (tanpa DB) |
| GET | `/api/v1/health` | Publik |
| POST | `/api/v1/auth/google-login` | Publik (Firebase ID token) |
| GET | `/api/v1/auth/me` | Authenticated |
| GET/PUT | `/api/v1/settings/max-period` | **Super Admin only** |
| GET/PUT | `/api/v1/settings/maintenance` | Super Admin & Admin Utama |
| GET/PUT | `/api/v1/settings/telegram` | **Super Admin only** |
| POST | `/api/v1/settings/telegram/test` | **Super Admin only** |
| GET | `/api/v1/settings/parameters` | Authenticated |
| GET/PUT | `/api/v1/settings/parameters/{periode}` | Baca: Authenticated · Ubah: Super Admin & Admin Utama |
| GET | `/api/v1/settings/users` | Super Admin & Admin Utama |
| GET/PATCH | `/api/v1/settings/users/{user_id}` | Super Admin & Admin Utama |
| GET | `/api/v1/audit/activity-logs` | Super Admin, Admin Utama, Admin Kota, Audit |
| GET | `/api/v1/masters/tpp-besaran` | Authenticated |
| GET | `/api/v1/masters/tpp-besaran/template?jenis=STRUKTURAL` | Authenticated (unduh template per jenis jabatan) |
| POST | `/api/v1/masters/tpp-besaran/import?jenis=STRUKTURAL` | Super Admin, Admin Utama, Admin Kota (`masters.tpp_besaran.write`; `.xlsx`/`.csv`) |
| GET | `/api/v1/masters/units?induk_id=&search=` | Authenticated (hierarki induk → unit untuk dropdown form) |
| GET | `/api/v1/masters/tpp-besaran/summary` | Authenticated |
| POST | `/api/v1/masters/tpp-besaran` | Super Admin, Admin Utama, Admin Kota (`masters.tpp_besaran.write`) |
| PUT | `/api/v1/masters/tpp-besaran/{besaran_id}` | Super Admin, Admin Utama, Admin Kota |
| PATCH | `/api/v1/masters/tpp-besaran/bulk` | Super Admin, Admin Utama, Admin Kota |
| DELETE | `/api/v1/masters/tpp-besaran/{besaran_id}` | Super Admin, Admin Utama, Admin Kota |
| GET | `/api/v1/masters/recipients` | Authenticated |
| POST | `/api/v1/masters/recipients/sync-api` | Super Admin, Admin Utama, Admin Kota (`masters.recipients.write`) |
| GET | `/api/v1/masters/ptkp` | Authenticated |
| GET | `/api/v1/masters/ptkp/template` | Authenticated (unduh `.xlsx`) |
| GET | `/api/v1/masters/ptkp/lock` | Authenticated (status Hard-Lock) |
| POST | `/api/v1/masters/ptkp/{tahun}/lock` | Super Admin, Admin Utama, Admin Kota (`masters.ptkp.write`) |
| POST | `/api/v1/masters/ptkp/{tahun}/add-new` | Super Admin, Admin Utama, Admin Kota (Insert-Only) |
| POST | `/api/v1/masters/ptkp/import` | Super Admin, Admin Utama, Admin Kota (upload `.xlsx`) |
| POST | `/api/v1/masters/ptkp/{tahun}` | Super Admin, Admin Utama, Admin Kota (ditolak pasca-lock) |
| PUT | `/api/v1/masters/ptkp/{row_id}` | Super Admin, Admin Utama, Admin Kota (ditolak pasca-lock) |
| DELETE | `/api/v1/masters/ptkp/{row_id}` | Super Admin, Admin Utama, Admin Kota (ditolak pasca-lock) |
| POST | `/api/v1/pengajuan/generate` | Super Admin, Admin Utama, Admin Kota (`pengajuan.write`) |
| GET | `/api/v1/pengajuan` | Authenticated |
| GET | `/api/v1/pengajuan/{master_id}` | Authenticated |
| GET | `/api/v1/pengajuan/{master_id}/details` | Authenticated (paginasi server-side) |
| PATCH | `/api/v1/pengajuan/{master_id}/lock` | Super Admin, Admin Utama, Admin Kota |
| PUT | `/api/v1/pengajuan/{master_id}/details` | Super Admin, Admin Utama, Admin Kota (ditolak saat terkunci) |
| POST | `/api/v1/pengajuan/{master_id}/calculate` | Super Admin, Admin Utama, Admin Kota (Proses Hitung) |
| GET | `/api/v1/pencairan/history-options` | Authenticated (Tahap 1 — riwayat pengajuan) |
| GET | `/api/v1/pencairan/approved-nips` | Authenticated (NIP yang sudah ditetapkan cair) |
| POST | `/api/v1/pencairan/approve` | Super Admin, Admin Utama, Admin Kota (`pencairan.write`) |
| GET | `/api/v1/pencairan/approvals` | Authenticated (riwayat penetapan) |
| GET | `/api/v1/pencairan/approvals/{approval_id}` | Authenticated (snapshot item) |
| POST | `/api/v1/pencairan/{approval_id}/revoke` | **Super Admin & Admin Utama** (`pencairan.write`) |
| GET | `/api/v1/external/pencairan/summary` | **`X-API-Key`** scope `pencairan:read` |
| GET | `/api/v1/external/pencairan/items` | **`X-API-Key`** scope `pencairan:read` |
| GET | `/api/v1/pengajuan/{master_id}/export/pdf` | Authenticated (`lampiran=B1..B6`, `format=pdf\|html`) |
| GET | `/api/v1/pengajuan/{master_id}/export/bank-xlsx` | Authenticated (pemindahbukuan bank) |
| GET | `/api/v1/pencairan/{approval_id}/bukti` | Authenticated (Bukti Penetapan F4) |
| GET | `/api/v1/exports/bruto-xlsx` | Authenticated (TPP bruto per periode/OPD) |
| GET | `/api/v1/exports/disiplin` | Authenticated (`format=xlsx\|pdf`) |
| GET | `/api/v1/exports/special-final` | Authenticated (Lampiran C.1) |
| GET | `/api/v1/dashboard/summary` | Authenticated (Executive Context + KPI + progres OPD) |
| GET | `/api/v1/monitoring/tpp` | Authenticated (Admin OPD: unit sendiri) |
| GET | `/api/v1/monitoring/pph21` | Authenticated |
| GET | `/api/v1/monitoring/bpjs` | Authenticated |
| GET | `/api/v1/masters/special-final-tpp` | Authenticated (Admin OPD: unit sendiri) |
| GET | `/api/v1/masters/special-final-tpp/template` | Authenticated (unduh `.xlsx`) |
| POST | `/api/v1/masters/special-final-tpp` | Super Admin, Admin Utama, Admin Kota (`masters.special_final.write`) |
| PUT/DELETE | `/api/v1/masters/special-final-tpp/{row_id}` | Super Admin, Admin Utama, Admin Kota |
| POST | `/api/v1/masters/special-final-tpp/import` | Super Admin, Admin Utama, Admin Kota (upload `.xlsx`) |
| POST | `/api/v1/masters/special-final-tpp/calculate` | Super Admin, Admin Utama, Admin Kota (hitung otomatis) |
| GET | `/api/v1/masters/{module}/template` | Authenticated (template import master bulanan) |
| POST | `/api/v1/masters/{module}/import` | Super Admin, Admin Utama, Admin Kota (`masters.import.write`) |
| GET/POST | `/api/v1/settings/api-keys` | Baca: +Admin Kota/Audit · Buat: Super Admin & Admin Utama |
| GET | `/api/v1/settings/api-keys/logs` | Super Admin, Admin Utama, Admin Kota, Audit |
| POST | `/api/v1/settings/api-keys/{key_id}/revoke` | Super Admin & Admin Utama |
| POST | `/api/v1/settings/backup` | Super Admin & Admin Utama |
| GET | `/api/v1/settings/backup/history` | Super Admin & Admin Utama |
| POST | `/api/v1/settings/restore` | Super Admin & Admin Utama (konfirmasi `RESTORE`) |

## Skema Database

27 tabel aplikasi (25 tabel DDL `prd.md` §7 + `master_tpp_besaran` + `master_unit`). Migrasi
berantai: `0001_core` → `0002_master` → `0003_pengajuan` → `0004_besaran` → `0005_besaran_induk`.

Tambahan terbaru:

| Tabel | Fungsi |
| :--- | :--- |
| `master_tpp_besaran` | Besaran TPP **bulanan** per `induk_id`/`unit_id`/`jabatan_id` — 3 jenis jabatan (STRUKTURAL/FUNGSIONAL/PELAKSANA), label `nama_unit`/`nama_jabatan`, 4 komponen reguler + 4 komponen tambahan |
| `master_unit` | Hierarki unit kerja (induk OPD → unit posisi), terisi otomatis dari import besaran; sumber dropdown form struktural |

## Calculation Engine (`prd.md` §5.4)

Modul murni (tanpa akses database) — presisi `Decimal`, siap dipanggil service pengajuan:

| Modul | Isi |
| :--- | :--- |
| `app/services/tax_engine.py` | PTKP tahunan, kategori TER (A/B/C), lookup TER PP 58/2023, PPh 17 progresif UU HPP, `floor_rupiah`/`floor_ribuan`/`quantize_money` |
| `app/services/calculation_engine.py` | Pagu 4 kriteria + TPP Tambahan, 80% (proteksi PPPK ganda), Cuti Sakit, selisih Jasa Pelayanan BLUD; KPT-PRK 70% & KPT-DK 30% (termasuk kehadiran < 50% → hanya DK, NRB, Hukdis); PPh 21 TER/Pasal 17 + kelebihan bayar; PPh Final Jaspel; BPJS 1%/4% + plafon; periode 13/14 (PPPK `n/12`, bebas BPJS, PPh DTP) |

Contoh pemakaian:

```python
from app.services.calculation_engine import CalculationInput, calculate

result = calculate(CalculationInput(...))
result.total_tpp_diperhitungkan  # Decimal
result.snapshot                  # dict JSON (disimpan ke pengajuan_detail.calc_snapshot)
```

## Outbound REST API Pencairan

Endpoint eksternal `/api/v1/external/pencairan/*` **wajib** header `X-API-Key`
(scope `pencairan:read`) dan **hanya membaca** `pencairan_approval_items`
dengan `is_active_approved = TRUE` (snapshot immutable; tidak pernah membaca
draft `pengajuan_detail`). Setiap panggilan dicatat ke `api_access_logs`.

| Endpoint | Isi |
| :--- | :--- |
| `GET /summary?periode=&unit_id=` | Rekap bruto/PPh 21/BPJS/diterima per OPD & jenis ASN |
| `GET /items?periode=&unit_id=&nip=` | Rincian ASN + `rincian_kriteria` + nomor penetapan + `approved_by_email` |

## Cetak & Export (Phase 4.7)

- `report_renderer.py` — HTML print-ready F4 (`@page` 330×215mm landscape / 215×330mm portrait) + render PDF via **WeasyPrint** (produksi) atau **Chromium/Playwright** (fallback lokal).
- `excel_export.py` — workbook `.xlsx` (pemindahbukuan bank, TPP bruto, disiplin kinerja) dengan format angka `#,##0.00`.
- Lampiran: **B.1–B.6** (per pengajuan OPD), **C.1** (Master Khusus PPh Final), **Bukti Penetapan Pencairan**, **Export Disiplin**.
- **Mesin PDF** dipilih otomatis (`PDF_RENDERER=auto`): **WeasyPrint** bila pustaka sistem (`libpango`, `libcairo`, `libharfbuzz`, `libgdk-pixbuf`) tersedia (image Docker produksi), jika tidak **fallback Chromium/Playwright** sehingga cetak PDF F4 tetap berfungsi pada pengembangan Windows tanpa GTK. Paksa mesin lewat `PDF_RENDERER=weasyprint|chromium`; `?format=html` tetap tersedia untuk pratinjau.

## Keamanan

- **JWT HS256** dengan issuer + expiry; secret minimal 32 karakter.
- **API Key Outbound** disimpan sebagai **hash SHA-256** (plaintext hanya sekali tampil), divalidasi lewat dependency `require_api_key(scope)`.
- **Enkripsi AES-256-GCM** untuk token Telegram & file backup (kunci turunan `APP_MASTER_ENCRYPTION_KEY`).
- **RBAC** ditegakkan di dependency: `require_roles`, `require_permission` (checklist Admin Kota), `require_unit_scope` (Admin OPD), `maintenance_guard`, `ensure_period_within_max`.
- **Guard produksi:** `FIREBASE_MOCK_MODE=true` + `APP_ENV=production` → aplikasi **menolak start**; `SECRET_KEY` default juga ditolak.
- Semua aksi krusial tercatat ke `activity_logs` (audit trail).

## Mode Mock (Pengembangan Lokal)

`FIREBASE_MOCK_MODE=true` membuat endpoint terautentikasi memakai pengguna
`MOCK_USER_EMAIL` (Super Admin aktif) **tanpa memverifikasi Firebase**.
Login juga menerima token mock apa pun. **Jangan aktifkan di produksi.**

## Dataset TER (PP 58/2023) — Terisi & Terverifikasi

`app/seeds/data/ter_pp58_2023.json` berisi **125 bracket resmi** Kategori A/B/C
dan sudah ditandai `"verified": true`:

| Kategori | PTKP | Jumlah bracket | Rentang tarif |
| :--- | :--- | :--- | :--- |
| **A** | TK/0, TK/1, K/0 | 44 | 0% – 34% |
| **B** | TK/2, TK/3, K/1, K/2 | 40 | 0% – 34% |
| **C** | K/3 | 41 | 0% – 34% |

Aturan lapisan: `bruto_min < penghasilan_bruto <= bruto_max` (lapisan pertama
`0 <= bruto <= bruto_max`, lapisan terakhir `bruto > bruto_min` dengan
`bruto_max = null`).

Seeder memuat dataset ini otomatis dengan flag `--with-ter`:

```bash
python -m app.seeds.seed --with-ter
```

Loader tetap **menolak** memuat dataset yang ditandai `verified: false` agar
tidak terjadi kesalahan kalkulasi PPh 21; integritas dataset dijaga oleh
`tests/test_ter_dataset.py` (kontinuitas lapisan, jumlah bracket, dan
monotonisitas tarif).

> **Masih ditunggu:** nominal **Basic & Besaran TPP SK 491/2025**
> (Lampiran I/II/III) — tabel `master_tpp_tariffs` sudah siap menerima data.
