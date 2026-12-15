# Checklist Migrasi GTK, Cinnamon, dan X11

**Target:** Smithay + Slint/wgpu. Audit rinci: [X11_GTK_INVENTORY.md](./X11_GTK_INVENTORY.md).  
**Aturan:** jangan jadikan X11/GTK fallback permanen; jangan purge paket atau cutover login sebelum replacement dan recovery teruji. TTY7 jangan disentuh.

## Belum selesai

- [ ] Luluskan gate visual/scanout DRM dan parity WGPU: capture TTY3 terbaru memuat UI 2560x1080 tetapi teks Slint tampak terbalik; DRM master tidak didapat. Orientasi dan scanout fisik belum terbukti; jangan restart proses TTY3 aktif.
- [ ] Verifikasi runtime clipboard Wayland (copy/paste antar-klien, termasuk Slint ↔ aplikasi Wayland) pada sesi nested/DRM aman; kode memakai `smithay-clipboard`, tetapi jangan restart sesi TTY3 aktif untuk uji ini.
- [ ] Verifikasi interaksi UI picker 4K Slint secara langsung di TTY3 setelah pengguna restart PC (multi-select, audio, folder, cancel/status/error). Binary WGPU baru sudah ditempatkan pada path yang dipakai launcher tes TTY3; proses TTY3 yang berjalan tetap memakai image lama sampai restart/launch ulang. Binary lama disimpan untuk rollback; jangan ambil alih TTY/DRM secara manual.
- [ ] Migrasikan aplikasi/UI Flowork berbasis GTK/WebKit2GTK, HUD, tray, panel, notifikasi, dan pengaturan Cinnamon satu per satu. Pisahkan HUD Spatial yang dipensiunkan dari GTK `flowork-stage` yang masih terpasang dan dirujuk trigger browser; status runtime rinci ada di inventaris.
- [ ] Uji sesi Smithay + Slint, login, VT recovery, dan rollback tanpa mengganggu sesi pengguna; jangan alihkan display manager atau hapus GTK/X11 dari host sebelum gate lulus.
- [ ] Hapus XWayland dan sisa X11/GTK hanya setelah aplikasi konsumen, template, paket, dan reverse-dependency selesai diaudit.

## Selesai

- [x] Audit dependency/source, paket, sesi, proses dan batas bukti dicatat di [X11_GTK_INVENTORY.md](./X11_GTK_INVENTORY.md) dan [ROADMAP_X11_GTK.md](./ROADMAP_X11_GTK.md). TTY7 diverifikasi read-only; bukan fallback otomatis.
- [x] Slint memiliki feature opt-in `renderer-wgpu`; backend runtime dipilih eksplisit Wayland. WGPU belum menjadi default karena gate visual/DRM belum selesai.
- [x] Backend Slint dibatasi ke Wayland; `x11-dl` tidak aktif dan graph Linux Wayland tidak mengaktifkan `arboard`/`x11rb`. Record opsional/dev di Cargo.lock bukan dependency aktif.
- [x] XWayland Smithay hanya dikompilasi dengan `xwayland-compat` dan perlu `FLOWORK_ENABLE_XWAYLAND=1` saat runtime.
- [x] Backend nested Winit menjadi feature `nested-winit`. Build compositor DRM `--no-default-features --features drm` lolos dan graph-nya tidak memuat `winit`, `x11rb`, atau `x11-dl`.
- [x] QC kombinasi compositor `--no-default-features --features drm,xwayland-compat`: 21/21 tes dan `cargo check` lulus; graph tidak memuat Winit/`x11-dl`. `x11rb` tetap ada di graph compositor compatibility eksplisit, tidak lagi di graph Linux Wayland Slint default.
- [x] Setiap langkah build compositor memakai checkout bersih dari backup; tidak menjalankan ulang compositor, mengubah sesi, atau menyentuh TTY7.
- [x] Checklist diringkas, butir selesai dipindah ke bagian ini, dan perubahan tahap terbaru didorong hanya ke backup `citralona801/flow-project`.
- [x] Graph build Linux Wayland Slint tidak lagi mengaktifkan `arboard`/`x11rb`; backend clipboard tetap `smithay-clipboard`, dan feature X11 eksplisit tetap mengaktifkan `arboard`. Tiga varian `cargo check` lulus; 60 tes lulus dan satu tes lama gagal karena launcher 4K yang tidak tersedia pada backup checkout. Detail: [migration-step-07-slint-wayland-no-x11rb-20261215.log](../tty3-evidence/migration-step-07-slint-wayland-no-x11rb-20261215.log).
- [x] QC Slint step 08: 62/62 unit tests, `cargo fmt --check`, dan `git diff --check` lulus. Tes workflow 4K kini memverifikasi launcher terpasang/source jika tersedia atau error eksplisit jika tidak; ini memperbaiki asumsi tes pada checkout backup, bukan menyatakan UI 4K sudah termigrasi. Bukti: [migration-step-08-slint-4k-workflow-gate-20261215.log](../tty3-evidence/migration-step-08-slint-4k-workflow-gate-20261215.log).
- [x] Implementasi workflow 4K native Slint: multi-select gambar, picker audio, pemilihan folder output, nama MP4 unik, dan CLI renderer tanpa wrapper Zenity/GTK. 64 tes, WGPU `cargo check`, format, dan diff check lulus; render sintetis 3840x2160 dengan audio juga tervalidasi. Uji klik UI tetap gate terbuka. Bukti: [migration-step-09-native-4k-slint-20261215.log](../tty3-evidence/migration-step-09-native-4k-slint-20261215.log).
- [x] Uji renderer end-to-end dengan dua gambar + audio sintetis: memperbaiki filtergraph `visualizer=none` (split tak terpakai) dan persentase progress negatif; 3 tes Python lulus. Render konfigurasi default native workflow sukses dan `ffprobe` mengonfirmasi video 3840x2160 serta audio. Output sementara dibersihkan. Bukti: [migration-step-09-native-4k-slint-20261215.log](../tty3-evidence/migration-step-09-native-4k-slint-20261215.log).

## Bukti dan backup

- QC DRM tanpa Winit: [migration-step-05-compositor-drm-no-winit-20261215.log](../tty3-evidence/migration-step-05-compositor-drm-no-winit-20261215.log).
- QC DRM + XWayland compatibility dan pemetaan `arboard`/`x11rb`: [migration-step-06-drm-xwayland-compat-20261215.log](../tty3-evidence/migration-step-06-drm-xwayland-compat-20261215.log).
- Push backup wajib fast-forward ke `https://github.com/citralona801/flow-project`; token hanya dari `/home/mrflow/Downloads/token.txt`. Verifikasi SHA remote setiap push.
- Step 08–09 sudah dipush fast-forward hanya ke backup `citralona801/flow-project`; SHA remote terverifikasi `d73f5859b7686ba31f616f7450086aa583e02bbd`.
