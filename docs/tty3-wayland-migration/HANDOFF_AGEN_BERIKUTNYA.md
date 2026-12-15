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
  [WGPU capture](./nested-wgpu-capture-postswap-20261215-0835.log) /
  [PNG](./nested-wgpu-capture-postswap-20261215-0835.png) dan
  [OpenGL capture](./nested-opengl-capture-postswap-20261215-0840.log) /
  [PNG](./nested-opengl-capture-postswap-20261215-0840.png). Log historis:
  [WGPU capture](./nested-wgpu-poc-20261215-0758.log),
  [WGPU tanpa capture](./nested-wgpu-runtime-20261215-0810.log),
  [OpenGL stabil](./nested-baseline-20261215-0805.log), dan
  [OpenGL capture sebelum perbaikan](./nested-baseline-capture-20261215-0818.log).
  Tidak ada perubahan dependency produksi atau DRM takeover.
- Roadmap masih memiliki Gate 1–5 terbuka. Jangan memulai canary/cutover
  sebelum gate prasyarat lulus.

## LANGKAH BERIKUT YANG DIREKOMENDASIKAN

1. Rust stable 1.100.1 tersedia, tetapi PATH shell mengutamakan rustc/cargo 1.75
   dari `/opt/floworkos/bin`. Untuk Slint 1.19.1, gunakan executable toolchain
   stable dan `RUSTUP_HOME`/`RUSTC` eksplisit; jangan mengganti toolchain global.
2. Uji integrasi capture/lampiran end-to-end setelah regresi capture nested Winit
   dinyatakan bersih pada WGPU dan OpenGL.
3. Uji input klien WGPU, skala, presentasi, dan komposisi multi-window. Jangan
   aktifkan fitur WGPU pada manifest produksi sebelum bukti tersebut tersedia.
   Smithay output compositor tetap memakai `GlesRenderer`.
4. Pesan `xprop` menu input-region masih muncul di shell; ganti jalur root-window
   property dengan IPC Smithay sebelum menutup blocker itu.
5. Setelah blocker WGPU ditangani, lanjutkan blocker roadmap lain satu per satu:
   IPC window tracker, integrasi capture/lampiran, clipboard/portal/IME,
   input/fitur baseline TTY3, serta scanout visual.

## FILE DAN LOG RUJUKAN

- Roadmap serta gate: [ROADMAP_X11_GTK.md](./ROADMAP_X11_GTK.md)
- Aturan dan prosedur pengujian: [README.md](./README.md)
- Audit dependensi/fitur legacy: [X11_GTK_INVENTORY.md](./X11_GTK_INVENTORY.md)
- Bukti PoC WGPU: [screenshot](./nested-wgpu-poc-20261215-0758.png),
  [runtime dengan capture](./nested-wgpu-poc-20261215-0758.log), dan
  [runtime tanpa capture](./nested-wgpu-runtime-20261215-0810.log).
- Launcher tes TTY3: [start.py](./start.py) — jalankan hanya sesuai prosedur
  dan izin DRM di README.
- Log nested:
  - [klik/wheel dan drag aplikasi ditolak](./nested-app-move-policy-20261215-0733.log)
  - [drag shell](./nested-shell-drag-20261215-0734.log)
  - [startup Slint dan temuan portal/GDK](./nested-slint-startup-20261215-0727.log)
  - [panic saat window ditutup paksa](./nested-window-close-20261215-0733.log)
  - [cleanup IPC logout bersih](./nested-cleanup-20261215-0735.log)
- Log DRM/browser terakhir tercantum di README; log tersebut tidak membuktikan
  scanout visual atau bahwa halaman Chrome tampil.

## KETENTUAN SERAH TERIMA

Sebelum berhenti, perbarui bagian “Kondisi sekarang dan langkah berikutnya”
di roadmap, tulis hasil uji yang benar-benar dilakukan, tautkan log, dan
nyatakan blocker yang tersisa. Jangan menandai gate lulus tanpa bukti yang bisa
diulang. **JANGAN MELAKUKAN DRM TAKEOVER TANPA IZIN EKSPLISIT USER.**
