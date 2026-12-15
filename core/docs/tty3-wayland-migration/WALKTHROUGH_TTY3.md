# Walkthrough diagnosis Flowork di TTY3

Dokumen ini merangkum bukti terbaru, sisa masalah, dan urutan uji berikutnya
untuk migrasi Flowork ke Smithay + Slint tanpa mengganggu sesi desktop TTY7.
TTY7 wajib dipertahankan tanpa perubahan sebagai fallback sampai TTY3 stabil;
launcher hanya boleh mengaktifkannya kembali saat pemulihan.
Log dan screenshot tidak disimpan di folder dokumentasi ini; launcher TTY3
menulis bukti ke `/home/mrflow/Downloads/tty3-evidence`.

Dokumen walkthrough lama tidak ditemukan di folder `tty3`; dokumen roadmap,
inventaris, README, dan handoff tetap dipertahankan.

## Temuan utama: tes TTY3 terakhir memakai release lama (build sudah diperbarui)

Launcher TTY3 di `Downloads/tty3-tools/start.py` secara eksplisit menjalankan:

- `DESKTOP-AGENT/core/engine/flowork-compositor/target/release/flowork-compositor`
- `DESKTOP-AGENT/core/engine/flowork-slint-preview/target/release/flowork-slint-preview`

Waktu modifikasi release shell yang diperiksa saat walkthrough ini dibuat adalah
08:57 dan compositor 09:38. Perubahan source terbaru belum masuk ke release saat
tes TTY3 pukul 10:24, sehingga tes itu tidak menguji source terbaru. Pada 10:39,
keduanya dibangun ulang dengan Rust stable dan `--locked`; waktu modifikasi
binary release kini lebih baru dari source. Pemeriksaan `--help` mengonfirmasi
`Compiled DRM backend: enabled`. Ini memperbaiki ketidakcocokan source/release,
tetapi belum membuktikan hasil runtime setelah rebuild.

Selain itu, tes TTY3 pukul 10:24 meluncurkan Chrome langsung dari launcher tes.
Tes tersebut tidak menguji alur aplikasi melalui launcher Slint, sehingga tidak
memvalidasi perubahan D-Bus pada `src/launcher.rs`, alur GitHub sign-in VS Code,
atau klik tombol taskbar Slint.

Laporan terbaru user membedakan jalur Chrome: Chrome yang dibuka dari pencarian
desktop bisa dipakai, tetapi Chrome yang dimulai otomatis oleh `start.py`
dengan URL awal gagal saat alur Save/unduh. Keduanya tidak identik: launcher
Python memberi `--ozone-platform=wayland`, `--disable-vulkan`, profil sementara
di `XDG_RUNTIME_DIR`, `--no-first-run`, `--no-default-browser-check`,
`--new-window`, dan URL awal; launcher desktop memakai perintah desktop entry
tanpa argumen-argumen tersebut. Ini mempersempit reproduksi ke jalur peluncuran,
profil, atau URL awal, tetapi belum mengisolasi penyebab.

User juga melaporkan dialog **Open Folder** VS Code muncul tetapi membeku dan
tidak dapat memilih folder. Ini konsisten dengan log TTY3 10:03–10:04: portal
memilih backend GTK untuk FileChooser, portal GTK gagal mengaitkan dialog ke
parent Wayland, dan GDK mencatat seat assertions. Belum ada bukti bahwa
perbaikan aplikasi atau compositor telah diuji setelah laporan tersebut.

## Yang sudah terbukti

- Tes TTY3 pukul 11:00 menerima durasi `18000` dan timer recovery
  `18025` detik berhasil dipasang. Compositor membuka DRM dan Wayland sync
  selesai, tetapi proses Chrome keluar dengan status `0` saat startup. Launcher
  lama memperlakukan exit bersih itu sebagai kegagalan seluruh tes; cleanup
  menghentikan compositor, membatalkan timer, lalu mengaktifkan kembali TTY7
  kira-kira empat detik setelah start. Jadi durasi lima jam tidak kedaluwarsa.
- Launcher diperbaiki agar exit Chrome status `0` tidak membatalkan sesi TTY3.
  Sesi tetap berjalan sampai durasi compositor; bila jendela Chrome tidak
  muncul, output memberi instruksi untuk meluncurkannya dari app launcher
  Flowork. Exit Chrome nonzero tetap menghentikan tes dan menjalankan recovery.
  Perilaku baru sudah diverifikasi dengan tes helper lokal, belum direproduksi
  pada TTY3/DRM.
- Build/debug Slint berhasil dan seluruh 56 tes lulus; formatting bersih.
- Compositor lulus 19 tes default dan 21 tes dengan fitur DRM.
- Build release compositor (`--features drm`) dan shell berhasil tanpa warning
  compiler; binary release compositor melaporkan DRM aktif. Tidak ada compositor
  yang dijalankan dalam langkah build ini.
- Uji tambahan Winit nested pada 10:41 memakai release terbaru tanpa DRM
  takeover. Klien Alacritty native Wayland diuji lewat IPC: focus, maximize,
  restore, minimize, dan pulihkan lewat focus; setiap state yang dilaporkan
  sesuai. Capture IPC, setelah menunggu publikasi atomik, lolos validasi CRC
  seluruh chunk dan menghasilkan PNG 1280x720. Klien ditutup dan compositor
  logout melalui IPC; proses dan socket privat bersih.
- Uji nested itu mencatat error Chrome GDK `gdk_seat_get_keyboard` dan warning
  kompatibilitas Vulkan pada Ozone Wayland, serta error jaringan GCM
  `DEPRECATED_ENDPOINT`. Itu blocker runtime yang masih perlu diagnosis; tes
  ini tidak menguji Save Chrome/OAuth dan bukan bukti scanout TTY3. Klik taskbar
  fisik belum dinyatakan lulus.
- Eksekusi ini tidak berada di TTY. Pemeriksaan menunjukkan sesi login TTY3
  tersedia tetapi tidak aktif (`tty7` aktif), dan launcher resmi menolak input
  non-TTY. Karena itu tes DRM/TTY3 tidak dijalankan atau dipaksakan dari sesi
  lain.
- Uji **nested Winit** terbaru berjalan di dalam window desktop, tanpa DRM
  takeover. IPC maximize, minimize, restore, dan unmaximize mengembalikan state
  yang sesuai; screenshot IPC menghasilkan PNG valid 1280x720.
- Uji nested berikutnya juga mengklik tombol taskbar Slint secara langsung:
  minimize mengubah state menjadi `is_minimized=true`, klik pemulihan
  memetakannya kembali, dan maximize/restore mengubah `is_maximized` sesuai.
  Jadi callback tombol taskbar bekerja pada uji nested; ini belum membuktikan
  koordinat/input atau perilaku binary DRM di TTY3.
- Uji TTY3 pukul 10:24 mencatat pembuatan `xdg_popup`, lalu klik di dalam popup
  dengan `hit_popup=true` dan `target_matched=true`. Ini membuktikan compositor
  mengarahkan event ke popup surface, bukan bahwa aksi Save selesai.
- Sesi nested dan proses klien uji ditutup bersih. Sesi desktop TTY7 tidak
  dihentikan.

## Masalah yang belum selesai

1. **Revalidasi runtime release/visual scanout TTY3:** tes sebelumnya memakai
   binary lama. Binary terbaru sudah dibangun, tetapi belum diuji ulang dari
   login TTY3; scanout visual dan teks widget masih belum diverifikasi. Jangan
   jalankan DRM takeover tanpa izin eksplisit user.

2. **Save/unduh Chrome:** belum ada bukti file hasil tersimpan dengan nama akhir.
   Log TTY3 pukul 10:04 menunjukkan klik pada popup Chrome berhasil diarahkan
   (`hit_popup=true`, `target_matched=true`). Tepat sesudah klik itu, backend
   `xdg-desktop-portal-gtk` melaporkan `Unhandled parent window type`,
   `Failed to associate portal window with parent`, lalu GDK seat assertion.
   Urutan ini kuat mengarah ke dialog/portal chooser yang macet, bukan klik menu
   yang hilang; tetapi log belum merekam pemanggilan metode `FileChooser` atau
   bukti file unduhan final.
3. **GitHub sign-in VS Code:** belum direproduksi dengan VS Code pada binary
   terbaru. Belum diketahui apakah VS Code gagal memanggil handler browser,
   handler membuka browser di sesi yang salah, atau OAuth berhenti pada tahap
   lain. Pemeriksaan konfigurasi host menunjukkan HTTPS default ke
   `google-chrome.desktop` dan skema `vscode://` ke handler VS Code; itu belum
   membuktikan kedua proses tampil pada sesi TTY3 atau alur OAuth selesai.
   User kini juga melaporkan dialog **Open Folder** VS Code tampil tetapi freeze
   dan folder tidak dapat dipilih. Log portal GTK di bawah memberi petunjuk
   kuat, tetapi belum ada tes perbaikan.
4. **Minimize/maximize melalui taskbar:** klik tombol taskbar langsung dan
   perubahan state lulus di uji nested. Perilaku pada binary release TTY3 masih
   perlu diuji langsung.
5. **Move/resize:** source compositor menerima permintaan move/resize Wayland
   dengan pointer grab yang valid, tetapi interaksi drag/resize belum
   direproduksi ulang setelah perubahan. Callback move/resize klien XWayland
   belum diimplementasikan.
6. **Portal di TTY3:** hasil routing portal belum diketahui. Backend GTK host
   sebelumnya terikat ke TTY7. Pada log launcher TTY3 pukul 10:03 VS Code
   mengaktifkan portal frontend; portal memilih `gtk.portal` sebagai fallback
   FileChooser. Pada 10:04, setelah klik di menu Chrome, backend GTK gagal
   mengaitkan dialog ke parent window dan mencatat GDK seat errors. Ini bukti
   kuat jalur chooser saat ini tidak cocok dengan sesi/compositor Flowork,
   meskipun log tidak menunjukkan metode D-Bus `FileChooser` secara langsung.
   Satu-satunya backend terpasang ialah GTK; belum ada backend chooser native
   Flowork. Perubahan source launcher agar aplikasi mewarisi user D-Bus session
   tidak mengganti backend portal dan belum membuktikan chooser dapat dipakai.
   Jangan menutupi masalah dengan mengarahkan portal ke sesi TTY7.
   Log juga mencatat `xdg-document-portal` gagal memasang FUSE pada
   `/run/user/1001/doc` (`Permission denied`), yang dapat mengganggu alur portal
   dokumen; hubungan langsungnya dengan dialog folder belum terbukti.
7. **Validasi DRM:** tes TTY3 mencatat warning `Unable to become drm master`.
   Sesi selesai dan TTY7 dipulihkan, tetapi output visual independen dan
   penyelesaian interaksi yang diminta tetap harus dibuktikan. Jangan abaikan
   warning; catat dan diagnosis sesuai aturan roadmap.

Kontrol radio Wi-Fi pada header kini memakai `nmcli` langsung, bukan
`nm-connection-editor`; tes parser radio termasuk dalam 56 tes shell. UI toggle
belum diuji runtime dan belum menggantikan pemilihan profil, scan/connect,
password, atau portal jaringan.

## Langkah berikutnya

### 1. Build release terbaru (selesai; runtime belum diuji)

Kedua binary release telah dibangun dengan toolchain stable dan `--locked`.
Waktu modifikasi binary lebih baru dari source, dan `flowork-compositor --help`
melaporkan `Compiled DRM backend: enabled`. Build ini tidak menjalankan
compositor dan tidak menguji output visual.

### 2. Uji ulang hanya dengan persetujuan user

Jangan melakukan DRM takeover tanpa izin eksplisit. Jika user memilih menguji:

1. Login sebagai `mrflow` langsung di TTY3.
2. Jalankan `python3 /home/mrflow/Downloads/tty3-tools/start.py`.
3. Masukkan durasi dalam detik: minimum 60 dan maksimum 18.000 (5 jam).
   Pemulihan TTY7 otomatis dijadwalkan 25 detik setelah batas tes; pada batas
   maksimum, timer recovery berjalan setelah 18.025 detik.
4. Jangan hentikan atau ubah compositor, shell, service, maupun konfigurasi
   TTY7. Sesi itu harus tetap utuh sebagai fallback; launcher hanya
   mengaktifkannya kembali saat pemulihan.
5. Uji satu alur pada satu waktu. Catat apakah aplikasi yang dibuka berasal dari
   launcher Flowork atau diluncurkan langsung.
6. Pastikan TTY7 kembali aktif dan tes/proses/socket selesai bersih. Jangan
   memperpanjang durasi untuk mengejar beberapa kasus sekaligus.

### 3. Reproduksi dan catat kasus secara terpisah

- **Save gambar Chrome:** lakukan satu Save, tunggu hasilnya, lalu periksa file
  final dan ukurannya. Catat apakah chooser tampil, apakah tombol bereaksi, dan
  apakah portal request terlihat di log.
- **GitHub sign-in VS Code:** buka VS Code melalui launcher Flowork, mulai sign
  in satu kali, lalu periksa apakah browser dibuka di sesi yang sama dan apakah
  callback kembali ke VS Code.
- **Window controls:** klik minimize, pulihkan dari taskbar, maximize, lalu
  restore; catat respons UI dan state compositor.
- **Move/resize:** uji drag pada titlebar dan resize dari tepi native Wayland
  window; jangan anggap unit test geometri sebagai uji interaksi.

Kontrol radio Wi-Fi header sudah dipindahkan dari `nm-connection-editor` ke
`nmcli` dan memiliki error UI; tes/build lulus, tetapi interaksi UI belum diuji.
Perubahan ini tidak menyediakan pengelolaan profil atau chooser jaringan.

Jangan menyimpulkan semua kasus dari satu klik atau satu log. Simpan bukti
runtime hanya di `/home/mrflow/Downloads/tty3-evidence`, lalu perbarui roadmap
dan inventaris dengan hasil yang benar-benar teramati.

## Batas nested test

Nested Winit aman untuk uji shell, IPC, window state, dan capture tanpa
mengambil alih DRM/TTY. Uji itu **tidak** membuktikan scanout DRM, portal host
TTY3, Save Chrome, OAuth VS Code, atau klik fisik pada layar TTY3. Gunakan
nested untuk regresi awal, lalu lakukan DRM hanya dengan izin dan timer recovery.

## Rujukan

- [README prosedur TTY3](./README.md)
- [Roadmap migrasi dan status gate](./ROADMAP_X11_GTK.md)
- [Inventaris X11/GTK dan status interaksi](./X11_GTK_INVENTORY.md)
- [Handoff untuk agen berikutnya](./HANDOFF_AGEN_BERIKUTNYA.md)
- Launcher TTY3: `/home/mrflow/Downloads/tty3-tools/start.py`
- Log TTY3 terbaru saat penulisan: `/home/mrflow/Downloads/tty3-evidence/drm-browser-20261215-102428-46658.log`
