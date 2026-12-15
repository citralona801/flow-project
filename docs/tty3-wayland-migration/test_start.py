import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


START_MODULE_PATH = Path(__file__).with_name("start.py")
START_MODULE_SPEC = importlib.util.spec_from_file_location("tty3_start", START_MODULE_PATH)
assert START_MODULE_SPEC is not None
assert START_MODULE_SPEC.loader is not None
start = importlib.util.module_from_spec(START_MODULE_SPEC)
START_MODULE_SPEC.loader.exec_module(start)


class ProcessGroupCleanupTests(unittest.TestCase):
    def test_cleanup_signals_children_after_launcher_exits(self):
        with tempfile.TemporaryDirectory(prefix="flowork-tty3-test-") as directory:
            directory_path = Path(directory)
            ready_path = directory_path / "ready"
            stopped_path = directory_path / "stopped"
            child_code = (
                "import signal, time\n"
                "from pathlib import Path\n"
                f"ready = Path({str(ready_path)!r})\n"
                f"stopped = Path({str(stopped_path)!r})\n"
                "def stop(*_):\n"
                "    stopped.write_text('stopped', encoding='utf-8')\n"
                "    raise SystemExit(0)\n"
                "signal.signal(signal.SIGTERM, stop)\n"
                "ready.write_text('ready', encoding='utf-8')\n"
                "while True:\n"
                "    time.sleep(1)\n"
            )
            launcher_code = (
                "import subprocess, sys, time\n"
                f"child_code = {child_code!r}\n"
                "subprocess.Popen([sys.executable, '-c', child_code])\n"
                f"ready = {str(ready_path)!r}\n"
                "deadline = time.monotonic() + 3\n"
                "while time.monotonic() < deadline:\n"
                "    try:\n"
                "        open(ready, encoding='utf-8').close()\n"
                "        break\n"
                "    except FileNotFoundError:\n"
                "        time.sleep(0.01)\n"
            )
            launcher = subprocess.Popen(
                [sys.executable, "-c", launcher_code],
                start_new_session=True,
            )
            launcher.wait(timeout=4)

            start.terminate_process_group(launcher)

            self.assertEqual(stopped_path.read_text(encoding="utf-8"), "stopped")


class PersistentChromeProfileTests(unittest.TestCase):
    def test_profile_path_is_stable_and_separate_from_runtime_directory(self):
        home = Path("/home/test-user")

        profile = start.chrome_profile_path(home)

        self.assertEqual(profile, home / ".local/share/flowork/tty3-chrome-profile")
        self.assertNotIn("run/user", str(profile))

    def test_profile_setup_preserves_existing_browser_data(self):
        with tempfile.TemporaryDirectory(prefix="flowork-chrome-profile-test-") as directory:
            profile = Path(directory) / "chrome-profile"
            profile.mkdir()
            history = profile / "History"
            history.write_text("existing browser data", encoding="utf-8")

            start.prepare_chrome_profile(profile)

            self.assertEqual(history.read_text(encoding="utf-8"), "existing browser data")

    def test_prepare_chrome_profile_heals_crash_and_restores_session(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            profile = Path(temp_dir)
            default_dir = profile / "Default"
            default_dir.mkdir(parents=True, exist_ok=True)
            pref_file = default_dir / "Preferences"
            with open(pref_file, "w", encoding="utf-8") as f:
                import json
                json.dump({
                    "profile": {"exit_type": "Crashed", "exited_cleanly": False},
                    "session": {"restore_on_startup": 1}
                }, f)

            start.prepare_chrome_profile(profile)

            with open(pref_file, "r", encoding="utf-8") as f:
                import json
                healed = json.load(f)

            self.assertEqual(healed.get("profile", {}).get("exit_type"), "Normal")
            self.assertTrue(healed.get("profile", {}).get("exited_cleanly"))
            self.assertEqual(healed.get("session", {}).get("restore_on_startup"), 4)

    def test_chrome_command_uses_persistent_profile_and_restores_session(self):
        profile = Path("/home/test-user/.local/share/flowork/tty3-chrome-profile")

        command = start.chrome_command("https://example.com", profile)

        self.assertIn(f"--user-data-dir={profile}", command)
        self.assertIn("--restore-last-session", command)
        self.assertEqual(command[-1], "https://example.com")


if __name__ == "__main__":
    unittest.main()
