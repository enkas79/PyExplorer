"""Test unitari per l'apertura del terminale SSH nel percorso remoto."""

import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import utils  # noqa: E402


class TestSshTerminal(unittest.TestCase):
    def test_posix_single_quote_handles_spaces_and_quotes(self) -> None:
        self.assertEqual(utils.posix_single_quote("/home/pi/My Folder"), "'/home/pi/My Folder'")
        self.assertEqual(utils.posix_single_quote("/home/pi/a'b"), "'/home/pi/a'\\''b'")

    def test_build_remote_cd_command(self) -> None:
        cmd = utils.build_remote_cd_command("/var/www/html")
        self.assertIn("cd '/var/www/html'", cmd)
        self.assertIn("exec ${SHELL:-/bin/bash} -l", cmd)

    def test_open_ssh_terminal_windows_with_wt(self) -> None:
        def fake_which(name: str):
            return {"ssh": "C:\\ssh.exe", "wt": "C:\\wt.exe"}.get(name)

        with patch("utils.platform.system", return_value="Windows"), \
             patch("utils.shutil.which", side_effect=fake_which), \
             patch("utils.subprocess.Popen") as popen:
            utils.open_ssh_terminal("192.168.1.50", "pi", "/home/pi/progetti")

        popen.assert_called_once()
        args = popen.call_args[0][0]
        self.assertEqual(args[0], "C:\\wt.exe")
        self.assertIn("pi@192.168.1.50", args)
        self.assertTrue(any("cd '/home/pi/progetti'" in a for a in args))

    def test_open_ssh_terminal_windows_fallback_without_wt_or_with_semicolon(self) -> None:
        def fake_which(name: str):
            return {"ssh": "C:\\ssh.exe", "wt": "C:\\wt.exe"}.get(name)

        with patch("utils.platform.system", return_value="Windows"), \
             patch("utils.shutil.which", side_effect=fake_which), \
             patch("utils.subprocess.Popen") as popen:
            utils.open_ssh_terminal("192.168.1.50", "pi", "/home/pi/a;b")

        popen.assert_called_once()
        args = popen.call_args[0][0]
        self.assertEqual(args[0], "C:\\ssh.exe")
        self.assertIn("cd '/home/pi/a;b'", args[-1])

    def test_open_ssh_terminal_linux(self) -> None:
        def fake_which(name: str):
            return {"ssh": "/usr/bin/ssh", "gnome-terminal": "/usr/bin/gnome-terminal"}.get(name)

        with patch("utils.platform.system", return_value="Linux"), \
             patch("utils.shutil.which", side_effect=fake_which), \
             patch("utils.subprocess.Popen") as popen:
            utils.open_ssh_terminal("raspberrypi.local", "pi", "/etc/nginx")

        popen.assert_called_once()
        args = popen.call_args[0][0]
        self.assertEqual(args[:4], ["/usr/bin/gnome-terminal", "--", "/usr/bin/ssh", "-t"])

    def test_open_ssh_terminal_raises_without_ssh(self) -> None:
        with patch("utils.shutil.which", return_value=None):
            with self.assertRaises(FileNotFoundError):
                utils.open_ssh_terminal("192.168.1.50", "pi", "/home/pi")

    def test_open_ssh_terminal_raises_without_credentials(self) -> None:
        with self.assertRaises(ValueError):
            utils.open_ssh_terminal("", "pi", "/home/pi")


if __name__ == "__main__":
    unittest.main()
