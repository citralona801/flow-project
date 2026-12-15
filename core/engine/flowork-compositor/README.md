# Flowork Compositor

This crate starts the first migration milestone: a Smithay compositor running
inside a normal Winit window under the current desktop session. It exposes a
separate Wayland socket, supports `wl_shm`, EGL/dmabuf client buffers, and
basic `xdg-shell` toplevel surfaces. Keyboard, pointer, and scroll input from
the Winit window is forwarded to the focused Wayland client, and frame
callbacks are sent after rendering. The compositor exposes the core
`wl_data_device` protocol and updates selection focus with keyboard focus so
native Wayland clients can share clipboard data.

The nested prototype currently uses full repaints instead of querying EGL
buffer age. On NVIDIA nested Wayland, `eglQuerySurface(EGL_BUFFER_AGE_EXT)`
intermittently returned `EGL_BAD_SURFACE`; using age `0` avoids that query and
keeps rendering correct at the cost of repainting the full output each frame.

The `nested-winit` Cargo feature is enabled by default for development and
continues to provide the nested test backend. Production DRM builds should
disable default features: this excludes Winit and its X11-related dependencies
from the compositor's dependency graph while keeping Smithay's DRM/EGL/GLES
renderer enabled.

## Optional DRM preflight

The compositor still defaults to the Winit nested backend. An opt-in,
non-modesetting preflight binary can verify that the active dedicated virtual
terminal has a libseat session and can open the seat's DRM card device nodes:

```sh
cargo run --manifest-path core/engine/flowork-compositor/Cargo.toml \
  --no-default-features --features drm-probe --bin flowork-drm-probe
```

Run this directly from the active `tty3`, not from a terminal emulator or
`tty1`. The probe refuses non-TTY, inactive-VT, and other-TTY execution. It
opens and closes DRM device nodes through libseat, but does not scan
connectors, initialize a renderer, or change display modes. It is only a
preflight; it does not enable the compositor's DRM backend.

## Experimental DRM backend

The Winit backend remains the default. The DRM runner is opt-in and requires
the `drm` feature. Its bounded test mode requires active `tty3` and an explicit
timeout from 1 to 18,000 seconds (five hours). It selects one GPU and one
connected output, initializes GBM/EGL rendering, and uses libinput and libseat
pause/activate events.

First run the non-modesetting preflight directly from the active `tty3`:

```sh
target/release/flowork-drm-probe
```

For an interactive Flowork TTY3 test, use the guarded launcher after preflight:

```sh
python3 /home/mrflow/Downloads/tty3-tools/start.py
```

The launcher validates the DRM build and active TTY, asks for explicit
confirmation, and arms a recovery timer for TTY7 before starting the compositor.
Do not invoke the DRM compositor directly on a live display: direct invocation
does not arm a recovery timer.

Build the DRM compositor without the nested Winit/X11 dependency path:

```sh
cargo build --release --no-default-features --features drm \
  --bin flowork-compositor
```

Build the companion preflight binary with:

```sh
cargo build --release --no-default-features --features drm-probe \
  --bin flowork-drm-probe
```

Do not launch either from `tty1`, a terminal emulator, or a systemd unit. Both
programs reject other contexts; the probe only opens and closes DRM devices
through libseat and never modesets. After preflight succeeds, compositor startup
scans connectors and may modeset the selected output. The run exits after its
60-second timeout and releases the libseat DRM device. If the screen goes blank,
wait for timeout or press Ctrl+C; then return to the existing desktop with
Ctrl+Alt+F7. VT pause stops rendering and input; activation reinitializes output
state before rendering resumes.

TTY3 input-test result (2026-12-15): preflight opened `/dev/dri/card1`. The
bounded compositor initialized GBM/EGL with the NVIDIA GeForce RTX 4060,
selected `HDMI-A-1` at `2560x1080`/60 Hz, launched the Slint shell as a native
Wayland client, and ended after its 60-second bound. Libinput motion reached the
compositor; pointer hit-testing found the shell surface, and left-button events
reported `hit_test=true`, `focus=true`, and `target_matched=true`. A keyboard
event was received while the Wayland surface had focus and followed the normal
forwarding path. The compositor dropped its DRM device and logged
`DRM session ended; compositor resources are released` without `SessionLost`,
verifying the cleanup fix on TTY3. The 75-second `loginctl` recovery timer was
verified separately, and the test
returned to tty7 with the desktop service still active. These logs validate
input event routing, not visual cursor/scanout or text appearing in a widget.
Startup still warns that it could not become DRM master. XWayland is unavailable
in this environment; a GTK/Code app launch produced GDK/portal errors and is not
validated by this native Slint input test.

Native Wayland is the default. To opt in to the temporary XWayland compatibility
layer for an inventoried legacy application, set
`FLOWORK_ENABLE_XWAYLAND=1` in the compositor environment. Without that exact
value, the compositor does not attempt to spawn XWayland. When opted in, it
checks for the executable before startup and records its absence at info level.
If the executable is present but spawning it fails, that remains a warning and
must be diagnosed. Do not use this compatibility switch as a fallback for
Flowork's own shell or panel.

For a bounded DRM build that explicitly needs XWayland compatibility, use
`--no-default-features --features drm,xwayland-compat`. This retains the
compatibility-only `x11rb` dependency but does not compile the nested Winit
backend. Keep this feature off for the native-only DRM build.

Shutdown diagnosis update (2026-12-15): Smithay's `LibSeatSession` holds a weak
reference to the libseat owner, which is retained by its session notifier. The
DRM runner previously removed that notifier before explicitly closing the DRM
device, allowing the close to fail with `SessionLost`. Cleanup now retains the
notifier until after `Session::close`. The DRM-feature test suite passes 17/17, the release
compositor builds successfully, and the bounded TTY3 run ended cleanly without
`SessionLost`.

The DRM-master warning is emitted by Smithay 0.7's `DrmDeviceFd::new`: it
attempts `acquire_master_lock`, logs a warning if that best-effort attempt
fails, and continues as unprivileged because newer kernels may allow DRM
operations when no other master exists. Smithay does not include the underlying
errno in this warning. Therefore the warning alone does not establish that
another process owns the device or that modesetting failed. Read-only
inspection while the host is on tty7 showed Xorg owning `/dev/dri/card1`, but
that does not establish ownership during the earlier TTY3 test. Verify actual
modesetting/visual scanout in a bounded TTY3 run; record a fatal modeset error
if one occurs.

### Persistent tty1 login session

The system starts an autologin shell on `tty1`. The user's login profile starts
`flowork-session.sh`, which runs:

```sh
flowork-compositor --backend drm --session
```

Unlike the bounded test mode, this has no runtime limit. It is accepted only
from the active local logind user session attached to `/dev/tty1`; it verifies
the terminal, session leader, seat, and active VT before opening DRM. It
rejects root, terminal-emulator launches, inactive sessions, and systemd
services. SIGINT and SIGTERM trigger compositor and shell cleanup. The session
launches the installed Slint shell as its Wayland desktop; it does not start
or depend on another compositor.

The host boots to `multi-user.target`, starts only the autologin `getty@tty1`,
and does not start SDDM. This avoids SDDM's Xorg greeter on `tty2`; `tty3` is
reserved for an explicitly started migration test and is not used by the
desktop session. The current development host has `getty@tty3` enabled as a
plain login prompt only; it does not autostart Smithay or change the boot
target. Switch to it with Ctrl+Alt+F3 and return to the current desktop on
tty7 with Ctrl+Alt+F7. Legacy session files have been removed; Flowork Smithay
is the selected Wayland desktop session.

The bounded DRM renderer has now been exercised on this display and GPU, but
visible scanout, input devices, and VT recovery with the Slint shell have not
been validated. A successful renderer startup is not proof that the desktop is
ready for migration; preserve the bounded TTY3 smoke test and recovery checks.

For DRM testing, the compositor overlays a small high-contrast crosshair
whenever the client has not hidden the cursor, including over client-provided
cursor surfaces. This diagnostic fallback keeps the pointer visible while
client cursor rendering is being validated.

Validated `xdg_toplevel.move` requests move a window while the initiating
pointer button is held. New toplevels are given an initial size based on the
output and placed separately so multiple clients can remain visible. A
not-yet-committed toplevel reserves its suggested initial size, preventing
overlap when clients are created concurrently.
`xdg_toplevel.resize` requests use a validated pointer grab and resize the
window interactively. Initial configure and resize limits honor the client's
committed minimum and maximum size hints per axis. The compositor keeps a
64-pixel minimum on axes without a client minimum; when a client's maximum is
below that effective minimum, the minimum takes precedence.

Initial `xdg_popup` support tracks nested popups, constrains their placement
to the output, handles reposition requests, and uses Smithay's popup grabs.
The native popup demo has been used to validate nested popup dismissal,
repositioning, edge placement, and keyboard focus return. This remains a nested test mode: with the default Winit backend it does not
take over DRM/TTY or replace the active desktop session.

## Run

From the repository root:

```sh
cargo run --manifest-path core/engine/flowork-compositor/Cargo.toml
```

The compositor logs its private socket name, for example `wayland-2`. In a
second terminal, launch a Wayland client with that socket. For example:

```sh
WAYLAND_DISPLAY=wayland-2 alacritty -e sh -lc 'printf "Smithay render test\n"; sleep 10'
```

Replace the example socket with the name printed at startup. Alacritty and the
Flowork Slint preview have both rendered successfully as nested clients.
Use the test procedures below to validate popup behavior, keyboard focus, and
multiple clients. New application windows are initially sized to about 80% of
the work area and centered. Native Wayland toplevels can request interactive
move and resize when they hold a valid pointer grab; the compositor keeps them
within the output work area.
Do not move on to a separate DRM/TTY experiment until the nested roadmap
criteria are complete.

## Opt-in Slint shell

The installed Flowork Slint Preview can be started as the nested compositor's
fullscreen shell client:

```sh
FLOWORK_SHELL_EXECUTABLE=/opt/floworkos/engine/flowork-slint-preview/target/debug/flowork-slint-preview \
  cargo run --manifest-path core/engine/flowork-compositor/Cargo.toml
```

The compositor gives that process its private `WAYLAND_DISPLAY`, sets
`FLOWORK_NESTED_SHELL=1`, removes the host `DISPLAY`, and
starts a private XWayland server. It passes the resulting X11 display to the
shell as `FLOWORK_NESTED_X11_DISPLAY`. Applications launched by the shell use
the private Wayland socket and private XWayland display. Apps inherit the
user's existing D-Bus session rather than creating a separate bus, so they can
reach user services; host portal routing and chooser usability from the nested
Wayland session are not yet verified. GTK prefers Wayland with X11 fallback;
Qt and SDL choose their available backend. Chromium apps use the desktop Chrome
profile; VS Code receives a session-specific profile and a new Wayland window.
X11 clipboard transfers are not integrated yet. The shell toplevel is
configured fullscreen at the output origin and is
excluded from ordinary window placement. Ordinary Wayland and X11 applications
are placed in the output work area below the 50-pixel top panel. Native Wayland
applications can move and resize through validated pointer grabs; XWayland
pointer move/resize callbacks are not implemented. Wayland popups and X11
override-redirect surfaces are constrained below the panel. X11 configure
requests retain those work-area bounds. In nested mode,
the Slint app manages windows through
the Flowork compositor IPC; confirmed restart and shutdown actions apply to
the host, while Log Out cleanly ends the Flowork compositor and Slint desktop
session and returns to the tty1 login shell. The compositor
creates a private Unix socket in `XDG_RUNTIME_DIR` (mode `0600`) and
passes its path as
`FLOWORK_NESTED_IPC_SOCKET`. The newline-delimited protocol accepts `list`, `focus<TAB><window-id>`,
`minimize<TAB><window-id>`, `toggle-maximize<TAB><window-id>`,
`close<TAB><window-id>`,
`header-menu<TAB>open|closed`, and `logout`; responses are JSON. The shell uses
it to populate the running-app strip and focus, minimize, maximize, or close
nested applications,
request a clean desktop logout, and tell Smithay when its header menu is open.
Smithay keeps the header above mapped or focused windows, and routes pointer
input to it only within the visible menu height (112 logical pixels closed,
244 open), allowing clicks below it to reach underlying windows. The shell
itself is excluded from the list. The window
tracker has no `wmctrl`/`xprop` fallback; missing or unavailable compositor IPC
is reported explicitly.
Capture requests return the final runtime path immediately; the PNG becomes
visible there only after encoding finishes and the compositor atomically
renames the completed temporary file into place. On DRM, a capture request
resets the swapchain buffers to force a fresh full repaint, then reads back the
composited primary-plane DMA-BUF after renderer synchronization and frame
submission. Winit and DRM therefore use the same PNG publication path.

If XWayland cannot be started, the compositor still launches the shell as a
native Wayland client without an X11 display; X11 applications are unavailable
in that mode.

The same private socket accepts `capture`. The next Winit output frame is read
back through Smithay's `ExportMem` renderer API and encoded as PNG under
`XDG_RUNTIME_DIR`; the response returns that path. The Slint shell copies the
completed capture into `~/Pictures/Screenshots` and attaches it to the next
Mr. Flow message. This capture route is available only when the shell is running
inside this Smithay nested compositor; it does not capture an unrelated host
X11 desktop.

The fullscreen shell was runtime-tested: searching for Alacritty and pressing
Enter launched it on the nested socket, where it mapped above the shell.
The IPC list, focus, and close actions were also runtime-tested against a
nested Alacritty window. The header menu IPC and capture request were
runtime-tested; menu input-height boundaries are unit tested. Closing the
compositor window normally stops the shell child and removes both private
sockets.

The current source was also runtime-tested in a bounded Winit nested session:
a nested Alacritty window was maximized, minimized, restored, and unmaximized
through IPC; each reported state matched the request. The `capture` request
produced a valid 1280x720 PNG. This verifies compositor IPC/state and screenshot
capture, not physical taskbar clicks or DRM/TTY behavior. A separate bounded
TTY3 Chrome run logged a click inside an `xdg_popup` with `hit_popup=true` and
`target_matched=true`, showing that the compositor routed that click to the
popup surface. It still logged a GDK seat assertion at Chrome startup; the log
did not establish a successful download/save or GitHub OAuth flow.

### Session-preserving restart

The power menu's Restart action sends `restart` over the compositor IPC instead
of rebooting the machine or starting a fallback desktop. The compositor records
a restart marker under `XDG_RUNTIME_DIR`, exits cleanly, and the tty1 session
wrapper relaunches the new compositor and Slint shell.

VS Code uses a persistent profile at
`~/.config/flowork/vscode-profile` instead of a profile under `XDG_RUNTIME_DIR`.
Chat history and workspace state are therefore restored after a compositor
restart. Logout remains a separate explicit action and should be used only when
the login session itself is intentionally ending.

## MrFlow CLI shortcut

Press `Ctrl+M` in the compositor to open MrFlow CLI in a new Alacritty window.
The terminal uses the compositor's private Wayland socket, so it appears in the
same session rather than being redirected to the host desktop. `alacritty` and
`mrflow` must be available in `PATH`; launch failures are written to the
compositor log.

## Multiple windows and resize

Launch two Wayland clients using the socket printed by the compositor, for
example the native popup demo and Alacritty in separate terminals. New clients
receive an initial size based on the nested output and distinct positions;
uncommitted windows reserve that initial size, so concurrent startup does not
place both clients in the same slot. On the default test output, two clients
were visible side by side. Click each client and type in Alacritty to check
keyboard focus switching.

The native demo's bottom-right grip requests an interactive resize. Drag it
while holding the pointer button and confirm the demo redraws at the configured
size. The demo requests a minimum size of `320x240` by default. Launch it with
`--test-size-hints` to request min `1100x240` and max `1200x650`, exercising
both limits. With the default nested output, the initial `1012x757` suggestion
is constrained to `1100x650`. Drag the grip further to exercise interactive
limits. Closing a client unmaps its toplevel; also verify that keyboard focus
returns to the remaining client after closing the focused one.

## Native popup demo

The Slint preview's context menu is drawn inside its main surface, so it does
not exercise the compositor's `xdg_popup` support. This small client requests
real nested `xdg_popup` surfaces and grabs when its button is clicked.

Build it from the repository root (requires Wayland and Cairo development
packages plus `wayland-scanner`):

```sh
demo_dir=core/engine/flowork-compositor/target/popup-demo
mkdir -p "$demo_dir"
wayland-scanner client-header /usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml "$demo_dir/xdg-shell-client-protocol.h"
wayland-scanner private-code /usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml "$demo_dir/xdg-shell-protocol.c"
cc -std=c11 -Wall -Wextra -I"$demo_dir" core/engine/flowork-compositor/examples/xdg-popup-demo.c "$demo_dir/xdg-shell-protocol.c" $(pkg-config --cflags --libs wayland-client cairo) -o "$demo_dir/xdg-popup-demo"
WAYLAND_DISPLAY=wayland-2 "$demo_dir/xdg-popup-demo"
```

Replace `wayland-2` with the socket printed by the compositor. The demo has a
cyan button for a normal popup and an amber button near the bottom-right of its
surface for output-edge placement. Click the first popup row to open a nested
popup. Click the popup's **Reposition popup (R)** row, or press `R`, to request
repositioning between the normal and an in-view anchor. Click a blank area of
the main surface outside the popup tree to test dismissal; the demo handles
clicks on its own parent surface, as required by `xdg-shell`. Clicking another
client tests compositor-driven dismissal by the popup grab. The amber button
opens a separate popup near the bottom-right of the demo surface for edge
placement testing. The client logs keyboard focus entries and popup
configure/reposition events; after dismissal, press a key to confirm keyboard
focus returned to the main surface.
