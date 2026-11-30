"""Test unitari per il caricamento ricorsivo di intere cartelle."""

import os
import posixpath
import stat
import sys
import tempfile
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from main import SftpManager  # noqa: E402


class FakeSftpClient:
    """Simulazione in memoria di paramiko.SFTPClient per test."""

    def __init__(self) -> None:
        self.dirs: set[str] = {"/", "/home", "/home/pi"}
        self.files: dict[str, bytes] = {}

    def stat(self, path: str) -> SimpleNamespace:
        norm = posixpath.normpath(path)
        if norm in self.dirs:
            return SimpleNamespace(st_mode=stat.S_IFDIR | 0o755)
        if norm in self.files:
            return SimpleNamespace(st_mode=stat.S_IFREG | 0o644)
        raise FileNotFoundError(norm)

    def mkdir(self, path: str) -> None:
        norm = posixpath.normpath(path)
        parent = posixpath.dirname(norm)
        if parent not in self.dirs:
            raise FileNotFoundError(parent)
        if norm in self.dirs or norm in self.files:
            raise IOError("Esiste già")
        self.dirs.add(norm)

    def put(self, local: str, remote: str, callback=None) -> None:
        norm = posixpath.normpath(remote)
        parent = posixpath.dirname(norm)
        if parent not in self.dirs:
            raise FileNotFoundError(parent)
        with open(local, "rb") as f:
            data = f.read()
        self.files[norm] = data
        if callback:
            callback(len(data), len(data))


class TestFolderUpload(unittest.TestCase):
    def setUp(self) -> None:
        self.manager = SftpManager()
        self.fake = FakeSftpClient()
        self.manager.sftp_client = self.fake

    def test_ensure_remote_dir_creates_nested_and_is_idempotent(self) -> None:
        self.manager.ensure_remote_dir("/home/pi/a/b/c")
        self.assertIn("/home/pi/a", self.fake.dirs)
        self.assertIn("/home/pi/a/b", self.fake.dirs)
        self.assertIn("/home/pi/a/b/c", self.fake.dirs)

        # Chiamata ripetuta su cartella esistente non deve sollevare errori
        self.manager.ensure_remote_dir("/home/pi/a/b/c")

    def test_ensure_remote_dir_raises_when_target_is_file(self) -> None:
        self.fake.files["/home/pi/blocco"] = b"abc"
        with self.assertRaises(OSError):
            self.manager.ensure_remote_dir("/home/pi/blocco")

    def test_upload_directory_recursive_with_empty_subfolder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root_folder = os.path.join(tmp, "progetto")
            sub_a = os.path.join(root_folder, "sub_a")
            sub_empty = os.path.join(root_folder, "vuota")
            nested = os.path.join(sub_a, "deep")
            os.makedirs(nested)
            os.makedirs(sub_empty)

            with open(os.path.join(root_folder, "readme.txt"), "wb") as f:
                f.write(b"ciao")
            with open(os.path.join(sub_a, "zero.txt"), "wb") as f:
                f.write(b"")
            with open(os.path.join(nested, "data.bin"), "wb") as f:
                f.write(b"123456")

            events: list[tuple[str, int]] = []
            self.manager.upload_directory(
                root_folder,
                "/home/pi",
                progress_callback=lambda lbl, pct: events.append((lbl, pct)),
            )

            self.assertIn("/home/pi/progetto", self.fake.dirs)
            self.assertIn("/home/pi/progetto/sub_a", self.fake.dirs)
            self.assertIn("/home/pi/progetto/sub_a/deep", self.fake.dirs)
            self.assertIn("/home/pi/progetto/vuota", self.fake.dirs)

            self.assertEqual(self.fake.files["/home/pi/progetto/readme.txt"], b"ciao")
            self.assertEqual(self.fake.files["/home/pi/progetto/sub_a/zero.txt"], b"")
            self.assertEqual(self.fake.files["/home/pi/progetto/sub_a/deep/data.bin"], b"123456")
            self.assertTrue(events)
            self.assertEqual(events[-1][1], 100)

    def test_upload_directory_empty_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty_root = os.path.join(tmp, "solo_cartella")
            os.makedirs(empty_root)
            events: list[tuple[str, int]] = []
            self.manager.upload_directory(
                empty_root,
                "/home/pi",
                progress_callback=lambda lbl, pct: events.append((lbl, pct)),
            )
            self.assertIn("/home/pi/solo_cartella", self.fake.dirs)
            self.assertEqual(events[-1][1], 100)


if __name__ == "__main__":
    unittest.main()
