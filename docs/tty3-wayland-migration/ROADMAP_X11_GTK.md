# Roadmap Migrasi Flowork dari X11 dan GTK

Dokumen kerja untuk migrasi bertahap Flowork menuju **Smithay + Slint + wgpu**.
Ini bukan izin untuk mengganti desktop host, mematikan service aktif, atau
menghapus paket X11/GTK. Perubahan runtime dilakukan hanya setelah gate uji
dan pemulihan pada dokumen ini terpenuhi.

## Aturan emas

- **HARAM MENINGGALKAN WARNING DAN ERROR. UJI STEP BY STEP.**
- Jangan menandai masalah selesai hanya karena ada workaround, proses hidup,
  atau tes parsial lolos. Temukan penyebab warning/error, perbaiki pada jalur
  target Smithay/Slint/wgpu, lalu ulangi tes yang membuktikan masalah benar-benar
  hilang. Jika belum bisa diverifikasi, catat sebagai blocker terbuka dan jangan
  lanjut ke langkah berikutnya.
- Error pada jalur target diselesaikan pada Smithay/Slint/wgpu, bukan dengan
  menghidupkan kembali X11/GTK sebagai solusi permanen.
- Jangan menghapus dependensi sistem yang mungkin dipakai aplikasi pengguna.
  Migrasi dimulai dari komponen Flowork yang dimiliki proyek; kompatibilitas
  aplikasi pihak ketiga dipisahkan dan dipensiunkan setelah ada pengganti nyata.
- Jangan me-restart desktop, sesi VS Code/Copilot, atau mengganti display manager
  selama sesi kerja pengguna aktif.
- Semua uji yang mengambil alih display harus berjalan langsung dari TTY3,
  berbatas waktu, memiliki timer pemulihan ke TTY7, dan diverifikasi setelahnya.
- Jangan lanjutkan takeover DRM ketika gate tahap sebelumnya gagal.

## Inventaris permukaan X11/GTK

Inventaris bukti dan pengganti per fitur berada di
[X11_GTK_INVENTORY.md](./X11_GTK_INVENTORY.md). Ringkasan audit:

| Domain | Temuan utama | Implikasi |
|---|---|---|
| Host sekarang | LightDM → Xorg `:0` → Flowork/XFCE di tty7; GTK 3 aktif pada panel, WM, notifications, network applet. | Host belum menggunakan sesi Smithay. Jangan ganti login aktif saat sesi VS Code/Copilot berjalan. |
| Source shell/compositor | Smithay build mengaktifkan Winit/X11 dan XWayland; Slint lockfile memuat backend Winit/X11; launcher memakai GDK Wayland lalu X11. `wmctrl`/`xprop` masih dipakai fallback dan header menu. | Port window/menu signaling ke IPC Smithay; pisahkan backend development dan kompatibilitas dari target deploy. |
| OS Flowork | Login LightDM/Slick Greeter/XFCE; session script menyiapkan GTK3, menjalankan compositor, XFCE panel dan `xfwm4`. Sejumlah app Flowork memakai GTK3/WebKit2GTK/GdkX11. | Migrate panel/status/notifications/power dan app GTK sebelum menghapus dependency. Pilih greeter Wayland dengan recovery yang teruji. |
| Hardware gate | Preflight lolos; uji bounded meluncurkan compositor dan Slint shell, menerima input, lalu menutup device bersih tanpa `SessionLost`. Warning DRM master tetap muncul; output visual dan teks widget belum dibuktikan. | Input event routing terbukti, tetapi Gate 2 tetap terbuka sampai DRM master/scanout serta pemeriksaan visual diklarifikasi. |
| Gap lintas sistem | Audit lanjutan mencatat clipboard/DnD, portals/file picker, IME/accessibility, screen casting, multi-monitor/DPI/hotplug, login/lock/power, shortcuts, GTK overlays/tray, nested X desktop, Popamp dan packaging. | Daftar bukti, batas kepastian, dan acceptance test ada di bagian “Gap tambahan” pada inventaris. “Tidak ditemukan” bukan bukti fitur tidak tersedia di seluruh sistem. |

## Tahapan dan gate

### 0 — Inventaris dan baseline (audit selesai, baseline parsial)

1. [x] Tiga audit awal dan empat audit lanjutan dirangkum dalam
   [X11_GTK_INVENTORY.md](./X11_GTK_INVENTORY.md), dengan pembedaan runtime,
   source, konfigurasi, dan hal yang belum diketahui.
2. [x] Kondisi host, alur session yang teramati, dependensi utama, serta jalur
   pemulihan TTY7 didokumentasikan tanpa restart desktop atau VS Code.
3. [~] Baseline fungsi desktop sudah diinventarisasi, tetapi parity test belum
   lengkap. Fungsi yang harus dipertahankan: login, panel/shell,
   launcher, jendela, mouse movement/hover/scroll/left click/right click,
   keyboard/focus, file attach, screenshot, voice, alert/error
   messages, desktop notifications, File Manager open/close, context menu,
   submenu, dialog/popup, open file berdasarkan tipe/MIME dengan default app
   dan `Open With`, koneksi internet/network controls, volume/mute, power/session,
   lock/login/autologin, shortcut global, virtual keyboard, multi-monitor/
   hotplug/DPI, clipboard/selection, drag-and-drop, portal/file picker,
   IME/text input/accessibility, screencast/recording, serta aplikasi pihak
   ketiga dan build-image provenance.
   Status bukti per interaksi ada di
   [inventaris interaksi](./X11_GTK_INVENTORY.md#interaksi-tty3-status-uji-campuran).

**Gate 0:** audit awal dan dokumentasi baseline selesai; Gate 0 keseluruhan
masih terbuka sampai setiap komponen legacy memiliki owner, replacement target,
dan rencana uji yang spesifik. Tidak ada perubahan boot/runtime saat audit.

### 1 — Siapkan jalur Wayland target tanpa mengganti host (parsial)

1. [x] Slint shell berhasil diluncurkan sebagai native Wayland client di bawah
   Smithay dalam uji bounded TTY3 dan surface-nya dimap. Ini membuktikan jalur
   client startup dasar, bukan validasi seluruh fungsi shell atau visual scanout.
2. [~] PoC renderer Slint `wgpu` dibangun dan dijalankan secara terisolasi di
   nested Winit, tanpa DRM takeover atau perubahan manifest/lockfile produksi.
   Shell mem-pin Slint 1.19.1; fitur WGPU diuji melalui Cargo CLI:
   `renderer-femtovg-wgpu` + `unstable-wgpu-30` (dependency `wgpu 30.0.2`).
   `cargo check` dan `cargo build` pada salinan terisolasi selesai tanpa warning
   atau error. Runtime dengan `SLINT_BACKEND=winit-femtovg-wgpu` menghasilkan
   screenshot visual 1280x720; runtime tanpa capture bertahan lebih dari 20
   detik dan logout IPC bersih. Capture IPC setelah perbaikan menghasilkan PNG
   1280x720 pada renderer WGPU dan OpenGL; compositor tetap hidup tanpa error EGL
   dan kedua sesi berakhir lewat IPC logout bersih. Akar masalahnya adalah
   pemetaan PBO (`map_texture`) sebelum swap yang mengubah EGL context. Capture
   kini menyalin framebuffer sebelum swap lalu memetakan/menulis PNG sesudahnya.
   Skala, input klien WGPU, dan komposisi banyak window belum diuji. Smithay
   compositor tetap memakai `GlesRenderer`; WGPU pada Slint tidak memindahkan
   output/composition compositor ke WGPU.
   Toolchain stable Rust 1.100.1 tersedia, tetapi PATH shell tetap memilih
   rustc/cargo 1.75.0 dari `/opt/floworkos/bin`. Uji memakai binary toolchain
   stable dan `RUSTUP_HOME`/`RUSTC` eksplisit, tanpa mengganti toolchain sistem.
   Keputusan produksi tetap menunggu verifikasi fitur lainnya.
3. [ ] Ganti jalur `wmctrl`/`xprop` window tracker dan sinyal root-window menu
   dengan IPC Smithay; tegaskan error bila IPC belum tersedia, bukan fallback
   diam-diam ke window-manager X11.
4. [ ] Buktikan screenshot capture + preview/lampiran + send ke Mr. Flow, file attach,
   voice, semua gerak/klik mouse, keyboard/focus, launcher, alert/notification,
   File Manager/context menu/popup, buka file per tipe, koneksi internet, dan
   kontrol volume/mute melalui shell native.
5. [ ] Pertahankan GTK/XWayland terbatas sebagai compatibility hanya bagi aplikasi
   yang terinventarisasi; jangan jadikan panel/shell Flowork legacy sebagai
   fallback.
6. [ ] Putuskan desain clipboard/data transfer, portal/file picker, text-input/IME,
   accessibility, shortcut global, screencast/recording, dan output management.
   Jangan menandai protokol sebagai tersedia sebelum implementasi serta uji klien
   membuktikannya.

**Gate 1:** build/test bersih; sesi native Wayland tetap stabil; fungsi baseline
utama lulus uji, termasuk clipboard, file picker, keyboard/IME, dan scale yang
relevan; tidak ada restart desktop host. Fitur belum tersedia harus tercatat
sebagai blocker atau keputusan scope yang eksplisit.

### 2 — Diagnosa dan validasi DRM di TTY3 (parsial; input routing terbukti)

Preflight TTY3 membuka `/dev/dri/card1`. Uji terbaru menginisialisasi
GBM/EGL pada NVIDIA RTX 4060, memilih `HDMI-A-1` 2560x1080@60, meluncurkan
Slint shell, dan menyelesaikan timeout dengan cleanup bersih tanpa `SessionLost`.
Startup mencatat warning gagal menjadi DRM master, tetapi pemeriksaan source
Smithay 0.7 menunjukkan bahwa ini adalah percobaan `acquire_master_lock`
best-effort: error diabaikan karena kernel baru dapat mengizinkan operasi DRM
tanpa master lock jika tidak ada master lain. Smithay tidak mencatat errno,
sehingga warning saja tidak membuktikan kepemilikan konflik maupun gagalnya
modeset. Log belum membuktikan visual scanout.

1. [x] Telusuri lifecycle shutdown libseat: ditemukan notifier adalah pemilik
   kuat sesi sementara `LibSeatSession` memegang weak reference. Cleanup
   diperbaiki agar `session.close()` terjadi sebelum notifier dilepas.
   `cargo test --locked --features drm` lulus 17/17; build release berhasil.
2. [~] Telusuri warning DRM master ke `DrmDeviceFd::new` Smithay 0.7:
   kegagalan `acquire_master_lock` sengaja ditoleransi dan errno tidak
   diteruskan ke log. Penyebab runtime spesifik belum diketahui; jangan
   mengasumsikan Xorg TTY7 sebagai penyebab saat uji TTY3. Warning ini sendiri
   bukan blocker jika modeset/scanout berhasil.
3. [x] Perbarui [test-drm-tty3.sh](./test-drm-tty3.sh): preflight non-modeset,
   konfirmasi eksplisit, compositor timeout 60 detik, timer cadangan 75 detik
   yang mengaktifkan sesi tty7 dengan `loginctl`, serta peluncuran Slint shell.
   Timer pemulihan diuji terpisah dari tty3 ke tty7.
4. [~] Buat [start.py](./start.py) untuk tes interaktif: validasi TTY3, durasi
   15–900 detik (default 60), URL awal browser, preflight, timer recovery
   berdurasi tes + 25 detik, Chrome Wayland dengan profil sementara, log, dan
   cleanup. Perbaiki pemeriksaan permission `/dev/tty3` yang terlalu ketat;
   kini memakai terminal yang sudah dibuka login shell. Uji TTY3 60 detik
   berhasil menyelesaikan preflight, membuka compositor dan Slint, lalu timer
   mengembalikan TTY7 dengan bersih. Percobaan Chrome pertama gagal
   menyambung ke socket Wayland (`ENOENT`). Launcher kini menunggu balasan
   protokol `wl_display.sync` sebelum menjalankan Chrome, menonaktifkan Vulkan
   yang tidak kompatibel pada Chrome Wayland di host ini, dan gagal eksplisit
   bila proses Chrome langsung keluar. Uji helper dengan server tertunda dan
   socket hilang lulus; uji ulang pada DRM nyata masih pending dari shell
   login TTY3. Warning GDK seat belum ditangani. Setiap pemanggilan kini juga
   menyimpan transcript terminal `launcher-<waktu>-<pid>.log`; URL dirahasiakan,
   sementara detail preflight dan DRM/browser tetap ada di log pendamping.
   Compositor juga kini memeriksa binary `Xwayland` sebelum spawn: ketiadaan
   executable opsional dicatat sebagai info pada mode native-only, sedangkan
   kegagalan spawn ketika executable tersedia tetap warning. Test DRM-feature
   lulus 18/18 tanpa menjalankan compositor atau mengambil alih display.
5. [x] Uji input dasar pada shell native Wayland: log menangkap pointer motion,
   hit-test ke shell, klik kiri dengan `hit_test=true`, `focus=true`,
   `target_matched=true`, serta keyboard event saat surface memiliki fokus.
   Cleanup mencatat `DRM session ended` tanpa `SessionLost`, dan timer
   memulihkan TTY7; service desktop tetap aktif.
6. [~] Tes launcher DRM-browser dari login TTY3 sudah berjalan 60 detik:
   compositor memilih output `HDMI-A-1`, memetakan Slint shell, menerima klik
   kiri dengan hit-test/focus cocok, lalu melepas device tanpa `SessionLost`.
   Log tidak membuktikan hasil visual scanout atau teks di widget. Percobaan
   Chrome pertama gagal menemukan socket; retry 8 detik tersambung tanpa error
   koneksi, namun mencatat warning GDK seat/Vulkan dan belum membuktikan halaman
   tampil. GTK Calculator juga gagal karena antarmuka compositor yang
   dibutuhkan tidak tersedia. TTY7 dan service desktop pulih aktif; timer
   cadangan dihentikan setelah pemulihan.
   Perbaikan source untuk menunggu readiness socket sudah dibuat dan diuji
   dengan server simulasi; runtime ulang masih memerlukan login shell TTY3.
   Validasi Chrome, diagnosis warning GDK, dan observasi scanout/cursor serta
   teks Slint tetap terbuka.
7. [x] Uji input pada backend Winit nested tanpa DRM takeover:
   klik dan wheel terbukti diterima klien Wayland; drag shell berhasil
   memindahkan surface sekitar 100x80 px. Drag toplevel aplikasi biasa
   ditolak oleh kebijakan compositor, jadi kemampuan tersebut belum
   terimplementasi. Uji ini bukan pengganti validasi input pada DRM/TTY3;
   portal FUSE dan error GDK dari salah sasaran input serta panic saat window
   ditutup paksa dicatat sebagai temuan, bukan dianggap lulus. Shutdown
   melalui IPC logout berakhir bersih. Lihat log berseri di
   [README TTY3](./README.md).

   **Referensi implementasi interaksi:** repo
   [DESKTOP-AGENT `pujikhikmah1-collab`](https://github.com/pujikhikmah1-collab/DESKTOP-AGENT)
   pada branch `main` memakai blob `97fc706d...` untuk
   `flowork-compositor/src/main.rs`, identik dengan baseline lokal. Jalur yang
   dipertahankan: `PointerMotion` hit-test + focus, `PointerButton` diteruskan
   ke surface Wayland, `PointerAxis` menjadi `AxisFrame` (termasuk v120,
   direction, dan stop gesture), serta `xdg_toplevel` pointer grabs untuk drag
   move/resize. Perubahan kerja lokal menambah observability dan lifecycle DRM,
   tidak mengganti handler interaksi tersebut. Uji Winit nested tanpa takeover
   membuktikan klik dan scroll sampai ke klien Wayland; drag shell berhasil
   menggeser surface 100x80 px. Drag toplevel aplikasi biasa ditolak eksplisit
   oleh kebijakan "application windows stay centered", sehingga belum lulus.
   Percobaan Slint shell nyata menghasilkan error FUSE portal/warning GTK dan
   GDK critical; visual Slint bersih dan resize runtime belum terverifikasi.
   Penutupan paksa window X11 test pernah panic `BadDrawable`; shutdown lewat
   IPC `logout` bersih. Lihat bukti dan status rinci pada
   [inventaris interaksi](./X11_GTK_INVENTORY.md#interaksi-tty3-status-uji-campuran)
   serta log berseri di [README TTY3](./README.md).

Status hasil rinci ada pada
[log DRM TTY3](./drm-20261215-063952-87322.log) dan
[inventaris interaksi](./X11_GTK_INVENTORY.md#interaksi-tty3-status-uji-campuran).

**Gate 2 belum lulus:** scanout visual dan teks yang tampil di widget belum
diverifikasi. Jangan jadikan warning master best-effort sebagai bukti kegagalan
atau keberhasilan; catat hasil modeset dan verifikasi visual dari tes TTY3
bertimer sebelum lanjut ke canary atau cutover.

### 3 — Migrasikan permukaan GTK milik Flowork

1. Port XFCE panel, WM/task/window-list, notification, network applet, settings,
   menu auto-close, dan tema ke UI/servis native sesuai inventaris.
2. Prioritaskan app Flowork GTK/WebKit2GTK berdasar penggunaan/kritikalitas;
   tentukan pengganti frontend/engine web yang kompatibel target atau tandai
   sebagai compatibility dependency dengan owner dan deadline.
3. Uji per feature di host yang masih memakai login lama tanpa mengubah display
   manager atau me-restart sesi desktop.

**Gate 3:** setiap UI/app Flowork punya owner dan hasil parity test; tidak ada
fitur penting yang hanya tersedia lewat GTK/X11 tanpa keputusan eksplisit.

### 4 — Canary session Wayland terpisah, bukan default

1. Baru setelah Gate 2 lulus, sediakan launcher/session Flowork Smithay opt-in
   pada jalur terpisah; jangan mengganti default boot, LightDM, tty1, atau service
   desktop aktif.
2. Jalankan dengan log, timeout, dan timer recovery; pastikan semua child
   shell/app dibersihkan dan DRM/VT dilepas. Uji seluruh baseline, logout/restart,
   file/screenshot/voice, clipboard/DnD, portals, notifications, IME,
   accessibility, screen capture, output hotplug/penskalaan, lock/power,
   dan aplikasi compatibility. Audit aplikasi berdasarkan source tidak cukup:
   validasi paket/permissions/runtime tiap image canary.

**Gate 4:** beberapa sesi canary lolos tanpa kehilangan data, hang, blank
permanen, kebocoran proses, atau dampak sesi VS Code/Copilot.

### 5 — Cutover login dan pensiunkan dependency

1. Pilih dan uji greeter/login Wayland-native yang mendukung kredensial, lock,
   user session, dan recovery. Jangan mengasumsikan LightDM/Xorg dapat memulai
   compositor DRM dengan aman.
2. Snapshot semua config/service dan uji rollback lokal. Cutover dilakukan
   hanya dengan persetujuan user setelah sesi VS Code/Copilot aman.
3. Alihkan satu jalur boot/session saja dan pertahankan rollback yang bisa
   dipakai tanpa jaringan. Uji boot, login/logout, VT switching, input, output,
   sleep/wake, multi-monitor, apps, restart/update.
4. Buat provenance image reproducible dengan base image dan manifest paket
   eksplisit/pinned; periksa dependency paket, Flatpak permissions, AppImage,
   dan source agar dependensi X11/GTK yang tak lagi diperlukan tidak tersisip
   dari build host.
5. Hapus Winit/X11/GTK fallback, launcher, unit, dan paket milik Flowork hanya
   setelah source/build/image/runtime canary bersih dan semua replacement teruji.
6. Jangan hapus GTK/XWayland sistem selama aplikasi pengguna yang penting masih
   membutuhkannya; dokumentasikan compatibility boundary, owner, dan rencana
   penggantinya.

**Gate 5:** cutover dan rollback teruji; tidak ada dependency Flowork aktif
tertinggal, provenance image dapat direproduksi, serta dependency aplikasi
pengguna yang masih ada terdokumentasi.

## Kondisi sekarang dan langkah berikutnya

- Host masih menggunakan desktop legacy yang aktif pada TTY7; TTY3 hanya
  menyediakan login uji. Jangan restart host desktop atau VS Code/Copilot.
- Smithay nested pernah gagal EGL dan capture attachment belum diuji end-to-end.
- PoC Slint/WGPU telah diuji di salinan terisolasi. Rust stable 1.100.1 berhasil
  melakukan `cargo check` locked pada shell aktual; WGPU `cargo check` dan
  `cargo build` juga lulus pada salinan terisolasi dengan fitur
  `renderer-femtovg-wgpu` + `unstable-wgpu-30`. PATH shell masih memilih Rust
  1.75, jadi uji memakai executable stable dan override environment lokal.
  Tidak ada fitur WGPU yang diaktifkan pada manifest produksi.
- Bukti visual WGPU nested 1280x720 disimpan di
  [nested-wgpu-poc-20261215-0758.png](./nested-wgpu-poc-20261215-0758.png).
  Runtime tanpa capture bertahan >20 detik dan logout IPC bersih. Sebelum
  perbaikan, capture menghasilkan PNG lalu menyebabkan EGL `BAD_SURFACE`/
  `BAD_ALLOC`. Setelah pemetaan PBO dipindah ke sesudah swap, capture WGPU dan
  OpenGL menghasilkan PNG 1280x720, compositor bertahan tanpa error EGL, dan
  logout IPC bersih. Log lama:
  [WGPU capture](./nested-wgpu-poc-20261215-0758.log),
  [WGPU tanpa capture](./nested-wgpu-runtime-20261215-0810.log),
  [OpenGL stabil](./nested-baseline-20261215-0805.log), dan
  [OpenGL capture sebelum perbaikan](./nested-baseline-capture-20261215-0818.log).
  Regresi setelah perbaikan:
  [WGPU capture](./nested-wgpu-capture-postswap-20261215-0835.log) /
  [PNG](./nested-wgpu-capture-postswap-20261215-0835.png) dan
  [OpenGL capture](./nested-opengl-capture-postswap-20261215-0840.log) /
  [PNG](./nested-opengl-capture-postswap-20261215-0840.png).
- Pesan shell `[Flowork header] Could not update menu input region: xprop:
  unable to open display ''` tetap terlihat pada uji nested; jalur root-window
  X11 itu belum dipindah ke compositor IPC.
- Cleanup `SessionLost` sudah diperbaiki dan diverifikasi pada uji bounded TTY3.
  Slint shell berhasil dimap; log menunjukkan pointer motion/hit-test/klik kiri
  cocok ke surface dan keyboard event melalui jalur normal saat surface fokus.
  Uji berakhir bersih dan timer memulihkan TTY7.
- Uji input Winit nested tanpa takeover telah selesai: klik, wheel, dan drag
  shell terverifikasi di klien; drag aplikasi biasa ditolak kebijakan. Ini
  tidak menutup validasi DRM/TTY3. Error portal/GDK dan panic dari penutupan
  paksa tercatat; IPC logout bersih.
- Gate 2 **belum lulus**: tes launcher 60 detik pada 2026-12-15 selesai dan
  memulihkan TTY7; Slint dimap dan klik kiri mencapai surface. Percobaan Chrome
  otomatis pertama gagal menyambung ke socket Wayland; retry 8 detik tersambung
  tetapi warning GDK/Vulkan muncul. Belum ada bukti visual scanout atau teks di
  widget. Warning DRM master Smithay bersifat best-effort tanpa errno dan bukan
  bukti tunggal kegagalan DRM. XWayland tidak tersedia; GTK Calculator juga
  tidak dapat membuka display.
- Langkah aman berikutnya: diagnosis dan perbaiki kegagalan EGL pada capture
  nested Winit, lalu ulangi capture dengan renderer default dan WGPU. Setelah
  itu uji input klien WGPU, skala, dan komposisi multi-window. Jangan aktifkan
  WGPU di jalur produksi sebelum seluruh hasil tersebut bersih. Tes
  Chrome/scanout serta input DRM/TTY3 tetap blocker terpisah; jangan migrasi ke
  canary atau cutover dulu.
- Catat tiap perubahan dan hasilnya di folder `Downloads/tty3`; jangan menandai
  gate lulus tanpa bukti yang bisa diulang.
