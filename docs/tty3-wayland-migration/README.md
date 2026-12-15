# Uji Smithay di TTY3

## RULE EMAS

**HARAM MENINGGALKAN WARNING DAN ERROR. UJI STEP BY STEP.**

Jangan lanjut ke langkah berikutnya selama warning atau error aktif dari langkah
sekarang belum dijelaskan dan diselesaikan. Jangan anggap workaround atau proses
yang sekadar hidup sebagai bukti berhasil. Perbaiki pada jalur Smithay/Slint/wgpu,
ulangi tes yang relevan, dan catat bukti. Jika belum dapat diverifikasi, tandai
sebagai blocker terbuka.

## Catatan migrasi

- [Inventaris fitur X11/GTK dan bukti audit](./X11_GTK_INVENTORY.md)
- [Roadmap migrasi bertahap dan gate validasi](./ROADMAP_X11_GTK.md)

## Langkah pertama

Login sebagai `mrflow` di TTY3, lalu jalankan launcher interaktif:

```sh
python3 /home/mrflow/Downloads/tty3/start.py
```

Script meminta durasi (detik; default 60, rentang 15–900) dan URL browser.
Setelah preflight DRM non-modeset lolos dan kamu mengetik `TEST`, script
menjalankan compositor Smithay, shell Slint, dan Google Chrome pada Wayland
privat. Chrome memakai profil sementara terpisah agar tidak mengganggu browser
yang mungkin sedang terbuka di desktop TTY7. Sebelum Chrome dijalankan,
launcher menunggu balasan `wl_display.sync` dari socket Wayland (bukan hanya
file socket dibuat) dan memberi Chrome waktu untuk gagal secara eksplisit bila
startup tidak berhasil. Vulkan Chrome dinonaktifkan karena backend Wayland
Chrome pada GPU ini melaporkan ketidakcocokan Vulkan.

Jangan jalankan binary compositor dengan `sudo`, dari terminal emulator, atau
dari TTY lain. Script menolak kondisi itu. Sesudah konfirmasi, timer systemd
cadangan mengaktifkan kembali sesi TTY7 pada durasi tes + 25 detik. Saat selesai
atau `Ctrl+C`, proses tes dihentikan, profil Chrome sementara dibersihkan, dan
TTY7 diaktifkan kembali. Desktop host dan sesi VS Code tidak dihentikan.
Pemulihan `loginctl` sudah diuji terpisah dari TTY3 ke TTY7.

Jika sebelumnya muncul pesan device TTY3 tidak bisa diakses, itu berasal dari
pengecekan permission `/dev/tty3` yang terlalu ketat. Versi launcher sekarang
memvalidasi terminal yang sudah diberikan oleh login shell (`stdin` pada
`/dev/tty3`) dan tidak mencoba membuka ulang device node tersebut.

Setiap pemanggilan launcher otomatis menyimpan transcript terminal lengkap
sebagai `launcher-<waktu>-<pid>.log`; path-nya dicetak saat mulai. Transcript
mencakup pemeriksaan awal, pilihan durasi, hasil preflight, pesan timer, error,
dan output compositor yang ditampilkan. URL tidak dicatat. Log pendamping
`preflight-browser-<waktu>-<pid>.log` berisi detail preflight DRM, sedangkan
`drm-browser-<waktu>-<pid>.log` berisi output compositor, Chrome, input dan
cleanup. Ketiga log tersimpan di folder ini. Kalau preflight gagal, compositor
tidak dijalankan. Tidak perlu foto layar untuk diagnosis: setelah tes selesai,
beritahu saya dan saya bisa membaca file log terbaru langsung. Input browser
dapat diuji dengan mengklik address bar, mengetik URL, lalu menguji mouse/scroll
dan halaman web.

## Status uji terakhir

Tes launcher browser 2026-12-15: preflight membuka `/dev/dri/card1`; compositor
menginisialisasi GBM/EGL pada NVIDIA RTX 4060, memilih `HDMI-A-1`, memetakan
Slint shell, menerima klik kiri dengan hit-test/focus cocok, lalu selesai
setelah 60 detik. Cleanup melepas DRM tanpa `SessionLost`; timer memulihkan
TTY7 dan service desktop tetap aktif.

Chrome pada percobaan otomatis pertama gagal menyambung ke `wayland-1` dengan
`ENOENT`. Retry manual yang dibatasi 8 detik berjalan tanpa error koneksi,
namun mencatat warning GDK seat dan Vulkan; belum ada bukti bahwa halaman
tergambar. Percobaan GTK Calculator juga gagal karena compositor tidak
menyediakan satu atau lebih antarmuka yang dibutuhkan. Log belum membuktikan
scanout visual atau teks Slint, sehingga Gate 2 tetap terbuka. Warning DRM
master tetap tercatat, tetapi Smithay 0.7 memperlakukannya sebagai
best-effort; warning tersebut sendiri tidak membuktikan modeset gagal.

Detail tes terbaru: [drm-browser-20261215-065405-92436.log](./drm-browser-20261215-065405-92436.log)
dan [preflight-browser-20261215-065405-92436.log](./preflight-browser-20261215-065405-92436.log).
Tes input sebelumnya:
[drm-20261215-063952-87322.log](./drm-20261215-063952-87322.log).

Perbaikan startup socket terbaru sudah diuji dengan server Wayland simulasi
yang sengaja terlambat siap dan dengan socket yang tidak pernah muncul.
Pengujian ulang pada compositor DRM nyata masih perlu dijalankan dari shell
login TTY3; jangan membuka `/dev/tty3` sebagai root untuk melewati permission.

Perbaikan non-DRM terbaru: karena `Xwayland` memang tidak terpasang, compositor
tidak lagi mencoba menjalankannya lalu menghasilkan warning `ENOENT`. Mode
native-only mencatat info yang jelas; jika executable ada tetapi gagal spawn,
warning tetap dilaporkan agar tidak menutupi error sungguhan. Perubahan ini
divalidasi dengan 18 unit test; compositor tidak dijalankan.

Referensi interaksi: [repo DESKTOP-AGENT milik user](https://github.com/pujikhikmah1-collab/DESKTOP-AGENT)
branch `main` (`ea66e2b5...`). Source compositor upstream memiliki jalur click,
scroll (AxisFrame), dan drag move/resize. Blob `src/main.rs`-nya
(`97fc706d...`) identik dengan baseline lokal, jadi tidak ada patch scroll/drag
tambahan yang perlu disalin; perubahan lokal mempertahankan handler tersebut.

Uji runtime nested Winit (15 Desember 2026, tanpa DRM takeover) memakai klien
Wayland kecil yang mencatat event di sisi klien. Klik kiri/hit-test terkonfirmasi;
wheel `v120=±120` dikirim sebagai `AxisFrame` dan diterima klien sebagai event
axis. Permintaan `xdg_toplevel.move` dengan serial klik valid berhasil untuk
surface yang diluncurkan sebagai shell; screenshot membuktikan permukaan pindah
sekitar 100x80 px. Namun, permintaan move dari toplevel aplikasi biasa sengaja
ditolak oleh kebijakan `application windows stay centered`; jadi drag aplikasi
belum lulus. Resize baru lulus uji unit geometri, belum runtime.

Saat uji Slint sungguhan, koordinat input yang keliru tidak sengaja membuka
Network Connections (`nm-connection-editor`). Peluncuran itu memicu error
`xdg-document-portal: fuse init failed: Can't mount path /run/user/1001/doc`,
warning pemilihan portal GTK, dan GDK critical. Ini blocker dari percobaan
aplikasi tersebut, bukan bukti startup shell gagal; log tetap harus ditangani,
bukan disembunyikan. Menutup paksa window Winit test juga pernah memicu panic
X11 `BadDrawable/GetGeometry`; keluar lewat IPC `logout` berhasil dengan exit
code 0 dan tanpa warning/error. Semua proses/socket test dibersihkan, TTY7 dan
service desktop tetap aktif.

Log bukti:
[app move policy](./nested-app-move-policy-20261215-0733.log),
[shell drag](./nested-shell-drag-20261215-0734.log),
[warning startup Slint](./nested-slint-startup-20261215-0727.log),
[window-close panic](./nested-window-close-20261215-0733.log), dan
[IPC cleanup bersih](./nested-cleanup-20261215-0735.log). Uji nested ini bukan
bukti scanout/visual runtime DRM; Gate 2 tetap terbuka.

PoC renderer Slint/WGPU (15 Desember 2026) diuji di salinan terisolasi dengan
`renderer-femtovg-wgpu` + `unstable-wgpu-30` dan `SLINT_BACKEND=winit-femtovg-wgpu`.
Build `cargo check`/`cargo build` lulus tanpa warning/error. Screenshot nested
1280x720 menunjukkan shell ter-render:
[nested-wgpu-poc-20261215-0758.png](./nested-wgpu-poc-20261215-0758.png).
Tanpa capture, runtime WGPU berjalan lebih dari 20 detik dan berhenti lewat IPC
logout bersih. Capture IPC WGPU dan OpenGL kini menghasilkan PNG 1280x720,
compositor tetap berjalan tanpa error EGL, dan kedua sesi berakhir lewat IPC
logout bersih. Akar masalahnya adalah pemetaan PBO (`map_texture`) sebelum swap
yang mengubah EGL context; capture kini menyalin framebuffer sebelum swap, lalu
memetakan/menulis PNG sesudah swap. Skala/input/komposisi banyak window belum
diuji. Tidak ada perubahan fitur/dependency WGPU pada source produksi, dan tidak
ada DRM takeover.

Log PoC:
[WGPU capture](./nested-wgpu-poc-20261215-0758.log),
[WGPU tanpa capture](./nested-wgpu-runtime-20261215-0810.log),
[OpenGL stabil](./nested-baseline-20261215-0805.log), dan
[OpenGL capture sebelum perbaikan](./nested-baseline-capture-20261215-0818.log).
Regresi setelah perbaikan:
[WGPU capture](./nested-wgpu-capture-postswap-20261215-0835.log) /
[PNG](./nested-wgpu-capture-postswap-20261215-0835.png) dan
[OpenGL capture](./nested-opengl-capture-postswap-20261215-0840.log) /
[PNG](./nested-opengl-capture-postswap-20261215-0840.png).
