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
| Source shell/compositor | Smithay build mengaktifkan Winit/X11 dan XWayland; Slint lockfile memuat backend Winit/X11; launcher memakai GDK Wayland lalu X11. Window tracker dan status menu header memakai IPC privat tanpa fallback `wmctrl`/`xprop`. XWayland sekarang hanya di-spawn dengan opt-in eksplisit. | Pisahkan backend development dan kompatibilitas dari target deploy; audit dependency X11 yang masih diperlukan XWayland. |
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
3. [x] Ganti jalur `wmctrl`/`xprop` window tracker dan sinyal root-window menu
   dengan IPC Smithay; tegaskan error bila IPC belum tersedia, bukan fallback
   diam-diam ke window-manager X11. Daftar/focus/close diuji dengan klien
   Wayland nested; buka/tutup menu dan capture diuji melalui socket privat.
   Shell kini memberi error eksplisit bila IPC tidak dikonfigurasi. Smithay
   membatasi hit-test header ke 112 logical px saat tertutup dan 244 px saat
   menu dibuka. Log runtime:
   IPC menu/capture dan
   window list/focus/close.
4. [~] Capture screenshot dari shell, simpan PNG 1280x720 lengkap, dan preview/
   lampiran lokal telah diuji di nested OpenGL. Send ke Mr. Flow sengaja belum
   diuji; file attach biasa, voice, gerak/klik mouse, keyboard/focus, launcher,
   alert/notification, File Manager/context menu/popup, buka file per tipe,
   koneksi internet, serta kontrol volume/mute masih terbuka. Bukti capture:
   shell 1280x720,
   preview lampiran, dan
   runtime.
5. [~] Compositor native-Wayland-only secara default; XWayland hanya dicoba
   bila `FLOWORK_ENABLE_XWAYLAND=1` diberikan eksplisit. Ini memisahkan jalur
   native dari compatibility runtime tanpa menghapus feature atau paket sistem.
   Launcher shell sekarang hanya memberi `GDK_BACKEND=wayland,x11` dan `DISPLAY`
   ketika private XWayland display tersedia; pada native-only, GTK client
   dipaksa memakai `GDK_BACKEND=wayland`.
   Startup compatibility belum diuji dengan klien X11; inventaris aplikasi
   pemakai/owner dan uji per aplikasi masih terbuka. Jangan jadikan panel/shell
   Flowork legacy sebagai fallback.
6. [x] Keputusan target dan acceptance test untuk clipboard/DnD,
   portal/file picker, text-input/IME, accessibility, shortcut global,
   screencast/recording, dan output management dicatat di
   [inventaris](./X11_GTK_INVENTORY.md#keputusan-arsitektur-target-belum-implementasi).
   Ini menyelesaikan desain saja; semua protokol/layanan tetap blocker sampai
   implementasi dan uji klien membuktikannya.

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
3. [x] Perbarui [test-drm-tty3.sh](../tty3-tools/test-drm-tty3.sh): preflight non-modeset,
   konfirmasi eksplisit, compositor timeout 60 detik, timer cadangan 75 detik
   yang mengaktifkan sesi tty7 dengan `loginctl`, serta peluncuran Slint shell.
   Timer pemulihan diuji terpisah dari tty3 ke tty7.
4. [~] Buat [start.py](../tty3-tools/start.py) untuk tes interaktif: validasi TTY3, durasi
   60–18.000 detik (1 menit–5 jam; default 60), URL awal browser, preflight,
   timer recovery berdurasi tes + 25 detik (maksimum 18.025 detik), Chrome Wayland dengan profil
   sementara, log, dan cleanup. Perbaiki pemeriksaan permission `/dev/tty3`
   yang terlalu ketat; kini memakai terminal yang sudah dibuka login shell.
   Uji TTY3 60 detik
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
   lulus 21/21 tanpa menjalankan compositor atau mengambil alih display.
   Percobaan terbaru (08:53) berhasil preflight, tetapi mendapati binary release
   compositor yang dipanggil launcher dibangun tanpa fitur DRM; compositor
   berhenti sebelum socket/desktop tampil. Timer memulihkan TTY7. Binary release
   sudah dibangun ulang dengan `--features drm`; launcher sekarang memeriksa
   capability lewat `--help` sebelum meminta konfirmasi. Uji ulang visual dari
   login TTY3 masih pending. Bukti:
   runtime gagal sebelum perbaikan,
   build DRM, dan
   capability check.
   Percobaan berikutnya (09:00) menginisialisasi DRM/GBM/EGL dan meluncurkan
   shell; launcher gagal menemukan socket Wayland (`ENOENT`) dan menghentikan
   uji sebelum Chrome. Akar masalahnya regex readiness menangkap titik penutup
   pada log sehingga mencoba `wayland-1.`; parser sudah diperbaiki dan
   regression check memastikan nama yang diparse `wayland-1`.
   Percobaan 09:02 memilih 120 detik, sedangkan parser compositor lama membatasi
   60 detik, sehingga compositor keluar sebelum DRM dimulai. Batas parser kini
   diselaraskan dengan launcher (1–900 detik), regression tests untuk 120/900
   lulus, dan binary release sudah dibangun ulang. Retry 09:10 dari login TTY3
   menerima protocol sync pada `wayland-1`, memulai Chrome Wayland dan Slint,
   serta log menunjukkan input keyboard/pointer diterima. Batas 120 detik
   selesai normal; launcher mengonfirmasi `DRM session ended` dan `Test
   completed`, TTY7 aktif lagi, timer/proses/socket/profil sementara bersih.
5. [x] Uji input dasar pada shell native Wayland: log menangkap pointer motion,
   hit-test ke shell, klik kiri dengan `hit_test=true`, `focus=true`,
   `target_matched=true`, serta keyboard event saat surface memiliki fokus.
   Cleanup mencatat `DRM session ended` tanpa `SessionLost`, dan timer
   memulihkan TTY7; service desktop tetap aktif.
6. [~] Tes launcher DRM-browser 09:10 dari TTY3 berjalan selama 120 detik:
   compositor memilih `HDMI-A-1`, sync Wayland berhasil, Chrome dan Slint
   berjalan, dan input keyboard/pointer diterima. Timeout berakhir normal;
   TTY7 aktif lagi serta seluruh child, socket, profil Chrome, dan timer
   dibersihkan. Perbaikan regex mengatasi `ENOENT` karena titik penutup pada log
   sebelumnya ikut dianggap bagian dari `wayland-1`. Bukti:
   launcher 120 detik dan
   compositor/browser.
   Gate tetap parsial: belum ada screenshot/observasi visual independen;
   warning DRM-master dan GDK seat, peringatan Vulkan, GCM `DEPRECATED_ENDPOINT`,
   serta Wayland `Broken pipe` Chrome saat compositor timeout masih perlu
   ditangani. Uji unduh meninggalkan `.com.google.Chrome.vpy4m3` (JPEG
   441x453, 23,219 bytes) sebagai file sementara sebelum timeout; unduhan final
   belum terbukti. Layanan portal GTK pada user bus memakai `DISPLAY=:0` TTY7,
   tetapi belum ada bukti Chrome meminta portal. Launcher hanya memaksa Ozone
   Wayland; tidak menambah konfigurasi atau workaround GTK untuk Chrome.
   Perlu validasi ulang file chooser/unduhan pada runtime.
   Pada uji pengguna berikutnya, YouTube dan audio berfungsi, tetapi dialog
   “Save image” tampil tanpa menuntaskan simpan dan dialog pemilihan project
   VS Code juga gagal. Pemeriksaan source menemukan workflow Flowork sendiri
   masih memanggil `zenity`; pemeriksaan sistem menemukan `gtk.portal` sebagai
   satu-satunya backend chooser dan tidak menemukan backend/konfigurasi portal
   Flowork. Chrome pada launcher tes berbagi session bus host yang portalnya
   terikat ke TTY7; VS Code diluncurkan dengan D-Bus session privat. Ini
   mengonfirmasi gap integrasi chooser dan session bus yang perlu diuji, bukan
   penyebab pasti tombol Save atau bukti portal mana yang dipakai. Perbaikan
   sebelumnya pada source Flowork mengganti pemilihan file workflow audio/
   gambar dengan browser Slint internal, filter ekstensi, validasi pilihan,
   dan aksi pilih/batal tanpa `zenity`; hasil tersebut tidak memperbaiki
   chooser Chrome/VS Code.
   Perubahan lokal terbaru menghilangkan `dbus-run-session` per-app agar app
   Wayland mewarisi user session bus host; ini menargetkan kegagalan mount FUSE
   portal dari bus privat, tetapi belum membuktikan portal atau OAuth pulih.
   Source compositor menerima move/resize dan aksi minimize/maximize lewat
   IPC/taskbar. Build Slint berhasil; 55 tes Slint dan 21 tes compositor dengan
   feature DRM lulus.
   Uji bounded Winit nested pada source terbaru berhasil: Alacritty
   dimaksimalkan, diminimalkan, dipulihkan, lalu dikembalikan ke ukuran awal
   lewat IPC; state IPC sesuai setelah tiap aksi, dan capture menghasilkan PNG
   valid 1280x720. Ini menguji jalur IPC/compositor, bukan klik fisik di tombol
   taskbar atau DRM/TTY3.
   Log TTY3 terbaru (10:24) menunjukkan klik saat popup terbuka dilaporkan
   `hit_popup=true` dan `target_matched=true`: event sampai ke popup surface,
   tetapi log tidak membuktikan aksi tombol Save berhasil. Chrome masih
   mencatat GDK seat assertion. Log ini tidak mencatat FUSE/portal failure,
   namun juga tidak membuktikan dialog Save atau GitHub OAuth berhasil.
   Perlu reproduksi spesifik untuk Save dan OAuth; jangan menandai gap portal
   selesai.
   GTK Calculator juga gagal karena antarmuka compositor yang dibutuhkan belum
   tersedia.
8. [~] Tes ulang browser dimulai 09:17 dengan batas 900 detik dan timer
   pemulihan 925 detik. User melaporkan browser hang, unduhan/dialog tetap tidak
   berfungsi, lalu komputer direstart sebelum timer 925 detik berakhir. Log juga
   mencatat assertion GDK seat pada Chrome saat startup dan jendela GTK
   `nm-connection-editor`; jendela GTK dimap sebagai `xdg_toplevel` lalu
   dihancurkan sekitar empat detik kemudian. Kegagalan `flowork-screenshot`
   pada surface berukuran nol juga berulang, tetapi tidak membuktikan penyebab
   hang Chrome. Dua file sementara `.com.google.Chrome.*` yang tertinggal adalah
   JPEG valid (441x453 dan 387x516): data gambar sempat ditulis, tetapi unduhan
   final tidak terbukti. Nemo 6.0.2 terpasang. Source review memastikan
   `PopupKeyboardGrab` Smithay menolak permintaan fokus root selama popup aktif
   dan memulihkan fokus root saat grab selesai; ini tidak membuktikan bug popup.
   Tidak ada perubahan pada aturan fokus. Compositor kini mencatat pembuatan/
   grab `xdg_popup` dan apakah target klik merupakan popup supaya jalur input
   bisa didiagnosis saat direproduksi. Penyebab klik belum dipastikan. Belum
   menjelaskan unduhan yang tidak difinalisasi; unduhan perlu diuji terpisah.
   Portal GTK host terikat ke `DISPLAY=:0`, tetapi tidak ada bukti Chrome
   memintanya; routing portal belum terverifikasi. Workaround GDK/GTK untuk
   Chrome dihapus agar jalur uji tidak menambah ketergantungan GTK. Launcher
   sebelumnya membatasi tes ke 150 detik, timer kembali paling lambat pada
   detik ke-175.
7. [~] Uji input pada backend Winit nested tanpa DRM takeover:
   klik dan wheel terbukti diterima klien Wayland; drag shell berhasil
   memindahkan surface sekitar 100x80 px. Source terbaru menerima permintaan
   move/resize dari toplevel aplikasi, tetapi drag/resize belum direproduksi
   ulang setelah perubahan. Uji ini bukan pengganti validasi input pada DRM/TTY3;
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
   menggeser surface 100x80 px. Kebijakan lama yang menolak move/resize app
   telah dihapus dari source; kontrol taskbar dan state compositor ditambahkan,
   tetapi belum diuji runtime. Percobaan Slint shell nyata menghasilkan error
   FUSE portal/warning GTK dan GDK critical; visual Slint bersih dan resize
   runtime belum terverifikasi.
   Penutupan paksa window X11 test pernah panic `BadDrawable`; shutdown lewat
   IPC `logout` bersih. Lihat bukti dan status rinci pada
   [inventaris interaksi](./X11_GTK_INVENTORY.md#interaksi-tty3-status-uji-campuran)
   serta log berseri di [README TTY3](./README.md).

Status hasil rinci ada pada
log DRM TTY3 dan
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
- Nested OpenGL 1280x720 kini memverifikasi skala fit dan header terlihat.
  Header sebelumnya tertutup oleh MainWindow yang dimapping sesudahnya; compositor
  kini menjaga header di atas jendela yang baru dipetakan/difokuskan. Tombol
  screenshot shell menghasilkan PNG utuh dan menampilkan preview lampiran lokal.
  Pengiriman pesan belum dijalankan.
- Capture nested kini menulis ke file sementara lalu memublikasikan PNG dengan
  rename atomik. Uji awal menemukan file 33-byte yang hanya berisi header PNG;
  setelah perbaikan, file UI 1280x720 lolos validasi CRC semua chunk dan
  dekompresi payload. Compositor lulus `cargo fmt --check`, 18 tes, dan build.
- Bukti runtime baru:
  tampilan skala/header,
  tampilan setelah lampiran,
  log runtime.
- PoC Slint/WGPU telah diuji di salinan terisolasi. Rust stable 1.100.1 berhasil
  melakukan `cargo check` locked pada shell aktual; WGPU `cargo check` dan
  `cargo build` juga lulus pada salinan terisolasi dengan fitur
  `renderer-femtovg-wgpu` + `unstable-wgpu-30`. PATH shell masih memilih Rust
  1.75, jadi uji memakai executable stable dan override environment lokal.
  Tidak ada fitur WGPU yang diaktifkan pada manifest produksi.
- Bukti visual WGPU nested 1280x720 disimpan di
  nested-wgpu-poc-20261215-0758.png.
  Runtime tanpa capture bertahan >20 detik dan logout IPC bersih. Sebelum
  perbaikan, capture menghasilkan PNG lalu menyebabkan EGL `BAD_SURFACE`/
  `BAD_ALLOC`. Setelah pemetaan PBO dipindah ke sesudah swap, capture WGPU dan
  OpenGL menghasilkan PNG 1280x720, compositor bertahan tanpa error EGL, dan
  logout IPC bersih. Log lama:
  WGPU capture,
  WGPU tanpa capture,
  OpenGL stabil, dan
  OpenGL capture sebelum perbaikan.
  Regresi setelah perbaikan:
  WGPU capture /
  PNG dan
  OpenGL capture /
  PNG.
- Jalur `xprop` menu header dan `wmctrl` window tracker sudah diganti IPC
  Smithay; runtime nested tidak lagi mencetak error `xprop`.
- Tombol menu jaringan shell tidak lagi meluncurkan `nm-connection-editor`;
  header Slint membaca dan mengendalikan radio Wi-Fi lewat `nmcli`, serta
  menampilkan error kontrol secara eksplisit. Parser radio diuji dan shell
  lulus 56 tes serta build tanpa warning/error. Ini belum menggantikan
  pengelolaan profil, scan/connect/disconnect, password, captive portal,
  Ethernet, atau applet GTK host; interaksi runtime belum diuji.
- Sesudah tes TTY3 10:24 diketahui memakai release lama, kedua binary release
  dibangun ulang dari source terkini dengan Rust stable dan `--locked`.
  Compositor `--help` mengonfirmasi `Compiled DRM backend: enabled`; tes
  compositor lulus 19/19 default dan 21/21 dengan fitur DRM, shell lulus
  56/56, serta formatting dan `git diff --check` bersih. Rebuild belum diuji
  runtime TTY3: scanout visual, teks widget, Save Chrome, OAuth VS Code,
  portal, dan kontrol taskbar masih blocker terpisah. Tidak ada DRM takeover.
- Uji Winit nested 10:41 pada release terbaru membuktikan IPC focus/maximize/
  restore/minimize dan PNG capture 1280x720 dengan CRC valid; logout membersihkan
  proses/socket. Klik taskbar tidak dianggap lulus. Runtime mencatat GDK seat,
  warning Vulkan Ozone Wayland, dan error GCM `DEPRECATED_ENDPOINT`; belum
  didiagnosis. Shell eksekusi tidak memiliki TTY, TTY7 aktif dan TTY3 login
  berstatus online tetapi nonaktif. Launcher resmi menolak stdin non-TTY,
  sehingga pengujian DRM/TTY3 tidak dijalankan dari luar TTY3.
- XWayland sekarang opt-in melalui `FLOWORK_ENABLE_XWAYLAND=1`; default
  compositor tidak mencoba spawn XWayland. Tes source compositor lulus 19/19
  pada konfigurasi default dan 21/21 dengan fitur DRM, termasuk validasi bahwa
  hanya nilai persis `1` yang mengaktifkan compatibility; formatting dan
  `git diff --check` juga lulus. Bukti:
  log default /
  log DRM-feature. Runtime X11
  opt-in dan daftar aplikasi/owner yang diizinkan masih belum divalidasi.
- Launcher native-only mengunci GTK client ke Wayland dan tidak meneruskan
  `DISPLAY`; pasangan X11 hanya dibuka bila private XWayland display disediakan.
  Unit test memastikan kedua mode tersebut. Shell lulus 53/53 unit tests dan
  `cargo build --locked` tanpa warning/error; bukti:
  log test shell /
  log build shell. Ini bukan
  runtime end-to-end atas aplikasi GTK, jadi warning GTK/GDK di runtime lama
  belum dianggap terselesaikan.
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
- Percobaan tambahan 08:53 gagal sebelum desktop tampil karena binary release
  compositor tidak memiliki fitur DRM (`The DRM backend is not enabled`).
  Recovery timer memulihkan TTY7 dan compositor/shell/browser tidak dijalankan.
  Binary telah dibangun ulang dengan DRM dan launcher kini menolak build tanpa
  fitur itu sebelum konfirmasi; bukti:
  log gagal,
  build DRM, dan
  pemeriksaan capability.
  Scanout visual tetap belum diverifikasi; ulangi launcher dari login TTY3.
- Langkah aman berikutnya: uji alur send hanya setelah ada izin yang sesuai;
  lanjutkan file attach, voice, clipboard/portal/IME, dan input/komposisi multi-
  window. Capture WGPU/OpenGL sebelumnya sudah menghasilkan PNG, namun input
  klien WGPU serta scanout/Chrome dan input DRM/TTY3 tetap blocker terpisah.
  Validasi XWayland/GTK hanya secara opt-in dengan klien yang tercatat dalam
  inventaris. Jangan aktifkan WGPU produksi, canary, atau cutover sebelum gate
  prasyarat lulus.
- Catat tiap perubahan dan hasilnya di folder `Downloads/tty3`; jangan menandai
  gate lulus tanpa bukti yang bisa diulang.
- Launcher TTY3 kini meminta browser menutup grup prosesnya delapan detik
  sebelum compositor timeout dan tetap membersihkan grup ketika proses
  launcher sudah keluar. Regresi Python untuk child yang bertahan setelah
  launcher exit lulus. Tes TTY3 18.000 detik
  (`drm-browser-20261215-110238-69623.log`) masih aktif saat inspeksi dan tidak
  menggunakan perubahan launcher yang baru; validasi runtime berikutnya masih
  terbuka. Jangan memulai DRM takeover lain tanpa izin eksplisit.
- Tombol kamera header Slint tidak lagi menjalankan utility screenshot GTK.
  Tombol meminta full-output PNG melalui Smithay IPC, mempublikasikan file di
  `~/Pictures/Screenshots`, dan menampilkan status berhasil/gagal. Tes IPC
  simulasi memverifikasi signature PNG, file disalin dan sumber sementara
  dihapus; 57 tes Slint dan `cargo fmt --check` lulus. Runtime TTY3 belum
  diuji: compositor yang sedang aktif meluncurkan binary lama dan dibiarkan
  tanpa gangguan. Pemilihan area dan clipboard native masih blocker.

### Patch selesai pada iterasi terakhir (gate runtime tetap terbuka)

- [x] Cleanup launcher browser: grup child dihentikan sebelum timeout meski
  launcher browser sudah keluar; regresi Python lulus. Tes TTY3 18.000 detik
  yang aktif tidak memakai launcher baru, jadi validasi runtime perubahan ini
  masih terbuka.
- [x] Tombol kamera header beralih dari utility screenshot GTK ke capture
  full-output lewat IPC Smithay. Tes IPC memvalidasi signature PNG, publikasi
  file, dan cleanup. `cargo fmt --check`, 57 tes Slint, dan build shell lulus.
  Capture runtime dari binary baru belum diverifikasi; seleksi area dan
  clipboard native belum diimplementasikan.
- [x] Pemilih File Manager yang dibuka dari Chat kini diprioritaskan saat
  Escape ditekan agar tertutup tanpa menutup Chat lebih dulu. Menutup Chat
  saat pemilih lampiran terbuka juga menutup File Manager. Validasi runtime UI
  untuk perubahan ini masih perlu dilakukan di sesi nested yang aman; tes DRM
  yang sedang berlangsung tidak disentuh.
- [x] Klik ulang tombol lampiran di Chat sekarang menutup pemilih File Manager
  dan membersihkan kedua state visibility, sebagai jalur tutup langsung bila
  tombol close pada overlay tidak dapat dijangkau. `cargo fmt --check`,
  57 tes Slint, `cargo build --release --locked`, dan `git diff --check` lulus.
  Proses shell DRM yang sedang aktif masih memegang image lama (inode dan
  waktu build berbeda); binary release di disk sudah diperbarui, tetapi proses
  aktif tidak direstart agar tes lima jam tidak terganggu. Perilaku baru perlu
  divalidasi pada sesi nested berikutnya.
- [x] Jalur implementasi capture DRM: penyebab request IPC tidak pernah
  menghasilkan PNG adalah konsumen `pending_screenshot` hanya ada di frame loop
  Winit. DRM kini memaksa repaint lewat reset swapchain, membaca balik buffer
  DMA-BUF primary plane yang terkomposisi setelah sinkronisasi renderer, lalu
  memakai publikasi PNG atomik yang sama. Tes DRM-feature 21/21, formatting,
  release build `--features drm`, dan `git diff --check` lulus.
- [ ] Validasi runtime capture visual DRM tetap terbuka: sesi TTY3 lima jam
  aktif masih menjalankan binary compositor lama. Jangan restart atau
  mengganggunya; uji permintaan capture end-to-end di sesi DRM berikutnya yang
  aman dan terotorisasi. `grim` tidak tersedia karena compositor belum
  mengiklankan `wlr-screencopy-unstable-v1`; pembacaan `/dev/fb0` menampilkan
  teks console/log TTY3, bukan scanout desktop, sehingga bukan bukti screenshot
  visual. PNG DRM `~/Pictures/Screenshots/chrome_drm_captured.png` (2560x1080,
  dibuat 11:36) juga diperiksa dan seluruh frame hitam, jadi capture tersebut
  gagal secara visual. PID compositor masih 69759 (dimulai 11:03) dan shell
  69772; executable yang sedang dipakai berbeda dari binary release di disk.
  Binary DRM terbaru selesai dibangun 11:48 dan `--help` mengonfirmasi DRM
  aktif; launcher TTY3 sudah menunjuk langsung ke binary release tersebut.
  Pada pemeriksaan 11:50, tes lima jam baru berjalan sekitar 48 menit, sehingga
  proses aktif tidak direstart dan timer recovery tidak direset. Tetap jangan
  klaim tampilan File Manager sudah diverifikasi.
- [x] Perbaikan jalur buka browser dari search: hasil `Web Browser` ternyata
  menjalankan wrapper XFCE `exo-open --launch WebBrowser`, yang gagal di sesi
  Smithay. Shell sekarang menyelesaikan shortcut itu ke default HTTP/HTTPS
  desktop entry lalu menjalankan browser langsung. Chromium nested kembali
  mendapat `--user-data-dir` privat sehingga tidak mengalihkan permintaan ke
  instance host. Tes launcher terarah, seluruh 59 tes shell, `cargo fmt
  --check`, build release `--locked`, dan `git diff --check` lulus. Resolver
  handler HTTPS lokal terdeteksi sebagai `google-chrome.desktop`.
- [ ] Validasi klik search → window browser di desktop TTY3 masih terbuka:
  proses shell aktif memakai binary release lama. Binary terbaru perlu
  dipasang pada sesi nested/DRM berikutnya yang aman; jangan restart tes DRM
  lima jam sekarang. Pemeriksaan 11:52 menunjukkan proses shell PID 69772
  memakai executable bertimestamp 10:39, sedangkan release shell terbaru
  bertimestamp 11:40. IPC compositor PID 69759 hanya menampilkan VS Code;
  proses Chrome yang terlihat adalah instance host (`--ozone-platform=x11`),
  bukan window Wayland pada desktop Flowork. Resolver shortcut dan Chromium
  Wayland lulus 11 tes launcher, formatting dan build release; kegagalan pada
  sesi aktif berasal dari shell lama yang belum menjalankan perubahan tersebut.
- [x] Fokus shortcut internal File Manager: saat properti
  `file-browser-open` menjadi aktif, fokus diarahkan ke scope keyboard panel.
  Catatan: ini hanya mengatur clipboard internal File Manager, bukan penyebab
  paste clipboard sistem Chrome → chat yang dilaporkan kemudian. Tes shell dan
  build lulus; interaksi langsung TTY3 masih menunggu sesi aman.
- [x] Perbaikan akar masalah paste teks antar-aplikasi: Slint memakai
  `wl_data_device` pada koneksi Wayland, tetapi compositor belum mengiklankan
  global data-device dan belum mengirim clipboard offer saat fokus keyboard
  berganti. Smithay kini menginisialisasi `DataDeviceState`, mendelegasikan
  protokolnya, dan memperbarui selection focus untuk klien yang difokuskan.
  Tes compositor default 19/19 dan DRM 21/21, formatting, build release DRM,
  serta `git diff --check` lulus.
- [ ] Validasi paste teks Chrome Wayland → input chat dan copy/paste balik
  masih terbuka karena compositor aktif memakai binary lama. Jangan restart
  tes DRM berjalan; verifikasi end-to-end di sesi nested/DRM berikutnya yang
  aman. XWayland `send_selection`, primary selection, dan DnD tetap belum
  diimplementasikan.
