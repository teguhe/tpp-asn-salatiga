# Design System & UI/UX Specification (`design.md`)
## e-TPP ASN Pemerintah Kota Salatiga — Impeccable Custom Enterprise Ledger Theme

---

## 1. Design Philosophy & Visual Direction (Impeccable Custom Theme)

Antarmuka **e-TPP ASN Pemerintah Kota Salatiga** dirancang dengan pendekatan **Impeccable Custom Enterprise Theme** — menghindari template admin generik, kartu dekoratif berlebihan, gradien hero/jumbotron artifisial, maupun bayangan mengambang yang tidak fungsional. Setiap piksel melayani kejelasan audit keuangan daerah dan ergonomi kerja operator kepegawaian:

- **No Generic Boilerplate / No Executive Context Header Strip:** Tidak ada Executive Context Header Strip gradien besar atau banner hero pemboros ruang vertikal di atas layar. Halaman Dashboard langsung dibuka dengan **Executive Context & KPI Ledger Strip** yang tajam dan padat informasi (identitas operator, periode berjalan, status kunci PTKP, dan metrik utama sejajar secara horizontal), sehingga area kerja dan data dapat langsung diakses tanpa *scroll*.
- **Structural Precision & Hairline Geometry:** Hierarki visual dibangun melalui kontras permukaan (*surface stepping*), garis batas presisi (`1px solid`), dan spasi terukur—bukan *drop shadow* berlapis. Sudut komponen konsisten di `4px` (`--radius-sm`) untuk kontrol dan `6px` (`--radius-md`) untuk kontainer panel/modal.
- **High-Density Financial Ergonomics:** Dirancang khusus untuk verifikasi ratusan baris NIP dan puluhan kolom nominal Rupiah/persentase—mengutamakan kepadatan baris (`32px`), keselarasan vertikal mutlak (`tabular-nums`), dan kontras warna hangat-netral yang nyaman untuk layar berjam-jam.
- **Domain-Tailored Custom Palette ("Salatiga Civic Ledger"):** Menggantikan biru-slate generik bawaan Tailwind dengan palet kustom bertema **Civic Ledger** — memadukan warna kertas arsip hangat (*Warm Alabaster / Stone Paper*) pada Light Mode dan tinta arang (*Charcoal Ink*) pada Dark Mode dengan aksen **Civic Teal-Emerald** yang berwibawa.

---

## 2. Custom Color System & Design Tokens

Menggunakan CSS Custom Properties (`:root` untuk Light Mode dan `.dark` untuk Dark Mode) yang diinjeksi sebelum React *mount* agar transisi tema instan tanpa FOUC.

### 2.1 Light Mode (`Salatiga Civic Paper` — Anti-Glare Warm Neutral)
| Token | Hex | Penggunaan |
| :--- | :--- | :--- |
| `--bg-canvas` | `#F3F2EE` | Latar kanvas utama (kertas kerja netral hangat, meredam silau putih murni) |
| `--bg-surface` | `#FFFFFF` | Latar panel utama, kartu KPI, input form, dan baris genap tabel |
| `--bg-surface-alt` | `#EAE8E1` | Header panel, docked toolbar, baris zebra ganjil tabel, footer summary |
| `--bg-sidebar` | `#182226` | Sidebar navigasi gelap kontras tinggi (*Civic Charcoal-Teal*) |
| `--bg-header` | `#FFFFFF` | Top Utility Bar bersih dengan border bawah tegas (`1px solid var(--border-default)`) |
| `--border-default` | `#D6D3C9` | Garis tepi panel, sel tabel, dan input |
| `--border-strong` | `#A8A295` | Pembatas kolom frozen, hover input, garis total summary |
| `--text-primary` | `#18191B` | Teks utama, judul panel, & angka finansial |
| `--text-secondary` | `#4B4E54` | Label form, header kolom tabel, subjudul |
| `--text-muted` | `#71757D` | Placeholder, metadata, timestamp, keterangan |
| `--accent-primary` | `#0F5C5C` | Tombol utama (*Proses Hitung*, *Tetapkan Pencairan*, *Simpan*), tab aktif |
| `--accent-hover` | `#0B4646` | State hover tombol utama |
| `--accent-subtle` | `#E4F0EF` | Latar pill aktif, fokus ring halus, hover baris ringan |
| `--row-selected` | `#D7ECEA` | Highlight baris tabel tercentang/aktif |

### 2.2 Dark Mode (`Salatiga Civic Ink` — Low-Strain Charcoal)
| Token | Hex | Penggunaan |
| :--- | :--- | :--- |
| `--bg-canvas` | `#111315` | Latar belakang kanvas utama |
| `--bg-surface` | `#181B1E` | Latar panel, kartu, baris genap tabel |
| `--bg-surface-alt` | `#212529` | Header panel, docked toolbar, baris zebra ganjil tabel |
| `--bg-sidebar` | `#0D0F10` | Sidebar navigasi |
| `--bg-header` | `#181B1E` | Top Utility Bar |
| `--border-default` | `#2E3338` | Garis tepi panel, sel grid, dan input |
| `--border-strong` | `#474E56` | Garis pembatas kolom frozen & summary |
| `--text-primary` | `#F2F3F5` | Teks utama & angka finansial |
| `--text-secondary` | `#B8BEC6` | Label, header tabel |
| `--text-muted` | `#838B95` | Placeholder & metadata |
| `--accent-primary` | `#2A9D8F` | Tombol primer & indikator aktif |
| `--accent-hover` | `#218377` | Hover tombol primer |
| `--accent-subtle` | `#183634` | Latar pill aktif |
| `--row-selected` | `#1B3D3A` | Highlight baris tabel terpilih |

### 2.3 Semantic Status Colors (Light / Dark)
- **Success (Ditetapkan Cair / Terkunci / Valid):** `#166534` (bg `#DCFCE7`) / Dark: `#4ADE80` (bg `#14532D/45`)
- **Warning (Draft / Belum Kunci PTKP / Potongan):** `#9A3412` (bg `#FFEDD5`) / Dark: `#FDBA74` (bg `#7C2D12/45`)
- **Danger (Destruktif / Revoke / Error / Hukdis):** `#B91C1C` (bg `#FEE2E2`) / Dark: `#F87171` (bg `#7F1D1D/45`)
- **Info (Tersedia di Outbound API / Periode Aktif):** `#0E5A8A` (bg `#E0F2FE`) / Dark: `#38BDF8` (bg `#0C4A6E/45`)

---

## 3. Typography & Optical Hierarchy

- **UI & Heading Font:** `'Plus Jakarta Sans', 'Inter', system-ui, -apple-system, sans-serif` (karakter geometris modern, tegas pada judul ringkas dan kontrol UI).
- **Numeric / Financial / NIP Font:** `'JetBrains Mono', ui-monospace, SFMono-Regular, monospace` dengan aturan wajib `font-variant-numeric: tabular-nums;`.
- **Aturan Wajib Angka:** Seluruh NIP, nomor penetapan, nomor rekening, nominal Rupiah (`Rp 15.896.000`), persentase (`72,75%`), jumlah kejadian (`TL1–TMK`), dan tanggal dalam tabel **WAJIB** menggunakan class `.font-mono-num` (rata kanan untuk nominal/persentase, rata kiri/tengah untuk NIP).

| Elemen | Font Family | Size | Weight | Line Height | Tracking |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Page / Context Title (`H1`) | Plus Jakarta Sans | `18px` (`1.125rem`) | `700` | `1.25` | `-0.015em` |
| Panel Header Title (`H2`) | Plus Jakarta Sans | `13.5px` (`0.84375rem`) | `600` | `1.3` | `-0.01em` |
| Section Subtitle (`H3`) | Plus Jakarta Sans | `12.5px` (`0.78125rem`) | `600` | `1.35` | `0` |
| Body & Form Label | Plus Jakarta Sans | `12.5px`–`13px` | `400` / `500` | `1.4` | `0` |
| Grid Table Header (`th`) | Plus Jakarta Sans | `11px` (Uppercase) | `600` | `1.25` | `0.04em` |
| Grid Table Cell (`td` teks) | Plus Jakarta Sans | `12.5px` | `400` | `1.3` | `0` |
| Grid Table Cell (`td` angka) | JetBrains Mono | `12px` | `500` | `1.3` | `0` |
| Badge / Caption / Status | Plus Jakarta Sans | `11px` | `600` | `1.2` | `0.02em` |

---

## 4. Layout Architecture & Spatial Rhythm

- **App Shell Frame:**
  - **Top Utility Bar (Height `48px` fixed):** Kiri: Toggle Sidebar + Brand Mark & Judul Aplikasi + Indikator Periode Aktif Global; Kanan: Switch Bahasa (`ID | EN`), Toggle Theme (`Sun`/`Moon`), dan **Google User Profile Dropdown**.
  - **Collapsible Left Sidebar:**
    - *Expanded (Desktop):* Lebar `244px`, navigasi terstruktur dengan pengelompokan jelas (`Dashboard`, `Proses` [Generate, Pengajuan TPP, Penetapan Pencairan], `Master Data`, `Monitoring`, `Export Data`, `Setting`).
    - *Collapsed (Desktop):* Lebar `56px` (mode *icon-only* dengan tooltip presisi saat hover).
    - *Mobile / Tablet (`< 1024px`):* Tersembunyi default, terbuka sebagai *slide-over drawer* dengan backdrop gelap.
  - **Main Workspace Area:** Padding `14px`–`16px`, *fluid full-width* (`max-width: 100%`) agar grid data berkolom banyak memanfaatkan lebar layar maksimal tanpa *whitespace* terbuang.
  - **Border Radius:** Panel & Modal `6px`, Button & Input `4px`, Badge `3px`.

---


### 4.1 Referensi Tata Letak Visual (Dashboard Mockup Blueprint)
- **Top Utility Bar (`48px`):** Logo Pemkot Salatiga + Judul Aplikasi + Pill Periode Aktif di sisi kiri; Switch Bahasa (`ID | EN`), Toggle Theme (`Moon`/`Sun`), Notifikasi, dan Google User Profile Dropdown di sisi kanan.
- **Left Sidebar (`244px` expanded / `56px` collapsed):** Latar gelap `#182226` dengan indikator menu aktif beraksen Civic Teal, dikelompokkan ke dalam `Dashboard`, `Proses TPP`, `Master Data`, `Monitoring & Audit`, `Export Data`, `Pengaturan Sistem`, serta tautan versi `Tentang Aplikasi • v1.0.0` di dasar sidebar.
- **Dashboard Content Flow:**
  1. **Executive Context Header Strip** berborder kiri aksen tebal `#0F5C5C` (sapaan personal + peran/OPD di kiri; pill Periode Aktif, badge status Kunci PTKP Coretax, tombol `Proses Hitung Global` & `Unduh Rekap F4` di kanan).
  2. **4 Kartu KPI Utama sejajar horizontal:** `Total ASN Terdaftar`, `Total TPP Bruto`, `Pajak PPh 21 (TER & Pasal 17)`, dan `Penetapan Pencairan` (seluruh angka utama memakai `JetBrains Mono` `tabular-nums`).
  3. **LedgerPanel Monitoring Progres OPD:** Docked Toolbar pencarian & filter kategori di kiri + tombol `Export Excel (.xlsx)`, `Cetak Rekap F4 (.pdf)`, dan pill jumlah OPD aktif di kanan; diikuti `CompactDataGrid` baris `32px` dengan badge status (`TERKUNCI`, `PROSES HITUNG`, `DRAFT`), progress pill pencairan (`100%`, `72%`, `0%`), baris total rekapitulasi tebal di dasar tabel, serta pagination aktif.

---

## 5. Mandatory Global UI Components Specification

### 5.1 Dashboard Executive Context Header (Pengganti Executive Context Header Strip Generik)
- Diletakkan di baris paling atas halaman Dashboard sebelum kartu statistik **tanpa Executive Context Header Strip besar atau banner gradien dekoratif**.
- Struktur: Strip panel datar (`--bg-surface`, border `1px solid var(--border-default)`, border kiri aksen `4px solid var(--accent-primary)`) setinggi ±`64px`–`76px` yang memuat:
  - **Kiri:** Sapaan langsung dan ringkas (`Selamat Datang, {full_name}`), badge Role & Nama OPD, serta 1 baris deskripsi operasional sistem e-TPP Pemkot Salatiga.
  - **Kanan:** Status pill **Periode Aktif** (default bulan berjalan), status **Kunci PTKP Tahun Berjalan**, dan tombol aksi cepat ke *Pengajuan TPP* / *Penetapan Pencairan*.
- Diikuti langsung oleh **4 Kartu Metrik Sistem** (Jumlah User, Jumlah Periode, Periode Awal, Periode Akhir) dan ringkasan realisasi TPP/Pajak/BPJS/Pencairan.

### 5.2 Top Utility Bar & Google User Profile Dropdown
- Posisi: Pojok kanan atas Top Utility Bar.
- Trigger: Avatar bulat `30px × 30px` memuat `photo_url` dari Google Account (dengan fallback inisial nama) + nama singkat user + ikon chevron.
- Isi Dropdown (`width: 240px`, border `1px solid var(--border-default)`, elevasi halus `0 4px 12px rgba(0,0,0,0.08)`):
  1. **Header Identitas:** Avatar `36px`, Nama Lengkap (bold), Email Google (muted, truncate), dan Badge Role.
  2. **Divider (`1px`)**
  3. **Menu Aksi:** Profil Akun & Hak Akses, **Tentang Aplikasi (About App)**.
  4. **Divider (`1px`)**
  5. **Footer Wajib (Paling Bawah):** Tombol **Sign Out / Keluar** berwarna teks danger (`#DC2626`) dengan ikon `LogOut`.

### 5.3 Collapsible Sidebar
- Tombol toggle (`PanelLeftClose` / `PanelLeftOpen`) di kiri Top Utility Bar.
- Transisi halus `transition: width 180ms ease-in-out`.
- State collapsed tersimpan di `localStorage` (`sidebar_collapsed`).
- Item menu tersembunyi secara kondisional berdasarkan Role (`Periode Maksimal` & `Notifikasi Telegram` hanya dirender untuk `super_admin`).

### 5.4 Toggle Dark / Light Mode
- Tombol ikon di Top Utility Bar sebelah kiri Profile Dropdown.
- Ikon `Sun` (saat Dark Mode aktif) dan `Moon` (saat Light Mode aktif).
- Script inline kecil di `index.html` membaca `localStorage.theme` sebelum React *mount* agar nol FOUC.

### 5.5 About App Modal (Tentang Aplikasi)
- Dapat diakses dari Dropdown Profil dan footer kecil sidebar.
- Menampilkan: Logo/ikon aplikasi, **e-TPP ASN Pemerintah Kota Salatiga**, Versi (`v1.0.0`), Build info, daftar regulasi acuan, dan kartu **Developer Credits**:
  - 👤 **Teguh Prasetyo**
  - ✉️ `teguhe@gmail.com` (link `mailto:`)
  - ✈️ `@teguhe` (link Telegram)

### 5.6 UI Feedback Standards
- **Floating Toast Notifications:** Posisi pojok kanan atas (`top: 60px; right: 16px`), border kiri tebal `4px` sesuai warna semantik (`success`, `error`, `warning`, `info`), auto-dismiss `4.5 detik` (pause saat hover), lengkap dengan tombol `×` tutup manual.
- **Destructive Confirmation Modal:** Wajib muncul sebelum aksi hapus data, *unlock* paksa, *revoke* penetapan pencairan, *revoke* API Key, atau *restore* database. Header peringatan tegas, teks menjelaskan konsekuensi secara spesifik, tombol Batal (netral) di kiri dan tombol Konfirmasi Destruktif berwarna **merah solid (`#DC2626`)** di kanan.
- **Approval / Statement Modals:**
  - *PTKP Hard-Lock Modal:* Kotak pernyataan Coretax + checkbox wajib centang sebelum tombol kunci aktif.
  - *Penetapan Pencairan Modal:* Ringkasan jumlah ASN terpilih & total Rupiah + kotak pernyataan pertanggungjawaban Admin OPD + checkbox wajib centang sebelum tombol **"Tetapkan untuk Pencairan"** aktif.

### 5.7 Print Stylesheet Standards (`@media print` — Khusus F4 / Folio)
```css
@page {
  size: 330mm 215mm; /* F4 / Folio Landscape default untuk Lampiran B.1-B.3 & C.1 */
  margin: 8mm 10mm;
}
@page portrait_f4 {
  size: 215mm 330mm; /* F4 / Folio Portrait */
  margin: 10mm;
}
@media print {
  .no-print, nav, aside, header, .toolbar, .pagination, .dropdown-menu, .toast-container {
    display: none !important;
  }
  html, body {
    background: #FFFFFF !important;
    color: #000000 !important;
    font-size: 8.5pt !important;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }
  .print-area {
    width: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    box-shadow: none !important;
    border: none !important;
  }
  table.print-table {
    width: 100%;
    border-collapse: collapse;
    page-break-inside: auto;
  }
  table.print-table thead { display: table-header-group; }
  table.print-table tr { page-break-inside: avoid; page-break-after: auto; }
  table.print-table th, table.print-table td {
    border: 0.75pt solid #000000 !important;
    padding: 2pt 3pt !important;
  }
  .signature-block {
    page-break-inside: avoid;
    margin-top: 14pt;
    display: flex;
    justify-content: space-between;
  }
}
```

---

## 6. High-Density Ledger Component Standards (Impeccable Custom Grid)

1. **LedgerPanel:** Header strip tinggi `36px` (`--bg-surface-alt`), border bawah `1px solid var(--border-default)`, judul di kiri, *badge*/kontrol kecil di kanan.
2. **DockedToolbar:** Strip aksi tepat di atas tabel berisi tombol compact tinggi `30px` (`Tambah`, `Import Excel`, `Unduh Template`, `Proses Hitung`, `Tetapkan Pencairan`, `Export PDF F4`, `Export Excel`), dipisahkan vertical divider `1px`, dilengkapi pencarian cepat di kanan.
3. **CompactDataGrid (TanStack Table):**
   - Tinggi baris: **`32px`** (compact), padding sel `4px 8px`.
   - Border antar sel vertikal & horizontal `1px solid var(--border-default)`.
   - *Sticky Header* (`top: 0; z-index: 10`) dan *Frozen Columns* (`position: sticky; left: ...`) untuk kolom `Checkbox`/`No`/`NIP`/`Nama`.
   - *Inline numeric inputs* pada `Pengajuan Detail` berukuran `24px`, rata kanan, font `JetBrains Mono`.
   - *Pinned Footer Row* menampilkan `TOTAL` tebal dengan latar `--bg-surface-alt`.
   - **Pagination Wajib:** Setiap tabel dilengkapi pagination (`10`, `25`, `50`, `100` baris/halaman), namun dirender penuh saat mode `@media print`.
4. **SelectionDataGrid (Form Penetapan Pencairan TPP):**
   - Docked Toolbar memuat dropdown **Pilih Riwayat Pengajuan**, filter status (`Semua` / `Belum Ditetapkan` / `Sudah Ditetapkan`), dan tombol primer **"Tetapkan untuk Pencairan"**.
   - Kolom paling kiri berupa **Checkbox Selection Column** (*frozen*) dengan checkbox `Select All` yang hanya memilih baris *eligible*.
   - Baris yang sudah `APPROVED` tampil dengan latar *muted*, checkbox *disabled*, dan badge hijau **`Ditetapkan Cair`**.
   - *Sticky Selection Summary Bar* di dasar grid memperbarui hitungan secara real-time (font `JetBrains Mono`): `Terpilih: 42 / 45 ASN | Total Bruto: Rp ... | Total Diterima: Rp ...`.
   - Tab **Riwayat Penetapan Pencairan** menampilkan badge info **`Tersedia di Outbound API`** pada penetapan aktif, tombol cetak bukti F4, dan tombol merah **`Batalkan (Revoke)`** khusus Super Admin/Admin Utama.
5. **Loading & Micro-interactions:** Skeleton table rows saat fetching data; spinner kecil di dalam tombol saat aksi async; transisi hover `120ms`.
