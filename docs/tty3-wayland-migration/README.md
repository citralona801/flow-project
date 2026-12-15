# Uji Smithay di TTY3

## RULE EMAS — migrasi dari X11 dan GTK

Flowork sedang bermigrasi dari X11 dan GTK menuju compositor Smithay serta UI
Slint dengan rendering wgpu. Ini keputusan arsitektur yang tegas, bukan opsi
yang dibatalkan setiap kali ada kendala.

- Jangan mengembalikan, mengaktifkan kembali, atau memperbaiki X11/GTK sebagai
  solusi untuk error atau fitur yang belum berjalan. Cari akar masalah dan
  perbaiki atau implementasikan jalurnya pada Smithay/Slint/wgpu.
- Migrasikan secara bertahap: audit dependensi dan dampaknya, siapkan serta uji
  pengganti, lalu hapus komponen X11/GTK setelah tidak lagi diperlukan.
- Komponen lama hanya boleh dipertahankan sementara dalam lingkup migrasi yang
  jelas, dengan penggantinya dan langkah penghapusannya tercatat. Fallback lama
  bukan hasil akhir atau alasan untuk menghentikan migrasi.
- Jaga pemulihan sistem dan data pengguna, tetapi jangan menjadikan pemulihan
  X11/GTK sebagai respons default atau diam-diam menggeser target arsitektur.

**HARAM MENINGGALKAN WARNING DAN ERROR. UJI STEP BY STEP.**

Jangan lanjut ke langkah berikutnya selama warning atau error aktif dari langkah
sekarang belum dijelaskan dan diselesaikan. Jangan anggap workaround atau proses
yang sekadar hidup sebagai bukti berhasil. Perbaiki pada jalur Smithay/Slint/wgpu,
ulangi tes yang relevan, dan catat bukti. Jika belum dapat diverifikasi, tandai
sebagai blocker terbuka. Catatan error atau komponen lama di bawah merupakan
bukti kondisi transisi, bukan izin untuk menjadikan X11/GTK sebagai solusi.

## Catatan migrasi

- [Inventaris fitur X11/GTK dan bukti audit](./X11_GTK_INVENTORY.md)
- [Roadmap migrasi bertahap dan gate validasi](./ROADMAP_X11_GTK.md)

## Langkah pertama

Login sebagai `mrflow` di TTY3, lalu jalankan launcher interaktif:

```sh
python3 /home/mrflow/Downloads/tty3-tools/start.py
```

Launcher lebih dulu memeriksa bahwa binary compositor yang dipilih memang
dibangun dengan fitur DRM. Jika tidak, launcher berhenti sebelum meminta
konfirmasi takeover. Untuk membangun ulang secara manual, gunakan toolchain
stable yang tersedia:

```sh
cd /home/mrflow/Downloads/DESKTOP-AGENT/core/engine/flowork-compositor
RUSTUP_HOME=/home/mrflow/.rustup CARGO_HOME=/home/mrflow/.cargo \
RUSTC=/home/mrflow/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/rustc \
/home/mrflow/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/cargo \
build --locked --release --no-default-features --features drm --bin flowork-compositor
RUSTUP_HOME=/home/mrflow/.rustup CARGO_HOME=/home/mrflow/.cargo \
RUSTC=/home/mrflow/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/rustc \
/home/mrflow/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/cargo \
build --locked --release --no-default-features --features drm-probe --bin flowork-drm-probe
```

Build tersebut mengecualikan backend nested Winit/X11 dari binary DRM dan probe.
Untuk pengembangan nested, build terpisah dengan
`--features nested-winit` (fitur ini aktif secara default pada build development).
Jalankan build dari sesi pengembangan, bukan saat sedang dalam tes DRM.

Script meminta durasi dalam detik (default 60; rentang 60–18.000, yaitu
1 menit–5 jam) dan URL browser. Timer cadangan mengaktifkan kembali TTY7
25 detik setelah batas tes; untuk durasi maksimum, pemulihan dijadwalkan pada
18.025 detik (5 jam 25 detik).
TTY7 harus tetap utuh sebagai sesi fallback selama TTY3 belum stabil: jangan
menghentikan compositor, shell, service, atau mengubah konfigurasi TTY7.
Launcher hanya mengaktifkan kembali sesi TTY7 untuk pemulihan; jangan gunakan
TTY7 untuk menjalankan langkah uji ini.
Jika proses launcher Chrome keluar dengan status 0 saat startup, itu tidak
membatalkan sesi TTY3: compositor dan timer recovery tetap berjalan. Bila
jendela Chrome tidak muncul, coba jalankan Chrome dari app launcher Flowork dan
catat hasilnya.
Sebelum meminta konfirmasi atau melakukan preflight, launcher memeriksa lewat
`--help` bahwa binary compositor mengandung fitur DRM. Jika tidak, launcher
berhenti aman dan memberi instruksi build; tidak akan memasang timer atau
mencoba mengambil alih display. Setelah preflight DRM non-modeset lolos dan
kamu mengetik `TEST`, script menjalankan compositor Smithay, shell Slint, dan
Google Chrome pada Wayland privat. Chrome memakai profil TTY3 khusus yang
persisten di `~/.local/share/flowork/tty3-chrome-profile`, terpisah dari profil
browser desktop TTY7. Launcher tidak menghapus profil itu saat cleanup dan
meminta Chrome memulihkan sesi sebelumnya. Bookmark, riwayat, cookies, dan data
profil bertahan antar-sesi; pemulihan tab bergantung pada data sesi Chrome yang
sempat tersimpan, jadi perubahan terakhir mungkin hilang jika proses dihentikan
paksa. Jendela tetap ditutup ketika compositor logout atau timeout. Simpan
salinan direktori profil secara berkala jika data browser penting. Sebelum
Chrome dijalankan,
launcher menunggu balasan `wl_display.sync` dari socket Wayland (bukan hanya
file socket dibuat) dan memberi Chrome waktu untuk gagal secara eksplisit bila
startup tidak berhasil. Vulkan Chrome dinonaktifkan karena backend Wayland
Chrome pada GPU ini melaporkan ketidakcocokan Vulkan. Chrome dipaksa memakai
Ozone Wayland; launcher tidak mengatur backend GDK atau menambah workaround
GTK/portal. Target migrasi Flowork tetap compositor dan shell native Wayland,
bukan ketergantungan desktop GTK.

Riwayat chat Copilot adalah data terpisah dari profil Chrome dan tidak dapat
dipulihkan oleh launcher. Untuk menyambung pekerjaan setelah logout, lihat
[HANDOFF_AGEN_BERIKUTNYA.md](./HANDOFF_AGEN_BERIKUTNYA.md), yang mencatat konteks,
keadaan TTY, dan batasan agar sesi berikutnya tidak menyentuh TTY7.

## Status uji terbaru

Pada percobaan 09:00, compositor sudah membuat shell, tetapi launcher
menganggap titik penutup pada log sebagai bagian nama socket: ia mencoba
`wayland-1.` alih-alih `wayland-1`. Regex launcher kini mengabaikan titik
tersebut. Batas durasi launcher dan parser compositor kini sampai 18.000 detik
(5 jam), dengan timer pemulihan 25 detik setelah batas.
Tes 5 jam pukul 11:00 menerima nilai `18000` dan memasang timer `18025`, tetapi
berhenti kira-kira empat detik kemudian karena proses Chrome keluar dengan
status 0 sebelum pemeriksaan startup selesai. Launcher sebelumnya salah
menganggap exit bersih itu sebagai kegagalan seluruh sesi, lalu menghentikan
compositor, membatalkan timer, dan mengaktifkan TTY7; timer 5 jam bukan
penyebabnya. Launcher kini mempertahankan sesi compositor untuk exit status 0
dan mencatat agar Chrome dijalankan dari app launcher Flowork jika jendelanya
tidak muncul. Exit Chrome nonzero tetap dianggap gagal dan menjalankan cleanup
serta recovery.

Retry dari login TTY3 pukul 09:10 memakai durasi 120 detik dan `about:blank`.
Socket `wayland-1` lolos `wl_display.sync`, Chrome Wayland dan Slint shell
berjalan, Chrome tetap aktif selama uji, dan compositor menerima input
keyboard/pointer. Batas 120 detik selesai normal (`DRM session ended`, `Test
completed`), TTY7 kembali aktif, serta proses, socket dan profil sementara
dibersihkan pada versi launcher saat itu; launcher sekarang mempertahankan
profil khusus TTY3. Bukti ada di
transcript launcher dan
log compositor/browser.

Masih ada warning/error log yang perlu ditangani sebelum menutup gate: percobaan
menjadi DRM master ditolak (best effort), GDK mencatat assertion seat, Chrome
tetap mencatat peringatan Vulkan meski `--disable-vulkan` diberikan, dan GCM
melaporkan `DEPRECATED_ENDPOINT`. Saat timeout, Chrome juga melaporkan Wayland
`Broken pipe` ketika sesi compositor berakhir. Error-error tersebut tidak
menghentikan sesi 120 detik, tetapi hasil visual/scanout belum direkam dengan
screenshot; durasi proses dan protokol yang berhasil bukan bukti piksel
terlihat secara independen.

Saat mencoba unduh gambar, Chrome meninggalkan file sementara
`.com.google.Chrome.vpy4m3` (JPEG 441x453, 23,219 bytes) di `Downloads`;
file ini sengaja tidak dihapus. Karena uji dibatasi 120 detik, penghentian
Chrome saat timeout dapat membatalkan unduhan yang belum selesai. Ulangi unduh
dengan sesi uji yang cukup panjang dan cek hasil final sebelum menganggap
unduhan browser sudah lulus.

Percobaan berikutnya dimulai pukul 09:17 dengan batas 900 detik, tetapi komputer
direstart sebelum batas/timer 925 detik. Log tidak menunjukkan hasil unduhan
final. Dua file `.com.google.Chrome.*` yang tersisa dapat dibaca sebagai JPEG
(441x453 dan 387x516), artinya byte gambar sempat ditulis, bukan bukti Chrome
menyelesaikan unduhan atau memindahkannya ke nama final. Nemo 6.0.2 terpasang;
ketiadaan file manager bukan penyebabnya.

Log menerima klik dengan `hit_test=true`. Source review memastikan permintaan
fokus root toplevel setelah klik tidak mengganti fokus popup selama
`PopupKeyboardGrab` aktif; Smithay menolak perubahan fokus di luar popup dan
memulihkan root setelah grab selesai. Jadi perilaku itu bukan bukti bug popup.
Saya tidak mengubah aturan fokusnya. Sebagai gantinya, compositor kini mencatat
pembuatan/grab `xdg_popup` dan apakah target tiap klik memang popup, agar
reproduksi berikutnya bisa menunjukkan apakah dialog memakai jalur ini.

Ada GDK `gdk_seat_get_keyboard` assertion pada Chrome saat startup dan
berulang pada jendela GTK `nm-connection-editor`; jendela itu dipetakan sebagai
`xdg_toplevel` lalu dihancurkan sekitar empat detik kemudian. Log TTY3
10:04:08 yang lebih baru menunjukkan klik di dalam popup Chrome diterima,
kemudian backend `xdg-desktop-portal-gtk` mengeluarkan `Unhandled parent window
type`, `Failed to associate portal window with parent`, dan GDK seat
assertions. Ini mengarah kuat ke chooser/portal yang gagal di sesi Flowork,
bukan event klik yang hilang; metode D-Bus FileChooser dan hasil akhir Save
belum terekam. Log 10:03 juga menunjukkan VS Code mengaktifkan portal frontend
dan portal memilih GTK sebagai fallback FileChooser. Host hanya menyediakan
backend GTK, yang tidak terintegrasi dengan parent native Wayland Flowork.
Jangan menganggap fallback portal GTK berfungsi atau mengarahkan dialog ke
TTY7; backend chooser native Flowork belum tersedia.

User kemudian melaporkan dialog **Open Folder** VS Code terlihat tetapi freeze
dan folder tidak dapat dipilih. Ini sejalan dengan kegagalan portal/GTK di atas,
namun belum ada uji setelah perubahan untuk membuktikan perbaikan. Chrome dari
pencarian desktop dilaporkan berfungsi, sedangkan Chrome yang dijalankan
otomatis oleh `start.py` dengan URL awal gagal. Jalur Python memakai profil
sementara serta argumen Ozone/Vulkan/window tambahan, jadi hasil kedua cara
tidak boleh dianggap setara; bandingkan dalam tes TTY3 berikutnya.

Perbaikan fokus popup tidak menjelaskan file unduhan yang belum difinalisasi:
byte JPEG sempat ditulis, tapi Chrome tidak terbukti menyelesaikan/rename file.
Unduhan tetap perlu diuji terpisah dari dialog.

Jangan jalankan binary compositor dengan `sudo`, dari terminal emulator, atau
dari TTY lain. Script menolak kondisi itu. Sesudah konfirmasi, timer systemd
cadangan mengaktifkan kembali sesi TTY7 pada durasi tes + 25 detik. Saat selesai
atau `Ctrl+C`, proses tes dihentikan, profil Chrome sementara dibersihkan, dan
TTY7 diaktifkan kembali. (Perilaku profil sementara ini adalah catatan historis;
launcher saat ini mempertahankan profil khusus TTY3.) Desktop host dan sesi
VS Code tidak dihentikan. Pemulihan `loginctl` sudah diuji terpisah dari TTY3
ke TTY7.

Jika sebelumnya muncul pesan device TTY3 tidak bisa diakses, itu berasal dari
pengecekan permission `/dev/tty3` yang terlalu ketat. Versi launcher sekarang
memvalidasi terminal yang sudah diberikan oleh login shell (`stdin` pada
`/dev/tty3`) dan tidak mencoba membuka ulang device node tersebut.

Folder evidence `/home/mrflow/Downloads/tty3-evidence` sudah dikosongkan dari log dan screenshot.
Setiap pemanggilan launcher otomatis menyimpan transcript terminal lengkap
sebagai `launcher-<waktu>-<pid>.log`; path-nya dicetak saat mulai. Transcript
mencakup pemeriksaan awal, pilihan durasi, hasil preflight, pesan timer, error,
dan output compositor yang ditampilkan. URL tidak dicatat. Log pendamping
`preflight-browser-<waktu>-<pid>.log` berisi detail preflight DRM, sedangkan
`drm-browser-<waktu>-<pid>.log` berisi output compositor, Chrome, input dan
cleanup. Ketiga log tersimpan di folder evidence. Kalau preflight gagal, compositor
tidak dijalankan. Tidak perlu foto layar untuk diagnosis: setelah tes selesai,
beritahu saya dan saya bisa membaca file log terbaru langsung. Input browser
dapat diuji dengan mengklik address bar, mengetik URL, lalu menguji mouse/scroll
dan halaman web.

## Status uji terakhir

Uji Winit nested 10:41 (release terbaru, tanpa DRM takeover) mengonfirmasi
focus/maximize/restore/minimize klien Wayland lewat IPC dan capture PNG
1280x720 dengan CRC chunk valid setelah publikasi selesai. Logout IPC
membersihkan proses serta socket. Uji ini bukan pengganti tes TTY3. Runtime
tetap mencatat error GDK seat Chrome, warning Vulkan Ozone Wayland, dan error
GCM `DEPRECATED_ENDPOINT`; jangan menyatakan bersih sebelum didiagnosis.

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

Detail tes terbaru: drm-browser-20261215-065405-92436.log
dan preflight-browser-20261215-065405-92436.log.
Tes input sebelumnya:
drm-20261215-063952-87322.log.

Percobaan launcher 2026-12-15 08:53: preflight lolos, tetapi compositor
langsung berhenti karena binary release lama tidak dikompilasi dengan fitur
DRM. Timer cadangan mengembalikan TTY7; tidak ada shell/Chrome yang dimulai.
Binary release telah dibangun ulang dengan fitur yang benar, dan launcher kini
memeriksa kapabilitas DRM sebelum meminta konfirmasi. Pemeriksaan `--help`
melaporkan `Compiled DRM backend: enabled`; uji nyata ulang masih harus
dilakukan dari shell login TTY3. Bukti:
kegagalan sebelumnya,
build DRM, dan
capability check.

Perbaikan startup socket terbaru sudah diuji dengan server Wayland simulasi
yang sengaja terlambat siap dan dengan socket yang tidak pernah muncul.
Pengujian ulang pada compositor DRM nyata masih perlu dijalankan dari shell
login TTY3; jangan membuka `/dev/tty3` sebagai root untuk melewati permission.

Perbaikan non-DRM terbaru: compositor kini native-Wayland-only secara default.
XWayland hanya dicoba jika `FLOWORK_ENABLE_XWAYLAND=1` diberikan eksplisit;
nilai lain tidak mengaktifkan compatibility layer. Jika diaktifkan, executable
diperiksa sebelum spawn; kegagalan spawn tetap dilaporkan sebagai warning.
Perubahan ini divalidasi dengan 19 unit test default, 21 unit test dengan fitur
DRM, dan pemeriksaan formatting; tidak ada compositor DRM yang dijalankan.
Log:
default /
DRM-feature.
Launcher Slint native-only juga hanya menetapkan `GDK_BACKEND=wayland`;
fallback X11/`DISPLAY` hanya disetel bila private XWayland tersedia. Shell
lulus 53 unit test dan build:
test /
build.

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
app move policy,
shell drag,
warning startup Slint,
window-close panic, dan
IPC cleanup bersih. Uji nested ini bukan
bukti scanout/visual runtime DRM; Gate 2 tetap terbuka.

PoC renderer Slint/WGPU (15 Desember 2026) diuji di salinan terisolasi dengan
`renderer-femtovg-wgpu` + `unstable-wgpu-30` dan `SLINT_BACKEND=winit-femtovg-wgpu`.
Build `cargo check`/`cargo build` lulus tanpa warning/error. Screenshot nested
1280x720 menunjukkan shell ter-render:
nested-wgpu-poc-20261215-0758.png.
Tanpa capture, runtime WGPU berjalan lebih dari 20 detik dan berhenti lewat IPC
logout bersih. Capture IPC WGPU dan OpenGL kini menghasilkan PNG 1280x720,
compositor tetap berjalan tanpa error EGL, dan kedua sesi berakhir lewat IPC
logout bersih. Akar masalahnya adalah pemetaan PBO (`map_texture`) sebelum swap
yang mengubah EGL context; capture kini menyalin framebuffer sebelum swap, lalu
memetakan/menulis PNG sesudah swap. Skala/input/komposisi banyak window belum
diuji. Tidak ada perubahan fitur/dependency WGPU pada source produksi, dan tidak
ada DRM takeover.

Log PoC:
WGPU capture,
WGPU tanpa capture,
OpenGL stabil, dan
OpenGL capture sebelum perbaikan.
Regresi setelah perbaikan:
WGPU capture /
PNG dan
OpenGL capture /
PNG.

Window tracker dan status menu header juga sudah dipindahkan ke IPC privat
Smithay; fallback `wmctrl`/`xprop` di shell dihapus dan ketiadaan socket kini
menghasilkan error eksplisit. Uji nested mengonfirmasi list/focus/close pada
klien Alacritty Wayland, IPC menu terbuka/tertutup, capture 1280x720, dan logout
bersih tanpa error `xprop`:
IPC menu/capture /
PNG dan
window list/focus/close.

## Catatan cleanup dan tes aktif (15 Desember 2026)

Log [tes 18.000 detik](../tty3-evidence/drm-browser-20261215-110238-69623.log)
menunjukkan bahwa tes TTY3 masih berjalan saat diperiksa; log belum berisi
hasil akhir. Error GDK seat, peringatan Vulkan, dan error GCM yang tercatat
tetap merupakan temuan terbuka, bukan bukti bahwa scanout visual atau portal
sudah berfungsi.

Launcher sekarang menutup grup proses Chrome delapan detik sebelum compositor
mencapai batas waktu, lalu menunggu seluruh grup berakhir meskipun proses
launcher Chrome sendiri sudah keluar. Ini menghindari penghentian compositor
lebih dulu yang dapat menghasilkan `Broken pipe` dari klien dan mencegah child
browser tertinggal. Regresi proses-grup lulus melalui
`python3 -m unittest -v /home/mrflow/Downloads/tty3-tools/test_start.py`;
`py_compile` juga lulus. Perubahan ini hanya berlaku untuk pemanggilan
launcher berikutnya; tidak mengubah tes TTY3 yang sedang berjalan. Validasi
runtime setelah perubahan masih pending, dan tidak ada DRM takeover tambahan
yang dilakukan.

## Langkah migrasi berikutnya: screenshot header native

Tombol kamera header Slint kini menggunakan fungsi capture yang meminta frame
langsung dari Smithay melalui socket IPC privat; PNG disalin ke
`~/Pictures/Screenshots`, file sementara compositor dibersihkan, dan hasil atau
error ditampilkan sebagai status. Pemanggilan utility Gtk screenshot lama
dihapus dari callback shell. Tes regresi menggunakan server IPC simulasi
memverifikasi permintaan `capture`, publikasi file lengkap, dan cleanup sumber;
signature PNG diperiksa sebelum publikasi; seluruh 57 tes Slint lulus,
formatting bersih, dan `git diff --check` bersih.

Ini belum menguji tombol pada runtime TTY3. Tes lima jam yang sudah aktif
menggunakan proses shell lama dan sengaja tidak diubah. Uji berikutnya harus
memastikan tombol menyimpan PNG yang valid; pemilihan area dan salin ke
clipboard masih blocker dan belum diimplementasikan pada jalur Slint/Smithay.
