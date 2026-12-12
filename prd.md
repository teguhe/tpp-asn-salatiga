# Product Requirements Document (PRD)
## Aplikasi Perhitungan Tambahan Penghasilan Pegawai (e-TPP) ASN Pemerintah Kota Salatiga

- **Versi Dokumen:** 1.3.0 (Final — Pagination Global, Template Import Excel Lengkap, Database Eksternal Non-Docker, Potongan Kehadiran <50% Khusus DK, & Rekonsiliasi Akhir Periode Per-NIP)
- **Tanggal:** 12 Desember 2026
- **Target Lingkungan Eksekusi:** Docker Compose (Backend + Frontend/Nginx) pada VPS AlmaLinux terhubung ke Database Eksternal (non-Docker)
- **Target Coding Environment:** Google Antigravity IDE
- **Dasar Regulasi:**
  - Peraturan Wali Kota Salatiga Nomor 1 Tahun 2025 tentang Pemberian TPP ASN
  - Keputusan Wali Kota Salatiga Nomor 800.1.12/491/2025 tentang Basic dan Besaran TPP ASN Tahun 2026
  - Surat Edaran Wali Kota Salatiga Nomor 800.1.10.3/1274 tentang Teknis Pelaksanaan Pemberian TPP ASN Tahun 2026
  - Peraturan Pemerintah Nomor 9 Tahun 2026 tentang Pemberian THR dan Gaji Ketiga Belas Tahun 2026

---

## 1. Ringkasan Proyek & Tujuan

### 1.1 Deskripsi Produk
**e-TPP ASN Pemerintah Kota Salatiga** adalah aplikasi web enterprise untuk menghitung, memverifikasi, menetapkan pencairan, memantau, mencetak, dan mengekspor pembayaran Tambahan Penghasilan Pegawai (TPP) bulanan, TPP THR, dan TPP Gaji ke-13 bagi PNS, CPNS, dan PPPK Penuh Waktu di lingkungan Pemerintah Kota Salatiga. Sistem mencakup kalkulasi potongan Produktivitas Kerja (PRK 70%), Disiplin Kerja (DK 30%), Jasa Pelayanan BLUD, Zakat, PPh 21 (TER Bulanan, Rekonsiliasi Akhir Periode Pasal 17, PPh 21 Final, dan PPh 21 DTP), Iuran BPJS Kesehatan (1% PPU dan 4% APBD), serta layanan **Outbound REST API** berbasis data pencairan resmi yang telah ditetapkan oleh Admin OPD.

### 1.2 Aturan Operasional Global
1. **Validasi Periode Maksimal (Hard-Gate):** Sistem hanya boleh beroperasi hingga **Periode Maksimal** (misalnya `2027-12`) yang dikonfigurasi secara eksklusif oleh **Super Admin**. Periode di luar batas tersebut ditolak di sisi UI dan API karena belum memiliki dasar hukum tarif.
2. **Struktur 14 Periode per Tahun:** Setiap tahun anggaran memiliki 12 periode reguler (`01`–`12` / Januari–Desember), ditambah `13` (**TPP THR**) dan `14` (**TPP 13**).
3. **Default Auto-Select Periode:** Setiap kali pengguna membuka halaman/form berbasis periode, sistem otomatis memilih **periode bulan berjalan** (atau otomatis menempel ke Periode Maksimal jika tanggal sistem melampaui batas maksimal).
4. **Dukungan Multi-Bahasa (i18n):** Tersedia pilihan bahasa **Bahasa Indonesia (ID — default)** dan **English (EN)** pada seluruh antarmuka (dokumen cetak resmi Pemkot Salatiga tetap mengikuti format baku Bahasa Indonesia).
5. **Snapshot Integritas Historis:** Setiap kali proses hitung dijalankan pada `pengajuan_detail` dan saat penetapan pencairan dilakukan pada `pencairan_approval_items`, sistem menyimpan *snapshot* nilai tarif, gaji, PTKP, parameter, dan nominal final agar histori cetak dan data API tidak pernah berubah bila master tarif diubah di kemudian hari.

---

## 2. Tech Stack & Arsitektur Infrastruktur

| Lapisan | Teknologi | Alasan Pemilihan |
| :--- | :--- | :--- |
| **Frontend** | React 18+ (TypeScript), Vite, Tailwind CSS, TanStack Table v8, React Query, Lucide Icons, `react-i18next` | Ringan, *rendering* tabel kolom banyak (*high-density grid* berdensitas tinggi) sangat cepat dengan *frozen columns* & virtualisasi. |
| **Backend** | Python 3.12 + FastAPI + SQLAlchemy 2.0 (Async) + Alembic + Pydantic v2 | Ringan di container Docker, mendukung tipe `Decimal` presisi tinggi untuk kalkulasi rupiah/pajak/BPJS tanpa *floating-point error*. |
| **Database** | Database Eksternal Terinstal di Host/Server (PostgreSQL 16 / kompatibel sesuai konfigurasi `.env`, di luar Docker) | Sudah disiapkan di luar container Docker; aplikasi terhubung melalui `.env` (`DATABASE_URL` / host / port / kredensial) tanpa membuat container `db`. |
| **Autentikasi** | Google Sign-In + Firebase Authentication (Verifikasi token via `firebase-admin` di FastAPI) | Autentikasi SSO aman sekaligus menyediakan foto profil Google pengguna untuk header navbar. |
| **Import/Export & Cetak** | `openpyxl` (Import/Export `.xlsx` & Template), WeasyPrint / Server PDF + `@media print` CSS F4 (`215mm × 330mm`) | Mendukung file pemindahbukuan bank, ekspor massal, dan cetak resmi F4 Landscape/Portrait tanpa terpotong. |
| **Enkripsi Backup** | `cryptography` (AES-256-GCM / Fernet) membungkus hasil `pg_dump` terkompresi `.zip.enc` | Menjamin keamanan data keuangan & NIP saat diunduh/disimpan oleh admin. |
| **Deployment** | Docker & Docker Compose pada VPS AlmaLinux (Nginx/Frontend container + FastAPI container terhubung ke DB eksternal) | Isolasi rapi, mudah di-deploy ulang, hemat RAM/CPU, tanpa membungkus database di dalam Docker. |

---

## 3. Autentikasi & Matriks Hak Akses (RBAC)

Login menggunakan **Google Account + Firebase Authentication**. Akun baru yang belum terdaftar masuk dengan status `is_active = false` (menunggu persetujuan) kecuali `teguhe@gmail.com` yang otomatis terdaftar aktif sebagai **Super Admin**.

| Fitur / Modul | Super Admin | Admin Utama | Admin Kota | Admin OPD | Audit / Monitoring |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Dashboard & Executive Context Header Strip** | Penuh | Penuh | Sesuai Checklist | Khusus OPD-nya | Read-Only (Semua OPD) |
| **Setting: Periode Maksimal** | **Eksklusif** | Tersembunyi | Tersembunyi | Tersembunyi | Tersembunyi |
| **Setting: Notifikasi Telegram** | **Eksklusif** | Tersembunyi | Tersembunyi | Tersembunyi | Tersembunyi |
| **Setting: Backup Terenkripsi, Restore & Maintenance Mode** | Penuh | Penuh | Tidak | Tidak | Tidak |
| **Setting: Master Pengguna (Role, Aktif/Nonaktif, Custom Menu)** | Penuh | Penuh (Non-SuperAdmin) | Tidak | Tidak | Tidak |
| **Setting: Umum Aplikasi & Parameter Perhitungan** | Penuh | Penuh | Sesuai Checklist | Tidak | Read-Only |
| **Setting: Manajemen API Key Outbound & Log API** | Penuh | Penuh | Sesuai Checklist | Tidak | Read-Only Log |
| **Master Data Bulanan & PTKP Tahunan (Lock Coretax)** | Penuh | Penuh | Sesuai Checklist | Read-Only | Read-Only |
| **Master Khusus PPh Final (Plt/Plh/Pj, Tubel, Penugasan)** | Penuh | Penuh | Sesuai Checklist | Read-Only / Cetak OPD | Read-Only |
| **Proses: Generate Data & Lock/Unlock Pengajuan** | Penuh | Penuh | Sesuai Checklist | Tidak | Tidak |
| **Proses: Pengajuan Detail (Input Presensi/Jaspel/Zakat, Hitung, Cetak/Export)** | Penuh | Penuh | Sesuai Checklist | Penuh (OPD-nya, saat unlocked) | Read-Only & Export |
| **Proses: Penetapan Pencairan TPP (Approve & Export REST API)** | Pantau & **Revoke** | Pantau & **Revoke** | Sesuai Checklist | **Approve OPD-nya** (Pilih Riwayat + Checklist) | Read-Only |
| **Monitoring (TPP, PPh 21, BPJS) & Export Global** | Penuh | Penuh | Sesuai Checklist | Khusus OPD-nya | Penuh (Read-Only) |
| **Log Aktivitas User (Audit Trail)** | Penuh | Penuh | Sesuai Checklist | Log OPD-nya | Penuh (Read-Only) |

---

## 4. Fitur Wajib UI Global & Operasional

1. **Dashboard + Executive Context Header Strip:**
   - Executive Context Header Strip di bagian atas Dashboard menampilkan sapaan personal dinamis (*"Selamat Datang, [Nama User] 👋"* / *"Welcome, [User Name] 👋"*), badge Role & OPD aktif, serta ringkasan fungsi aplikasi dan status periode aktif.
   - Kartu statistik wajib: **Jumlah User** (aktif/total per role), **Jumlah Periode** terdaftar, **Periode Awal**, **Periode Akhir**, serta statistik realisasi TPP bruto/netto, PPh 21, BPJS, status kunci pengajuan OPD, dan status penetapan pencairan OPD.
2. **Navbar User Profile Dropdown (Kanan Atas):** Foto profil dari akun Google, klik membuka dropdown berisi Nama Lengkap, Email, Role, menu *About App*, dan tombol **Sign Out** di posisi paling bawah.
3. **Collapsible Navbar / Sidebar:** Di desktop dapat diciutkan menjadi *icon-only rail* dengan tooltip; di mobile/tablet berubah menjadi *off-canvas drawer*.
4. **Toggle Dark / Light Mode:** Ikon Matahari/Bulan di samping profil, tersimpan di `localStorage`, sinkron di seluruh komponen tanpa *flash of unstyled content*.
5. **About App Modal:** Menampilkan nama aplikasi, versi, nomor build, dasar regulasi aktif, dan kredit pengembang:
   - 👤 Teguh Prasetyo
   - ✉️ `teguhe@gmail.com`
   - ✈️ `@teguhe`
6. **UI Feedback Standards:** Floating Toast Notifications (Success, Error, Warning, Info) dengan auto-dismiss + tombol tutup manual; Modal Dialog Konfirmasi Destruktif dengan tombol aksi merah untuk semua operasi hapus, reset, *unlock* paksa, *revoke* penetapan pencairan, *revoke* API key, dan *restore* database.
7. **Pagination Wajib di Setiap Tabel Data:** Seluruh tabel data di aplikasi (Master Data, PTKP, Master Khusus PPh Final, Pengajuan Master & Detail, Penetapan Pencairan, Riwayat Penetapan, Monitoring, Log Aktivitas, API Access Logs, Master User) wajib menggunakan **pagination** dengan kontrol ukuran halaman (`10`, `25`, `50`, `100` baris/halaman), navigasi halaman lengkap, dan *server-side pagination* untuk dataset besar. Saat cetak (`@media print`), seluruh baris yang difilter/terpilih tetap dicetak penuh meskipun terbagi halaman di layar.
8. **Print CSS Standards (`@media print`):** Khusus ukuran kertas **F4 / Folio (`215mm × 330mm`)** (Landscape untuk tabel lebar B.1–B.3 & C.1; Portrait/Landscape sesuai kepadatan untuk B.4–B.6, Bukti Penetapan Pencairan, & Export Disiplin). Menyembunyikan navbar, sidebar, toolbar, pagination, dan dropdown; menampilkan kop resmi & blok tanda tangan PA/Bendahara tanpa terpotong antar halaman.

---

## 5. Spesifikasi Modul Fungsional

### 5.1 Master Data (Per Periode: Jan–Des, TPP THR, TPP 13)
Seluruh form import data **wajib menyediakan tombol "Unduh Template"** (format `.xlsx`/`.xls` lengkap dengan header kolom & contoh baris dummy) serta validasi preview error sebelum simpan ke database.
- **Penerima TPP:** Tetap ditarik melalui **Pull API Eksternal** (`.env`), tidak menggunakan import file.
- **Master Khusus PPh 21 Final:** Selain form input per periode, disediakan **template import massal** beserta contoh baris dummy untuk seluruh sub-kategori (`PLT_PLH_PJ`, `TUBEL_BEASISWA`, `PENUGASAN`).

1. **Penerima TPP (Pull API Eksternal):** Menarik data ASN dari endpoint API eksternal yang dikonfigurasi melalui `.env` (`EXTERNAL_TPP_API_URL`, `EXTERNAL_TPP_API_TOKEN`, `EXTERNAL_TPP_API_TIMEOUT`). Menggunakan kontrak *placeholder* JSON standar berisi: `nip, nama, unit_id, nama_unit, jenis_asn (PNS|CPNS|PPPK), golongan, nama_jabatan, jenis_jabatan, kelas_jabatan, tmt_spmt, npwp, nomor_rekening, is_active`.
2. **Gaji ASN (Import Excel):** `nip, nama, gaji_pokok, tj_istri, tj_anak, tj_struktural, tj_fungsional, tj_pelaksana, gaji_bruto, biaya_jabatan, iuran_pensiun, pph21_gaji, bpjs_ppu_gaji`.
3. **Besaran TPP (Relasi ke Pengajuan Detail):** Master tarif tetap berdasarkan kombinasi `kategori_opd` (`SETDA`, `INSPEKTORAT`, `PD_LAINNYA`), `unit_id` (opsional override), `jenis_asn` (`PNS`, `PPPK`), `jenis_jabatan`, `nama_jabatan` (untuk TPP Tambahan Lampiran III SK 491/2025), dan `kelas_jabatan`. Menyimpan `basic_tpp` dan 4 kriteria nominal tetap: `beban_kerja`, `prestasi_kerja`, `kondisi_kerja`, `kelangkaan_profesi`.
4. **Kinerja ASN (3 Tab Import Excel):**
   - *Nilai Kinerja:* `nip, nama, nilai_kinerja` (integer `1`–`5`).
   - *Pengecualian ASN Tidak Dinilai Atasan:* `nip, nama`.
   - *ASN Tidak Menilai Kinerja Bawahan:* `nip, nama`.
5. **Cuti (Import Excel):** `nip, nama, jenis_cuti` (`CT`, `CS`, `CAP`, `CB`, `CM`, `CLTN`).
6. **Hukuman Disiplin (Import Excel):** `nip, nama, tingkat_hukuman` (`1`=Ringan, `2`=Sedang, `3`=Berat).
7. **Nilai Rataan Bulanan / NRB (Import Excel):** `nip, nama, nilai_nrb`.
8. **Daftar Flag Khusus (Masing-masing Import Excel `nip, nama`):**
   - Kepala Puskesmas
   - Koordinator Wilayah (Korwil)
   - Fungsional 80%
   - CPNS–PPPK 80%
   - ASN Dikecualikan
   - Akhir Periode Pajak
9. **PTKP Tahunan (Import Excel + Hard-Lock Coretax):**
   - Kolom: `nip, nama, status_kawin (TK|K), jumlah_tanggungan (0|1|2|3)`.
   - **Aturan Gatekeeper:** Sebelum Admin mengunci PTKP tahun `YYYY`, sistem memblokir tombol *Generate Data* dan *Proses Hitung* pada periode Januari tahun `YYYY`.
   - **Modal Pernyataan Kesiapan:** Admin wajib mencentang pernyataan bahwa data PTKP sudah diverifikasi sesuai **Coretax** dan siap menjadi dasar perhitungan setahun penuh.
   - **Mode Pasca-Kunci:** Data PTKP lama berstatus *read-only* selama 1 tahun. Penambahan ASN baru di tengah tahun hanya diperbolehkan dalam mode **Insert-Only** (backend menolak jika NIP sudah terdaftar di tahun tersebut).
10. **Master Khusus PPh 21 Final (Per Periode — Terpisah dari TER Bulanan):**
    - Form terpisah dengan 3 sub-kategori: **Plt./Plh./Penjabat (Tambahan 20%)**, **Tugas Belajar Beasiswa (50% Basic Kelas 7)**, dan **PNS Penugasan**.
    - Mencatat `nip, nama, unit_id_bayar, kategori_khusus, jabatan_dirangkap, kelas_jabatan_dirangkap, tgl_mulai, tgl_selesai, tpp_beban_kerja, tpp_prestasi_kerja, tpp_kondisi_kerja, tpp_kelangkaan_profesi, pot_nrb, tarif_pph_final, pph21_final, tpp_diterima, nomor_rekening, npwp`.
    - Dilengkapi fitur hitung otomatis, cetak PDF F4 format **Lampiran C.1**, dan export Excel Bank.

### 5.2 Form Proses Pengajuan TPP
1. **Generate Data:**
   - Memvalidasi periode ≤ Periode Maksimal dan PTKP tahun berjalan sudah terkunci.
   - Mendukung multi-riwayat pengajuan per OPD dalam satu periode melalui `batch_no` dan `jenis_pengajuan` (`INDUK`, `SUSULAN`, `REVISI`).
   - Mengolah Master Penerima TPP pada periode aktif, menyaring ASN yang masuk daftar `ASN Dikecualikan` atau belum memenuhi `Tanggal Aktif ASN`, lalu membentuk `pengajuan_master` dan `pengajuan_detail` per `unit_id`.
2. **Form Pengajuan TPP (Master):**
   - Menampilkan tabel riwayat pengajuan per OPD untuk periode aktif: batch/jenis pengajuan, kode/nama OPD, jumlah pegawai, status (`Draft`/`Locked`), total bruto, total PPh 21, total BPJS, total netto, dan tombol aksi (`Detail`, `Lock/Unlock`, `Cetak`).
3. **Form Pengajuan TPP Detail:**
   - Grid bergaya Impeccable high-density ledger dengan *frozen columns* (`No`, `NIP`, `Nama`), **pagination** (dengan opsi cetak penuh seluruh baris saat print), badge metode pajak per baris (`TER` vs `Akhir Periode` + indikator `Kelebihan Bayar` bila `< 0`), dan *inline edit* oleh Admin OPD untuk kolom: `TL1, TL2, TL3, TL4, PSW1, PSW2, PSW3, PSW4, TMK, Persentase Kehadiran (`%`, opsional jika kehadiran <50% / hari kerja hadir, atau dihitung otomatis dari hari kerja efektif), Jasa Pelayanan, Zakat`.
   - Tombol **Proses Data (Hitung)** menjalankan Calculation Engine untuk seluruh baris OPD.
   - Tombol **Cetak / Export PDF (F4):** Menghasilkan dokumen resmi **Lampiran B.1 (Tabel 1–3)**, **B.2 (Tabel 1–3)**, **B.3 (Tabel 1–2)**, **B.4**, **B.5**, dan **B.6** lengkap dengan blok tanda tangan Pengguna Anggaran & Bendahara Pengeluaran.
   - Tombol **Export Excel Pemindahbukuan Bank (`.xlsx`):** Kolom `No, NIP, Nama, Nominal TPP Bruto, TPP Diterima, Nomor Rekening`.

### 5.3 Form Penetapan Pencairan TPP (Admin OPD → Outbound REST API)
Form khusus bagi **Admin OPD** untuk menyatakan secara resmi nominal TPP mana yang digunakan sebagai dasar pencairan dan diekspor melalui layanan **Outbound REST API**:
1. **Alur Pemilihan 2 Tahap:**
   - **Tahap 1 — Pilih Riwayat Pengajuan:** Admin OPD memilih salah satu riwayat `pengajuan_master` OPD-nya pada periode aktif yang sudah selesai dihitung (`calculated_at IS NOT NULL`), misalnya `Batch #1 (INDUK)` atau `Batch #2 (SUSULAN)`.
   - **Tahap 2 — Checklist Semua atau Sebagian Pegawai:** Tabel menampilkan seluruh ASN dalam pengajuan terpilih. Admin OPD dapat menggunakan checkbox **`Select All`** (untuk mencairkan seluruh pegawai sekaligus) atau **mencentang satu per satu** (bila sebagian ASN ditunda pencairannya karena kendala rekening/SK/sanggah presensi).
2. **Modal Pernyataan Persetujuan Admin OPD:** Sebelum menetapkan pencairan, Admin OPD wajib mencentang pernyataan pertanggungjawaban:
   > *"Saya menyatakan bahwa nominal TPP ASN terpilih telah diperiksa, sesuai dokumen pertanggungjawaban OPD, dan ditetapkan sebagai dasar pencairan resmi melalui layanan API."*
3. **Pengaman Kritis (Guardrails):**
   - **Anti-Pencairan Ganda:** Satu pasangan `(periode, nip)` hanya boleh berstatus `APPROVED` satu kali (ditegakkan via PostgreSQL partial unique index). Baris NIP yang sudah `APPROVED` otomatis terkunci/disabled dengan badge `"Ditetapkan Cair"`.
   - **Snapshot Immutable & Auto-Lock:** Saat ditetapkan, seluruh rincian nominal (4 kriteria, PPh 21, BPJS 1%/4%, TPP Diterima, No. Rekening) disalin permanen ke `pencairan_approval_items` dan baris pengajuan terkait otomatis dikunci.
   - **Pembatalan (Revoke):** Hanya **Super Admin** dan **Admin Utama** yang dapat membatalkan penetapan (`status = 'REVOKED'`, `is_active_approved = FALSE`) melalui **Destructive Confirmation Modal** (wajib mengisi `revoke_reason`, dicatat ke `activity_logs`, dan memicu notifikasi Telegram).
   - **Isolasi Sumber Outbound REST API:** Endpoint `/api/v1/external/pencairan/*` **hanya membaca data dengan `status = 'APPROVED'`** dari tabel penetapan pencairan, sehingga aplikasi eksternal tidak pernah menarik data draft/mentah.

### 5.4 Aturan Perhitungan (Calculation Engine)

Semua kalkulasi di backend menggunakan tipe `Decimal` dengan pembulatan terkontrol.

#### A. Pagu TPP Sebelum Potongan (4 Kriteria)
1. Ambil tarif dari `master_tpp_tariffs` berdasarkan `unit_id`/kategori OPD, `jenis_asn`, `jenis_jabatan`, `kelas_jabatan` → menghasilkan 4 kriteria (`Beban Kerja`, `Prestasi Kerja`, `Kondisi Kerja`, `Kelangkaan Profesi`).
2. Tambahkan **TPP Tambahan** jika terdaftar di `Kepala Puskesmas`, `Korwil`, atau jabatan khusus Lampiran III SK 491/2025.
3. Penyesuaian:
   - Jika masuk `Fungsional 80%` atau `CPNS-PPPK 80%` (khusus basis tarif PNS; proteksi agar tarif PPPK Lampiran II tidak terpotong 80% ganda) → kalikan `0.80`.
   - Jika masuk `Cuti` dengan jenis `CS` (Cuti Sakit) → terapkan `% Potongan Cuti Sakit` dari Parameter Perhitungan periode aktif.
   - Jika `Jasa Pelayanan > 0` (BLUD Puskesmas/KPM) → terapkan selisih bayar: `max(0, Total_TPP_Awal - Jasa_Pelayanan)` yang dialokasikan proporsional ke 4 kriteria.

#### B. Komponen Pengurang TPP (PRK 70% & DK 30%)
- **KPT-PRK (Maksimal 70%):**
  - Nilai Kinerja: `5` = `0%`, `4` = `0%`, `3` = `10%`, `2` = `15%`, `1` = `20%`.
  - Jika NIP **tidak ada** di Nilai Kinerja dan **tidak ada** di Pengecualian Tidak Dinilai Atasan → `50%`.
  - Jika NIP ada di `ASN Tidak Menilai Kinerja Bawahan` → `+25%`.
  - Jika toggle NRB aktif di Parameter Periode → tambahkan potongan NRB (`<30%` = 15%, `30%–50%` = 10%, `>50%–60%` = 5% atau sesuai persentase parameter).
  - `PRK_persen = max(0, 70 - Total_KPT_PRK)`.
- **KPT-DK (Maksimal 30% — Termasuk Potongan Kehadiran < 50%):**
  - Menggunakan parameter periode aktif (persen, 2 desimal):
    `Total_KPT_DK = (TL1*pTL1) + (TL2*pTL2) + (TL3*pTL3) + (TL4*pTL4) + (PSW1*pPSW1) + (PSW2*pPSW2) + (PSW3*pPSW3) + (PSW4*pPSW4) + (TMK*pTMK) + pHukdis + pKehadiran_Kurang_50pct`
    *(Default SE 2026: TL1/PSW1=0.50%, TL2/PSW2=1.25%, TL3/PSW3=1.50%, TL4/PSW4=2.00%, TMK=3.00%, Hukdis Ringan/Sedang=25.00%, Hukdis Berat=sesuai parameter).*
  - **Aturan Potongan Kehadiran < 50% (`pKehadiran_Kurang_50pct`):**
    - Berlaku jika persentase masuk/kehadiran kerja ASN pada periode berjalan **kurang dari 50% hari kerja** (`persentase_kehadiran < 50%`), misalnya kehadiran 40% dikenakan potongan 10% (`10.00%`) dan kehadiran 30% dikenakan potongan 20% (`20.00%`), sesuai aturan/tabel tier kehadiran yang dikonfigurasi pada Parameter Perhitungan.
    - **Isolasi Komponen:** Potongan kehadiran `< 50%` **hanya memotong komponen Disiplin Kerja (DK)** (`pKehadiran_Kurang_50pct` masuk ke `Total_KPT_DK` sehingga mengurangi `DK_persen`), dan **tidak** memotong komponen Produktivitas Kerja (PRK) maupun komponen lainnya.
  - `DK_persen = max(0, 30 - Total_KPT_DK)`.
- **TPP Diperhitungkan (Setelah Potongan):**
  - `persen_tpp = PRK_persen + DK_persen`
  - `TPP_Diperhitungkan[k] = TPP_Sebelum_Potongan[k] * (persen_tpp / 100)` untuk tiap kriteria `k`.

#### C. Perhitungan PPh 21
- **Periode Reguler (Jan–Nov & tidak ada di daftar `Akhir Periode Pajak`):**
  - `Bruto_Pajak = Gaji_Bruto + Total_TPP_Diperhitungkan`.
  - Tentukan Kategori TER (`A`, `B`, `C`) dari `PTKP Tahunan` (`status_kawin` + `jumlah_tanggungan`) dan cari `% TER` sesuai bracket PP 58/2023.
  - `PPh21_TER_Total = floor(Bruto_Pajak * persen_TER)`.
  - `PPh21_TPP = max(0, PPh21_TER_Total - PPh21_Gaji)` → alokasikan proporsional ke 4 kriteria TPP.
- **Campuran `TER Bulanan` & `Akhir Periode Pajak` dalam Satu Pengajuan:**
  - Kalkulasi pajak dievaluasi **per baris pegawai (`nip`)**. Dalam satu pengajuan yang sama, ASN reguler dihitung dengan **TER Bulanan**, sedangkan ASN pada bulan Desember atau ASN yang terdaftar di `Akhir Periode Pajak` (`master_period_flags`) dihitung dengan **Rekonsiliasi Akhir Periode (Pasal 17)**.
  - Proses hitung ulang (`Proses Data`) lebih dari 1x pada baris/pengajuan yang belum terkunci menimpa hasil dan snapshot terbaru secara bersih tanpa menggandakan rekonsiliasi tahunan (agregasi mengambil satu record sah per `(periode, nip)`).
- **Periode Akhir Pajak (Desember atau NIP ada di daftar `Akhir Periode Pajak`):**
  - **Validasi Lock Periode Sebelumnya (Khusus `NIP` yang Masuk Akhir Periode):**
    - Sebelum menghitung baris `NIP` yang berstatus `Akhir Periode Pajak`, sistem memeriksa apakah seluruh periode reguler sebelumnya pada tahun berjalan (`YYYY-01` s.d. bulan sebelum periode berjalan) untuk `NIP`/OPD terkait sudah berstatus `status_lock = true` (dan terhitung).
    - Jika ada periode sebelumnya yang belum terkunci: **Admin OPD diblokir** dengan informasi periode dan `NIP` yang belum terkunci; **Super Admin & Admin Utama** memperoleh **Modal Peringatan** dan dapat melanjutkan dengan flag `force_unclosed_prior_periods: true` yang dicatat ke `calc_snapshot` dan `activity_logs`.
  - Akumulasikan `Bruto_Setahun`, `Pengurang_Setahun` (`Biaya_Jabatan + Iuran_Pensiun + Zakat`), `PPh21_Gaji_Setahun`, dan `Total_TER_TPP_Sebelumnya` dari bulan Januari s.d. bulan berkenaan.
  - `Netto_Setahun = Bruto_Setahun - Pengurang_Setahun`.
  - `PKP = floor_ribuan(max(0, Netto_Setahun - PTKP_Tahunan))`.
  - Hitung `PPh21_Setahun` dengan tarif progresif Pasal 17 UU HPP (5%, 15%, 25%, 30%, 35%).
  - `PPh21_Akhir = PPh21_Setahun - PPh21_Gaji_Setahun - Total_TER_TPP_Sebelumnya`. Jika `< 0`, simpan di `kelebihan_bayar_pajak` dan set `PPh21_TPP = 0`.
- **PPh 21 Final Jasa Pelayanan:** `Jasa_Pelayanan * tarif_final_golongan` (Gol I/II: 0%, Gol III: 5%, Gol IV: 15%).

#### D. Perhitungan BPJS Kesehatan (1% PPU & 4% APBD)
- `Bruto_BPJS = (Gapok + Tj_Istri + Tj_Anak + Tj_Struktural + Tj_Fungsional + Tj_Pelaksana) + Total_TPP_Diperhitungkan + Jasa_Pelayanan`.
- `Dasar_BPJS_Total = min(Bruto_BPJS, Batas_Atas_BPJS)`.
- `Basis_BPJS_Gaji = BPJS_PPU_Gaji * 100`.
- `Netto_Dasar_BPJS_TPP = max(0, Dasar_BPJS_Total - Basis_BPJS_Gaji)`.
- `BPJS_PPU_1pct = Netto_Dasar_BPJS_TPP * 1%` (memotong TPP pegawai) dan `BPJS_APBD_4pct = Netto_Dasar_BPJS_TPP * 4%` (beban Pemda), dialokasikan proporsional ke 4 kriteria TPP dan Jasa Pelayanan.

#### E. TPP Diterima (Netto Transfer)
- `TPP_Diterima = Total_TPP_Diperhitungkan - PPh21_TPP - BPJS_PPU_1pct_TPP`.

#### F. Aturan Khusus Periode `13` (TPP THR) & `14` (TPP 13) — PP No. 9 Tahun 2026
- Mengacu pada komponen penghasilan bulan **Februari** (untuk THR) dan **Mei** (untuk TPP 13), dikalikan `persen_kebijakan_thr_13` dari Parameter Periode.
- **PPPK Masa Kerja < 1 Tahun:** Dikalikan rasio `n / 12` (`n` = jumlah bulan bekerja penuh). Masa kerja `< 1` bulan kalender sebelum Hari Raya (THR) atau sebelum 1 Juni (TPP 13) → `Rp0`.
- **Pengecualian:** ASN dengan cuti `CLTN` atau penugasan luar instansi yang gajinya dibayar instansi luar → `Rp0`.
- **Bebas Potongan & PPh DTP:** `BPJS_PPU_1pct = 0`, `PPh21_DTP` tetap dihitung untuk pelaporan namun **tidak memotong** `TPP_Diterima` (`TPP_Diterima = TPP_Bruto_THR_13`).

### 5.5 Form Setting
1. **Periode Maksimal *(Super Admin Only)*:** Set `max_period` (`YYYY-MM`).
2. **Notifikasi Telegram *(Super Admin Only)*:** Konfigurasi `bot_token` (disimpan terenkripsi), `chat_id`, toggle trigger notifikasi (OPD Lock Pengajuan, Penetapan/Revoke Pencairan, PTKP Locked, Backup Selesai, Error API Sync), dan tombol **Kirim Pesan Uji Coba**.
3. **Setting Umum Aplikasi:** Nama Pemerintah Daerah, Kop Surat, Pejabat Penanda Tangan Default, dan Bahasa Default.
4. **Master Pengguna:** Tabel user Google, ubah Role, penetapan `unit_id` (Admin OPD), checklist granular menu (Admin Kota), dan toggle `Aktif/Nonaktif`.
5. **Parameter Perhitungan (Per Periode):**
   - `TL1, TL2, TL3, TL4, PSW1, PSW2, PSW3, PSW4, TMK` (persen, 2 desimal)
   - `Hukdis Ringan, Hukdis Sedang, Hukdis Berat` (persen, 2 desimal)
   - `Potongan Cuti Sakit` (persen, 2 desimal)
   - `NRB` (persen, 2 desimal + toggle `is_nrb_active`)
   - `Tanggal Aktif ASN` (date)
   - `Batas Atas BPJS Kesehatan` (Rupiah, default `12.000.000`)
   - `Aturan Potongan Kehadiran < 50%` (aktif/nonaktif & tabel/tier persentase potongan khusus Disiplin Kerja saat kehadiran < 50% hari kerja, misal 40% → 10%, 30% → 20%)
   - `Persen Kebijakan THR/13` & flag `is_pph_dtp` / `is_bpjs_exempt` (khusus periode 13 & 14)
6. **Manajemen API Key Outbound & Log API:**
   - Generate API Key (`X-API-Key` ber-hash SHA-256 di DB, ditampilkan penuh sekali saat dibuat) yang terikat pada **Email pemilik**, **Deskripsi/Aplikasi konsumen**, **Tanggal Kedaluwarsa (`expires_at`)**, **Scope endpoint** (`tpp:read`, `pencairan:read`), dan status **Aktif/Revoke**.
   - Tab **Log Akses API:** Mencatat timestamp, email pemilik API key, endpoint, method, query params, HTTP status, IP address, dan durasi (ms).
7. **Backup, Restore & Maintenance Mode *(Super Admin & Admin Utama)*:**
   - **Backup Terenkripsi:** Menjalankan `pg_dump`, kompresi ZIP, enkripsi AES-256-GCM/Fernet menggunakan key server, simpan metadata di `backup_logs`, dan sediakan tombol unduh.
   - **Restore Database:** Unggah file backup terenkripsi (`.enc`) + konfirmasi modal destruktif + verifikasi integritas sebelum restore.
   - **Maintenance Mode:** Toggle mengaktifkan mode pemeliharaan dengan pesan kustom; seluruh user selain Super Admin & Admin Utama otomatis diarahkan ke layar Maintenance.

### 5.6 Form Monitoring, Audit Trail & Export Data
1. **Monitoring:**
   - Monitoring Nominal TPP per Bulan (ringkasan OPD, Jenis ASN, progres penetapan pencairan, grafik tren).
   - Monitoring Pajak Penghasilan (PPh 21 TER, Akhir Periode, Kelebihan Bayar, PPh Final, PPh DTP) per periode.
   - Monitoring Iuran BPJS Kesehatan (1% PPU & 4% APBD) per periode.
2. **Log Aktivitas User (Audit Trail):** Mencatat `user_email, role, action_type, module, target_id, old_value_json, new_value_json, ip_address, user_agent, created_at` untuk setiap login, CRUD, import, generate, proses hitung, lock/unlock, penetapan/revoke pencairan, lock PTKP, export, dan backup/restore.
3. **Export Data:**
   - **Export Nominal TPP Bruto (`.xlsx`):** Kolom `No, Periode, NIP, Nama, Nominal TPP Bruto`.
   - **Export Data Inputan Disiplin Kinerja (`.xlsx` & `.pdf` F4):** Kolom `No, OPD, NIP, Nama, TL1, TL2, TL3, TL4, PSW1, PSW2, PSW3, PSW4, TMK, Hukdis` dengan filter **Keseluruhan per Periode** atau **Per Periode per OPD**.

---

## 6. User Stories & Acceptance Criteria (GWT)

- **US-01 (Validasi Periode Maksimal):**
  - *Given* Super Admin menetapkan Periode Maksimal = `2027-12`.
  - *When* Admin mencoba membuka atau mengirim API untuk periode `2028-01`.
  - *Then* Sistem menolak permintaan dengan HTTP `403/422` dan menampilkan Toast Warning bahwa periode belum memiliki dasar regulasi.
- **US-02 (Dashboard Executive Context Header Strip & Auto-Period):**
  - *Given* User berhasil login melalui Google Sign-In.
  - *When* User masuk ke halaman Dashboard.
  - *Then* Executive Context Header Strip tampil menyapa nama user dengan penjelasan singkat aplikasi, kartu metrik menampilkan jumlah user/periode/awal/akhir, dan filter periode otomatis menunjuk bulan berjalan.
- **US-03 (PTKP Tahunan Hard-Lock):**
  - *Given* PTKP tahun `2026` belum dikunci oleh Admin.
  - *When* Admin menekan tombol Generate Data periode `2026-01`.
  - *Then* Sistem memblokir aksi dan meminta Admin mengunci PTKP terlebih dahulu dengan mencentang Modal Pernyataan Kesiapan Coretax. Setelah terkunci, ubah/hapus baris lama ditolak, dan hanya NIP baru yang dapat ditambahkan.
- **US-04 (Proses Hitung & Cetak F4):**
  - *Given* Admin OPD telah mengisi `TL1..TMK`, `Jasa Pelayanan`, `Zakat` pada `pengajuan_detail` dan menekan **Proses Data**.
  - *When* Admin OPD menekan **Cetak / Export PDF (F4)** atau `window.print()`.
  - *Then* Navigasi, sidebar, dan tombol disembunyikan; dokumen Lampiran B.1–B.6 tercetak rapi dengan format F4 (`215mm × 330mm`) dan kolom angka sejajar dalam font monospace.
- **US-05 (Penetapan Pencairan TPP & Anti-Ganda):**
  - *Given* Admin OPD memilih salah satu riwayat pengajuan yang sudah dihitung, mencentang semua atau sebagian ASN, dan menyetujui Modal Pernyataan Persetujuan.
  - *When* Data penetapan disimpan.
  - *Then* Sistem membuat snapshot `APPROVED`, mengunci detail terkait, mencegah NIP yang sama ditetapkan ulang di periode yang sama, dan langsung menyediakan datanya pada endpoint `/api/v1/external/pencairan/*`.
- **US-06 (Aksi Destruktif):**
  - *Given* Super Admin / Admin Utama ingin menghapus data master, membatalkan penetapan pencairan (`Revoke`), me-revoke API Key, atau me-restore database.
  - *When* Tombol aksi destruktif ditekan.
  - *Then* Modal konfirmasi eksplisit dengan tombol berwarna merah muncul sebelum eksekusi API terjadi.
- **US-07 (Outbound API Key & Logging):**
  - *Given* Aplikasi eksternal mengakses `/api/v1/external/pencairan/items` dengan `X-API-Key` valid milik `eksternal@salatiga.go.id` yang memiliki scope `pencairan:read` dan belum expired.
  - *When* Request diproses oleh backend.
  - *Then* Sistem mengembalikan hanya data pencairan berstatus `APPROVED` dalam JSON dan mencatat riwayat akses lengkap di tabel `api_access_logs`.

---

## 7. Skema Database (PostgreSQL 16 DDL)

```sql
-- 1. Pengguna & Hak Akses
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    firebase_uid VARCHAR(128) UNIQUE,
    email VARCHAR(150) UNIQUE NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    photo_url TEXT,
    role VARCHAR(30) NOT NULL CHECK (role IN ('super_admin','admin_utama','admin_kota','admin_opd','audit')),
    unit_id VARCHAR(50),
    custom_permissions JSONB DEFAULT '[]'::jsonb,
    is_active BOOLEAN DEFAULT FALSE,
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Pengaturan Sistem & Periode
CREATE TABLE system_settings (
    key VARCHAR(100) PRIMARY KEY,
    value_text TEXT,
    value_json JSONB,
    is_encrypted BOOLEAN DEFAULT FALSE,
    updated_by INTEGER REFERENCES users(id),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE calculation_parameters (
    id SERIAL PRIMARY KEY,
    periode VARCHAR(7) UNIQUE NOT NULL, -- YYYY-01..YYYY-12, YYYY-13 (THR), YYYY-14 (TPP13)
    tl1 NUMERIC(5,2) DEFAULT 0.50,
    tl2 NUMERIC(5,2) DEFAULT 1.25,
    tl3 NUMERIC(5,2) DEFAULT 1.50,
    tl4 NUMERIC(5,2) DEFAULT 2.00,
    psw1 NUMERIC(5,2) DEFAULT 0.50,
    psw2 NUMERIC(5,2) DEFAULT 1.25,
    psw3 NUMERIC(5,2) DEFAULT 1.50,
    psw4 NUMERIC(5,2) DEFAULT 2.00,
    tmk NUMERIC(5,2) DEFAULT 3.00,
    hukdis_ringan NUMERIC(5,2) DEFAULT 25.00,
    hukdis_sedang NUMERIC(5,2) DEFAULT 25.00,
    hukdis_berat NUMERIC(5,2) DEFAULT 50.00,
    cuti_sakit_pct NUMERIC(5,2) DEFAULT 0.00,
    nrb_pct NUMERIC(5,2) DEFAULT 0.00,
    is_nrb_active BOOLEAN DEFAULT FALSE,
    tanggal_aktif_asn DATE NOT NULL,
    bpjs_max_cap NUMERIC(15,2) DEFAULT 12000000.00,
    attendance_below_50_enabled BOOLEAN DEFAULT TRUE,
    attendance_below_50_tiers JSONB DEFAULT '[{"max_pct": 40, "deduction_pct": 10.00}, {"max_pct": 30, "deduction_pct": 20.00}]'::jsonb,
    thr_13_policy_pct NUMERIC(5,2) DEFAULT 100.00,
    is_pph_dtp BOOLEAN DEFAULT FALSE,
    is_bpjs_exempt BOOLEAN DEFAULT FALSE,
    updated_by INTEGER REFERENCES users(id),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Master OPD & Tarif Besaran TPP
CREATE TABLE master_opd (
    unit_id VARCHAR(50) PRIMARY KEY,
    nama_unit VARCHAR(200) NOT NULL,
    kategori_opd VARCHAR(30) NOT NULL CHECK (kategori_opd IN ('SETDA','INSPEKTORAT','PD_LAINNYA')),
    pola_keuangan VARCHAR(30) DEFAULT 'NON_BLUD' CHECK (pola_keuangan IN ('NON_BLUD','BLUD_PUSKESMAS','BLUD_RSUD')),
    pa_nama VARCHAR(150), pa_pangkat VARCHAR(100), pa_nip VARCHAR(30),
    bendahara_nama VARCHAR(150), bendahara_pangkat VARCHAR(100), bendahara_nip VARCHAR(30)
);

CREATE TABLE master_tpp_tariffs (
    id SERIAL PRIMARY KEY,
    tahun INTEGER NOT NULL,
    kategori_opd VARCHAR(30) NOT NULL,
    unit_id VARCHAR(50),
    jenis_asn VARCHAR(20) NOT NULL CHECK (jenis_asn IN ('PNS','PPPK')),
    jenis_jabatan VARCHAR(100) NOT NULL,
    nama_jabatan_khusus VARCHAR(200),
    kelas_jabatan INTEGER NOT NULL,
    basic_tpp NUMERIC(15,2) NOT NULL,
    beban_kerja NUMERIC(15,2) DEFAULT 0,
    prestasi_kerja NUMERIC(15,2) DEFAULT 0,
    kondisi_kerja NUMERIC(15,2) DEFAULT 0,
    kelangkaan_profesi NUMERIC(15,2) DEFAULT 0,
    is_tambahan BOOLEAN DEFAULT FALSE
);

-- 4. Master Data Bulanan
CREATE TABLE master_tpp_recipients (
    id SERIAL PRIMARY KEY,
    periode VARCHAR(7) NOT NULL,
    nip VARCHAR(30) NOT NULL,
    nama VARCHAR(150) NOT NULL,
    unit_id VARCHAR(50) NOT NULL,
    jenis_asn VARCHAR(20) NOT NULL,
    golongan VARCHAR(20),
    jenis_jabatan VARCHAR(100),
    nama_jabatan VARCHAR(200),
    kelas_jabatan INTEGER NOT NULL,
    tmt_spmt DATE,
    npwp VARCHAR(30),
    nomor_rekening VARCHAR(50),
    raw_payload JSONB,
    UNIQUE(periode, nip)
);

CREATE TABLE master_salaries (
    id SERIAL PRIMARY KEY,
    periode VARCHAR(7) NOT NULL,
    nip VARCHAR(30) NOT NULL,
    gaji_pokok NUMERIC(15,2) DEFAULT 0,
    tj_istri NUMERIC(15,2) DEFAULT 0,
    tj_anak NUMERIC(15,2) DEFAULT 0,
    tj_struktural NUMERIC(15,2) DEFAULT 0,
    tj_fungsional NUMERIC(15,2) DEFAULT 0,
    tj_pelaksana NUMERIC(15,2) DEFAULT 0,
    gaji_bruto NUMERIC(15,2) DEFAULT 0,
    biaya_jabatan NUMERIC(15,2) DEFAULT 0,
    iuran_pensiun NUMERIC(15,2) DEFAULT 0,
    pph21_gaji NUMERIC(15,2) DEFAULT 0,
    bpjs_ppu_gaji NUMERIC(15,2) DEFAULT 0,
    UNIQUE(periode, nip)
);

CREATE TABLE master_performance_scores (
    id SERIAL PRIMARY KEY, periode VARCHAR(7) NOT NULL, nip VARCHAR(30) NOT NULL,
    nama VARCHAR(150), nilai_kinerja SMALLINT CHECK (nilai_kinerja BETWEEN 1 AND 5),
    UNIQUE(periode, nip)
);

CREATE TABLE master_leaves (
    id SERIAL PRIMARY KEY, periode VARCHAR(7) NOT NULL, nip VARCHAR(30) NOT NULL,
    nama VARCHAR(150), jenis_cuti VARCHAR(10) NOT NULL,
    UNIQUE(periode, nip, jenis_cuti)
);

CREATE TABLE master_disciplinary_actions (
    id SERIAL PRIMARY KEY, periode VARCHAR(7) NOT NULL, nip VARCHAR(30) NOT NULL,
    nama VARCHAR(150), tingkat_hukuman SMALLINT CHECK (tingkat_hukuman BETWEEN 1 AND 3),
    UNIQUE(periode, nip)
);

CREATE TABLE master_nrb (
    id SERIAL PRIMARY KEY, periode VARCHAR(7) NOT NULL, nip VARCHAR(30) NOT NULL,
    nama VARCHAR(150), nilai_nrb NUMERIC(6,2) NOT NULL,
    UNIQUE(periode, nip)
);

CREATE TABLE master_period_flags (
    id SERIAL PRIMARY KEY,
    periode VARCHAR(7) NOT NULL,
    flag_type VARCHAR(40) NOT NULL,
    nip VARCHAR(30) NOT NULL,
    nama VARCHAR(150),
    UNIQUE(periode, flag_type, nip)
);

-- 5. PTKP Tahunan & Kunci Coretax
CREATE TABLE ptkp_annual_locks (
    tahun INTEGER PRIMARY KEY,
    is_locked BOOLEAN DEFAULT FALSE,
    statement_accepted BOOLEAN DEFAULT FALSE,
    locked_by INTEGER REFERENCES users(id),
    locked_at TIMESTAMPTZ
);

CREATE TABLE master_ptkp_annual (
    id SERIAL PRIMARY KEY,
    tahun INTEGER NOT NULL,
    nip VARCHAR(30) NOT NULL,
    nama VARCHAR(150) NOT NULL,
    status_kawin VARCHAR(5) NOT NULL CHECK (status_kawin IN ('TK','K')),
    jumlah_tanggungan SMALLINT NOT NULL CHECK (jumlah_tanggungan BETWEEN 0 AND 3),
    ter_category VARCHAR(1) NOT NULL CHECK (ter_category IN ('A','B','C')),
    is_midyear_addition BOOLEAN DEFAULT FALSE,
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(tahun, nip)
);

-- 6. Master Khusus PPh 21 Final
CREATE TABLE master_special_final_tpp (
    id SERIAL PRIMARY KEY,
    periode VARCHAR(7) NOT NULL,
    unit_id VARCHAR(50) NOT NULL,
    kategori VARCHAR(30) NOT NULL CHECK (kategori IN ('PLT_PLH_PJ','TUBEL_BEASISWA','PENUGASAN')),
    nip VARCHAR(30) NOT NULL,
    nama VARCHAR(150) NOT NULL,
    jabatan_definitif VARCHAR(200),
    jabatan_dirangkap VARCHAR(200),
    tgl_mulai DATE,
    tgl_selesai DATE,
    tpp_bk NUMERIC(15,2) DEFAULT 0, tpp_pk NUMERIC(15,2) DEFAULT 0,
    tpp_kk NUMERIC(15,2) DEFAULT 0, tpp_kp NUMERIC(15,2) DEFAULT 0,
    pot_nrb NUMERIC(15,2) DEFAULT 0,
    tarif_pph_final NUMERIC(5,2) DEFAULT 0,
    pph21_final NUMERIC(15,2) DEFAULT 0,
    tpp_diterima NUMERIC(15,2) DEFAULT 0,
    nomor_rekening VARCHAR(50),
    npwp VARCHAR(30),
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 7. Proses Pengajuan Master-Detail (Mendukung Multi-Riwayat Batch)
CREATE TABLE pengajuan_master (
    id SERIAL PRIMARY KEY,
    periode VARCHAR(7) NOT NULL,
    unit_id VARCHAR(50) NOT NULL,
    batch_no SMALLINT NOT NULL DEFAULT 1,
    jenis_pengajuan VARCHAR(20) NOT NULL DEFAULT 'INDUK' CHECK (jenis_pengajuan IN ('INDUK','SUSULAN','REVISI')),
    tanggal_pengajuan DATE DEFAULT CURRENT_DATE,
    keterangan TEXT,
    status_lock BOOLEAN DEFAULT FALSE,
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT uq_pengajuan_batch UNIQUE (periode, unit_id, batch_no)
);

CREATE TABLE pengajuan_detail (
    id SERIAL PRIMARY KEY,
    id_pengajuan INTEGER NOT NULL REFERENCES pengajuan_master(id) ON DELETE CASCADE,
    nip VARCHAR(30) NOT NULL,
    tl1 SMALLINT DEFAULT 0, tl2 SMALLINT DEFAULT 0, tl3 SMALLINT DEFAULT 0, tl4 SMALLINT DEFAULT 0,
    psw1 SMALLINT DEFAULT 0, psw2 SMALLINT DEFAULT 0, psw3 SMALLINT DEFAULT 0, psw4 SMALLINT DEFAULT 0,
    tmk SMALLINT DEFAULT 0,
    hari_kerja SMALLINT DEFAULT 0,
    hari_hadir SMALLINT DEFAULT 0,
    persentase_kehadiran NUMERIC(6,2),
    potongan_kehadiran_dk_pct NUMERIC(5,2) DEFAULT 0.00,
    jasa_pelayanan NUMERIC(15,2) DEFAULT 0,
    zakat NUMERIC(15,2) DEFAULT 0,
    tpp_bruto_awal NUMERIC(15,2) DEFAULT 0,
    prk_persen NUMERIC(5,2) DEFAULT 70.00,
    dk_persen NUMERIC(5,2) DEFAULT 30.00,
    tpp_diperhitungkan NUMERIC(15,2) DEFAULT 0,
    pph21_tpp NUMERIC(15,2) DEFAULT 0,
    pph21_final_jaspel NUMERIC(15,2) DEFAULT 0,
    pph21_kelebihan_bayar NUMERIC(15,2) DEFAULT 0,
    bpjs_ppu_1pct NUMERIC(15,2) DEFAULT 0,
    bpjs_apbd_4pct NUMERIC(15,2) DEFAULT 0,
    tpp_diterima NUMERIC(15,2) DEFAULT 0,
    calc_snapshot JSONB,
    calculated_at TIMESTAMPTZ,
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(id_pengajuan, nip)
);

-- 8. Penetapan Pencairan TPP (Sumber Resmi Outbound REST API)
CREATE TABLE pencairan_approvals (
    id SERIAL PRIMARY KEY,
    periode VARCHAR(7) NOT NULL,
    unit_id VARCHAR(50) NOT NULL,
    id_pengajuan INTEGER NOT NULL REFERENCES pengajuan_master(id),
    nomor_penetapan VARCHAR(80) UNIQUE NOT NULL,
    total_pegawai INTEGER NOT NULL,
    total_bruto NUMERIC(18,2) NOT NULL,
    total_pph21 NUMERIC(18,2) NOT NULL,
    total_bpjs_ppu NUMERIC(18,2) NOT NULL,
    total_bpjs_apbd NUMERIC(18,2) NOT NULL,
    total_diterima NUMERIC(18,2) NOT NULL,
    statement_accepted BOOLEAN NOT NULL DEFAULT TRUE,
    status VARCHAR(20) NOT NULL DEFAULT 'APPROVED' CHECK (status IN ('APPROVED','REVOKED')),
    approved_by INTEGER NOT NULL REFERENCES users(id),
    approved_at TIMESTAMPTZ DEFAULT NOW(),
    revoked_by INTEGER REFERENCES users(id),
    revoked_at TIMESTAMPTZ,
    revoke_reason TEXT
);

CREATE TABLE pencairan_approval_items (
    id BIGSERIAL PRIMARY KEY,
    approval_id INTEGER NOT NULL REFERENCES pencairan_approvals(id) ON DELETE CASCADE,
    id_pengajuan_detail INTEGER NOT NULL REFERENCES pengajuan_detail(id),
    periode VARCHAR(7) NOT NULL,
    unit_id VARCHAR(50) NOT NULL,
    nip VARCHAR(30) NOT NULL,
    nama VARCHAR(150) NOT NULL,
    jenis_asn VARCHAR(20) NOT NULL,
    nomor_rekening VARCHAR(50),
    npwp VARCHAR(30),
    tpp_bruto NUMERIC(15,2) NOT NULL,
    tpp_beban_kerja NUMERIC(15,2) DEFAULT 0,
    tpp_prestasi_kerja NUMERIC(15,2) DEFAULT 0,
    tpp_kondisi_kerja NUMERIC(15,2) DEFAULT 0,
    tpp_kelangkaan_profesi NUMERIC(15,2) DEFAULT 0,
    jasa_pelayanan NUMERIC(15,2) DEFAULT 0,
    pph21_tpp NUMERIC(15,2) DEFAULT 0,
    pph21_final_jaspel NUMERIC(15,2) DEFAULT 0,
    bpjs_ppu_1pct NUMERIC(15,2) DEFAULT 0,
    bpjs_apbd_4pct NUMERIC(15,2) DEFAULT 0,
    tpp_diterima NUMERIC(15,2) NOT NULL,
    is_active_approved BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE UNIQUE INDEX uq_active_pencairan_periode_nip
    ON pencairan_approval_items (periode, nip)
    WHERE is_active_approved = TRUE;

-- 9. Outbound API Keys, Logs, Audit Trail & Backup
CREATE TABLE api_keys (
    id SERIAL PRIMARY KEY,
    owner_email VARCHAR(150) NOT NULL,
    label VARCHAR(150) NOT NULL,
    key_prefix VARCHAR(16) NOT NULL,
    key_hash VARCHAR(64) UNIQUE NOT NULL,
    scopes JSONB DEFAULT '["tpp:read","pencairan:read"]'::jsonb,
    expires_at TIMESTAMPTZ NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE api_access_logs (
    id BIGSERIAL PRIMARY KEY,
    api_key_id INTEGER REFERENCES api_keys(id) ON DELETE SET NULL,
    owner_email VARCHAR(150),
    method VARCHAR(10),
    endpoint VARCHAR(255),
    query_params TEXT,
    status_code SMALLINT,
    ip_address VARCHAR(64),
    duration_ms INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE activity_logs (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    user_email VARCHAR(150),
    role VARCHAR(30),
    action VARCHAR(80) NOT NULL,
    module VARCHAR(80) NOT NULL,
    target_id VARCHAR(100),
    details JSONB,
    ip_address VARCHAR(64),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE backup_logs (
    id SERIAL PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    file_size_bytes BIGINT,
    encryption_algo VARCHAR(40) DEFAULT 'AES-256-GCM',
    action_type VARCHAR(20) CHECK (action_type IN ('BACKUP','RESTORE')),
    status VARCHAR(20) NOT NULL,
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## 8. Kontrak API Utama (RESTful FastAPI `/api/v1`)

| Method | Endpoint | Auth / Role | Deskripsi |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/google-login` | Public (Firebase ID Token) | Verifikasi Firebase JWT, sinkronisasi profil/foto Google, auto-superadmin `teguhe@gmail.com`. |
| `GET` | `/dashboard/summary?periode=` | Authenticated | Metrik user, jumlah periode, periode awal/akhir, statistik nominal, progres pengajuan & pencairan OPD. |
| `POST` | `/masters/recipients/sync-api` | SuperAdmin/AdminUtama/Kota | Tarik data penerima TPP dari API eksternal (`.env` placeholder). |
| `GET/POST` | `/masters/{module}/template` & `/import` | Admin | Unduh template `.xlsx` & import massal seluruh master bulanan. |
| `GET/POST` | `/masters/ptkp/{tahun}` & `/lock` & `/add-new` | Admin | Import PTKP tahunan, Hard-Lock Coretax (`statement_accepted: true`), serta Insert-Only ASN baru. |
| `CRUD` | `/masters/special-final-tpp` | Admin | Pengelolaan Plt./Plh./Pj. 20%, Tubel Beasiswa, PNS Penugasan + cetak Lampiran C.1. |
| `POST` | `/pengajuan/generate` | SuperAdmin/AdminUtama/Kota | Generate `pengajuan_master` (multi-batch INDUK/SUSULAN/REVISI) & `pengajuan_detail`. |
| `GET/PATCH` | `/pengajuan/{id}/lock` | SuperAdmin/AdminUtama/Kota | Kunci / buka kunci pengajuan OPD. |
| `GET/PUT` | `/pengajuan/{id}/details` | Admin OPD (own) / Admin | Ambil & simpan inputan `TL1..TMK, Jasa Pelayanan, Zakat`. |
| `POST` | `/pengajuan/{id}/calculate` | Admin OPD (own) / Admin | Jalankan Calculation Engine penuh + simpan snapshot. |
| `GET` | `/pengajuan/{id}/export/pdf?type=B1..B6` | Admin OPD / Audit / Admin | Generate PDF siap cetak ukuran F4. |
| `GET` | `/pengajuan/{id}/export/bank-xlsx` | Admin OPD / Audit / Admin | Export Excel pemindahbukuan bank. |
| `GET` | `/pencairan/history-options?periode=&unit_id=` | Admin OPD (own) / Admin | Ambil riwayat `pengajuan_master` yang sudah dihitung & status approval per NIP. |
| `POST` | `/pencairan/approve` | Admin OPD (own) / Admin | Tetapkan pencairan (`id_pengajuan`, `detail_ids[]`, `statement_accepted: true`), validasi anti-ganda, simpan snapshot, auto-lock. |
| `GET` | `/pencairan/approvals?periode=&unit_id=` | Authenticated | Daftar riwayat penetapan pencairan beserta status `APPROVED`/`REVOKED`. |
| `POST` | `/pencairan/{approval_id}/revoke` | SuperAdmin / AdminUtama | Batalkan penetapan pencairan (wajib `revoke_reason`, kirim notifikasi Telegram). |
| `GET` | `/monitoring/{tpp\|pph21\|bpjs}?periode=` | Authenticated | Data monitoring TPP, PPh 21, dan BPJS Kesehatan. |
| `GET` | `/exports/bruto-xlsx` & `/exports/disiplin` | Authenticated | Export TPP Bruto `.xlsx` dan Disiplin Kinerja (`.xlsx` & `.pdf` F4, filter global/OPD). |
| `GET/PUT` | `/settings/max-period` & `/settings/telegram` | **Super Admin Only** | Atur Periode Maksimal & konfigurasi + test Telegram Bot. |
| `CRUD` | `/settings/parameters/{periode}` | Admin | Parameter perhitungan per periode. |
| `CRUD` | `/settings/users` | SuperAdmin/AdminUtama | Manajemen user, role, `unit_id`, checklist menu, aktif/nonaktif. |
| `CRUD` | `/settings/api-keys` & `/api-keys/logs` | Admin | Manajemen API Key Outbound (by email + expired + scopes) & riwayat akses. |
| `POST/GET` | `/settings/backup`, `/restore`, `/maintenance` | SuperAdmin & AdminUtama | Backup DB terenkripsi, Restore DB, dan toggle Maintenance Mode. |
| `GET` | `/audit/activity-logs` | Admin / Audit | Filter & telusuri Log Aktivitas User. |
| `GET` | `/external/pencairan/summary?periode=&unit_id=` | **`X-API-Key`** (`pencairan:read`) | **Outbound REST API:** Rekap nominal pencairan resmi (`APPROVED`) per OPD & jenis ASN. |
| `GET` | `/external/pencairan/items?periode=&unit_id=&nip=` | **`X-API-Key`** (`pencairan:read`) | **Outbound REST API:** Rincian ASN yang telah ditetapkan Admin OPD untuk pencairan (immutable snapshot). |

### Contoh Payload JSON Outbound API (`/api/v1/external/pencairan/items`)
```json
{
  "periode": "2026-11",
  "generated_at": "2026-11-29T10:15:00+07:00",
  "total_records": 1,
  "data": [
    {
      "nomor_penetapan": "CAIR/2026-11/DISKOMINFO/001",
      "unit_id": "DISKOMINFO",
      "nip": "198501012010011001",
      "nama": "Contoh ASN",
      "jenis_asn": "PNS",
      "nomor_rekening": "1023045678",
      "tpp_bruto": "4576000.00",
      "rincian_kriteria": {
        "beban_kerja": "4083000.00",
        "prestasi_kerja": "0.00",
        "kondisi_kerja": "493000.00",
        "kelangkaan_profesi": "0.00"
      },
      "pph21_tpp": "228800.00",
      "bpjs_ppu_1pct": "45760.00",
      "bpjs_apbd_4pct": "183040.00",
      "tpp_diterima": "4301440.00",
      "approved_by_email": "admin.diskominfo@salatiga.go.id",
      "approved_at": "2026-11-29T09:50:12+07:00"
    }
  ]
}
```

---

## 9. Non-Functional Requirements (NFR)
- **Keamanan:** Verifikasi token Firebase di setiap request; validasi RBAC & `unit_id` ownership di level middleware/dependency backend; rahasia Telegram & enkripsi backup menggunakan `APP_MASTER_ENCRYPTION_KEY` di `.env`.
- **Performa:** Import 5.000 baris Excel dan proses kalkulasi 1 OPD (< 1.000 pegawai) selesai dalam `< 3 detik` menggunakan bulk upsert SQLAlchemy.
- **Auditability:** Setiap perubahan data krusial terekam di `activity_logs` dan setiap pemanggilan outbound API terekam di `api_access_logs`.
- **Kepatuhan Cetak:** Seluruh template laporan F4 diuji tanpa teks terpotong di tepi kanan/bawah dan memiliki header tabel berulang (`thead { display: table-header-group; }`) saat lintas halaman.
