# Tutorial Upload Tema Spatial dan Mr. Flow Chat

Source tema Spatial baru yang sudah disesuaikan dan source mentah Mr. Flow Chat diunggah ke repositori khusus:
**https://github.com/iffacs2/flowchatdanthemes**

Untuk repositori ini, unggah hanya source project `flowork-slint-preview` (Rust, Slint,
`build.rs`, dan aset Spatial baru yang dipakai project) serta
`core/icons/screenshot-camera.png`. Struktur repo tujuan memakai `engine/` dan
`icons/` di root. Jangan unggah seluruh `core/theme`, binary hasil build, atau folder
`target/`.

```bash
git clone https://github.com/iffacs2/flowchatdanthemes.git
cd flowchatdanthemes
# Tambahkan source engine/flowork-slint-preview, icons/screenshot-camera.png,
# dan README.md saja; lalu commit dan push ke main.
```

Bagian di bawah tetap menjelaskan jalur sinkronisasi core/system dan rilis Flowork OS,
yang terpisah dari repositori tema dan chat tersebut.

Panduan lengkap untuk melakukan sinkronisasi kode, aset *decoupled*, dan rilis Live ISO ke repositori resmi Flowork OS:
`https://github.com/flowork-os/AI-Operating-System-AI-OS-.git`

---

## 1. Gambaran Arsitektur Baru (Decoupled Sovereign Architecture)

Pada arsitektur baru Flowork OS (`v7.3.0+`), repositori GitHub tidak lagi menampung seluruh file raksasa dalam satu *Git tree*. Sistem dibagi menjadi tiga jalur distribusi agar repositori tetap ringan, aman dari kebocoran rahasia, dan mendukung *Delta OTA Update*:

| Jalur Distribusi | Isi & Cakupan | Alat / Skrip Utama | Tujuan di GitHub |
| :--- | :--- | :--- | :--- |
| **1. Core & System Sync** | Source code, skrip sistem, konfigurasi, `iso-builder`, dan manifest OTA | `flowork-upload` atau `~/Downloads/upload-flowork-os.sh` | Branch `main` |
| **2. Decoupled Heavy Assets** | Subsistem berat (`android`, `wine-staging`, `audacity`, `social-auto-upload`) dalam format `.tar.zst` | `/opt/floworkos/iso-builder/package-assets.sh` | GitHub Release (`v7.3.0`) |
| **3. Live ISO Release** | File ISO > 2 GiB yang dipecah otomatis menjadi chunk `< 1.8 GiB` + verifikasi SHA-256 | `/opt/floworkos/iso-builder/release-iso.sh` atau `~/Downloads/burn-and-release-flowork-iso.sh` | GitHub Release (tag rilis ISO) |

### Pemetaan Direktori Host ke Repositori (`main`)
Saat menjalankan `upload-flowork-os.sh`, skrip melakukan *two-way mirror* berbasis `.gitignore` dari sistem host ke folder staging (`~/flowork-os-repo` atau `/opt/flowork-os-repo`):

- `/opt/floworkos` -> `core/`
- `/usr/local/bin` -> `system/bin/`
- `/etc/skel` -> `skel/`
- `/opt/floworkos/iso-builder` -> `iso-builder/`

---

## 2. Persiapan Awal (Prasyarat)

1. **GitHub Personal Access Token (PAT)**
   Pastikan file token tersedia di `~/Downloads/token` (berisi PAT GitHub dengan izin `repo`).
   Skrip uploader membaca token ini secara otomatis melalui `GIT_ASKPASS` sementara sehingga token tidak pernah tersimpan di URL remote atau riwayat Git.

2. **Folder Staging Repositori**
   Pastikan repositori lokal sudah ada di `~/flowork-os-repo` (atau `/opt/flowork-os-repo`).

3. **Aturan Keamanan & Anti-Leak (`.gitignore`)**
   Aturan di `/opt/floworkos/iso-builder/.gitignore` dan `upload-flowork-os.sh` secara otomatis memblokir:
   - File rahasia: `*token*`, `*vault.json*`, `*.key`, `*.pem`, `*.pfx`, `id_rsa`, `id_ed25519`
   - Database & riwayat lokal: `*.db`, `*.sqlite*`, `history/chats/*`, `screenshots/*`, `connector/data/*`
   - Dokumen internal: `*roadmap*`, `*flowork.dev*`
   - File berukuran di atas `95 MB` (batas aman sebelum limit `100 MB` GitHub)

---

## 3. Cara Upload Perubahan Kode & Sistem (Harian / OTA)

Gunakan perintah `flowork-upload` (alias dari `/usr/local/bin/flowork-upload` / `~/Downloads/upload-flowork-os.sh`).

### A. Simulasi Terlebih Dahulu (Dry Run)
Selalu disarankan mengecek file apa saja yang akan ditambah, diubah, atau dihapus sebelum benar-benar melakukan commit dan push:

```bash
flowork-upload --dry-run
```

### B. Upload Semua Perubahan yang Terdeteksi
Untuk menyinkronkan seluruh perubahan di `/opt/floworkos`, `/usr/local/bin`, `/etc/skel`, dan `iso-builder`:

```bash
flowork-upload
```

Atau dengan pesan commit khusus:

```bash
flowork-upload -m "fix: bersihkan sisa openscreen dan upgrade diskcraft"
```

### C. Upload File Tertentu Saja (Targeted Upload)
Jika hanya ingin mengunggah file spesifik tanpa memindai seluruh direktori:

```bash
flowork-upload /opt/floworkos/apps/diskcraft/bin/backend.py
```

### Apa yang Terjadi Otomatis di Balik Layar?
1. **Two-Way Mirror & Zero-Drift Gate:** Menyalin file baru/berubah dari host ke `~/flowork-os-repo` dan menghapus file di staging yang sudah dihapus di host (kecuali file root yang dilindungi seperti `README.md`, `DISTRIBUTION_MANUAL.md`, `llms.txt`, `.gitignore`, `manifest.json`).
2. **Anti-Leak Audit:** Memastikan tidak ada file terlarang atau file `> 95 MB` yang ikut ter-stage.
3. **Cryptographic Manifest Sync:** Menjalankan `/opt/floworkos/bin/flowork-manifest-gen` untuk membuat `manifest.json` dan `manifest.json.gz`, lalu memverifikasi SHA-256 seluruh file (`0 mismatches`).
4. **Version Metadata Update:** Memperbarui `manifest_id`, `last_updated`, dan `commit` di `/opt/floworkos/system/version.json`.
5. **Normal Push ke `origin main`:** Melakukan commit dan `git push origin main` secara aman tanpa force push.

---

## 4. Cara Upload Aset Berat Decoupled (GitHub Releases)

Subsistem berat tidak boleh masuk ke branch `main` karena ukurannya besar. Klien akan mengunduhnya secara *on-demand* menggunakan `flowork-hydrate` dari GitHub Release tag `v7.3.0`.

### Langkah 1: Kemas Aset Menjadi `.tar.zst`
Jalankan skrip pengemas aset:

```bash
bash /opt/floworkos/iso-builder/package-assets.sh
```

Skrip ini akan mengompresi subsistem berikut (jika ada di host) ke folder `~/Downloads/flowork-release-assets` dan menghasilkan file checksum `flowork-on-demand-assets.sha256`:
- `flowork-android-subsystem.tar.zst`
- `flowork-audacity.tar.zst`
- `flowork-social-auto-upload.tar.zst`
- `flowork-wine-staging.tar.zst`

### Langkah 2: Upload ke GitHub Release `v7.3.0`
Unggah arsip `.tar.zst` yang baru dibuat beserta file `flowork-on-demand-assets.sha256` ke release `v7.3.0` menggunakan GitHub CLI (`gh`):

```bash
gh release upload v7.3.0 \
  ~/Downloads/flowork-release-assets/flowork-*.tar.zst \
  ~/Downloads/flowork-release-assets/flowork-on-demand-assets.sha256 \
  --repo flowork-os/AI-Operating-System-AI-OS- \
  --clobber
```

> **Catatan:** Jika hanya menambah satu aplikasi yang belum ada di release, cukup unggah file `.tar.zst` aplikasi tersebut dan perbarui `flowork-on-demand-assets.sha256` agar tidak menimpa aset lain yang tidak berubah.

---

## 5. Cara Upload Rilis Live ISO (> 2 GiB)

GitHub membatasi ukuran satu file aset release maksimal `2 GiB`. Karena itu, Flowork OS menggunakan `release-iso.sh` untuk memecah ISO menjadi beberapa bagian `< 1.8 GiB` dan memverifikasi checksum SHA-256 sebelum dan sesudah penggabungan.

### Opsi A: Upload ISO yang Sudah Jadi
```bash
bash /opt/floworkos/iso-builder/release-iso.sh
```

Jika ingin memperbarui aset pada tag release yang sudah terbit:
```bash
bash /opt/floworkos/iso-builder/release-iso.sh --update
```

Untuk melihat seluruh opsi yang tersedia:
```bash
bash /opt/floworkos/iso-builder/release-iso.sh --help
```

### Opsi B: Build, Flash USB, dan Release Sekaligus
Gunakan skrip master di folder Downloads:
```bash
bash ~/Downloads/burn-and-release-flowork-iso.sh
```

---

## 6. Ringkasan Cepat & Troubleshooting

| Kebutuhan | Perintah |
| :--- | :--- |
| Cek perubahan sebelum upload | `flowork-upload --dry-run` |
| Upload perubahan kode & sistem | `flowork-upload -m "pesan commit"` |
| Upload file tertentu saja | `flowork-upload /path/ke/file` |
| Kemas aset berat decoupled | `bash /opt/floworkos/iso-builder/package-assets.sh` |
| Upload Live ISO ke GitHub Release | `bash /opt/floworkos/iso-builder/release-iso.sh` |

### Masalah Umum
1. **`GitHub Token file not found`:** Pastikan file `~/Downloads/token` ada dan berisi PAT GitHub yang valid.
2. **`File exceeds 95 MB limit`:** File tersebut terlalu besar untuk Git `main`. Masukkan path-nya ke `/opt/floworkos/iso-builder/.gitignore` dan distribusikan lewat GitHub Releases (`package-assets.sh` + `flowork-hydrate`).
3. **`No real modifications detected`:** Tidak ada perubahan baru dibanding staging repo, sehingga commit dilewati agar riwayat Git tetap bersih.
4. **Privasi dan OTA:** Uploader hanya menyinkronkan direktori sistem/aplikasi yang dikelola Flowork; tidak pernah memindai `/home`. Data lokal di `Documents`, `Downloads`, `Music`, `Pictures`, `Videos`, dan `/opt/floworkos/screenshots` tidak diunggah, dihapus, atau ditimpa. Profil tarot (`config/user_profile.json`), vault Connector, token, file `.env`, private keys, database, cache, dan `connector/data/` dikecualikan eksplisit. Source dan binary aplikasi/Connector boleh ikut rilis selama bukan data atau credential tersebut.
5. **Repo publik dan updater:** Updater klien mengunduh manifest serta file langsung dari URL publik GitHub tanpa token atau header `Authorization`. Jangan mengubah repository menjadi private kecuali updater lebih dulu mendapat mekanisme autentikasi yang aman.
