#!/usr/bin/env python3
"""Start a timed Smithay + Slint + Chrome test from the logged-in TTY3."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import socket
import stat
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue
from typing import TextIO
from urllib.parse import urlparse


TTY_NAME = "/dev/tty3"
RETURN_TTY = "tty7"
RETURN_SESSION = "c1"
LOG_DIR = Path("/home/mrflow/Downloads/tty3-evidence")
COMPOSITOR = Path(
    "/home/mrflow/Downloads/DESKTOP-AGENT/core/engine/flowork-compositor/target/release/flowork-compositor"
)
PROBE = Path(
    "/home/mrflow/Downloads/DESKTOP-AGENT/core/engine/flowork-compositor/target/release/flowork-drm-probe"
)
SHELL = Path(
    "/home/mrflow/Downloads/DESKTOP-AGENT/core/engine/flowork-slint-preview/target/release/flowork-slint-preview"
)
CHROME = Path("/usr/local/bin/google-chrome")
MIN_SECONDS = 60
MAX_SECONDS = 5 * 60 * 60
RECOVERY_MARGIN_SECONDS = 25
SOCKET_READY = re.compile(r"DRM Wayland socket ready: ([^\s.]+)")
WAYLAND_SOCKET_TIMEOUT_SECONDS = 5
BROWSER_SHUTDOWN_GRACE_SECONDS = 8


def chrome_profile_path(home: Path | None = None) -> Path:
    return (home or Path.home()) / ".local/share/flowork/tty3-chrome-profile"


def prepare_chrome_profile(profile_dir: Path) -> None:
    profile_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    profile_stat = profile_dir.lstat()
    if not stat.S_ISDIR(profile_stat.st_mode) or profile_stat.st_uid != os.getuid():
        raise RuntimeError(
            f"Chrome profile must be a directory owned by the current user: {profile_dir}"
        )

    # Bersihkan lockfile stale jika Chrome mati mendadak saat reboot
    singleton_lock = profile_dir / "SingletonLock"
    if singleton_lock.is_symlink():
        try:
            target = os.readlink(singleton_lock)
            pid_str = target.split("-")[-1]
            if pid_str.isdigit():
                try:
                    os.kill(int(pid_str), 0)
                except OSError:
                    singleton_lock.unlink(missing_ok=True)
                    (profile_dir / "SingletonSocket").unlink(missing_ok=True)
                    (profile_dir / "SingletonCookie").unlink(missing_ok=True)
        except Exception:
            pass

    # Pastikan exit_type Normal dan restore_on_startup 4 agar histori dan tab pulih otomatis
    default_dir = profile_dir / "Default"
    default_dir.mkdir(parents=True, exist_ok=True)
    pref_file = default_dir / "Preferences"
    if pref_file.exists():
        try:
            with open(pref_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            changed = False
            if data.get("profile", {}).get("exit_type") != "Normal":
                data.setdefault("profile", {})["exit_type"] = "Normal"
                changed = True
            if data.get("profile", {}).get("exited_cleanly") is not True:
                data.setdefault("profile", {})["exited_cleanly"] = True
                changed = True
            if data.get("session", {}).get("restore_on_startup") != 4:
                data.setdefault("session", {})["restore_on_startup"] = 4
                changed = True
            if changed:
                with open(pref_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
        except Exception:
            pass


def chrome_command(url: str, profile_dir: Path) -> list[str]:
    return [
        str(CHROME),
        "--ozone-platform=wayland",
        "--disable-vulkan",
        f"--user-data-dir={profile_dir}",
        "--restore-last-session",
        "--no-first-run",
        "--no-default-browser-check",
        "--new-window",
        url,
    ]


class TeeStream:
    def __init__(self, terminal: TextIO, log: TextIO) -> None:
        self.terminal = terminal
        self.log = log

    def write(self, text: str) -> int:
        written = self.terminal.write(text)
        self.log.write(text)
        return written

    def flush(self) -> None:
        self.terminal.flush()
        self.log.flush()

    def isatty(self) -> bool:
        return self.terminal.isatty()

    def fileno(self) -> int:
        return self.terminal.fileno()

    @property
    def encoding(self) -> str | None:
        return self.terminal.encoding

    @property
    def errors(self) -> str | None:
        return self.terminal.errors


def fail(message: str) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return 1


def check_compositor_drm_backend(compositor: Path) -> str | None:
    try:
        result = subprocess.run(
            [str(compositor), "--help"],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return f"Could not inspect compositor build capabilities: {error}"
    if result.returncode:
        return f"Compositor capability check failed with exit {result.returncode}."
    if "Compiled DRM backend: enabled" not in result.stdout:
        return (
            "The configured compositor was built without DRM support. Rebuild it "
            "with --release --features drm before starting this test."
        )
    return None


def check_tty3() -> str | None:
    if not sys.stdin.isatty():
        return "Run this from an interactive login shell on TTY3."
    try:
        tty = os.ttyname(sys.stdin.fileno())
    except OSError as error:
        return f"Cannot identify the terminal: {error}"
    if tty != TTY_NAME:
        return f"Run this script directly after logging in on TTY3 (current terminal: {tty})."
    try:
        active = Path("/sys/class/tty/tty0/active").read_text().strip()
    except OSError as error:
        return f"Cannot verify the active virtual terminal: {error}"
    if active != "tty3":
        return f"TTY3 is not active (active terminal: {active})."
    if os.geteuid() == 0:
        return "Do not run as root; run as mrflow from the TTY3 login."
    return None


def get_duration() -> int:
    while True:
        answer = input(f"Test duration in seconds ({MIN_SECONDS}-{MAX_SECONDS}, default 60): ").strip()
        if not answer:
            return 60
        try:
            seconds = int(answer)
        except ValueError:
            print("Enter a whole number of seconds.")
            continue
        if MIN_SECONDS <= seconds <= MAX_SECONDS:
            return seconds
        print(f"Duration must be between {MIN_SECONDS} and {MAX_SECONDS} seconds.")


def get_url() -> str:
    while True:
        url = input("Browser URL (default https://example.com): ").strip() or "https://example.com"
        parsed = urlparse(url)
        if (parsed.scheme in {"http", "https"} and parsed.netloc) or url == "about:blank":
            return url
        print("Use an http(s) URL or about:blank.")


def run_preflight(log_path: Path) -> bool:
    print(f"\nRunning non-modesetting DRM preflight; log: {log_path}")
    with log_path.open("w", encoding="utf-8") as log:
        result = subprocess.run(
            [str(PROBE)],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    print(log_path.read_text(encoding="utf-8", errors="replace"), end="")
    if result.returncode:
        print(f"Preflight failed (exit {result.returncode}); DRM test will not start.")
        return False
    return True


def start_recovery_timer(unit: str, seconds: int) -> None:
    command = [
        "sudo",
        "-n",
        "systemd-run",
        "--quiet",
        "--collect",
        f"--unit={unit}",
        f"--on-active={seconds}s",
        "/usr/bin/loginctl",
        "activate",
        RETURN_SESSION,
    ]
    subprocess.run(command, check=True)
    subprocess.run(
        ["sudo", "-n", "systemctl", "is-active", "--quiet", f"{unit}.timer"],
        check=True,
    )


def stop_recovery_timer(unit: str) -> None:
    subprocess.run(
        ["sudo", "-n", "systemctl", "stop", f"{unit}.timer", f"{unit}.service"],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def activate_return_session() -> bool:
    result = subprocess.run(
        ["sudo", "-n", "/usr/bin/loginctl", "activate", RETURN_SESSION],
        check=False,
    )
    return result.returncode == 0


def terminate_process_group(process: subprocess.Popen[str] | None) -> None:
    if process is None:
        return

    process_group_id = process.pid
    try:
        os.killpg(process_group_id, signal.SIGTERM)
    except ProcessLookupError:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        return

    deadline = time.monotonic() + 4
    try:
        process.wait(timeout=max(0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        pass

    while True:
        try:
            os.killpg(process_group_id, 0)
        except ProcessLookupError:
            break
        if time.monotonic() >= deadline:
            try:
                os.killpg(process_group_id, signal.SIGKILL)
            except ProcessLookupError:
                pass
            break
        time.sleep(0.05)

    if process.poll() is None:
        process.wait()


def wait_for_browser_startup(browser: subprocess.Popen[str], log: TextIO) -> bool:
    try:
        browser.wait(timeout=5)
    except subprocess.TimeoutExpired:
        return True

    if browser.returncode:
        raise RuntimeError(
            f"Chrome exited during startup with status {browser.returncode}; "
            "inspect the compositor/browser log."
        )

    message = (
        "Chrome launcher exited successfully during startup. Keeping the TTY3 "
        "compositor session active; launch Chrome from the Flowork app launcher "
        "if no browser window appeared."
    )
    print(message)
    log.write(message + "\n")
    log.flush()
    return False


def read_output(process: subprocess.Popen[str], lines: Queue[str | None]) -> None:
    assert process.stdout is not None
    try:
        for line in process.stdout:
            lines.put(line)
    finally:
        lines.put(None)


def log_available_compositor_output(lines: Queue[str | None], log: TextIO) -> bool:
    output_closed = False
    while True:
        try:
            line = lines.get_nowait()
        except Empty:
            return output_closed
        if line is None:
            output_closed = True
            continue
        print(line, end="", flush=True)
        log.write(line)
        log.flush()


def wait_for_wayland_socket(
    runtime_dir: Path,
    socket_name: str,
    compositor: subprocess.Popen[str],
    reader: threading.Thread,
    lines: Queue[str | None],
    log: TextIO,
) -> None:
    socket_path = runtime_dir / socket_name
    deadline = time.monotonic() + WAYLAND_SOCKET_TIMEOUT_SECONDS
    last_error: OSError | None = None

    while time.monotonic() < deadline:
        log_available_compositor_output(lines, log)
        if compositor.poll() is not None:
            reader.join(timeout=1)
            log_available_compositor_output(lines, log)
            raise RuntimeError(
                f"Compositor exited during Wayland socket readiness "
                f"(exit {compositor.returncode}); inspect the compositor log."
            )

        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.settimeout(min(0.5, max(0.01, deadline - time.monotonic())))
        try:
            client.connect(str(socket_path))
            client.sendall(struct.pack("=III", 1, 12 << 16, 2))
            response = bytearray()
            while len(response) < 8:
                chunk = client.recv(8 - len(response))
                if not chunk:
                    raise ConnectionError(f"Wayland socket {socket_name} closed before sync.")
                response.extend(chunk)
            object_id, header = struct.unpack("=II", response)
            event_size, opcode = header >> 16, header & 0xFFFF
            if object_id == 2 and opcode == 0 and event_size >= 8:
                return
            raise RuntimeError(f"Unexpected response from Wayland socket {socket_name}.")
        except (OSError, TimeoutError) as error:
            last_error = error
        finally:
            client.close()
        time.sleep(0.05)

    log_available_compositor_output(lines, log)
    if compositor.poll() is not None:
        reader.join(timeout=1)
        log_available_compositor_output(lines, log)
        raise RuntimeError(
            f"Compositor exited during Wayland socket readiness "
            f"(exit {compositor.returncode}); inspect the compositor log."
        )

    raise TimeoutError(
        f"Wayland socket {socket_path} did not complete a protocol sync within "
        f"{WAYLAND_SOCKET_TIMEOUT_SECONDS}s: {last_error or 'no response'}"
    )


def configure_browser_environment(
    environment: dict[str, str],
    runtime_dir: Path,
    socket_name: str,
) -> None:
    environment["XDG_RUNTIME_DIR"] = str(runtime_dir)
    environment["WAYLAND_DISPLAY"] = socket_name
    environment.pop("DISPLAY", None)


def run_test(seconds: int, url: str, run_id: str) -> int:
    runtime_dir_value = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime_dir_value:
        return fail("XDG_RUNTIME_DIR is not set for the TTY3 login.")
    runtime_dir = Path(runtime_dir_value)
    if not runtime_dir.is_dir() or runtime_dir.stat().st_uid != os.getuid():
        return fail("XDG_RUNTIME_DIR is missing or is not owned by the current user.")

    log_path = LOG_DIR / f"drm-browser-{run_id}.log"
    profile_dir = chrome_profile_path()
    timer_unit = f"flowork-tty3-browser-return-{run_id.replace('-', '')}"
    compositor: subprocess.Popen[str] | None = None
    browser: subprocess.Popen[str] | None = None
    timer_armed = False
    test_status = 1
    try:
        print(
            "\nThe DRM-master warning is unresolved. The test is time-limited, "
            "and the recovery timer will reactivate the desktop on TTY7. "
            "TTY7 remains untouched as the fallback session."
        )
        if input("Type TEST to start Smithay, Slint, and Chrome: ").strip() != "TEST":
            print("Cancelled; no DRM takeover was started.")
            return 0

        prepare_chrome_profile(profile_dir)
        print(f"Chrome uses a persistent TTY3 profile: {profile_dir}")
        start_recovery_timer(timer_unit, seconds + RECOVERY_MARGIN_SECONDS)
        timer_armed = True
        print(
            f"Recovery timer armed for {seconds + RECOVERY_MARGIN_SECONDS}s. "
            f"Test limit: {seconds}s. Log: {log_path}"
        )

        env = os.environ.copy()
        env["FLOWORK_SHELL_EXECUTABLE"] = str(SHELL)
        env.pop("DISPLAY", None)
        compositor = subprocess.Popen(
            [
                str(COMPOSITOR),
                "--backend",
                "drm",
                "--timeout-seconds",
                str(seconds),
            ],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            start_new_session=True,
        )
        compositor_started_at = time.monotonic()
        lines: Queue[str | None] = Queue()
        reader = threading.Thread(target=read_output, args=(compositor, lines), daemon=True)
        reader.start()
        socket_name: str | None = None
        output_closed = False
        deadline = time.monotonic() + 30

        with log_path.open("w", encoding="utf-8") as log:
            while socket_name is None and not output_closed:
                if compositor.poll() is not None and lines.empty():
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError("Compositor did not create its Wayland socket within 30 seconds.")
                try:
                    line = lines.get(timeout=0.2)
                except Empty:
                    continue
                if line is None:
                    output_closed = True
                    continue
                print(line, end="", flush=True)
                log.write(line)
                log.flush()
                match = SOCKET_READY.search(line)
                if match:
                    socket_name = match.group(1)

            if socket_name is None:
                raise RuntimeError(
                    f"Compositor exited before its Wayland socket was ready "
                    f"(exit {compositor.poll()}); inspect {log_path}."
                )

            wait_for_wayland_socket(
                runtime_dir,
                socket_name,
                compositor,
                reader,
                lines,
                log,
            )
            readiness_message = f"Wayland socket {socket_name} completed a protocol sync."
            print(readiness_message)
            log.write(readiness_message + "\n")
            log.flush()

            browser_env = os.environ.copy()
            configure_browser_environment(browser_env, runtime_dir, socket_name)
            browser = subprocess.Popen(
                chrome_command(url, profile_dir),
                env=browser_env,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            if wait_for_browser_startup(browser, log):
                print(f"Started Chrome on {socket_name}; use the browser and Slint shell to test.")

            browser_shutdown_requested = False
            browser_shutdown_at = (
                compositor_started_at
                + max(0, seconds - BROWSER_SHUTDOWN_GRACE_SECONDS)
            )
            while compositor.poll() is None:
                if not browser_shutdown_requested and time.monotonic() >= browser_shutdown_at:
                    shutdown_message = (
                        "Closing the Chrome process group before the compositor timeout."
                    )
                    print(shutdown_message)
                    log.write(shutdown_message + "\n")
                    log.flush()
                    terminate_process_group(browser)
                    browser_shutdown_requested = True
                try:
                    line = lines.get(timeout=0.2)
                except Empty:
                    continue
                if line is None:
                    output_closed = True
                    continue
                print(line, end="", flush=True)
                log.write(line)
                log.flush()
            test_status = compositor.returncode or 0
            while not output_closed:
                try:
                    line = lines.get(timeout=0.2)
                except Empty:
                    continue
                if line is None:
                    output_closed = True
                else:
                    print(line, end="", flush=True)
                    log.write(line)
                    log.flush()

        if test_status:
            print(f"Compositor exited with status {test_status}; see {log_path}.", file=sys.stderr)
        else:
            print(f"Test completed; see {log_path}.")
        return test_status
    except KeyboardInterrupt:
        print("\nInterrupted; stopping test processes.")
        return 130
    except (OSError, subprocess.SubprocessError, TimeoutError, RuntimeError) as error:
        print(f"Test could not continue: {error}", file=sys.stderr)
        return 1
    finally:
        terminate_process_group(browser)
        terminate_process_group(compositor)
        stop_recovery_timer(timer_unit)
        if timer_armed and not activate_return_session():
            print("Could not activate TTY7 automatically; press Ctrl+Alt+F7.", file=sys.stderr)


def run_launcher(run_id: str) -> int:
    tty_error = check_tty3()
    if tty_error:
        return fail(tty_error)

    required = (PROBE, COMPOSITOR, SHELL, CHROME)
    missing = [str(path) for path in required if not path.is_file() or not os.access(path, os.X_OK)]
    if missing:
        return fail("Missing executable(s): " + ", ".join(missing))

    drm_error = check_compositor_drm_backend(COMPOSITOR)
    if drm_error:
        return fail(drm_error)

    if not shutil.which("sudo") or not shutil.which("systemd-run"):
        return fail("sudo and systemd-run are required for the automatic recovery timer.")

    try:
        sessions = subprocess.run(
            ["/usr/bin/loginctl", "list-sessions", "--no-legend", "--no-pager"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.splitlines()
    except (OSError, subprocess.SubprocessError) as error:
        return fail(f"Could not inspect logind sessions: {error}")
    tty7_sessions = [
        fields[0]
        for line in sessions
        if len(fields := line.split()) >= 5 and fields[4] == RETURN_TTY
    ]
    if len(tty7_sessions) != 1:
        return fail(f"Expected one desktop session on {RETURN_TTY}; found {len(tty7_sessions)}.")
    global RETURN_SESSION
    RETURN_SESSION = tty7_sessions[0]

    try:
        subprocess.run(["sudo", "-n", "true"], check=True)
    except (OSError, subprocess.SubprocessError):
        return fail("Passwordless sudo is required to arm the recovery timer.")

    print("TTY3 browser test")
    print("This starts Smithay, the native Slint shell, and Google Chrome.")
    print("TTY7 is reserved as fallback; this test will not stop or modify its session.")
    seconds = get_duration()
    print(f"Selected test duration: {seconds} seconds.")
    url = get_url()
    parsed_url = urlparse(url)
    print(
        f"Browser URL accepted (scheme={parsed_url.scheme or 'about'}, "
        "host and path omitted from diagnostic log)."
    )
    if not LOG_DIR.is_dir() or not os.access(LOG_DIR, os.W_OK):
        return fail(f"Test log directory is unavailable: {LOG_DIR}")
    if not run_preflight(LOG_DIR / f"preflight-browser-{run_id}.log"):
        return 1
    return run_test(seconds, url, run_id)


def main() -> int:
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
    transcript_path = LOG_DIR / f"launcher-{run_id}.log"
    try:
        transcript = transcript_path.open("w", encoding="utf-8")
    except OSError as error:
        return fail(f"Cannot create diagnostic transcript {transcript_path}: {error}")

    original_stdout, original_stderr = sys.stdout, sys.stderr
    sys.stdout = TeeStream(original_stdout, transcript)
    sys.stderr = TeeStream(original_stderr, transcript)
    try:
        print(f"Diagnostic transcript: {transcript_path}")
        return run_launcher(run_id)
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        sys.stdout, sys.stderr = original_stdout, original_stderr
        transcript.close()


if __name__ == "__main__":
    raise SystemExit(main())
