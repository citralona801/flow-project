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
| Source shell/compositor | Winit nested kini merupakan feature `nested-winit`; build DRM `--no-default-features --features drm` menghilangkan `winit`, `x11-dl`, dan `x11rb`. Slint Wayland + `renderer-wgpu` memakai clipboard `smithay-clipboard` dan tidak menarik `arboard`/`x11rb`; feature X11 eksplisit tetap mengaktifkan compatibility tersebut. XWayland tetap opt-in. Launcher memakai Wayland dan hanya memberi GDK/X11 display saat private XWayland tersedia. Window tracker/header memakai IPC privat tanpa fallback `wmctrl`/`xprop`. | Pertahankan build DRM tanpa default features dan verifikasi clipboard runtime. Aplikasi host dan sisa compatibility tetap harus dimigrasikan. |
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
   - [x] Tambahkan fitur Cargo opt-in `renderer-wgpu` pada checkout
     `Downloads/DESKTOP-AGENT`; fitur mengaktifkan Slint
     `renderer-femtovg-wgpu` + `unstable-wgpu-30`, sementara `default = []`
     mempertahankan renderer default. `cargo check --locked` default dan dengan
     `--features renderer-wgpu`, serta `cargo build --locked
     --features renderer-wgpu` lulus; dependency tree menunjukkan `wgpu 30.0.2`.
     Tes default lulus 61/61, formatting dan `git diff --check` bersih, tanpa
     warning/error. Log:
     [migration-step-01-wgpu-opt-in-20261215.log](../tty3-evidence/migration-step-01-wgpu-opt-in-20261215.log).
     [x] Slint default features kini dinonaktifkan dan dipilih eksplisit:
     backend Winit Wayland saja, dengan renderer FemtoVG/software,
     accessibility, compatibility API, dan system tray tetap dipertahankan.
     `cargo tree` mengonfirmasi fitur backend X11 Slint dan `x11-dl` tidak
     aktif/tertarik; `x11rb` masih transitif melalui dependency Linux `arboard`
     Slint dan perlu ditinjau sebelum klaim penghapusan dependency X11 penuh.
     `cargo test --locked` lulus 61/61, `cargo build --locked
     --features renderer-wgpu`, `cargo fmt --check`, dan `git diff --check`
     berhasil. Tidak ada sesi/runtime yang diganti atau direstart.
     Runtime smoke test pada checkout aktual memakai
     `SLINT_BACKEND=winit-femtovg-wgpu` dan socket Wayland TTY3 yang sudah ada.
     Proses bertahan sampai batas 12 detik dan dihentikan oleh timeout; tidak
     ada output stdout/stderr. `HOME` dan `XDG_CONFIG_HOME` diarahkan ke lokasi
     sementara terisolasi, lalu file sementara dibersihkan. Ini membuktikan
     proses bertahan, bukan tampilan visual, respons event loop, atau pemilihan
     backend yang diverifikasi independen. Tidak ada DRM takeover atau sentuhan
     TTY7.
     Input, presentasi, multi-window, dan scanout tetap blocker sebelum
     renderer dijadikan default/cutover. Bukti:
     [migration-step-02-wgpu-wayland-smoke-20261215.log](../tty3-evidence/migration-step-02-wgpu-wayland-smoke-20261215.log).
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
5. [~] Compositor native-Wayland-only secara default; XWayland hanya tersedia
   bila binary dibangun dengan feature `xwayland-compat` dan dijalankan dengan
   `FLOWORK_ENABLE_XWAYLAND=1`. Build default tidak mengompilasi integrasi
   XWayland Smithay.
   Launcher shell sekarang hanya memberi `GDK_BACKEND=wayland,x11` dan `DISPLAY`
   ketika private XWayland display tersedia; pada native-only, GTK client
   dipaksa memakai `GDK_BACKEND=wayland`.
   `nested-winit` kini merupakan fitur terpisah yang aktif untuk build
   development, tetapi dikecualikan dari target DRM dengan
   `--no-default-features`. Slint memisahkan `arboard` ke feature X11 eksplisit;
   build Wayland target tidak menarik graph X11. Startup compatibility belum
   diuji dengan klien X11; inventaris aplikasi pemakai/owner dan uji per
   aplikasi masih terbuka.
   Jangan jadikan panel/shell Flowork legacy sebagai fallback.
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
   persisten khusus TTY3, log, dan cleanup. Profil berada di
   `~/.local/share/flowork/tty3-chrome-profile`, terpisah dari profil desktop TTY7;
   launcher memintanya memulihkan sesi Chrome dan tidak menghapus data profil
   saat cleanup. Tes unit dan syntax check lulus, tetapi pemulihan sesi dan
   penyimpanan data pada timeout belum diuji runtime. Perbaiki pemeriksaan permission `/dev/tty3`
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
   completed`, TTY7 aktif lagi, timer/proses/socket/profil sementara bersih pada
   versi launcher yang diuji saat itu. Launcher terbaru mempertahankan profil
   Chrome khusus TTY3.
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
   chooser Chrome/VS Code. Workflow 4K Render juga kini memakai picker Slint
   internal: multi-select gambar, pilih audio, pilih folder output, lalu
   renderer CLI membuat nama MP4 unik. Build/unit test lulus, tetapi render
   runtime dan hasil file belum diuji. Migrasi picker ini tidak memperbaiki
   chooser Chrome/VS Code atau backend portal third-party.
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
- Status runtime yang diverifikasi ulang pukul 13:02: session kerja aktif ada di
  TTY3; session TTY7 `online` tetapi `Active=no` dan Xorg masih hidup di sana.
  Jangan menyebutnya fallback otomatis dan jangan menyentuh TTY7.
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
  Renderer WGPU belum menjadi default; hanya jalur feature opt-in yang kini
  tersedia.
- Langkah migrasi pertama menambahkan feature build Slint WGPU opt-in pada
  `core/engine/flowork-slint-preview/Cargo.toml`; renderer default tidak
  berubah. `cargo check --locked` default dan `cargo check`/`cargo build
  --locked` dengan `--features renderer-wgpu` lulus, dependency tree
  mengonfirmasi `wgpu 30.0.2`, dan 61 tes default lulus. Belum ada runtime
  atau DRM test. Log:
  [hasil validasi step 1](../tty3-evidence/migration-step-01-wgpu-opt-in-20261215.log).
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
- XWayland kini membutuhkan dua opt-in: Cargo feature `xwayland-compat` saat
  build dan `FLOWORK_ENABLE_XWAYLAND=1` saat runtime. Validasi terbaru:
  default 16/16 tes, compatibility 19/19 tes, serta `cargo check` DRM dengan
  dan tanpa compatibility berhasil. Graph default tidak mengaktifkan
  `smithay/xwayland`, tetapi `x11rb` masih masuk lewat `winit` X11. Runtime
  X11 opt-in dan daftar aplikasi/owner yang diizinkan belum divalidasi.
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
- Audit ulang dependency graph working tree aktif pada 2026-12-15 menemukan
  ketidaksesuaian dengan klaim QC lama: build compositor awalnya tetap memuat
  `winit` lewat feature Smithay `backend_winit`, yang membawa `x11-dl` dan
  `x11rb`; Slint Linux Wayland + WGPU memuat `arboard` → `x11rb`.
  Winit sekarang dipisahkan ke feature `nested-winit`; validasi baru
  mengonfirmasi graph DRM-only tanpa Winit/X11 dan tes DRM-only 18/18 lulus.
  Update berikutnya menutup dependency X11 transitif pada graph Slint Wayland
  melalui patch backend lokal; graph yang sudah diverifikasi kini bebas
  `arboard`/`x11rb`/`x11-dl`. Jangan menyebut semua target bebas X11 karena
  nested development, feature X11 eksplisit, dan XWayland compatibility tetap
  tersedia di scope yang dibatasi; lihat inventory untuk status per-jalur.
- Tombol kamera header Slint tidak lagi menjalankan utility screenshot GTK.
  Tombol meminta full-output PNG melalui Smithay IPC, mempublikasikan file di
  `~/Pictures/Screenshots`, dan menampilkan status berhasil/gagal. Tes IPC
  simulasi memverifikasi signature PNG, file disalin dan sumber sementara
  dihapus; 57 tes Slint dan `cargo fmt --check` lulus. Runtime TTY3 belum
  diuji: compositor yang sedang aktif meluncurkan binary lama dan dibiarkan
  tanpa gangguan. Pemilihan area dan clipboard native masih blocker.

### Patch selesai pada iterasi terakhir (gate runtime tetap terbuka)

- [x] Persistensikan data Chrome pada launcher TTY3: profil sementara di
  `XDG_RUNTIME_DIR` diganti dengan profil user khusus
  `~/.local/share/flowork/tty3-chrome-profile`; cleanup tidak menghapusnya dan
  perintah Chrome meminta pemulihan sesi sebelumnya. Tiga tes regresi mencakup
  lokasi, pelestarian data lama, dan argumen restore; total 4/4 tes launcher
  serta `py_compile` lulus. Belum menjalankan Chrome/DRM untuk membuktikan
  pemulihan tab saat runtime, dan jendela tetap akan tertutup saat compositor
  logout/timeout. TTY7 tidak disentuh.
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
  masih terbuka. Jangan restart compositor atau tes DRM yang sedang berjalan;
  verifikasi end-to-end hanya di sesi nested/TTY3 yang aman. XWayland
  `send_selection`, primary selection, dan DnD tetap belum diimplementasikan.

## Progres bertahap — 2026-12-15

- Clipboard keluar dari shell kini hanya memakai `wl-copy`: pemilihan
  `xclip`/`xsel` dan fallback X11 dihapus. Penyalinan snippet dan path
  melaporkan kegagalan secara eksplisit; clipboard internal Copy/Cut File
  Manager tetap terpisah. Tes regresi mencakup pengiriman teks dan perintah
  yang hilang.
- Verifikasi source: `cargo test --locked` pada
  `flowork-slint-preview` lulus 61/61, `cargo build --locked` berhasil,
  `cargo fmt --check` dan `git diff --check` bersih. Ini bukan uji compositor
  atau uji clipboard lintas-aplikasi.
- Tidak ada DRM takeover dan tidak ada perubahan sesi TTY7. Sesi alat ini
  tidak terhubung ke login shell TTY3; prosedur launcher DRM juga mengaktifkan
  kembali TTY7 saat pemulihan, sehingga tes itu tidak dijalankan di bawah
  batas “jangan sentuh TTY7”. Validasi visual DRM dan clipboard runtime tetap
  blocker; Gate 2 tidak berubah status.
- Slint kini membangun backend Winit Wayland tanpa fitur backend X11; `x11-dl`
  hilang dari graph, tetapi `x11rb` tetap transitif melalui `arboard`. Validasi
  61 tes, build WGPU opt-in, formatting, dan diff check lulus. Proses DRM
  bounded yang telah berjalan sejak 12:47 pada TTY3 masih aktif ketika dicek
  13:27; proses/binary tidak disentuh. Log masih mencatat error Chromium terkait
  Vulkan Wayland, sehingga stabilitas fungsi browser dan visual scanout belum
  dinyatakan lulus. Bukti dependency dan build:
  [migration-step-03-slint-wayland-backend-20261215.log](../tty3-evidence/migration-step-03-slint-wayland-backend-20261215.log).
- Pengecekan ulang pada 13:33 menunjukkan tes bounded TTY3 masih berjalan
  dengan compositor dan Slint release yang dimulai 12:47, tanpa `SessionLost`.
  Log menerima input pointer, tetapi masih mencatat error Chromium Wayland
  terkait Vulkan dan belum ada validasi visual independen. Jangan menghentikan
  proses yang sedang berjalan; hasil ini bukan uji terhadap backend Slint
  Wayland-only yang baru dibangun.
- **Selesai — gate build XWayland compositor:** Smithay `xwayland` dikeluarkan
  dari fitur dependency default; integrasi source, state, dan handler XWayland
  sekarang hanya dibangun dengan feature `xwayland-compat`. Runtime tetap perlu
  `FLOWORK_ENABLE_XWAYLAND=1`. Tes 16/16 default, 19/19 compatibility; DRM
  check lulus pada kedua kombinasi. `x11-dl` dan `x11rb` masih transitif melalui
  Smithay `backend_winit` → Winit X11, sedangkan Slint masih punya `x11rb` via
  `arboard`; ini belum berarti dependency X11 bersih.
  Tidak ada compositor/desktop yang dijalankan ulang dan TTY7 tidak disentuh.
  Bukti: [migration-step-04-compositor-xwayland-build-gate-20261215.log](../tty3-evidence/migration-step-04-compositor-xwayland-build-gate-20261215.log).
- **Selesai — pisahkan Winit/X11 dari build target DRM:** fitur `nested-winit`
  menjaga backend nested tetap tersedia untuk development, sedangkan
  `--no-default-features --features drm` membangun compositor DRM tanpa
  `winit`, `x11rb`, atau `x11-dl`. Default tests 16/16, DRM-only tests 18/18,
  DRM-only `cargo check`, formatting, dan diff check lulus tanpa warning.
  Tidak ada compositor/runtime yang dijalankan ulang; TTY3 dan TTY7 tidak
  disentuh. Ini hanya membuktikan graph compositor DRM; pada checkpoint
  milestone ini Slint masih memiliki `x11rb` via `arboard` (sudah dihapus dari
  graph Wayland oleh follow-up patch vendor), dan sesi/GTK legacy belum
  dimigrasikan.
  Bukti: [migration-step-05-compositor-drm-no-winit-20261215.log](../tty3-evidence/migration-step-05-compositor-drm-no-winit-20261215.log).
- **Selesai — verifikasi batas XWayland compatibility:** kombinasi
  `--no-default-features --features drm,xwayland-compat` lulus 21/21 tes dan
  `cargo check`; dependency graph tidak memuat `winit` atau `x11-dl`, tetapi
  memuat `x11rb` karena kompatibilitas XWayland yang dipilih eksplisit.
  README compositor kini mencatat kombinasi build ini dan native-only DRM
  command secara terpisah. Validasi build saja; XWayland tidak dijalankan dan
  tidak ada runtime/TTY yang disentuh. Bukti:
  [migration-step-06-drm-xwayland-compat-20261215.log](../tty3-evidence/migration-step-06-drm-xwayland-compat-20261215.log).
- **Chromium Wayland/Vulkan masih blocker diagnosis:** launcher memang mengirim
  `--ozone-platform=wayland` dan `--disable-vulkan`, tetapi log sesi aktif
  tetap mencatat warning “not compatible with Vulkan”. Bukti belum menunjukkan
  warning itu fatal atau flag diabaikan; tidak ditambahkan workaround spekulatif.
  Sesi DRM TTY3 tetap berjalan dan tidak disentuh.
- **QC screenshot TTY3 terbaru, 2026-12-15 12:47 WIB:** proses DRM PID 29073
  menyimpan screenshot yang valid sebagai PNG 2560x1080 dan berisi UI Spatial,
  tetapi teks antarmuka Slint tampak terbalik 180°. Log mencatat compositor
  tidak mendapat DRM master; karena itu file capture belum membuktikan scanout
  fisik. Tidak ditemukan `EGL_BAD_SURFACE` atau `EGL_BAD_ALLOC` pada log ini.
  Jangan ubah transformasi secara spekulatif atau hentikan sesi aktif; pisahkan
  masalah orientasi render dari jalur readback dan verifikasi scanout pada sesi
  yang aman. Bukti: [drm-browser-20261215-124706-6941.log](../tty3-evidence/drm-browser-20261215-124706-6941.log)
  dan `/home/mrflow/Pictures/Screenshots/flowork-screenshot-29073-1797313808263.png`.
  QC source `flowork-slint-preview`: `cargo test --locked` 61/61 lulus,
  `cargo fmt --check` lulus dengan stable Rust. Tes IPC PNG dan submit
  attachment teruji terpisah; tombol chat → preview/lampiran → send belum
  dibuktikan end-to-end.
- **Pemeriksaan HUD:** `flowork-stage status` menghasilkan `Stage not running`,
  dan tidak ada proses `stage_hud.py`; namun launcher `/usr/local/bin/flowork-stage`
  serta HUD GTK3-nya masih terpasang dan trigger automation masih mewajibkan
  Flowork Stage untuk browser terisolasi. Ini bukan HUD tema Spatial yang
  dipensiunkan. `flowork-digital-clock-hud` juga inactive/disabled, dengan
  entri autostart hidden/disabled. Jangan menghapus Stage GTK sebelum browser
  automation punya pengganti dan acceptance test.
- **Selesai — graph dependency Slint Wayland Linux tanpa X11:** pada backup
  `6444e460`, feature Wayland `i-slint-backend-winit` masih mengaktifkan
  `arboard` walau display handle Wayland memakai `smithay-clipboard`. Source
  Slint 1.19.1 kini dipatch lokal pada vendor agar `arboard` hanya aktif saat
  feature X11 dipilih; clipboard Wayland tidak berubah dan tidak ada fallback
  X11 yang ditambahkan. `cargo tree --target x86_64-unknown-linux-gnu -e
  normal,build` mengonfirmasi graph default tidak berisi `arboard`, `x11rb`,
  atau `x11rb-protocol`. `cargo check --locked` default, dengan
  `slint/backend-winit-x11`, dan dengan `renderer-wgpu` lulus; 60/60 tes selain
  satu tes baseline lulus. Tes penuh gagal pada
  `desktop_workflows_map_to_the_legacy_theme_tools` karena helper
  `flowork-render-4k-studio` tidak ada dalam commit backup (yang tersedia hanya
  `flowork-render-4k`); kegagalan ini tidak diubah atau disamarkan. Clipboard
  antar-klien belum diuji runtime. Proses DRM TTY3 PID 29073 tetap berjalan dan
  tidak disentuh. Perubahan dipush fast-forward hanya ke backup
  `citralona801/flow-project`; remote SHA diverifikasi
  `666d3cdeb1cc3320ce088b7a2fe5c5bf048f5829`. Bukti:
  [migration-step-07-slint-wayland-no-x11rb-20261215.log](../tty3-evidence/migration-step-07-slint-wayland-no-x11rb-20261215.log).
- **Selesai — koreksi asumsi tes workflow 4K tanpa fallback GTK:** tes step 07
  mengasumsikan launcher `flowork-render-4k-studio` selalu ada, padahal file itu
  tidak termasuk backup step 07. Tes kini memverifikasi pemakaian binary/source
  bila tersedia dan memastikan error eksplisit bila tidak ada; implementasi
  runtime tidak diubah dan UI GTK belum dianggap termigrasi. QC stabil:
  `cargo test --locked` 62/62, `cargo fmt --check`, dan `git diff --check`
  lulus. Migrasi workflow 4K tetap blocker terbuka hingga UI native dapat
  memilih banyak gambar, audio, dan lokasi output. Bukti:
  [migration-step-08-slint-4k-workflow-gate-20261215.log](../tty3-evidence/migration-step-08-slint-4k-workflow-gate-20261215.log).
  Commit `7b4b63fe7ac04784dfcea31345c5c7a3f742d59a` kini termasuk rangkaian
  fast-forward yang terverifikasi pada backup `citralona801/flow-project`.
- **Selesai — port workflow 4K ke picker Slint native:** menu workflow 4K
  menjalankan tiga tahap tanpa wrapper Zenity/GTK: multi-select input gambar,
  pemilihan satu file audio, lalu pemilihan folder output; renderer Python
  dipanggil langsung dengan daftar gambar/audio/output MP4 unik. Pilihan media
  divalidasi sebelum renderer dijalankan, dan status/error dikirim ke UI Slint.
  Renderer diuji end-to-end dengan dua gambar + audio sintetis menggunakan
  opsi default workflow; MP4 valid 3840x2160 dengan audio. Uji awal menemukan
  bug `asplit` tak terpakai ketika visualizer `none`, lalu diperbaiki pada
  graph; progress percentage juga kini ter-clamp agar tidak negatif. Tiga tes
  Python regresi, 64/64 tes Rust, WGPU `cargo check`, format, dan diff check
  lulus. Interaksi klik UI picker belum diuji; verifikasi itu masih terbuka.
  TTY3 compositor aktif tidak direstart.
- **Selesai — hapus dependency X11 dari backend Slint Wayland:** vendored
  `i-slint-backend-winit` 1.19.1 mempertahankan clipboard `smithay-clipboard`
  sebagai jalur Wayland dan membatasi `arboard` ke feature X11 eksplisit.
  Graph Linux Wayland + WGPU tidak memuat `arboard`, `x11rb`, atau `x11-dl`;
  feature X11 compatibility eksplisit tetap lolos `cargo check`. Slint tests
  61/61, WGPU check, format, dan diff check lulus. Clipboard runtime lintas
  aplikasi masih harus diuji; tidak ada runtime/TTY yang disentuh.
- **Selesai — batas build DRM compositor diperjelas:** Smithay Winit hanya
  tersedia melalui feature `nested-winit`; build target DRM memakai
  `--no-default-features --features drm`, sementara XWayland tetap opt-in.
  Validasi kini lengkap: default 16/16, DRM-only 18/18, dan default/nested
  dengan `drm,xwayland-compat` 21/21; formatting juga lulus. Tidak menjalankan
  compositor atau mengganti binary runtime.
  Bukti: [migration-step-09-native-4k-slint-20261215.log](../tty3-evidence/migration-step-09-native-4k-slint-20261215.log).
  Commit `b71a6946b320ed3b4a81e4748b1e3a06063f9793` dan perbaikan berikutnya
  `39974f2ae16691642927afd457f905eda2d72ac5` serta `d73f5859b7686ba31f616f7450086aa583e02bbd`
  telah dipush fast-forward ke backup; SHA remote diverifikasi cocok.
  Binary release WGPU dari commit tersebut juga telah disiapkan secara atomik
  pada target shell launcher tes TTY3. SHA binary:
  `7d7f6ea6227a16bcacb7027bf301e7caa5f8d6e3db102a30ebb8e5d17377d4e5`;
  binary lama disimpan sebagai `flowork-slint-preview.pre-step09` untuk rollback.
  Proses aktif tetap memakai executable lama; interaksi UI belum diuji dan
  menunggu restart/tes baru oleh pengguna.
- **Selesai — QC render 4K menemukan dan memperbaiki bug filtergraph:** render
  sintetis pertama (`visualizer=none`) mereproduksi FFmpeg `asplit has an
  unconnected output`. Renderer kini hanya membagi audio ketika visualizer
  memerlukan stream kedua. Progress juga diklem di 0–99.9% sebelum final 100%
  agar timestamp awal negatif tidak menghasilkan progress negatif. 3 tes
  Python regresi lulus. Render ulang dua gambar + WAV memakai konfigurasi
  default workflow selesai lewat `h264_nvenc`; `ffprobe` membuktikan stream
  video 3840x2160 dan audio, durasi 0.32 detik. File fixture/output sementara
  dibersihkan. Interaksi picker langsung di UI Slint masih perlu diuji di
  sesi nested Wayland. Commit renderer
  `d73f5859b7686ba31f616f7450086aa583e02bbd` sudah dipush dan SHA remote
  diverifikasi.
  Bukti: [migration-step-09-native-4k-slint-20261215.log](../tty3-evidence/migration-step-09-native-4k-slint-20261215.log).
