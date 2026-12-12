# Initial Bootstrapping Prompt (Google Antigravity IDE)

Salin prompt di bawah ini pada sesi pertama di **Google Antigravity IDE** setelah menempatkan `prd.md`, `design.md`, `agents.md`, dan `tasks.md` di root repository proyek:

---

Saya ingin membangun aplikasi web **e-TPP ASN Pemerintah Kota Salatiga** (Perhitungan Tambahan Penghasilan Pegawai, BPJS Kesehatan, PPh 21, Penetapan Pencairan oleh Admin OPD, dan Outbound REST API) yang akan di-deploy menggunakan Docker Compose di VPS AlmaLinux.

Di dalam workspace ini terdapat 4 dokumen referensi mutlak yang WAJIB kamu baca seluruhnya terlebih dahulu sebelum menulis satu baris kode pun:
1. `prd.md` — Seluruh spesifikasi bisnis, dasar regulasi Pemkot Salatiga 2026 & PP 9/2026, matriks RBAC 5 role, aturan PTKP Hard-Lock Coretax, Calculation Engine, **Form Penetapan Pencairan TPP (2 tahap: pilih riwayat pengajuan → Select All/Partial) + Outbound REST API**, Manajemen API Key + Logging, Backup Terenkripsi, skema database PostgreSQL 16, dan kontrak REST API FastAPI.
2. `design.md` — Acuan mutlak implementasi UI/UX bergaya **Impeccable Custom Enterprise Ledger** (Crisp/Triton/Neptune), color tokens Cool/Deep Slate untuk Dark & Light Mode, tipografi **Inter** + **JetBrains Mono (`tabular-nums`)** untuk semua angka/NIP/Rupiah, compact grid (`32px` row, sticky header, frozen columns, selection grid + live summary bar), **7 komponen UI wajib** (Dashboard Executive Context Header Strip, Google Profile Photo Dropdown dengan tombol Sign Out di paling bawah, Collapsible Sidebar, Dark/Light Toggle tanpa FOUC, Modal About App dengan kredit Teguh Prasetyo / teguhe@gmail.com / @teguhe, Floating Toast & Destructive Confirmation Modal merah), serta **`@media print` khusus kertas F4 (215mm × 330mm)**.
3. `agents.md` — Aturan peran kerja, larangan penggunaan `float` untuk keuangan (WAJIB `Decimal`), isolasi keamanan RBAC & Outbound API di backend, dan protokol handoff antar fase.
4. `tasks.md` — Daftar tugas kronologis dari Phase 1 hingga Phase 6 yang wajib kamu ikuti satu per satu dan perbarui checkbox `- [x]` setiap kali selesai.

Instruksi Bootstrapping Awal:
1. Baca dan verifikasi keempat dokumen tersebut (`prd.md`, `design.md`, `agents.md`, `tasks.md`).
2. Buat ringkasan rencana arsitektur folder monorepo (`/backend`, `/frontend`, `/docker`) dan daftar dependency yang akan diinstal.
3. Langsung eksekusi **Phase 1 (`1.1` s.d. `1.7`)** di `tasks.md` secara tuntas: inisialisasi proyek, Docker Compose siap AlmaLinux, konfigurasi design tokens & tema Dark/Light sesuai `design.md`, komponen ExtJS Grid (`LedgerPanel`, `DockedToolbar`, `CompactDataGrid`, `SelectionDataGrid`), App Shell dengan seluruh 7 fitur UI wajib, i18n (`id.json`/`en.json`), serta stylesheet print F4.
4. Setelah Phase 1 selesai, jalankan pengecekan build/typecheck frontend (`npm run build` / `tsc --noEmit`), perbarui checkbox di `tasks.md`, lalu laporkan hasilnya dan berhenti menunggu instruksi untuk Phase 2.

- **Konfirmasi Desain Interaktif (`/teach-impeccable`):** Sebelum mulai menulis kode UI atau mengunci token desain, ajukan ringkasan pertanyaan konfirmasi singkat (3–5 poin) mengenai arah gaya Impeccable, kepadatan tabel, dan palet warna untuk dikonfirmasi terlebih dahulu.