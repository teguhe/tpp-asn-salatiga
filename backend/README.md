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
| GET/POST | `/api/v1/settings/api-keys` | Baca: +Admin Kota/Audit · Buat: Super Admin & Admin Utama |
| GET | `/api/v1/settings/api-keys/logs` | Super Admin, Admin Utama, Admin Kota, Audit |
| POST | `/api/v1/settings/api-keys/{key_id}/revoke` | Super Admin & Admin Utama |
| POST | `/api/v1/settings/backup` | Super Admin & Admin Utama |
| GET | `/api/v1/settings/backup/history` | Super Admin & Admin Utama |
| POST | `/api/v1/settings/restore` | Super Admin & Admin Utama (konfirmasi `RESTORE`) |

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

## Catatan Penting — Dataset TER (PP 58/2023)

Tabel resmi **TER Kategori A/B/C tidak dilampirkan pada `prd.md`**. Demi
integritas perhitungan PPh 21, `app/seeds/data/ter_pp58_2023.json` sengaja
dikosongkan dan ditandai `"verified": false`. Seeder akan **melewati** seeding
TER (dengan peringatan) sampai dataset resmi diisi dan ditandai `verified: true`.

Untuk pengujian lokal sementara: `python -m app.seeds.seed --with-ter --allow-unverified-ter`.
