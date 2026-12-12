"""Regressioni per il reset e il salvataggio delle chiavi host SSH."""

import importlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import paramiko

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

main = importlib.import_module("main")


class TestHostKeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.old_key = paramiko.RSAKey.generate(2048)
        cls.new_key = paramiko.ECDSAKey.generate()

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.known_hosts = Path(directory.name) / "known_hosts"
        archive = patch.object(main, "KNOWN_HOSTS_FILE", str(self.known_hosts))
        archive.start()
        self.addCleanup(archive.stop)
        self.manager = main.SftpManager()

    def test_reset_removes_all_keys_for_host_and_preserves_other_hosts(self) -> None:
        host, alias = "192.0.2.10", "raspberrypi.local"
        hashed = paramiko.HostKeys.hash_host(host)
        self.known_hosts.write_text(
            f"{host},{alias} {self.old_key.get_name()} {self.old_key.get_base64()}\n"
            f"{hashed} {self.new_key.get_name()} {self.new_key.get_base64()}\n",
            encoding="ascii",
        )

        self.assertTrue(self.manager.reset_host_keys(host))
        saved = paramiko.HostKeys(str(self.known_hosts))
        self.assertNotIn(host, saved)
        self.assertTrue(saved.check(alias, self.old_key))
        self.assertFalse(self.manager.reset_host_keys(host))

    def test_reset_all_is_safe_to_repeat(self) -> None:
        self.assertFalse(self.manager.reset_host_keys())
        keys = paramiko.HostKeys()
        for host in ("192.0.2.10", "192.0.2.20"):
            keys.add(host, self.old_key.get_name(), self.old_key)
        keys.save(str(self.known_hosts))

        self.assertTrue(self.manager.reset_host_keys())
        self.assertEqual(len(paramiko.HostKeys(str(self.known_hosts))), 0)
        self.assertFalse(self.manager.reset_host_keys())

    def test_reconnect_after_reset_preserves_keys_for_other_hosts(self) -> None:
        host, other_host = "192.0.2.10", "192.0.2.20"
        keys = paramiko.HostKeys()
        for address in (host, other_host):
            keys.add(address, self.old_key.get_name(), self.old_key)
        keys.save(str(self.known_hosts))
        self.assertTrue(self.manager.reset_host_keys(host))

        def fake_connect(client: paramiko.SSHClient, hostname: str, **kwargs) -> None:
            client.get_host_keys().add(hostname, self.new_key.get_name(), self.new_key)

        with patch.object(paramiko.SSHClient, "connect", fake_connect), \
             patch.object(paramiko.SSHClient, "open_sftp") as open_sftp:
            open_sftp.return_value.normalize.return_value = "/home/pi"
            self.assertTrue(self.manager.connect(host, "pi", ""))

        saved = paramiko.HostKeys(str(self.known_hosts))
        self.assertTrue(saved.check(host, self.new_key))
        self.assertTrue(saved.check(other_host, self.old_key))
