# Backend — e-TPP ASN Pemerintah Kota Salatiga

FastAPI + SQLAlchemy 2.0 (async) + Alembic. Database **PostgreSQL 16 eksternal**
(bukan container) sesuai `agents.md`.

## Struktur

```text
backend/
├── app/
│   ├── core/          # config (pydantic-settings), database (engine async)
│   ├── models/        # model SQLAlchemy 2.0 (25 tabel)
│   ├── schemas/       # DTO Pydantic v2 (bertahap Phase 3+)
│   ├── services/      # business logic (bertahap Phase 3–4)
│   ├── api/v1/        # router REST (health-check)
│   ├── seeds/         # seeder regulasi 2026 + dataset JSON
│   └── main.py        # entry point FastAPI
├── alembic/           # migrasi (3 revisi)
├── alembic.ini
├── pyproject.toml     # konfigurasi ruff & pytest
└── requirements.txt
```

## Prasyarat

- Python 3.12 (sesuai image `python:3.12-slim`)
- PostgreSQL 16 eksternal + `pg_dump`/`pg_restore`
- Variabel `.env` root (lihat `../.env.example`)

## Setup Lokal

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt

# Salin environment root lalu sesuaikan DATABASE_URL
cp ../.env.example ../.env

# Terapkan skema & seeding
alembic upgrade head
python -m app.seeds.seed --dry-run   # pratinjau rencana
python -m app.seeds.seed             # tulis ke database

# Jalankan server
uvicorn app.main:app --reload --port 8000
```

## Perintah Penting

| Perintah | Fungsi |
| :--- | :--- |
| `alembic upgrade head` | Terapkan seluruh migrasi |
| `alembic upgrade head --sql` | Hasilkan SQL migrasi (review/offline) |
| `alembic downgrade -1` | Rollback satu revisi |
| `alembic revision --autogenerate -m "pesan"` | Buat revisi baru dari perubahan model |
| `alembic history` | Riwayat revisi |
| `python -m app.seeds.seed --dry-run` | Pratinjau seeding |
| `python -m app.seeds.seed --with-sample-opd` | Seeding + contoh master OPD |
| `ruff check app alembic` | Lint |
| `ruff format app alembic` | Format |

## Skema Database (Phase 2)

25 tabel sesuai `prd.md` §7, ditambah dua tabel tarif pajak:

| Kelompok | Tabel |
| :--- | :--- |
| Identitas & setting | `users`, `system_settings`, `calculation_parameters`, `master_opd`, `master_tpp_tariffs` |
| Tarif pajak | `master_ter_brackets`, `master_pph17_brackets` |
| Master bulanan | `master_tpp_recipients`, `master_salaries`, `master_performance_scores`, `master_leaves`, `master_disciplinary_actions`, `master_nrb`, `master_period_flags` |
| PTKP & PPh Final | `ptkp_annual_locks`, `master_ptkp_annual`, `master_special_final_tpp` |
| Pengajuan | `pengajuan_master`, `pengajuan_detail` |
| Pencairan | `pencairan_approvals`, `pencairan_approval_items` + partial unique index `uq_active_pencairan_periode_nip` |
| API & audit | `api_keys`, `api_access_logs`, `activity_logs`, `backup_logs` |

## Catatan Penting — Dataset TER (PP 58/2023)

Tabel resmi **TER Kategori A/B/C tidak dilampirkan pada `prd.md`**. Demi integritas
perhitungan PPh 21, `app/seeds/data/ter_pp58_2023.json` sengaja dikosongkan dan
ditandai `"verified": false`. Seeder akan **melewati** seeding TER (dengan peringatan)
sampai dataset resmi diisi dan ditandai `verified: true`.

Untuk pengujian lokal sementara: `python -m app.seeds.seed --with-ter --allow-unverified-ter`.

## Health Check

```http
GET /api/v1/health
→ { "status": "ok", "app": "...", "version": "1.0.0", "build": "...", "environment": "...", "timestamp": "..." }
```
