# Flowork patch

This is the Slint `i-slint-backend-winit` 1.19.1 crate, vendored so the
Wayland-only Flowork build does not enable `arboard` and its unconditional
Linux `x11rb` dependency. Wayland clipboard access continues to use
`smithay-clipboard` on the existing Winit Wayland connection.

The X11 feature still enables `arboard`; only the Wayland feature was decoupled.
The crate's upstream license files are retained unchanged.
