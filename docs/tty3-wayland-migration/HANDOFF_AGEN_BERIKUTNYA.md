# SURAT WASIAT / HANDOFF UNTUK AGEN BERIKUTNYA

Tanggal: 2026-12-15
Proyek: Flowork OS — migrasi bertahap ke Smithay + Slint + wgpu

## RULE EMAS — WAJIB DIIKUTI

**HARAM MENINGGALKAN WARNING DAN ERROR. UJI STEP BY STEP.**

- Jangan mengklaim selesai berdasarkan source, workaround, atau proses yang
  sekadar hidup. Harus ada tes yang membuktikan perilaku yang diminta.
- Kerjakan satu langkah roadmap pada satu waktu. Jika ada warning/error baru,
  diagnosis dan selesaikan sebelum menganggap langkah itu lulus. Bila belum
  dapat diselesaikan atau diverifikasi, tulis sebagai blocker terbuka.
- Arah target adalah **Smithay + Slint + wgpu**. Jangan menghidupkan kembali
  X11/GTK sebagai solusi permanen untuk masalah pada jalur target.
- **DILARANG MELAKUKAN DRM TAKEOVER** kecuali user secara eksplisit memberi
  izin untuk langkah itu. Jangan mengambil alih display, mengganti sesi/DM,
  menghentikan desktop TTY7, atau mengganggu VS Code/Copilot.
- Jangan menjalankan compositor dengan `sudo`, dari terminal emulator, atau
  dari TTY selain TTY3. Uji DRM hanya dari login shell TTY3 dengan timer
  pemulihan dan batas waktu sesuai petunjuk di README.
- Jangan menghapus paket sistem X11/GTK yang mungkin dipakai aplikasi pengguna.
  Jangan membatalkan atau menimpa perubahan kerja yang sudah ada.
- Catat perubahan dan hasil uji di roadmap, serta simpan log di folder ini.

## Checkpoint kontinuitas sesi — 2026-12-15 15:17 WIB

- User melaporkan logout menghilangkan percakapan Copilot dan jendela Chrome.
  Chat Copilot dan profil Chrome adalah penyimpanan terpisah; file ini adalah
  checkpoint konteks untuk melanjutkan pekerjaan, bukan salinan transcript
  Copilot yang bisa membuka ulang sesi chat.
- Batas operasional saat ini: sesi kerja berada di TTY3 dan timer recovery akan
  mengaktifkan TTY7 sekitar lima jam setelah dimulai. Jangan menyentuh,
  menghentikan, mengubah, atau mengaktifkan TTY7; jangan menjalankan DRM
  takeover atau logout compositor saat timer/sesi aktif tanpa izin eksplisit.
  Hanya edit/test lokal yang tidak menjalankan launcher atau mengubah sesi.
- Launcher Chrome TTY3 diperbarui agar memakai profil persisten
  `~/.local/share/flowork/tty3-chrome-profile`, meminta pemulihan sesi Chrome,
  dan tidak menghapus profil saat cleanup. Profil ini terpisah dari profil
  Chrome TTY7. Tiga tes regresi profil dan tes cleanup proses (4/4 total), serta
  `py_compile` lulus. Perubahan belum diuji dengan menjalankan launcher atau
  Chrome karena itu akan memulai DRM takeover. Jendela Chrome tidak dapat tetap
  tampil setelah compositor logout, namun data profil dan sesi yang berhasil
  disimpan akan tersedia saat sesi Chrome TTY3 berikutnya.
- README menjelaskan lokasi profil dan batas pemulihan. Copilot chat tetap perlu
  dilanjutkan dari session history VS Code jika tersedia; jika tidak, gunakan
  checkpoint ini dan simpan checkpoint baru sebelum logout berikutnya.
- Audit dependency graph lalu memperbaiki dua kebocoran X11 pada build target:
  feature Smithay `backend_winit` kini terpisah sebagai `nested-winit`, dan
  patch lokal Slint membatasi `arboard` ke feature `x11` eksplisit.
  Graph compositor DRM-only tidak memuat Winit/X11; graph Slint Linux Wayland +
  WGPU tidak memuat `arboard`, `x11rb`, atau `x11-dl`. Validasi ulang lulus:
  compositor default 16/16, DRM-only 18/18, DRM + XWayland compat 21/21;
  Slint 61/61, WGPU check, dan check feature X11 compatibility. Formatting dan
  diff check bersih. `cargo` default di `/opt/floworkos/bin` adalah 1.75 dan
  tidak bisa membaca lockfile v4; gunakan `RUSTUP_HOME=/home/mrflow/.rustup
  PATH=/home/mrflow/.cargo/bin:$PATH cargo +stable ...`.
- Semua validasi di atas hanya source/build lokal. Tidak menjalankan browser,
  launcher, compositor, DRM takeover, atau menyentuh TTY7. Gate runtime visual,
  clipboard lintas-aplikasi, klik picker, Chrome restore, portal, parity input,
  dan migrasi aplikasi/desktop GTK tetap terbuka; lanjutkan satu gate lokal atau
  runtime yang aman pada satu waktu, jangan klaim migrasi selesai.

## KONDISI DAN BUKTI TERAKHIR

- TTY7 dan service desktop host dipertahankan aktif. Tidak ada DRM takeover
  dalam uji nested terbaru.
- Uji **nested Winit** membuktikan klik dan wheel sampai ke klien Wayland;
  drag shell memindahkan surface sekitar 100x80 px. Drag toplevel aplikasi
  biasa ditolak oleh kebijakan compositor. Ini bukan bukti input/scanout DRM.
- Uji Slint sebelumnya menghasilkan error FUSE portal, warning GTK, dan GDK
  critical akibat salah sasaran input. Panic X11 `BadDrawable` terjadi saat
  window test ditutup paksa. Shutdown lewat IPC `logout` bersih. Jangan
  menghapus atau menyamarkan temuan tersebut.
- Uji DRM sebelumnya berhasil memetakan Slint dan mengirim klik kiri dengan
  hit-test/focus cocok, lalu cleanup tanpa `SessionLost` dan timer memulihkan
  TTY7. **Scanout visual dan teks widget belum dibuktikan.** Warning DRM-master
  best-effort bukan bukti tunggal bahwa modeset gagal atau berhasil.
- PoC Slint/WGPU dibangun di salinan terisolasi dengan Slint 1.19.1,
  `renderer-femtovg-wgpu`, dan `unstable-wgpu-30` (wgpu 30.0.2). Build bersih;
  screenshot nested 1280x720 membuktikan render visual dan runtime tanpa capture
  berjalan >20 detik lalu logout bersih. Regresi sesudah perbaikan menunjukkan
  capture WGPU dan OpenGL menghasilkan PNG 1280x720, compositor tetap berjalan
  tanpa error EGL, dan kedua sesi berakhir lewat IPC logout bersih. Akar
  masalahnya adalah `map_texture` memetakan PBO sebelum swap sehingga EGL
  context untuk surface Winit berubah; pemetaan/penulisan PNG kini dilakukan
  setelah swap. Bukti:
  WGPU capture /
  PNG dan
  OpenGL capture /
  PNG. Log historis:
  WGPU capture,
  WGPU tanpa capture,
  OpenGL stabil, dan
  OpenGL capture sebelum perbaikan.
  Tidak ada perubahan dependency produksi atau DRM takeover.
- Roadmap masih memiliki Gate 1–5 terbuka. Jangan memulai canary/cutover
  sebelum gate prasyarat lulus.
- Runtime nested OpenGL 1280x720 membuktikan skala fit menjaga kontrol dalam
  viewport dan header tetap terlihat. Akar masalah header adalah MainWindow
  dimapping di atas HeaderWindow; compositor kini mengangkat kembali header
  sesudah jendela dipetakan/difokuskan. Tombol screenshot shell menghasilkan
  PNG utuh dan preview lampiran terlihat di UI. Pengiriman ke Mr. Flow tidak
  dilakukan.
- Screenshot IPC dipublikasikan lewat rename atomik sesudah encoding PNG
  selesai. Regresi awal menangkap PNG 33-byte yang terpotong; hasil setelah
  perbaikan lolos validasi semua CRC chunk dan dekompresi 1280x720. Compositor
  lulus `cargo fmt --check`, 18 tes, dan build. Bukti:
  runtime,
  tampilan header/skala, dan
  preview lampiran lokal.
- Launcher sekarang mematikan grup browser delapan detik sebelum batas
  compositor dan tidak melewatkan child proses saat launcher Chrome keluar
  lebih dulu. Regresi Python berhasil; perubahan belum diuji dalam sesi DRM.
  Pada saat inspeksi, tes TTY3 berdurasi 18.000 detik dari
  `launcher-20261215-110238-69623.log` masih berlangsung. Jangan hentikan atau
  mengubah sesi tersebut, dan jangan memulai DRM takeover lain tanpa izin
  eksplisit.

## LANGKAH BERIKUT YANG DIREKOMENDASIKAN

1. Rust stable 1.100.1 tersedia, tetapi PATH shell mengutamakan rustc/cargo 1.75
   dari `/opt/floworkos/bin`. Untuk Slint 1.19.1, gunakan executable toolchain
   stable dan `RUSTUP_HOME`/`RUSTC` eksplisit; jangan mengganti toolchain global.
2. Dengan izin yang sesuai, uji pengiriman pesan berlampiran; sampai saat itu
   jangan kirim prompt atau screenshot keluar. File attach biasa dan voice juga
   masih perlu diuji.
3. Uji input klien WGPU, presentasi, dan komposisi multi-window. Jangan aktifkan
   fitur WGPU pada manifest produksi sebelum bukti tersebut tersedia. Smithay
   output compositor tetap memakai `GlesRenderer`.
4. Window tracker dan sinyal menu header memakai IPC Smithay tanpa fallback
   `wmctrl`/`xprop`; list/focus/close, menu open/closed, header terlihat,
   capture/lampiran lokal, dan logout telah diuji nested. Lanjutkan uji
   interaksi menu nyata beserta clipboard/portal/IME dan scanout visual TTY3.
5. Launcher cleanup regression: jalankan
   `python3 -m unittest -v /home/mrflow/Downloads/tty3-tools/test_start.py`.
   Ulangi uji TTY3 bounded hanya dengan izin eksplisit; tes yang sedang berjalan
   bukan validasi bagi perubahan launcher baru.

## FILE DAN LOG RUJUKAN

- Roadmap serta gate: [ROADMAP_X11_GTK.md](./ROADMAP_X11_GTK.md)
- Aturan dan prosedur pengujian: [README.md](./README.md)
- Audit dependensi/fitur legacy: [X11_GTK_INVENTORY.md](./X11_GTK_INVENTORY.md)
- Bukti PoC WGPU: screenshot,
  runtime dengan capture, dan
  runtime tanpa capture.
- Launcher tes TTY3: [start.py](../tty3-tools/start.py) — jalankan hanya sesuai prosedur
  dan izin DRM di README.
- Log nested:
  - klik/wheel dan drag aplikasi ditolak
  - drag shell
  - startup Slint dan temuan portal/GDK
  - panic saat window ditutup paksa
  - cleanup IPC logout bersih
- Log DRM/browser terakhir tercantum di README; log tersebut tidak membuktikan
  scanout visual atau bahwa halaman Chrome tampil.

## KETENTUAN SERAH TERIMA

Sebelum berhenti, perbarui bagian “Kondisi sekarang dan langkah berikutnya”
di roadmap, tulis hasil uji yang benar-benar dilakukan, tautkan log, dan
nyatakan blocker yang tersisa. Jangan menandai gate lulus tanpa bukti yang bisa
diulang. **JANGAN MELAKUKAN DRM TAKEOVER TANPA IZIN EKSPLISIT USER.**
