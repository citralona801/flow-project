# Inventaris X11 dan GTK Flowork

Hasil audit tiga lingkup: source desktop Spatial/Smithay, konfigurasi OS Flowork,
dan runtime host. Audit ini read-only; tidak ada service/konfigurasi desktop yang
diubah selama pengumpulan bukti.

## Ringkasan runtime host

| Lapisan | Kondisi yang diaudit | Bukti / implikasi |
|---|---|---|
| Display manager | **Aktif: LightDM** | `/usr/lib/systemd/system/lightdm.service`; `/etc/X11/default-display-manager` menunjuk `/usr/sbin/lightdm`. |
| Login/session | **Aktif: X11, desktop `flowork`, display `:0`, VT7** | Logind session `c1`, `Type=x11`, session Flowork. |
| Greeter/session selection | **LightDM + Slick Greeter** | `/etc/lightdm/lightdm.conf` dan `/etc/lightdm/lightdm.conf.d/99-floworkos.conf`; sesi `/usr/share/xsessions/flowork.desktop`. |
| X server/window manager | **Aktif: Xorg dan XFCE** | Proses Xorg dan komponen XFCE teramati pada runtime. |
| GTK | **GTK 3 aktif** | Proses `xfce4-panel`, `xfwm4`, `xfce4-notifyd`, dan `nm-applet` memetakan `libgtk-3.so.0`/`libgdk-3.so.0`. |
| Paket tersedia | **Terpasang, tidak semua aktif** | Xorg, LightDM, GTK 2/3/4 tersedia; proses GTK 2/4 tidak teramati pada pemeriksaan. |
| XWayland | **Tidak teramati aktif/terpasang pada host** | Jangan menyamakan dengan XWayland opsional di source compositor nested. |
| Service legacy | `x11-common.service` masked | Tidak berarti semua dependensi X11 sudah tidak digunakan; LightDM/Xorg tetap aktif. |

**Ketidaksamaan repo dan host:** tree `/home/mrflow/flowork-os-repo` menjelaskan
jalur Flowork DRM/TTY sebagai arah instalasi, tetapi host yang diperiksa masih
menjalankan LightDM/Xorg/XFCE. Jangan melakukan cutover berdasarkan dokumentasi
repo saja; inventaris kondisi live kembali setiap tahap.

**Status sesi terbaru, 2026-12-15 13:02:** shell kerja berada di session `2`,
TTY3, `Active=yes`, `Type=tty`, dengan `DISPLAY` kosong dan
`WAYLAND_DISPLAY=wayland-1`. Session `c1` di TTY7 adalah X11 `:0`, `online`
tetapi `Active=no`; Xorg masih hidup di VT7. TTY7 tidak disentuh. Ini
menunjukkan jalur legacy masih ada untuk kemungkinan pemulihan manual, bukan
bukti fallback otomatis.

## Fitur/ketergantungan dan penggantinya

| Fitur/permukaan | Bukti dan status | Pengganti atau keputusan migrasi |
|---|---|---|
| Winit nested backend | Fitur Smithay `backend_winit` kini terpisah sebagai `nested-winit`; fitur itu aktif pada default development build. Build target memakai `--no-default-features --features drm`, yang mengompilasi tanpa `winit`, `x11-dl`, atau `x11rb`. Uji DRM-only 18/18 dan formatting lulus. | Pertahankan Winit hanya untuk development/nested; target DRM harus selalu dibangun tanpa default features. Runtime DRM/TTY3 belum diuji ulang terhadap binary hasil pemisahan ini. |
| XWayland di Smithay | Integrasi source dan dependency Smithay `xwayland` memakai Cargo feature `xwayland-compat`, lalu perlu `FLOWORK_ENABLE_XWAYLAND=1` saat runtime. Build `--no-default-features --features drm,xwayland-compat` lulus 21/21; dependency X11 yang tersisa adalah compatibility XWayland yang eksplisit, bukan Winit. Ini build QC, bukan runtime XWayland test. | Tetapkan hanya bagi aplikasi lama yang terinventarisasi. Aplikasi/owner serta runtime opt-in masih perlu divalidasi; jangan gunakan sebagai fallback panel/shell Flowork dan jangan klaim X11 bersih ketika compatibility dipakai. |
| Backend Slint Winit/X11 dan renderer WGPU | Slint menggunakan backend Winit Wayland secara eksplisit. Patch lokal pada crate `i-slint-backend-winit` mempertahankan `smithay-clipboard` untuk Wayland dan membatasi `arboard` ke feature `x11`; graph Linux Wayland + WGPU diverifikasi tanpa `arboard`, `x11rb`, atau `x11-dl`. Feature X11 eksplisit tetap lolos check dan menarik dependency compatibility. Feature opt-in `renderer-wgpu` mengaktifkan `renderer-femtovg-wgpu` + `unstable-wgpu-30`. Tidak ada dependency GTK langsung pada manifest Slint yang diaudit. | Verifikasi clipboard lintas-aplikasi, visual, input, dan presentation parity di runtime. WGPU tidak dijadikan default sebelum acceptance runtime lulus. |
| GTK client environment | `flowork-slint-preview/src/launcher.rs` kini menetapkan `GDK_BACKEND=wayland` dan menghapus `DISPLAY` pada sesi native-only. `GDK_BACKEND=wayland,x11` dan `DISPLAY` hanya diberikan bila compositor menyediakan private XWayland display. | Pertahankan sementara hanya untuk aplikasi compatibility yang terdaftar; migrasikan app Flowork milik sendiri ke Slint/native Wayland lalu hilangkan fallback X11. |
| Daftar/focus/close window | `flowork-slint-preview/src/window_tracker.rs` memakai IPC Smithay privat untuk daftar, focus, dan close; fallback `wmctrl`/`xprop` dihapus. Aksi diuji pada klien Wayland nested. | Pertahankan IPC sebagai jalur target tunggal; lanjutkan parity uji pada sesi target tanpa DRM takeover baru. |
| Isyarat menu header/root window property | Header mengirim `header-menu<TAB>open|closed` melalui IPC. Smithay membatasi hit-test area header agar klik di bawah menu terbuka mencapai window di belakangnya. | Uji interaksi menu nyata pada skala/output target; jangan memakai root-window property. |
| Window management/EWMH | Compositor punya lifecycle X11 window (map/configure/popups); source terbaru menambah move/resize Wayland toplevel, state minimize/maximize, IPC, dan kontrol taskbar. Uji Winit nested pada source terbaru menjalankan IPC maximize/minimize/restore/unmaximize dan state yang dikembalikan sesuai; capture menghasilkan PNG 1280x720. | IPC dan state compositor terbukti dalam nested run, tetapi klik fisik kontrol taskbar dan pointer move/resize belum direproduksi ulang. Validasi restore, focus, ukuran/geometri, dan lifecycle pada sesi target. Putuskan terpisah apakah app X11 masih diperlukan melalui XWayland. |
| Display manager/greeter/login | Repo: `core/system/lightdm/lightdm.conf`, `core/system/xsessions/flowork.desktop`, `core/session/install-session.sh`, ISO builder; runtime host juga LightDM + Slick Greeter. | Jangan ganti dahulu. Tentukan dan uji cara login Wayland-native yang tetap aman untuk autentikasi, sesi lokal, recovery, dan password sebelum perubahan LightDM/session. |
| Flowork session launch | Repo: `core/session/flowork-session.sh` menyiapkan GTK3 dan menjalankan service compositor, XFCE panel, `xfwm4`; skeleton unit `skel/.config/systemd/user/flowork-compositor.service` menjalankan `flowork-compositor --service`. Runtime host masih berjalan di jalur LightDM/X11. | Ganti session orchestration/UI legacy dengan launcher shell Slint + compositor Smithay setelah DRM gate lulus. Jangan aktifkan dua WM/compositor bersamaan. |
| XFCE panel/window chrome | `xfce4-panel` dan `xfwm4` aktif serta GTK 3; repo session script memulai komponen panel/WM. Ada `flowork-wm.service` yang menjalankan `xfwm4 --replace`; audit menemukan kemungkinan duplikasi, tetapi enablement aktual belum dipastikan. | Petakan panel/taskbar/menu/status/power/session behavior yang dipakai. Port ke Slint/Smithay atau service native satu per satu; pastikan unit duplikat/legacy dinonaktifkan hanya setelah pengganti siap. |
| Notifications/tray/network applet | `xfce4-notifyd`, `nm-applet` aktif sebagai proses GTK 3. | Implementasikan notifikasi/status/tray/network UX native atau integrasi Wayland/system service. Validasi interaksi NetworkManager dan notifikasi sebelum memensiunkan applet. |
| GTK theme/settings | Konfigurasi/theme GTK/XFCE disinkronkan builder ISO; runtime memakai GTK3. | Desain token/tema Slint yang konsisten; petakan pengaturan pengguna (font, skala, tema, aksesibilitas) agar migrasi tidak menghilangkan preferensi. |
| GTK + WebKit2GTK apps | `flowork_profile/bin/app.py` dan `core/apps/recflow/bin/app.py` mengimpor GTK3/WebKit2GTK. | Untuk setiap app: putuskan port ke Slint/native Wayland, gunakan engine web non-GTK yang didukung target, atau pertahankan sebagai app pihak pertama berstatus belum termigrasi. Jangan hapus GTK selagi app ini masih diperlukan. |
| GdkX11 helper | `core/theme/flowork-menu-autoclose.py` memakai GdkX11. | Ganti dengan lifecycle/popup native Slint/Wayland, lalu uji dismiss/Escape/focus. |
| Window embedding eksternal | `core/ARCHITECT.md` menandai window embedding sebagai fitur X11. | Inventaris consumer secara spesifik dan putuskan antara Wayland xdg-foreign/protokol yang aman, redesign menjadi permukaan terpisah, atau drop fitur dengan persetujuan. Jangan menganggap embedding lintas klien tersedia otomatis di Wayland. |

## Gap tambahan dari audit lanjutan

Temuan berikut memperluas audit awal. Paths dan status merujuk source/repo;
keberadaan file atau launcher tidak membuktikan proses sedang aktif.

| Fitur yang belum tercakup | Bukti / status | Pengganti atau validasi yang diperlukan |
|---|---|---|
| Clipboard dan selection | Compositor Smithay mengiklankan core `wl_data_device` dan memindahkan fokus selection mengikuti fokus keyboard. Penyalinan snippet/path dari shell kini memakai `wl-copy` saja; fallback `xclip`/`xsel` dihapus dan error ditampilkan bila jalur Wayland gagal. Clipboard internal Copy/Cut File Manager tetap terpisah. `send_selection` XWayland belum terintegrasi; primary selection dan DnD juga belum lengkap. Unit test/build lulus, tetapi copy/paste Chrome ↔ Slint belum diverifikasi runtime. | Verifikasi clipboard teks dua arah antar Slint native dan Chrome Wayland; implementasikan bridge XWayland, selection primary, MIME lain, DnD, dan lifecycle owner sebelum menyatakan migrasi clipboard selesai. |
| Drag-and-drop | Audit tidak menemukan implementasi native DnD pada compositor target. | Implementasikan wl_data_device/data-source pada klien/compositor atau protokol yang diperlukan; uji file/text drag, drop target, cancel, dan bridge XWayland bila compatibility dipertahankan. |
| File chooser dan desktop portals | GTK chooser masih dipakai wallpaper settings (`core/theme/flowork-wallpaper-settings.py`) dan Orbital Reactor (`core/engine/orbital_reactor/reactor_hud.py`). File Manager share menyatakan backend portal belum tersedia (`core/engine/flowork-slint-preview/src/file_browser.rs`). Workflow Flowork berbasis file memakai browser/picker internal Slint; perubahan step 09 mengganti pemanggilan 4K Studio Zenity dengan multi-select gambar, picker audio, pemilih direktori output, dan renderer CLI. Render sintetis dua gambar sukses pada opsi yang sama dengan workflow UI; `ffprobe` mengonfirmasi video 3840x2160 dan audio. Perbaikan renderer menutup `asplit` yang tak terpakai pada visualizer none dan membatasi progress agar tidak negatif. Klik UI/picker sendiri belum diuji runtime. Tes TTY3 terbaru tidak mencatat FUSE/portal error, tetapi dialog Save Chrome tetap dilaporkan bermasalah; log belum membuktikan permintaan portal maupun penyimpanan final. Sistem yang diaudit hanya memiliki `gtk.portal` pada TTY7. | Validasi interaksi UI picker 4K (multi-select, audio, folder, cancel/status/error) pada nested Wayland. Untuk Chrome/VS Code, verifikasi routing portal, layanan yang menerima request, dan hasil file/OAuth secara terpisah; migrasi picker internal Flowork tidak memperbaiki portal third-party. Jangan simpulkan dialog Save normal hanya dari event click compositor. |
| Screen sharing dan recording | Tidak ditemukan ScreenCast/RemoteDesktop portal/PipeWire pada audit; RecFlow memperoleh resolusi melalui `core/apps/recflow/bin/backend.py` memakai `xdpyinfo`. | Pakai portal/PipeWire dan compositor capture API; uji consent, pemilihan monitor/window, cursor, start/stop, audio dan revoke permission. |
| IME, text input dan accessibility | Smithay memakai konfigurasi XKB (`DESKTOP-AGENT/core/engine/flowork-compositor/src/main.rs`); tidak ditemukan implementasi text-input-v3/IME atau AT-SPI provider target. | Implementasikan text-input-v3/preedit/commit dan integrasi accessibility; uji input composition, layout switching, focus, keyboard navigation dan screen reader. AT-SPI hanya disebut di QC, bukan bukti implementasi. |
| Multi-monitor, hotplug dan DPI | DRM path memilih output/mode; source mengekspos xdg-output/fractional scaling, tetapi multi-output runtime belum terbukti. Skeleton XFCE memiliki EDID/mode/primary `HDMI-0` + `eDP-1` spesifik mesin (`skel/.config/xfce4/xfconf/xfce-perchannel-xml/displays.xml`). | Implementasikan discovery/output-management, scale/rotation/layout per-output dan hotplug; hilangkan asumsi EDID mesin dari default umum setelah profile native tersedia. Uji mixed DPI, unplug/replug, pointer/window crossing. |
| Lock screen dan power/session | `system/bin/flowork-power-menu` memakai `xflock4` (fallback `loginctl lock-session`) dan systemd/logind untuk suspend/reboot/poweroff/terminate; XFCE Ctrl+Alt+Delete memanggil helper. Source helper tidak membuktikan binding aktif pada host. | Buat session-lock protokol Smithay + UI lock Slint; tetap gunakan logind/systemd policy untuk aksi daya. Uji lock/unlock, suspend/resume, logout/reboot confirmation dan cegah akses shell saat terkunci. |
| Login/autologin dan virtual keyboard | Calamares users config dan ISO builder mengatur autologin pada source image; bukan bukti state runtime host. Virtual-keyboard `.desktop` di skeleton hidden/NoDisplay dan tanpa `Exec`. | Tentukan kebijakan autologin secara eksplisit; jangan pindahkan autentikasi ke Slint. Uji PAM/login-manager Wayland dan recovery. Sediakan keyboard layar yang dapat diluncurkan jika diperlukan untuk aksesibilitas/login. |
| Shortcut global | XFCE skeleton mengikat shortcut screenshot/launcher/power/audio. Popamp memiliki jalur X11 grab dan portal global-shortcuts. | Implementasikan compositor shortcuts dan portal global-shortcuts dengan consent/revoke. Uji konflik, key repeat, security boundaries dan fallback yang jelas. |
| Timer shutdown | `core/engine/shutdown_timer/shutdown_timer.py` adalah UI GTK3 on-demand dengan worker reboot/poweroff/suspend; tidak ditemukan autostart di audit. | Port UI ke Slint; jalankan countdown via systemd timer dan aksi melalui logind. Uji cancel, logout, reboot dan service stop. |
| Banyak klien GTK dan overlay | Selain Flowork Profile/RecFlow: `core/tools/app_manager/main.py`, `core/connector/bin/mrflow-gui.py`, Flowork Stage HUD/ghost overlay, FX/calendar/clock, Orbital Reactor, Tarot HUD dan theme rails memakai GTK/GDK. Pemeriksaan terkini: `flowork-stage status` menyatakan tidak berjalan; launcher dan `stage_hud.py` GTK3 tetap terpasang dan automation trigger masih mewajibkan Stage untuk browser terisolasi. `flowork-digital-clock-hud` unit inactive/disabled dan entri autostart hidden/disabled. Ini komponen terpisah dari HUD Spatial; tidak ada dasar untuk menghapus package/source. | Migrasikan atau pensiunkan komponen berdasarkan owner/fungsi: port app UI ke Slint, overlay ke layer-shell/protokol compositor, dan ganti Flowork Stage browser helper sebelum melepas GTK-nya. Verifikasi per-runtime; source/install manifest saja bukan bukti aktif. |
| Tray connector dan wallpaper root | `core/connector/bin/mrflow-tray-menu.py` memakai `Gtk.StatusIcon`, `xset`, `wmctrl`, dan `DISPLAY=:0`; service template mengunci DISPLAY. `core/theme/set-root-wallpaper.py` menulis root pixmap/property X11. | Sediakan StatusNotifierItem watcher atau tray native dalam Slint; ganti window focus dengan IPC. Jadikan wallpaper sebagai background surface yang dikelola compositor. |
| Nested X desktop/workspaces | `core/engine/flowork_stage/stage_daemon.py` meluncurkan Xephyr/xfwm4 pada DISPLAY terpisah; Quantum Rail memakai `wmctrl -s`. | Tentukan apakah mode nested diperlukan; ganti dengan nested Smithay/virtual output atau pensiunkan. Workspace harus jadi IPC/protokol Smithay, bukan EWMH. |
| Popamp X11 dan packaging | Popamp Debian declare `libx11` deps, Flatpak meminta socket X11; X11 module memakai RandR/Shape/EWMH strut. AppImage menganggap X11 library tersedia. Popamp sudah memiliki sebagian Wayland strip dan StatusNotifierItem D-Bus. | Uji semua artefak Popamp di Wayland; migrate monitor/shape/strut behavior atau putuskan redesign. Jangan simpulkan paket ISO dari daftar protected/uninstall. ISO builder menyalin XFCE config lalu SquashFS build-host `/`, sehingga provenance GTK/X11 tidak reproducible tanpa base image/package manifest pinned. |

### Progres implementasi

- **Selesai — langkah 1:** feature Cargo `renderer-wgpu` opt-in sudah ditambahkan
  ke checkout aktif Slint. Check/build default dan feature wgpu lulus; 61 tes
  default lulus. Ini belum memvalidasi runtime atau menghapus dependency X11.
- **Masih terbuka:** input, presentasi, multi-window dan scanout untuk renderer
  WGPU; X11 compatibility pada build development/XWayland dan aplikasi GTK host
  belum dipensiunkan.
  Lihat [log validasi](../tty3-evidence/migration-step-01-wgpu-opt-in-20261215.log).
- **Selesai — backend Slint Wayland-only:** fitur Slint kini dipilih eksplisit
  untuk Winit Wayland; backend X11 Slint dan `x11-dl` tidak lagi aktif.
  Pada saat checkpoint ini, `x11rb` masih transitif via `arboard`; follow-up
  patch vendor menghapusnya dari graph Wayland. 61 tes default, build WGPU
  opt-in, formatting, dan diff check lulus. Runtime tidak diubah saat tes DRM
  TTY3 berlangsung. Bukti:
  [migration-step-03-slint-wayland-backend-20261215.log](../tty3-evidence/migration-step-03-slint-wayland-backend-20261215.log).
- **Selesai — gate build XWayland compositor:** integrasi XWayland Smithay
  dikeluarkan dari build default dan menjadi Cargo feature `xwayland-compat`;
  mode runtime juga tetap mensyaratkan `FLOWORK_ENABLE_XWAYLAND=1`.
  Tes default 16/16 dan compatibility 19/19; `cargo check` DRM lulus untuk
  kedua variasi. Pada checkpoint ini, dependency X11 masih masuk lewat Winit
  pada compositor; follow-up feature `nested-winit` menghilangkannya dari
  target DRM-only. Dependency X11 belum seluruhnya dipensiunkan dari
  development/compatibility. Bukti:
  [migration-step-04-compositor-xwayland-build-gate-20261215.log](../tty3-evidence/migration-step-04-compositor-xwayland-build-gate-20261215.log).

## Validasi source terbaru — 2026-12-15 15:23

- Smithay `backend_winit` dipisahkan ke feature `nested-winit`; build target
  DRM dan DRM probe memakai `--no-default-features`. Cargo graph DRM-only
  diverifikasi tanpa `winit`, `x11-dl`, dan `x11rb`. Tes compositor DRM-only
  18/18 dan DRM+XWayland opt-in 21/21 lulus; formatting dan check bersih.
- Slint Wayland clipboard tetap memakai `smithay-clipboard`; patch vendor
  membatasi `arboard` ke feature X11 eksplisit. Graph Linux Wayland + WGPU
  diverifikasi tanpa `arboard`, `x11rb`, atau `x11-dl`; feature X11 explicit
  tetap lolos check. Tes Slint 61/61 dan check WGPU lulus.
- Ini validasi source/graph saja. Tidak menjalankan compositor, launcher,
  Chrome, atau DRM takeover; tidak menyentuh TTY7. Clipboard lintas-aplikasi,
  visual scanout dan sisa gate runtime tetap terbuka.

### Keputusan arsitektur target (belum implementasi)

Keputusan berikut menetapkan arah implementasi dan acceptance test; bukan klaim
bahwa protokol atau layanan tersebut sudah tersedia.

| Area | Target | Owner implementasi | Acceptance test minimum |
|---|---|---|---|
| Clipboard dan drag-and-drop | Smithay `wl_data_device` selection/data-source, transfer MIME melalui FD non-blocking; teks/HTML/file URI dahulu. X11 bridge hanya saat opt-in XWayland. | Compositor untuk protocol/ownership; Slint shell untuk copy/paste UI. | Copy/paste dua arah antar dua Wayland client; MIME yang tidak dikenal ditolak aman; owner exit/cancel tidak hang; drag file/text, drop, cancel, dan tanpa cross-display leak. |
| File chooser | Native Slint picker untuk app Flowork; desktop portal `org.freedesktop.portal.FileChooser` untuk aplikasi third-party/sandbox. Tidak memakai GTK chooser sebagai fallback. | Slint shell dan layanan portal terpisah di OS/session integration. | Open/save, MIME filters, cancel, file descriptor/path permissions dan kegagalan portal terlihat jelas. |
| IME/text input | Wayland `text-input-v3` + input-method-v2, koordinat cursor/rectangle, preedit/commit/delete-surrounding; jangan mengasumsikan XKB cukup untuk IME. | Compositor dan Slint text-input bridge. | Komposisi IME, preedit/commit, focus switch, keyboard layout, cursor position dan cancel pada klien Slint serta klien uji Wayland. |
| Accessibility | Expose accessibility tree/actions dari Slint ke AT-SPI2 D-Bus; protocol support tidak dianggap ada sebelum provider Slint tersedia. | Slint shell/accessibility bridge; session bus pada OS. | Screen reader menemukan roles/names/states, navigation/action works, focus updates, dan elemen sensitif tidak bocor. |
| Shortcut global | Portal `org.freedesktop.portal.GlobalShortcuts` untuk app third-party; binding internal milik desktop tetap dikelola compositor dengan konflik/izin eksplisit. | Compositor dan portal backend/session integration. | Request/register/revoke/restore, konflik, repeat/modifier handling, logout cleanup, dan app tidak bisa mengambil shortcut tanpa persetujuan. |
| Screencast/remote desktop | XDG ScreenCast/RemoteDesktop portal dengan PipeWire dan consent eksplisit; compositor capture internal hanya untuk screenshot lokal, bukan mengganti consent. | Compositor capture backend, portal service, session integration. | Pilih monitor/window, cursor/audio policy, start/stop, revoke, client crash, dan tidak ada frame sebelum consent. |
| Output, scale, hotplug | `wlr-output-management-unstable-v1` untuk konfigurasi output, `xdg-output` + fractional-scale untuk client; backend DRM tetap owner modeset. | Compositor dan Slint shell untuk per-output scale. | Multi-output, mixed DPI, rotate/mode change, unplug/replug, pointer/window crossing dan rollback konfigurasi invalid. |

Dependencies antar area: clipboard/DnD, portal services, IME, accessibility,
global shortcuts dan screencast harus lulus acceptance test sebelum canary.
Output management membutuhkan output discovery dan hotplug lebih dulu.

## Interaksi TTY3 (status uji campuran)

Keberadaan implementasi/source atau unit test **bukan** bukti fungsi runtime.
Uji launcher 2026-12-15 berjalan 60 detik dari TTY3: preflight DRM lolos,
compositor menginisialisasi GBM/EGL, memetakan Slint, menerima klik dengan
hit-test/focus cocok, lalu melepas device tanpa `SessionLost` dan memulihkan
TTY7. Percobaan Chrome pertama gagal menemukan socket; retry terbatas hidup
tanpa error koneksi tetapi tidak membuktikan halaman terlihat. Launcher kini
menunggu balasan protokol Wayland sebelum meluncurkan Chrome dan menonaktifkan
Vulkan yang tidak kompatibel; helper lolos uji socket tertunda dan hilang,
tetapi belum diuji ulang pada DRM nyata. Warning GDK seat masih perlu diagnosis.
Scanout visual dan teks widget belum diverifikasi. Bukti lengkap:
log DRM-browser terbaru,
log preflight, dan
log input sebelumnya.

| Interaksi | Bukti implementasi yang sudah ada | Verifikasi yang masih diperlukan |
|---|---|---|
| Mouse motion, klik, scroll, drag/move/resize | Source lokal menerima `xdg_toplevel.move`/`resize` untuk app non-shell hanya dengan pointer serial/grab/focus valid. Uji nested Winit sebelumnya membuktikan klien Wayland menerima klik dan wheel axis (`v120=±120`, nilai `±15`); drag shell memindahkan surface sekitar 100x80 px. | Belum ada reproduksi runtime app move/resize setelah kebijakan lama yang memusatkan app dihapus. Resize unit geometri lulus, compositor control source perlu validasi sesi. Dalam uji Slint, klik dengan koordinat keliru membuka Network Connections; error FUSE/portal dan GDK critical belum ditangani. Scanout DRM belum terverifikasi. |
| Keyboard dan fokus | Event keyboard tercatat saat Wayland surface memiliki keyboard focus; handler normal meneruskan event ke keyboard focus, dan surface Slint berhasil map. | Bukti runtime menunjukkan event diterima dan diforward dari compositor; belum ada pemeriksaan visual bahwa teks muncul pada kontrol input. Uji pengetikan, modifier, key repeat, shortcut dan refocus. |
| Klik kanan dan pemilihan file | `file_browser.slint` mengirim `item-right-clicked`; `file_browser.rs::apply_right_click_selection` menjaga multi-selection bila item yang diklik sudah terpilih. Ada unit test `right_click_selects_unselected_item_and_preserves_existing_multi_selection`. | Klik kanan file/folder dan area kosong pada DRM; menu muncul dekat pointer, selection konsisten, tidak salah menjadi double-click/open, dan menu bisa di-dismiss. |
| Context menu / submenu | `ui/context_menu.slint` mengimplementasikan menu, submenu, outside click, Escape, Up/Down/Enter; `src/context_menu.rs` punya test isi menu file/folder/area kosong. | Tampilkan runtime untuk file, folder, archive, symlink, area kosong; uji batas layar, submenu, pointer hover/click, keyboard focus dan dismiss. |
| Popup dan dialog File Manager | `ui/app.slint` membuka `FloworkFileBrowser`; `ui/file_browser.slint` menyediakan overlay, dialog operasi, error/info status, keyboard context menu dan popup. Compositor punya dukungan xdg_popup placement/grab. | Open/close browser; new folder, rename, properties, archive/extract, copy/paste, error/info alerts; popup/submenu tidak terpotong dan fokus kembali ke browser dengan benar. |
| Buka file sesuai tipe / aplikasi default | Double click/aksi `Open` pada file memanggil `file_browser.rs::open_with_default_app`, yang menjalankan `xdg-open`; menu konteks hanya mengaktifkan `Open With` bila aplikasi tersedia (`context_menu.rs`). Preview gambar memakai default opener; `.slint` preview memakai `slint-viewer`. Pada tes TTY3, XWayland tidak tersedia; launch aplikasi host GTK/Code dari UI memunculkan GDK seat/portal errors. | Uji association MIME per jenis (gambar, teks/dokumen, audio/video, archive, URL dan jenis yang tak dikenal), pilihan `Open With`, error saat handler hilang, serta memastikan aplikasi native Wayland terpilih. `xdg-open` masih jalur XDG/desktop legacy dan belum membuktikan bebas GTK/X11; ganti resolver/dispatcher dengan layanan aplikasi Flowork/Wayland sebelum dependency lama dipensiunkan. |
| Alert/notifikasi/status | Slint shell punya `file-error-message`, launcher `status-message`, power error, dan status UI; host GTK3 `xfce4-notifyd` aktif terpisah. | Bedakan alert inline dalam File Manager dari notification desktop. Uji alert success/error yang terlihat/dapat ditutup dan desain replacement notification native untuk mengganti `xfce4-notifyd`; parity runtime belum diuji. |
| Koneksi internet dan pengaturan network | `src/system_status.rs` membaca konektivitas dan status radio Wi-Fi dengan `nmcli`; `ui/components/top-bar.slint` menyediakan kontrol radio Wi-Fi native Slint. Tombol tersebut tidak lagi meluncurkan `nm-connection-editor`. Host yang diaudit masih memakai applet `nm-applet` GTK3. | Build dan unit test parser radio lulus, tetapi interaksi UI/runtime belum diuji. Daftar profil, scan/connect/disconnect, input password, captive portal, Ethernet, serta kehilangan/recovery internet masih terbuka. Ganti applet host dengan Slint/native Wayland atau service backend NetworkManager sebelum menghapus GTK. |
| Volume / mute | `src/system_status.rs` membaca default sink dengan `pactl get-sink-volume/get-sink-mute`, mengatur level `0–100`, dan toggle mute; Slint top bar memiliki slider dan mute. | Backend/control UI terimplementasi melalui `pactl` PulseAudio-compatible; belum terverifikasi di Smithay DRM atau untuk device/output switching. Uji slider, mute/unmute, perubahan sink, hot-plug dan state refresh; jangan klaim lulus sebelum dengar dan melihat hasil pada runtime target. |
| Screenshot desktop dan lampiran chat | Tombol capture chat memakai Smithay private IPC `capture`/`ExportMem`, mempublikasikan PNG, lalu mengisi callback attachment. Pada sesi TTY3 2026-12-15 12:47, tombol header menyimpan PNG 2560x1080 yang memperlihatkan UI Spatial, tetapi teks Slint tampak terbalik 180°. Log mencatat gagal menjadi DRM master; capture belum membuktikan scanout fisik. | Unit test secara terpisah meliputi publikasi PNG lewat IPC dan submit attachment tanpa prompt teks. Alur tombol chat → preview/lampiran → send belum diuji end-to-end. Diagnosis orientasi dan scanout masih terbuka; proses TTY3 aktif jangan direstart. Jalur `grim` bukan fallback X11 dan hanya boleh dipakai jika Wayland target mendukungnya. |

## Prioritas migrasi berdasarkan risiko

1. **Harus diselesaikan sebelum canary DRM:** pemulihan VT yang teruji,
   verifikasi visual scanout/cursor, teks yang tampil di Slint, dan launch
   browser yang andal pada Wayland native. Warning DRM master Smithay bersifat
   best-effort dan bukan blocker tanpa bukti error modeset; cleanup `SessionLost`
   dan basic pointer/keyboard event routing sudah teruji, parity interaksi
   belum lengkap.
2. **Porting Flowork UI tanpa mengganti login host:** window tracker/aksi ke
   compositor IPC, root X `xprop` ke IPC/protokol, panel/status/notification/
   power behavior ke Slint/Smithay; lanjutkan dari toggle radio Wi-Fi native
   menuju UI manajemen NetworkManager penuh, dan uji volume `pactl` melalui
   audio server yang dipakai target.
3. **Migrasi app GTK milik Flowork:** inventaris pemilik/pengguna dan prioritas
   `flowork_profile`, `recflow`, GdkX11 helper, network applet/theme.
4. **Transisi sesi:** pilih greeter/login dan launcher Wayland-native; uji pada
   image/VM atau jalur canary setelah DRM dan recovery teruji.
5. **Compatibility pihak ketiga:** ukur kebutuhan aplikasi X11-only dan GTK.
   XWayland/GTK dapat tetap sebagai compatibility layer sementara yang dibatasi;
   ini bukan alasan untuk mempertahankan panel atau shell Flowork berbasis X11.
6. **Pensiun:** hapus dependency/build features/paket milik Flowork hanya setelah
   source, manifest, image dan runtime canary bersih serta rollback diuji.

### Sumber audit

- Source desktop/compositor: `/home/mrflow/Downloads/DESKTOP-AGENT`
- OS/session integration: `/home/mrflow/flowork-os-repo`
- Runtime host: systemd, logind sessions, process mappings, LightDM config, dan
  package state pada 2026-12-15. Runtime dapat berubah; periksa lagi sebelum
  tindakan operasional.
