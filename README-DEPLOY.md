# README — Deployment e-TPP ASN Pemerintah Kota Salatiga

Panduan deployment produksi untuk VPS **AlmaLinux** dengan **PostgreSQL eksternal**
(di luar Docker) dan **Docker Compose** untuk layanan aplikasi (backend FastAPI +
frontend Nginx).

> Arsitektur: `Internet → Reverse Proxy/TLS (host) → frontend (Nginx :80) →
> /api proxy → backend (Uvicorn :8000) → PostgreSQL eksternal`.

> **Terverifikasi:** build multi-stage & `docker compose up` diuji pada Docker
> Desktop 29.9.3 (Windows 11): **backend + frontend healthy**, Nginx `/healthz`
> dan proxy `/api/v1/health` 200, backend membaca PostgreSQL eksternal via
> `host.docker.internal`, serta **WeasyPrint** menghasilkan PDF F4
> **330,0 × 215,0 mm**. Pin dependensi produksi sudah disesuaikan
> (`python-dotenv 1.2.2`, `httpx 0.28.1`) agar resolusi pip tidak konflik.

---

## 1. Prasyarat

| Komponen | Versi minimum | Catatan |
| :--- | :--- | :--- |
| AlmaLinux | 9.x | 8.x juga didukung |
| Docker Engine | 24.x | dengan plugin `docker compose` v2 |
| PostgreSQL | 15 / 16 | **eksternal**, tidak dijalankan Docker |
| Domain + TLS | — | disarankan Caddy atau Nginx di host |
| RAM | 2 GB | 4 GB disarankan (WeasyPrint + build) |

---

## 2. Persiapan Server (AlmaLinux)

```bash
# Docker Engine + Compose plugin
sudo dnf -y install dnf-plugins-core
sudo dnf config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
sudo dnf -y install docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo systemctl enable --now docker

# Verifikasi
docker --version && docker compose version

# Firewall: hanya 80/443 publik, 8000/3000 TIDAK dibuka
sudo firewall-cmd --permanent --add-service=http --add-service=https
sudo firewall-cmd --reload

# User deploy
sudo useradd -m -G docker deploy
sudo su - deploy
git clone https://github.com/teguhe/tpp-asn-salatiga.git
cd tpp-asn-salatiga
git checkout dev
```

---

## 3. Persiapan PostgreSQL Eksternal

Jalankan pada server database (bukan VPS aplikasi):

```sql
CREATE ROLE tpp_app LOGIN PASSWORD 'PASSWORD_KUAT_ANDA';
CREATE DATABASE tpp_asn_salatiga OWNER tpp_app ENCODING 'UTF8';
GRANT ALL PRIVILEGES ON DATABASE tpp_asn_salatiga TO tpp_app;
```

Izinkan koneksi dari IP VPS pada `pg_hba.conf`:

```
host    tpp_asn_salatiga    tpp_app    IP_VPS/32    scram-sha-256
```

```bash
sudo systemctl reload postgresql
# Uji dari VPS:
psql "host=IP_DB port=5432 dbname=tpp_asn_salatiga user=tpp_app" -c "SELECT 1;"
```

> Jika PostgreSQL berada di **host yang sama** dengan Docker, gunakan
> `DATABASE_HOST=host.docker.internal` (sudah dipetakan `extra_hosts` pada
> `docker-compose.yml`). Jika di server lain, isi dengan IP LAN/ publik DB.

---

## 4. Konfigurasi `.env`

```bash
cp .env.example .env
nano .env
```

Nilai wajib diubah untuk produksi:

```ini
APP_ENV=production
DEBUG=false
APP_BUILD=2026.12.12-phase5

# Database eksternal
DATABASE_HOST=IP_DB_ANDA
DATABASE_PORT=5432
DATABASE_NAME=tpp_asn_salatiga
DATABASE_USER=tpp_app
DATABASE_PASSWORD=PASSWORD_KUAT_ANDA
DATABASE_URL=postgresql+asyncpg://tpp_app:PASSWORD_KUAT_ANDA@IP_DB_ANDA:5432/tpp_asn_salatiga

# Kunci keamanan (WAJIB diganti)
SECRET_KEY=$(openssl rand -hex 32)
APP_MASTER_ENCRYPTION_KEY=$(openssl rand -hex 32)

# Firebase produksi (nonaktifkan mock)
FIREBASE_MOCK_MODE=false
FIREBASE_PROJECT_ID=proyek-firebase-anda
FIREBASE_CLIENT_EMAIL=firebase-adminsdk@proyek.iam.gserviceaccount.com
FIREBASE_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
SUPER_ADMIN_EMAIL=teguhe@gmail.com

# Frontend: gunakan path relatif agar lewat reverse proxy
VITE_API_BASE_URL=/api/v1
VITE_ENABLE_MOCK_AUTH=false

# CORS
CORS_ORIGINS=https://tpp.salatiga.go.id
```

Firebase **service account**: simpan file JSON di `secrets/firebase-service-account.json`
dan tambahkan volume pada `docker-compose.yml` backend bila memakai
`FIREBASE_CREDENTIALS_PATH`:

```yaml
    volumes:
      - ./secrets:/app/secrets:ro,Z
```

> `APP_MASTER_ENCRYPTION_KEY` dipakai untuk enkripsi backup AES-256-GCM dan
> token Telegram. Simpan di password manager — **jangan** di-commit.

---

## 5. Build & Jalankan

```bash
docker compose build
docker compose up -d
docker compose ps          # semua harus "healthy"
```

Jika frontend menunggu backend healthy terlalu lama, cek log:

```bash
docker compose logs -f backend
```

---

## 6. Migrasi Database & Seed Master

```bash
# Migrasi skema (idempotent)
docker compose exec backend alembic upgrade head

# Seed default: setting, parameter, master OPD, tarif TPP/PTKP + dataset TER/PPh17
docker compose exec backend python -m app.seeds.seed --with-ter

# Lihat opsi
docker compose exec backend python -m app.seeds.seed --help
```

> Migrasi **wajib** dijalankan sebelum seed. Untuk melihat SQL migrasi tanpa
> menyentuh DB: `alembic upgrade head --sql`.

---

## 7. Reverse Proxy + TLS (contoh Caddy)

Tanpa TLS, aplikasi hanya dapat diakses via IP:3000 — jangan dipakai untuk
produksi. Contoh Caddy di host:

```
tpp.salatiga.go.id {
    encode gzip zstd
    reverse_proxy 127.0.0.1:3000
    request_body {
        max_size 25MB
    }
}
```

Atau Nginx host:

```nginx
server {
    listen 443 ssl http2;
    server_name tpp.salatiga.go.id;

    ssl_certificate     /etc/letsencrypt/live/tpp.salatiga.go.id/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/tpp.salatiga.go.id/privkey.pem;

    client_max_body_size 25m;   # import Excel

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

---

## 8. Verifikasi Pasca-Deploy

```bash
curl -fsS http://127.0.0.1:3000/healthz
curl -fsS http://127.0.0.1:8000/api/v1/health
docker compose ps

# Uji login Google melalui browser di https://tpp.salatiga.go.id
# Login pertama harus memakai email SUPER_ADMIN_EMAIL.
```

Checklist fungsional cepat:

1. Login Google berhasil → role `super_admin`.
2. Setting → Periode Maksimal tersimpan.
3. Master → Import template `.xlsx` (PTKP, Gaji, dst.).
4. Pengajuan → Generate Data → Proses Hitung.
5. Penetapan Pencairan → Approve → cetak Bukti Penetapan PDF F4.
6. Outbound API (`X-API-Key`) hanya mengembalikan data `APPROVED`.

---

## 9. Backup Terjadwal

Aplikasi menyediakan backup terenkripsi AES-256-GCM dari UI **Setting → Backup**,
atau via API:

```bash
TOKEN=$(curl -fsS -X POST https://tpp.salatiga.go.id/api/v1/auth/google-login \
  -H 'Content-Type: application/json' \
  -d '{"id_token":"ID_TOKEN_FIREBASE"}' | jq -r .access_token)

curl -fsS -X POST https://tpp.salatiga.go.id/api/v1/settings/backup \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"label":"cron-harian"}'
```

Backup tersimpan di volume `tpp-backups` (`/app/backups`). Sinkronkan ke storage
offsite, minimal harian. Contoh cron host:

```cron
0 1 * * * cd /home/deploy/tpp-asn-salatiga && docker compose exec -T backend python -c "print('jadwalkan backup via UI/API')" >/dev/null
```

> Simpan `APP_MASTER_ENCRYPTION_KEY` secara terpisah; tanpa kunci tersebut berkas
> backup tidak dapat didekripsi.

---

## 10. Prosedur Update

```bash
cd /home/deploy/tpp-asn-salatiga
git fetch origin && git checkout dev && git pull
docker compose build backend frontend
docker compose up -d
docker compose exec backend alembic upgrade head
docker compose ps && curl -fsS http://127.0.0.1:3000/healthz
```

Rollback: `git checkout <commit-tag> && docker compose build && docker compose up -d`
(lalu restore backup bila migrasi tidak kompatibel mundur).

---

## 11. Troubleshooting

| Gejala | Penyebab umum | Solusi |
| :--- | :--- | :--- |
| Backend unhealthy, log `connection refused` | DB eksternal tidak menerima koneksi | Cek `pg_hba.conf`, firewall DB, `DATABASE_HOST` |
| `WeasyPrint` error / PDF gagal | Pustaka sistem tidak terpasang | Rebuild image backend (Dockerfile sudah memuat pango/cairo) |
| Login Google `invalid-credential` | Service account / project Firebase salah | Periksa `FIREBASE_*` dan file JSON |
| Upload import 413 | Batas body reverse proxy | Naikkan `client_max_body_size` ke 25m |
| TPP/PDF tidak muncul setelah login | `VITE_ENABLE_MOCK_AUTH=true` di produksi | Set `false` lalu build ulang frontend |
| Waktu log tidak sesuai | Zona waktu container | Pastikan `TZ=Asia/Jakarta` |
| 403 `Bearer token tidak valid` | `SECRET_KEY` berubah setelah deploy | Login ulang (token lama tidak valid) |

---

## 12. Checklist Keamanan Produksi

- [ ] `SECRET_KEY` & `APP_MASTER_ENCRYPTION_KEY` random kuat, unik, tersimpan aman.
- [ ] `FIREBASE_MOCK_MODE=false` dan `VITE_ENABLE_MOCK_AUTH=false`.
- [ ] `DEBUG=false`, `APP_ENV=production`.
- [ ] PostgreSQL tidak terekspos publik; hanya IP VPS yang diizinkan.
- [ ] TLS aktif (HTTPS) dan HTTP dialihkan ke HTTPS.
- [ ] Port 8000/3000 hanya listen localhost (atau tidak dipublikasikan).
- [ ] Backup harian + offsite, kunci enkripsi disimpan terpisah.
- [ ] API key Outbound diberi masa berlaku & dicabut bila tidak dipakai.
- [ ] Audit Trail dipantau (`/monitoring/log-aktivitas`).
- [ ] User nonaktif dinonaktifkan melalui **Setting → Master Pengguna**.

---

## 13. Referensi

- [`GO-LIVE.md`](GO-LIVE.md) — checklist rilis produksi (prasyarat, urutan input master, skenario uji, sign-off).
- `backend/scripts/check_go_live.py` — pemeriksaan kesiapan otomatis terhadap database.
- `README.md` — gambaran produk & cara menjalankan lokal.
- `backend/README.md` — kontrak endpoint, migrasi, dan service.
- `tasks.md` — status pekerjaan per phase.
- `prd.md`, `design.md`, `agents.md` — sumber kebenaran bisnis & desain.
