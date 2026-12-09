import os
from pathlib import Path
import shutil
import subprocess
import unittest


class ConfigurationTests(unittest.TestCase):
    def test_password_and_resolution_validation(self):
        bash = shutil.which("bash")
        if os.name == "nt":
            git_bash = Path("C:/Program Files/Git/bin/bash.exe")
            if git_bash.exists():
                bash = str(git_bash)
        if not bash:
            self.skipTest("Bash is needed to test runtime shell configuration")
        script = (Path(__file__).resolve().parents[1] / "runtime/config.sh").as_posix()
        cases = [
            ("abcdef", "1440x900", True),
            ("abc", "1440x900", False),
            ("abcdefgh9", "1440x900", False),
            ("密码1234", "1440x900", False),
            ("abcdef", "800x600", True),
            ("abcdef", "7680x4320", True),
            ("abcdef", "799x600", False),
            ("abcdef", "1440x599", False),
            ("abcdef", "1440x900;touch bad", False),
            ("abcdef", "0800x0600", False),
            ("abc def", "1000x600", True),
        ]
        for index, (password, dimensions, accepted) in enumerate(cases):
            with self.subTest(case=index):
                environment = os.environ.copy()
                environment.pop("VNC_PASSWORD_FILE", None)
                environment.update(VNC_PASSWORD=password, SCREEN_SIZE=dimensions)
                result = subprocess.run([bash, script], env=environment, text=True,
                                        capture_output=True, timeout=10)
                self.assertEqual(result.returncode == 0, accepted, result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
