# Flowork Slint Desktop Shell

Shell desktop Flowork menggunakan Rust dan Slint 1.19.1 di atas compositor
Flowork berbasis Smithay. Shell ini mengelola panel, launcher, file manager,
tema spatial, dan aksi desktop; compositor tetap menangani jendela dan sesi
Wayland.

Build Slint shell hanya mengaktifkan backend Winit Wayland; backend X11 Slint
tidak disertakan. Patch lokal pada `i-slint-backend-winit` mempertahankan
clipboard `smithay-clipboard` pada Wayland dan mengaktifkan `arboard` hanya
bersama feature X11 eksplisit. Dependency graph Linux Wayland (termasuk
`renderer-wgpu`) kini tidak memuat `arboard`, `x11rb`, atau `x11-dl`. Jalur
clipboard lintas-aplikasi tetap harus divalidasi saat runtime. Dukungan
kompatibilitas XWayland, bila dibutuhkan aplikasi lain, tetap dikendalikan
compositor dan terpisah dari backend shell.

Jalankan dari root repository:

```sh
cargo run --manifest-path engine/flowork-slint-preview/Cargo.toml
```

Preview saat ini menampilkan tema spatial berlayer dengan header TopBar dan
panel AgentPanel dari tema baru. Pesan dikirim secara asynchronous ke CLI
`/usr/local/bin/mrflow` dalam format stream JSON; jawaban asli ditampilkan
langsung di panel. Sesi menyimpan ID engine agar percakapan dapat dilanjutkan.
Aktivitas tool ditampilkan ringkas dengan status berjalan/selesai/gagal;
reasoning internal dan keluaran mentah tool tidak ditampilkan.
Konten visual di dalam tag `<present title="...">...</present>` membuka popup
Presentation Stage native Spatial dengan kontrol zoom, salin, tutup, dan Escape;
payload presentasi tidak ikut ditampilkan sebagai teks chat biasa.
Tombol Chats juga memuat arsip
percakapan Mr. Flow dari `~/.flowork/history/chats/mrflow/*.jsonl` secara
read-only; chat baru tetap disimpan terpisah di konfigurasi preview. Voice
mengaktifkan keluaran TTS berangsur saat kalimat jawaban tersedia sekaligus
mempertahankan teks jawaban sebagai subtitle. Attach membuka File Browser Spatial;
aktifkan file dengan klik ganda untuk melampirkannya, lalu kirim dengan tombol panah.
Screenshot meminta output frame langsung dari compositor Smithay melalui IPC
Wayland privat, menyimpan PNG, lalu melampirkannya ke pesan berikutnya. Tombol panah
atas/bawah di sisi riwayat menggulir percakapan panjang. Jalur screenshot ini aktif
saat shell berjalan di dalam compositor Smithay Flowork; tidak ada fallback GTK/X11.
Tombol kamera di header juga memakai IPC screenshot Smithay yang sama dan
menyimpan tangkapan seluruh output di `~/Pictures/Screenshots`, dengan status
berhasil/gagal langsung di header; capture berjalan asynchronous agar UI tidak
terkunci saat menunggu compositor. Pemilihan area dan clipboard belum dipindahkan
ke UI Slint, sehingga utility screenshot GTK lama tidak lagi dipanggil dari shell.
Window tracker dan status input menu header juga memakai IPC privat Smithay saja;
operasi window melaporkan error bila socket compositor tidak tersedia, tanpa
fallback `wmctrl`/`xprop`.
Shortcut desktop XFCE `Web Browser` diarahkan ke aplikasi default HTTP/HTTPS
secara langsung, bukan menjalankan `exo-open`; browser Chromium di sesi nested
mendapat profil privat dan dipaksa memakai Wayland agar tidak meneruskan
permintaan ke instance host.
Saat File Manager dibuka dari Search maupun jalur lain, fokus keyboard
dipindahkan ke panel File Manager agar shortcut internal seperti Ctrl+C, Ctrl+X,
dan Ctrl+V diterima konsisten.
Input teks Slint memakai clipboard Wayland compositor; dukungan
`wl_data_device` compositor diperlukan untuk paste teks dari aplikasi native
seperti Chrome. Uji interaksi lintas-aplikasi runtime tetap diperlukan.
Penyalinan snippet kode dan path menggunakan `wl-copy` saja; kegagalan
melaporkan error dan tidak beralih ke `xclip` atau `xsel`. Clipboard internal
Copy/Cut File Manager tetap terpisah dari system clipboard Wayland.
Klien yang diluncurkan dari sesi native-only menerima `GDK_BACKEND=wayland`
dan tanpa `DISPLAY`; fallback GTK X11 hanya diberikan jika compositor
menyediakan private XWayland display secara eksplisit.
Menu jaringan header mengendalikan radio Wi-Fi melalui NetworkManager `nmcli`
dan menampilkan error kontrol secara langsung; pengelolaan profil, pemindaian,
dan penyambungan jaringan belum tersedia sebagai UI native.
Kontrol Chats/Connector/Voice/New, judul `Session: ...`, dan notifikasi disembunyikan
saat panel riwayat ditutup, sedangkan input ringkas untuk membuka chat kembali tetap
tersedia. Panel atas dan chat lama disembunyikan agar tidak menimpa tema.

Tema Spatial menjadi acuan visual utama shell. Palet midnight-blue/cyan dan
tipografi bersama didefinisikan di `ui/theme.slint`, lalu dipakai oleh
permukaan shell seperti file manager, menu kontekstual, status, dan dialog.

Backend desktop tetap tersedia; tema visual tidak menjalankan workflow menu.
Jendela preview tetap dikelola oleh compositor yang sedang digunakan.
Menu Start/applications, taskbar/window list, status, power/session, dan context
menu harus tetap memakai menu bawaan theme/desktop; jangan menggantinya dengan
menu Slint atau menu custom. Connector adalah satu-satunya pengecualian untuk
UI/menu custom.

Tema spatial Slint memakai layer gambar terpisah di `assets/spatial-theme/`.
`ui/components/spatial-scene.slint` dan `ui/components/menu-tree.slint`
menambahkan cahaya hover serta animasi buka/tutup menu; delapan item workflow
memakai hitbox klik yang disejajarkan dengan tombolnya dan memanggil handler
workflow. Saat menu ditutup, hanya tombol hub yang tetap terlihat. SearchBar tema
menerima input dan menampilkan hasil dari launcher aplikasi yang sudah ada. Chat memakai CLI
Mr. Flow yang terpasang, sedangkan File Manager tetap tersedia di source. Tema
ini tidak memerlukan GTK maupun webview.
Permukaan translucent tetap punya warna dasar agar tetap terbaca tanpa blur
compositor.

## Experimental Slint WGPU build

The `renderer-wgpu` Cargo feature enables Slint's `renderer-femtovg-wgpu` with
`unstable-wgpu-30`. It is opt-in; the default build and renderer are unchanged.
Build-check it with:

```sh
cargo check --locked --manifest-path core/engine/flowork-slint-preview/Cargo.toml \
  --features renderer-wgpu
```

The feature has passed compile/build checks and a bounded 12-second Wayland
startup smoke test using `SLINT_BACKEND=winit-femtovg-wgpu`. The smoke test
confirmed that the process stayed alive until its timeout; it did not verify
visual output, input, presentation, or multi-window behavior. Run it only as a
nested Wayland client:

```sh
SLINT_BACKEND=winit-femtovg-wgpu cargo run --locked \
  --manifest-path core/engine/flowork-slint-preview/Cargo.toml \
  --features renderer-wgpu
```

Runtime input, presentation, visual output, and multi-window validation are
still required before enabling this renderer by default or using it for a
production session. Do not start a DRM session for this check.

Di desktop pengembangan, shell Spatial berjalan maximized pada work area agar
panel header native tetap berada di atasnya ketika area desktop diklik.

Untuk paket desktop OTA, executable release disimpan di direktori proyek sebagai
`flowork-slint-preview` (bukan di `target/`, yang memang dikecualikan dari mirror).
Updater membuat snapshot file lama sebelum mengganti executable; rollback delta
terakhir dapat dilakukan dengan `flowork-update --rollback`.

Pada mesin pengembangan Flowork, shell Spatial diaktifkan melalui user service
`flowork-spatial-desktop.service` yang dipanggil dari XDG Autostart setelah sesi
grafis siap. Untuk kembali ke desktop sebelumnya, tutup jendela dengan Alt+F4.
Untuk menonaktifkan autostart, hapus atau nonaktifkan
`~/.config/autostart/flowork-spatial-desktop.desktop`; tema lama tetap dipasang
sebagai fallback sampai tema Spatial dinyatakan stabil.
