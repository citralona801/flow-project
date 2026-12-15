# HAND OFF — Migrasi Desktop Spatial Flowork

Dokumen ini menjadi titik mulai untuk AI/pengembang berikutnya. Baca sebelum mengubah tema, chat, service, atau file boot/autostart.

## Arah proyek

Migrasikan desktop Flowork secara bertahap dari tema dan UI lama ke **tema Spatial baru**. Setelah pengganti siap dan teruji, hapus implementasi tema lama agar tidak ada UI duplikat yang berjalan di belakang.

Tujuan jangka panjang:

- Kurangi lalu lepaskan ketergantungan desktop pada cinamon, X11 dan GTK secara bertahap.
- Bergerak menuju compositor berbasis **Smithay** dan UI **Slint** dengan rendering **wgpu**.
- Jangan menghapus aplikasi, binary, atau data pengguna yang masih diperlukan hanya karena UI lamanya dipensiunkan.
- Jangan menampilkan reasoning privat/CoT atau output mentah tool ke dalam chat.

## ATURAN EMAS — migrasi dari X11 dan GTK

Flowork akan melepaskan ketergantungan pada **X11 dan GTK**, lalu menghapus keduanya secara bertahap setelah penggantinya siap. Arah ini adalah keputusan arsitektur yang tegas, bukan opsi yang dibatalkan setiap kali ada kendala.

- Untuk error atau fitur yang belum berjalan, **jangan mengembalikan, mengaktifkan kembali, atau memperbaiki X11/GTK sebagai solusi**. Cari akar masalah dan perbaiki atau implementasikan jalurnya pada **Smithay** (compositor) dan **Slint dengan rendering wgpu** (UI).
- Jangan menjadikan fallback ke X11/GTK sebagai hasil akhir atau alasan untuk menghentikan migrasi. Jika komponen lama masih diperlukan sementara selama transisi, pertahankan hanya dalam lingkup migrasi yang jelas dan lanjutkan penggantian menuju target.
- Migrasikan secara bertahap: audit dependensi dan dampak, siapkan serta uji pengganti, lalu hapus komponen X11/GTK yang sudah tidak diperlukan. Jaga pemulihan sistem dan data pengguna tanpa menjadikan pemulihan X11/GTK sebagai respons default.
- Setiap keputusan teknis dan penanganan error harus memprioritaskan target **Smithay + Slint + wgpu** dan tidak boleh diam-diam menggeser Flowork kembali ke desktop X11/GTK.

## Lokasi proyek yang ditemukan

- Repo utama Flowork OS: `/home/mrflow/flowork-os-repo`
- Source desktop Spatial yang dipulihkan: `/home/mrflow/Downloads/DESKTOP-AGENT/core/engine/flowork-slint-preview`
- ZIP desain Spatial: `/home/mrflow/Downloads/untitled.zip`
- Layer scene Spatial: `https://github.com/aolafiles-design/asset`
- Layer UI/agent: `https://github.com/aolafiles-design/aiagnt`
- Workspace Slint preview di dalam ZIP: `/home/mrflow/Documents/untitled/slint-project`
- Binary Spatial yang terpasang dan dijalankan: `/home/mrflow/.local/bin/flowork-spatial-desktop`
- Unit service Spatial: `/home/mrflow/.config/systemd/user/flowork-spatial-desktop.service`

### Source Spatial yang dipulihkan

Path lama `/home/mrflow/.local/share/Trash/files/DESKTOP-AGENT` dan Trash directory yang disebut di catatan sebelumnya tidak tersedia lagi. Source aplikasi berhasil dipulihkan dari repository `https://github.com/iffacs2/DESKTOP-AGENT` ke `/home/mrflow/Downloads/DESKTOP-AGENT` pada commit `7a3f6be59c548b0167e348bd691ba6b3f43da24b`. Checkout tersebut memuat source Slint/Rust, aset yang dirujuk build, serta source compositor Smithay.

`/home/mrflow/Documents/untitled/slint-project` adalah workspace preview terpisah di ZIP, bukan source Rust desktop aktif. Jangan gunakan file preview tersebut untuk menggantikan source aplikasi atau binary tanpa mencocokkan implementasi dan versinya.

Asset scene dan UI pada dua repo aolafiles-design di atas mempunyai nama file generatif; script `slint-project/scripts/setup-assets.sh` dalam ZIP mendokumentasikan pemetaan ke nama layer yang dipakai UI preview. Cocokkan hash/dimensi dan tata letak sebelum mengganti layer yang sudah dipakai aplikasi.

Jangan mengosongkan, menimpa, atau menghapus binary Spatial maupun source checkout sebelum build pengganti cocok dan diuji. Pertahankan perubahan lokal yang belum di-commit.

## Status runtime yang terakhir diperiksa

- `flowork-spatial-desktop.service`: **active**, enabled; menjalankan `/home/mrflow/.local/bin/flowork-spatial-desktop`.
- `flowork-neural-conduit.service`: **inactive dan masked**.
- `flowork-nitro-purge.service`: **inactive dan masked**.
- `getty@tty3.service`: **enabled dan active** sebagai prompt login biasa untuk uji migrasi; compositor tidak otomatis dijalankan.
- VT desktop aktif tetap `tty7`; VS Code/Copilot tidak di-restart. Pindah ke TTY3 dengan `Ctrl+Alt+F3`, kembali ke desktop dengan `Ctrl+Alt+F7`.
- Binari preflight DRM non-modeset dan compositor DRM bounded sudah dibangun pada `core/engine/flowork-compositor/target/release/`; tes DRM berfitur lulus 17/17. Paket development `libseat`, `libudev`, `libinput`, dan `libgbm` dipasang untuk build.
- Uji input TTY3 terbaru: preflight lolos, Slint shell berhasil dimap sebagai klien native Wayland, dan compositor berjalan hingga batas 60 detik. Log `Downloads/tty3/drm-20261215-063952-87322.log` mencatat motion libinput, hit-test ke shell, dua klik kiri dengan `hit_test=true`, `focus=true`, `target_matched=true`, serta event keyboard saat surface fokus (normal key path diteruskan). Cleanup berakhir `DRM session ended` tanpa `SessionLost`; timer pemulihan `loginctl` mengembalikan TTY7, desktop service tetap aktif. Ini memverifikasi routing event mouse dan keyboard dalam compositor, tetapi belum membuktikan visual scanout atau teks terlihat di widget. Warning gagal menjadi DRM master masih muncul; XWayland tidak tersedia dan peluncuran aplikasi GTK/Code menghasilkan GDK/portal errors. Jangan anggap aplikasi legacy atau scanout tervalidasi.
- Unit yang disimpan untuk pemulihan (jangan aktifkan tanpa permintaan):  
  `/home/mrflow/.config/systemd/user/flowork-neural-conduit.service.disabled`  
  `/home/mrflow/.config/systemd/user/flowork-nitro-purge.service.disabled`
- Binary/utilitas legacy dan data/riwayat dipertahankan; yang dipensiunkan adalah UI/service duplikatnya.
- Marker `/opt/floworkos/flowork.dev` ada (0 byte) dan menahan auto-update. **Jangan hapus** kecuali pengguna meminta auto-update diaktifkan kembali.
- Executable Spatial yang hidup terakhir diperiksa sebagai PID `2037`. Jangan restart saat ada turn atau pekerjaan pengguna yang sedang berjalan.

Status di atas adalah snapshot saat handoff ditulis; periksa kembali sebelum tindakan operasional.

## Chat Spatial dan scrollbar

Source chat Spatial berada pada checkout `DESKTOP-AGENT` yang dipulihkan. Perbaikan sebelumnya sudah dipasang ke `/home/mrflow/.local/bin/flowork-spatial-desktop`; tes Rust dan release build berhasil. Fix terbaru untuk menyembunyikan label sesi saat dock tertutup sudah lolos 53 tes dan release build. Binary baru dipasang di disk, tetapi proses desktop yang sedang berjalan tidak di-restart agar sesi VS Code/Copilot tetap aman.

Perbaikan menyembunyikan baris Chats/Connector/Voice/New, judul `Session: ...`, dan notifikasi saat panel riwayat tertutup; Attach memakai File Browser Spatial dan tombol kirim dapat mengirim lampiran tanpa teks. Voice mengirim jawaban terlihat ke TTS per kalimat, sambil mempertahankan teks subtitle. Riwayat chat kini memiliki tombol panah atas/bawah untuk menggulir percakapan panjang.

### Jangan reset sesi VS Code/Copilot saat me-restart desktop

Jangan samakan chat Mr. Flow dengan sesi VS Code/Copilot. Source checkout, build, tes, dan pembaruan binary di disk tidak memerlukan restart VS Code. Di sesi ini, VS Code berjalan sebagai proses anak dari `flowork-spatial-desktop.service`; me-restart service desktop dapat menutup VS Code dan mengganggu sesi Copilot. Karena itu:

1. Jangan restart `flowork-spatial-desktop.service` saat sesi VS Code/Copilot belum aman disimpan/ditutup. Restart service ini menghentikan proses anak VS Code; launcher dapat membuka VS Code baru tetapi itu bukan jaminan sesi Copilot aktif pulih.
2. Selesaikan perubahan, tes, dan build dahulu; pasang binary untuk penggunaan berikutnya tanpa me-restart proses desktop yang sedang berjalan.
3. Terapkan binary baru setelah VS Code dan turn Copilot aman ditutup secara normal, atau setelah proses VS Code dipisahkan dari service desktop dengan cara yang sudah diuji.
4. Jangan membunuh proses VS Code atau menganggap penyimpanan file source sebagai pengganti persistensi sesi Copilot.

Teks `Session: ...` pada dock tertutup berasal dari komponen [agent-panel.slint](core/engine/flowork-slint-preview/ui/components/agent-panel.slint). Komponen label kini memakai `visible: root.chat-history-open`, sama seperti toolbar. Fix label telah dipasang sebelumnya.

**Screenshot chat:** tombol kamera meminta capture frame melalui socket IPC privat compositor Smithay. Compositor membaca framebuffer dengan `ExportMem`, mengodekan PNG, lalu Slint menyalin hasilnya ke `~/Pictures/Screenshots` dan melampirkannya ke pesan berikutnya. Jalur ini tidak memakai GTK/X11/`grim`.

IPC capture telah diuji pada shell Slint nested: respons mengembalikan PNG valid yang menampilkan tema spatial dan panel Mr. Flow. Shell juga sekarang diluncurkan sebagai klien native Wayland jika XWayland tidak dapat dimulai saat startup. Uji compositor berakhir dengan `EGL_BAD_SURFACE`/`EGL_BAD_ALLOC` setelah sekitar 22 detik; klik kamera dari UI, kemunculan lampiran, dan pengiriman pesan belum diverifikasi.

**Batasan runtime penting:** sesi host sekarang belum memakai Smithay sebagai compositor desktop. `flowork-compositor.service` menjalankan script legacy yang memilih Picom/XFWM di `DISPLAY=:0`; source Smithay di repo adalah compositor nested opt-in. IPC capture tersedia saat shell berjalan sebagai child Smithay nested (`FLOWORK_SHELL_EXECUTABLE=...`), bukan di desktop host yang aktif. Jangan klaim screenshot berfungsi pada desktop host hingga shell dimigrasikan ke Smithay dan jalur UI diuji end-to-end. Jangan pulihkan capture GTK/X11.

Tombol panah scroll telah ditambahkan ke source, tetapi perlu verifikasi interaksi visual runtime:

1. Pastikan percakapan tetap memakai chat Spatial dan tidak memunculkan chat/bar prompt lama.
2. Pastikan tombol panah atas/bawah muncul untuk riwayat panjang dan menggulir percakapan.
3. Jalankan tes/build yang sesuai dengan source aktual.
4. Restart desktop hanya setelah sesi VS Code/Copilot aman ditutup atau dipisahkan dengan cara yang teruji; pastikan sesi Copilot tidak hilang.

## Repo Flowork OS dan kehati-hatian

Repo `/home/mrflow/flowork-os-repo` memiliki perubahan lokal terkait sesi, tema, Neural Conduit, Nitro Purge, dan manifest. Perubahan itu belum boleh dianggap selesai atau dibuang. Periksa `git status` dan diff sebelum mengedit; pertahankan perubahan yang sudah ada dan jangan melakukan reset/checkout massal.

Hindari mengaktifkan kembali Neural Conduit atau Nitro Purge hanya untuk menguji tampilan. Jangan menghapus aplikasi/data legacy yang masih diperlukan untuk migrasi.

## Langkah kerja berikutnya

1. Source utama berada di `/home/mrflow/Downloads/DESKTOP-AGENT`; pertahankan checkout dan perubahan lokalnya.
2. Selesaikan uji screenshot dari tombol kamera: pastikan lampiran terlihat dan dapat dikirim ke Mr. Flow. Atasi dahulu kegagalan EGL pada nested compositor tanpa me-restart sesi desktop/VS Code.
3. Migrasikan runtime host dari script X11/Picom ke compositor Smithay setelah nested compositor dan pemulihan sesi tervalidasi.
4. Verifikasi tombol scroll dan label `Session:` pada UI desktop live setelah perubahan bisa diterapkan tanpa kehilangan sesi Copilot.
5. Migrasikan fitur tema lama satu per satu; hapus hanya UI/aset/dependensi yang sudah tidak dipakai setelah pengganti stabil.
6. Perbarui dokumen handoff ini setiap kali source utama, status runtime, atau keputusan arsitektur berubah.

## Build workspace Slint yang ditemukan

README workspace menyebut Slint versi `1.19.1` dan `cargo run --release`, serta menyediakan `scripts/setup-assets.sh`. Namun karena file UI saat ini kosong dan aset belum ada, **jangan menganggap perintah tersebut sebagai build/test yang berhasil untuk desktop Spatial aktif**. Validasi dan perbaiki source terlebih dahulu.
