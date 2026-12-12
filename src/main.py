"""
Modulo Principale: PyExplorer - Pro.
Gestore file SFTP avanzato per Raspberry Pi e server Linux basato su PyQt6.

Autore: Enrico Martini
Versione: letta dinamicamente da version.txt
"""

import os
import json
import logging
import stat
import tempfile
import posixpath
import sys
import requests
import platform
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Optional

import paramiko
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, QPushButton,
    QLineEdit, QListWidget, QTreeWidget, QTreeWidgetItem, QHeaderView,
    QWidget, QMessageBox, QFileDialog, QLabel, QFrame, QMenu,
    QListWidgetItem, QDialog, QDialogButtonBox, QInputDialog,
    QPlainTextEdit, QProgressDialog, QStyle, QToolButton, QScrollArea,
    QSizePolicy
)
from PyQt6.QtGui import QAction, QFont, QDesktopServices, QIcon, QPixmap
from PyQt6.QtCore import Qt, QPoint, QThread, pyqtSignal, QUrl, QSize, QLockFile

import utils
import styles

try:
    import keyring
except ImportError:
    keyring = None

# --- CONFIGURAZIONE ---
GITHUB_REPO: str = "enkas79/PyExplorer"
AUTHOR: str = "Enrico Martini"
ROLE_IS_DIR: int = Qt.ItemDataRole.UserRole + 1


def _user_config_dir() -> str:
    """Cartella di configurazione utente (scrivibile anche se l'app è installata in Program Files)."""
    base = os.getenv("APPDATA") or os.path.expanduser("~/.config")
    path = os.path.join(base, "PyExplorer")
    os.makedirs(path, exist_ok=True)
    return path


def _resolve_config_file() -> str:
    """Determina il percorso del file profili, migrando quello legacy nella cwd se presente."""
    new_path = os.path.join(_user_config_dir(), "connessioni_raspberry.json")
    legacy_path = os.path.join(os.getcwd(), "connessioni_raspberry.json")
    if not os.path.exists(new_path) and os.path.exists(legacy_path):
        try:
            with open(legacy_path, "r") as f:
                data = f.read()
            with open(new_path, "w") as f:
                f.write(data)
        except OSError:
            return legacy_path
    return new_path


CONFIG_FILE: str = _resolve_config_file()
KNOWN_HOSTS_FILE: str = os.path.join(_user_config_dir(), "known_hosts")

logger = logging.getLogger("pyexplorer")


def _base_dir() -> str:
    """Cartella base dell'applicazione: bundle PyInstaller oppure root del progetto (src/..)."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


VERSION_FILE: str = os.path.join(_base_dir(), "version.txt")


def _read_version() -> str:
    """Legge dinamicamente la versione corrente da version.txt."""
    try:
        with open(VERSION_FILE, "r") as f:
            return f.read().strip()
    except Exception:
        return "0.0.0"


VERSION: str = _read_version()

# ==========================================
# LOGICA DI BUSINESS (MODEL)
# ==========================================

@contextmanager
def _lock_host_keys() -> Iterator[None]:
    lock = QLockFile(KNOWN_HOSTS_FILE + ".lock")
    lock.setStaleLockTime(0)
    if not lock.tryLock(2000):
        if lock.error() == QLockFile.LockError.LockFailedError:
            raise OSError("L’archivio delle chiavi SSH è in uso. Riprova tra poco.")
        raise OSError("Impossibile accedere all’archivio delle chiavi SSH.")
    try:
        yield
    finally:
        lock.unlock()


def _save_host_keys(keys: paramiko.HostKeys) -> None:
    fd, path = tempfile.mkstemp(prefix="known_hosts.", dir=os.path.dirname(KNOWN_HOSTS_FILE))
    os.close(fd)
    try:
        keys.save(path)
        os.replace(path, KNOWN_HOSTS_FILE)
    finally:
        if os.path.exists(path):
            os.unlink(path)


class SftpManager:
    """Gestore delle operazioni SFTP."""
    def __init__(self) -> None:
        self.ssh_client: Optional[paramiko.SSHClient] = None
        self.sftp_client: Optional[paramiko.SFTPClient] = None
        self.current_remote_path: str = "/"
        self.host: str = ""
        self.user: str = ""

    def connect(self, host: str, user: str, psw: str) -> bool:
        client = paramiko.SSHClient()
        keys = client.get_host_keys()
        try:
            with _lock_host_keys():
                try:
                    # Carica in memoria per salvare solo dopo una connessione SFTP riuscita.
                    keys.load(KNOWN_HOSTS_FILE)
                except FileNotFoundError:
                    pass
                new_host = host not in keys
                if new_host:
                    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                client.connect(hostname=host, username=user, password=psw, timeout=10)
                sftp = client.open_sftp()
                remote_path = sftp.normalize('.')
                if new_host:
                    _save_host_keys(keys)
        except Exception:
            client.close()
            raise
        self.ssh_client = client
        self.sftp_client = sftp
        self.host = host
        self.user = user
        self.current_remote_path = remote_path
        return True

    @staticmethod
    def reset_host_keys(host: "str | None" = None) -> bool:
        """Dimentica le chiavi dell’host indicato, oppure tutte se host è None."""
        with _lock_host_keys():
            remaining = paramiko.HostKeys()
            try:
                if host is None:
                    if os.path.getsize(KNOWN_HOSTS_FILE) == 0:
                        return False
                else:
                    keys = paramiko.HostKeys(KNOWN_HOSTS_FILE)
                    if host not in keys:
                        return False
                    for name, entries in keys.items():
                        if name == host or (name.startswith("|1|") and keys.hash_host(host, name) == name):
                            continue
                        for key_type, key in entries.items():
                            remaining.add(name, key_type, key)
            except FileNotFoundError:
                return False
            _save_host_keys(remaining)
            return True

    def disconnect(self) -> None:
        try:
            if self.sftp_client: self.sftp_client.close()
        finally:
            self.sftp_client = None
        try:
            if self.ssh_client: self.ssh_client.close()
        finally:
            self.ssh_client = None
            self.host = ""
            self.user = ""

    def list_dir(self, path: str) -> list[paramiko.SFTPAttributes]:
        if not self.sftp_client: raise ConnectionError("Client non connesso.")
        return self.sftp_client.listdir_attr(path)

    def get_info(self, path: str) -> paramiko.SFTPAttributes:
        return self.sftp_client.stat(path)

    def upload(self, local: str, remote: str, callback=None) -> None:
        self.sftp_client.put(local, remote, callback=callback)

    def download(self, remote: str, local: str, callback=None) -> None:
        self.sftp_client.get(remote, local, callback=callback)

    def delete_recursive(self, path: str) -> None:
        for entry in self.sftp_client.listdir_attr(path):
            full = posixpath.join(path, entry.filename)
            if stat.S_ISDIR(entry.st_mode):
                self.delete_recursive(full)
            else:
                self.sftp_client.remove(full)
        self.sftp_client.rmdir(path)

    def read_text_file(self, path: str) -> str:
        with self.sftp_client.open(path, 'rb') as f:
            data = f.read()
        try:
            return data.decode('utf-8')
        except UnicodeDecodeError as e:
            raise ValueError("Il file non sembra un file di testo UTF-8.") from e

    def write_text_file(self, path: str, content: str) -> None:
        with self.sftp_client.open(path, 'w') as f:
            f.write(content.encode('utf-8'))

    def delete(self, path: str, is_dir: bool = False) -> None:
        self.sftp_client.rmdir(path) if is_dir else self.sftp_client.remove(path)

    def rename(self, old: str, new: str) -> None:
        self.sftp_client.rename(old, new)

    def mkdir(self, path: str) -> None:
        self.sftp_client.mkdir(path)

    def ensure_remote_dir(self, remote_path: str) -> None:
        """Crea ricorsivamente una cartella remota se non esiste già."""
        if not self.sftp_client:
            raise ConnectionError("Client non connesso.")
        norm_path = posixpath.normpath(remote_path)
        if norm_path in ("", "/", "."):
            return
        try:
            attrs = self.sftp_client.stat(norm_path)
            if not stat.S_ISDIR(attrs.st_mode):
                raise OSError(f"Esiste già un file con il percorso: {norm_path}")
            return
        except (FileNotFoundError, IOError):
            pass

        parent = posixpath.dirname(norm_path)
        if parent and parent != norm_path:
            self.ensure_remote_dir(parent)
        try:
            self.mkdir(norm_path)
        except IOError:
            attrs = self.sftp_client.stat(norm_path)
            if not stat.S_ISDIR(attrs.st_mode):
                raise

    def upload_directory(self, local_dir: str, remote_parent_dir: str, progress_callback=None) -> None:
        """Carica ricorsivamente una cartella locale (incluse sottocartelle vuote) sul server SFTP."""
        if not self.sftp_client:
            raise ConnectionError("Client non connesso.")

        norm_local = os.path.normpath(local_dir)
        if not os.path.isdir(norm_local):
            raise NotADirectoryError(f"Cartella locale non valida: {local_dir}")

        folder_name = os.path.basename(norm_local)
        if not folder_name:
            raise ValueError(f"Impossibile determinare il nome della cartella per: {local_dir}")

        remote_root = posixpath.join(remote_parent_dir, folder_name)

        dirs_to_create: list[str] = [remote_root]
        files_to_upload: list[tuple[str, str, str, int]] = []
        total_bytes = 0

        for root, dirs, files in os.walk(norm_local):
            rel_root = os.path.relpath(root, norm_local)
            if rel_root == ".":
                current_remote = remote_root
            else:
                rel_posix = rel_root.replace(os.sep, "/")
                current_remote = posixpath.join(remote_root, rel_posix)

            for d in sorted(dirs):
                dirs_to_create.append(posixpath.join(current_remote, d))

            for f in sorted(files):
                local_file = os.path.join(root, f)
                remote_file = posixpath.join(current_remote, f)
                rel_display = f if rel_root == "." else posixpath.join(rel_root.replace(os.sep, "/"), f)
                size = os.path.getsize(local_file)
                total_bytes += size
                files_to_upload.append((local_file, remote_file, rel_display, size))

        if progress_callback:
            progress_callback(f"Creazione cartelle per {folder_name}...", 0)
        for rdir in dirs_to_create:
            self.ensure_remote_dir(rdir)

        total_files = len(files_to_upload)
        if total_files == 0:
            if progress_callback:
                progress_callback(f"Cartella {folder_name} creata.", 100)
            return

        uploaded_bytes = 0
        for idx, (local_file, remote_file, rel_display, size) in enumerate(files_to_upload, start=1):
            if progress_callback:
                pct = int(uploaded_bytes * 100 / total_bytes) if total_bytes > 0 else int((idx - 1) * 100 / total_files)
                progress_callback(f"Caricamento {rel_display} ({idx}/{total_files})", pct)

            def cb(done: int, fsize: int, base=uploaded_bytes, rel=rel_display, i=idx):
                if progress_callback:
                    if total_bytes > 0:
                        pct_val = int((base + done) * 100 / total_bytes)
                    else:
                        pct_val = int(i * 100 / total_files)
                    progress_callback(f"Caricamento {rel} ({i}/{total_files})", pct_val)

            self.upload(local_file, remote_file, callback=cb)
            uploaded_bytes += size

        if progress_callback:
            progress_callback(f"Caricamento {folder_name} completato.", 100)


class ProfileManager:
    """Gestore persistenza profili di connessione con migrazione automatica."""

    @staticmethod
    def _get_stored_password(alias: str) -> str:
        if keyring is not None:
            try:
                return keyring.get_password("PyExplorer", alias) or ""
            except Exception:
                logger.exception("Keyring non disponibile, uso il file JSON")
        return ""

    @staticmethod
    def _store_password(alias: str, password: str) -> bool:
        if keyring is not None and password:
            try:
                keyring.set_password("PyExplorer", alias, password)
                return True
            except Exception:
                logger.exception("Impossibile salvare la password nel keyring")
        return False

    @staticmethod
    def load() -> dict:
        if not os.path.exists(CONFIG_FILE):
            return {}
        try:
            with open(CONFIG_FILE, "r") as f:
                data = json.load(f)
        except Exception:
            logger.exception("Impossibile leggere %s", CONFIG_FILE)
            return {}
        # Migrazione vecchio formato v1.4.0
        if "host" in data and isinstance(data["host"], str):
            data = {"Profilo Migrato": data}
            ProfileManager.save(data)
        # Migrazione password in chiaro -> keyring di sistema
        migrated = False
        for alias, prof in data.items():
            if isinstance(prof, dict) and prof.get("pass"):
                if ProfileManager._store_password(alias, prof["pass"]):
                    prof["pass"] = ""
                    prof["pass_in_keyring"] = True
                    migrated = True
        if migrated or any(isinstance(p, dict) and p.get("pass_in_keyring") for p in data.values()):
            ProfileManager.save(data)
        for alias, prof in data.items():
            if isinstance(prof, dict) and prof.get("pass_in_keyring"):
                prof["pass"] = ProfileManager._get_stored_password(alias)
        return data

    @staticmethod
    def save(profiles: dict) -> None:
        to_write = {}
        for alias, prof in profiles.items():
            prof = dict(prof)
            if prof.get("pass") and ProfileManager._store_password(alias, prof["pass"]):
                prof["pass"] = ""
                prof["pass_in_keyring"] = True
            to_write[alias] = prof
        try:
            fd = os.open(CONFIG_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(to_write, f, indent=4)
        except OSError as e:
            raise RuntimeError(f"Impossibile salvare i profili in {CONFIG_FILE}: {e}") from e

    @staticmethod
    def delete_password(alias: str) -> None:
        if keyring is not None:
            try:
                keyring.delete_password("PyExplorer", alias)
            except Exception:
                pass


# ==========================================
# COMPONENTI UI
# ==========================================

class EditorDialog(QDialog):
    def __init__(self, filename: str, content: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Editor Remoto: {filename}")
        self.setMinimumSize(880, 620)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        header = QLabel(f"Modifica file: {filename}")
        header.setObjectName("FieldLabel")
        layout.addWidget(header)

        self.editor = QPlainTextEdit()
        self.editor.setPlainText(content)
        self.editor.setFont(QFont("Consolas" if platform.system() == "Windows" else "Monospace", 11))
        layout.addWidget(self.editor)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        save_btn = btns.button(QDialogButtonBox.StandardButton.Save)
        if save_btn:
            save_btn.setText("Salva")
            save_btn.setObjectName("Primary")
        cancel_btn = btns.button(QDialogButtonBox.StandardButton.Cancel)
        if cancel_btn:
            cancel_btn.setText("Annulla")
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def get_content(self) -> str: return self.editor.toPlainText()


def _version_tuple(v: str) -> tuple[int, ...]:
    """Converte 'x.y.z' in tupla di interi per un confronto semver corretto."""
    parts = []
    for p in v.strip().split('.'):
        digits = ''.join(c for c in p if c.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


class UpdateWorker(QThread):
    finished = pyqtSignal(bool, str, str, str)  # aggiornamento_disponibile, versione, url, errore

    def run(self) -> None:
        try:
            r = requests.get(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest", timeout=5)
            if r.status_code == 200:
                data = r.json()
                v = data.get('tag_name', '').replace('v', '')
                url = next((a['browser_download_url'] for a in data.get('assets', []) if '.exe' in a['name'] or '.deb' in a['name']), "")
                self.finished.emit(_version_tuple(v) > _version_tuple(VERSION), v, url, "")
            else:
                self.finished.emit(False, "", "", f"Risposta inattesa dal server (HTTP {r.status_code}).")
        except Exception as e:
            self.finished.emit(False, "", "", str(e))


class TaskWorker(QThread):
    """Esegue in background una funzione senza argomenti (I/O SFTP, rete, ecc.)."""
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, fn, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            self.succeeded.emit(self._fn())
        except Exception as e:
            self.failed.emit(str(e))


class TransferWorker(QThread):
    """Esegue in background un trasferimento file riportando l'avanzamento."""
    progress = pyqtSignal(str, int)
    succeeded = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, fn, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            self._fn(lambda label, pct: self.progress.emit(label, pct))
            self.succeeded.emit()
        except Exception as e:
            self.failed.emit(str(e))


# ==========================================
# MAIN WINDOW
# ==========================================

class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.sftp_manager = SftpManager()
        self.profiles = ProfileManager.load()
        self.full_list_cache: list[tuple[str, bool, str, str]] = []
        self._workers: set[QThread] = set()
        self._nav_token: int = 0
        self._init_ui()
        self._refresh_profile_list()
        self._check_for_updates(silent=True)

    @staticmethod
    def _repolish(widget: QWidget) -> None:
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _init_ui(self) -> None:
        self.setWindowTitle(f"PyExplorer Pro v{VERSION}")
        self.setMinimumSize(1160, 820)
        icon_path = os.path.join(_base_dir(), "icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        style = self.style()
        self.setStyleSheet(styles.STYLE_SHEET)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0); main_layout.setSpacing(0)

        # Sidebar
        sidebar = QFrame(); sidebar.setObjectName("Sidebar"); sidebar.setFixedWidth(256)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(0, 16, 0, 16); side_layout.setSpacing(8)

        # Brand header
        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(16, 0, 16, 4); brand_row.setSpacing(10)
        if os.path.exists(icon_path):
            lbl_icon = QLabel()
            lbl_icon.setPixmap(QPixmap(icon_path).scaled(28, 28, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            brand_row.addWidget(lbl_icon)
        brand_text_col = QVBoxLayout(); brand_text_col.setSpacing(0)
        lbl_brand = QLabel("PyExplorer Pro"); lbl_brand.setObjectName("BrandTitle")
        lbl_ver = QLabel(f"v{VERSION}"); lbl_ver.setObjectName("BrandVersion")
        brand_text_col.addWidget(lbl_brand); brand_text_col.addWidget(lbl_ver)
        brand_row.addLayout(brand_text_col); brand_row.addStretch()
        side_layout.addLayout(brand_row)

        div1 = QFrame(); div1.setObjectName("SidebarDivider"); div1.setFrameShape(QFrame.Shape.HLine)
        side_layout.addWidget(div1)

        badge_wrap = QHBoxLayout(); badge_wrap.setContentsMargins(12, 4, 12, 4)
        self.lbl_conn_badge = QLabel("● Disconnesso")
        self.lbl_conn_badge.setObjectName("ConnBadge")
        self.lbl_conn_badge.setProperty("connected", "false")
        badge_wrap.addWidget(self.lbl_conn_badge)
        side_layout.addLayout(badge_wrap)

        lbl_p = QLabel("DISPOSITIVI SALVATI"); lbl_p.setObjectName("Title")
        side_layout.addWidget(lbl_p)
        self.profile_list = QListWidget(); self.profile_list.setObjectName("ProfileList")
        self.profile_list.itemClicked.connect(self._load_selected_profile)
        self.profile_list.itemSelectionChanged.connect(self._update_profile_buttons)
        side_layout.addWidget(self.profile_list)

        side_btns = QHBoxLayout(); side_btns.setContentsMargins(12, 4, 12, 0); side_btns.setSpacing(8)
        btn_new = QPushButton("+ Nuovo"); btn_new.setObjectName("SidebarBtn")
        btn_new.setToolTip("Pulisci i campi per inserire un nuovo dispositivo")
        btn_new.clicked.connect(self._clear_conn_fields)
        self.btn_del_profile = QPushButton("Elimina"); self.btn_del_profile.setObjectName("SidebarDangerBtn")
        self.btn_del_profile.setToolTip("Elimina il profilo selezionato")
        self.btn_del_profile.setEnabled(False)
        self.btn_del_profile.clicked.connect(self._delete_selected_profile)
        side_btns.addWidget(btn_new, 2); side_btns.addWidget(self.btn_del_profile, 1)
        side_layout.addLayout(side_btns)
        main_layout.addWidget(sidebar)

        # Work Area
        work_area = QWidget()
        work_layout = QVBoxLayout(work_area)
        work_layout.setContentsMargins(20, 16, 20, 12); work_layout.setSpacing(12)

        # Conn Panel (Card con etichette chiare e proporzioni equilibrate)
        conn_group = QFrame(); conn_group.setObjectName("ConnPanel")
        conn_group.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        cl = QHBoxLayout(conn_group)
        cl.setContentsMargins(14, 12, 14, 12); cl.setSpacing(10)

        def _labeled_field(title: str, widget: QLineEdit) -> QVBoxLayout:
            col = QVBoxLayout(); col.setSpacing(4)
            lbl = QLabel(title); lbl.setObjectName("FieldLabel")
            col.addWidget(lbl); col.addWidget(widget)
            return col

        self.txt_alias = QLineEdit(); self.txt_alias.setPlaceholderText("es. Raspberry Pi 4")
        self.txt_host = QLineEdit(); self.txt_host.setPlaceholderText("es. 192.168.1.50")
        self.txt_user = QLineEdit(); self.txt_user.setPlaceholderText("es. pi")
        self.txt_pass = QLineEdit(); self.txt_pass.setPlaceholderText("Password SSH"); self.txt_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_pass.returnPressed.connect(lambda: self._toggle_connection() if self.btn_conn.text() == "Connetti" else None)

        cl.addLayout(_labeled_field("Alias", self.txt_alias), 2)
        cl.addLayout(_labeled_field("Host / IP", self.txt_host), 3)
        cl.addLayout(_labeled_field("Utente", self.txt_user), 2)
        cl.addLayout(_labeled_field("Password", self.txt_pass), 2)

        conn_btn_col = QVBoxLayout(); conn_btn_col.setSpacing(4)
        conn_btn_spacer = QLabel(" "); conn_btn_spacer.setObjectName("FieldLabel")
        conn_btn_row = QHBoxLayout(); conn_btn_row.setSpacing(8)
        self.btn_save = QPushButton("Salva"); self.btn_save.clicked.connect(self._save_profile)
        self.btn_conn = QPushButton("Connetti")
        self.btn_conn.setObjectName("Primary")
        self.btn_conn.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_DriveNetIcon))
        self.btn_conn.clicked.connect(self._toggle_connection)
        conn_btn_row.addWidget(self.btn_save); conn_btn_row.addWidget(self.btn_conn)
        conn_btn_col.addWidget(conn_btn_spacer); conn_btn_col.addLayout(conn_btn_row)
        cl.addLayout(conn_btn_col)
        work_layout.addWidget(conn_group)

        # Barra di navigazione unificata
        nav_frame = QFrame(); nav_frame.setObjectName("NavBar")
        nav_frame.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        nav_l = QHBoxLayout(nav_frame)
        nav_l.setContentsMargins(10, 8, 10, 8); nav_l.setSpacing(8)

        self.btn_up_dir = QToolButton()
        self.btn_up_dir.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_FileDialogToParent))
        self.btn_up_dir.setToolTip("Cartella superiore")
        self.btn_up_dir.setEnabled(False)
        self.btn_up_dir.clicked.connect(self._go_up)
        nav_l.addWidget(self.btn_up_dir)

        self.btn_refresh = QToolButton()
        self.btn_refresh.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload))
        self.btn_refresh.setToolTip("Aggiorna cartella corrente")
        self.btn_refresh.setEnabled(False)
        self.btn_refresh.clicked.connect(self.refresh_list)
        nav_l.addWidget(self.btn_refresh)

        self.breadcrumb_bar = QWidget(); self.breadcrumb_bar.setObjectName("BreadcrumbBar")
        self.breadcrumb_layout = QHBoxLayout(self.breadcrumb_bar)
        self.breadcrumb_layout.setContentsMargins(6, 0, 6, 0); self.breadcrumb_layout.setSpacing(2)
        breadcrumb_scroll = QScrollArea(); breadcrumb_scroll.setObjectName("BreadcrumbArea")
        breadcrumb_scroll.setWidget(self.breadcrumb_bar); breadcrumb_scroll.setWidgetResizable(True)
        breadcrumb_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        breadcrumb_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        breadcrumb_scroll.setFixedHeight(36)
        nav_l.addWidget(breadcrumb_scroll, 4)

        self.btn_edit_path = QToolButton()
        self.btn_edit_path.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView))
        self.btn_edit_path.setToolTip("Vai a un percorso specifico")
        self.btn_edit_path.clicked.connect(self._edit_path_manually)
        nav_l.addWidget(self.btn_edit_path)

        self.txt_search = QLineEdit(); self.txt_search.setObjectName("SearchInput")
        self.txt_search.setPlaceholderText("Filtra file...")
        self.txt_search.setClearButtonEnabled(True)
        self.txt_search.textChanged.connect(self._filter_list)
        nav_l.addWidget(self.txt_search, 1)
        work_layout.addWidget(nav_frame)

        # File Explorer a colonne allineate
        self.file_list = QTreeWidget(); self.file_list.setObjectName("FileTree")
        self.file_list.setHeaderLabels(["Nome", "Permessi", "Dimensione"])
        self.file_list.headerItem().setTextAlignment(2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.file_list.setRootIsDecorated(False)
        self.file_list.setAlternatingRowColors(True)
        self.file_list.setUniformRowHeights(True)
        self.file_list.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.file_list.setIconSize(QSize(20, 20))
        header = self.file_list.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.file_list.setColumnWidth(1, 130)
        self.file_list.setColumnWidth(2, 110)
        self.file_list.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.file_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.file_list.customContextMenuRequested.connect(self._show_context_menu)
        work_layout.addWidget(self.file_list, 1)

        # Actions
        act_l = QHBoxLayout()
        act_l.setContentsMargins(0, 2, 0, 0); act_l.setSpacing(8)
        self.btn_up = QPushButton("Carica File")
        self.btn_up.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_ArrowUp))
        self.btn_up.setEnabled(False); self.btn_up.clicked.connect(self._upload_file)
        self.btn_up_folder = QPushButton("Carica Cartella")
        self.btn_up_folder.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_DirOpenIcon))
        self.btn_up_folder.setEnabled(False); self.btn_up_folder.clicked.connect(self._upload_folder)
        self.btn_mk = QPushButton("Nuova Cartella")
        self.btn_mk.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_FileDialogNewFolder))
        self.btn_mk.setEnabled(False); self.btn_mk.clicked.connect(self._create_directory)
        self.btn_term = QPushButton("Apri Terminale")
        self.btn_term.setObjectName("Secondary")
        self.btn_term.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
        self.btn_term.setToolTip("Apri un terminale SSH nel percorso remoto corrente")
        self.btn_term.setEnabled(False); self.btn_term.clicked.connect(lambda: self._open_terminal())
        btn_exit = QPushButton("Esci")
        btn_exit.setObjectName("Danger")
        btn_exit.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_DialogCloseButton))
        btn_exit.clicked.connect(self.close)
        act_l.addWidget(self.btn_up); act_l.addWidget(self.btn_up_folder); act_l.addWidget(self.btn_mk); act_l.addWidget(self.btn_term); act_l.addStretch(); act_l.addWidget(btn_exit)
        work_layout.addLayout(act_l)

        main_layout.addWidget(work_area)

        self.lbl_status = QLabel("Pronto — Nessuna connessione attiva")
        self.statusBar().addWidget(self.lbl_status)

        self._create_menu_bar()
        self._set_breadcrumb("/")

    def _create_menu_bar(self) -> None:
        """Crea la barra dei menu principale dell'applicazione."""
        reset_menu = self.menuBar().addMenu("Reset SSH")
        reset_host = reset_menu.addAction("Reimposta chiavi di un host…")
        reset_host.triggered.connect(self._reset_host_keys)
        reset_all = reset_menu.addAction("Reimposta tutte le chiavi SSH…")
        reset_all.triggered.connect(lambda: self._confirm_host_key_reset())

        m = self.menuBar().addMenu("Aiuto")

        # Azione: Informazioni
        a_about = QAction("Informazioni", self)
        a_about.triggered.connect(self._show_about)
        m.addAction(a_about)

        # Azione: Update
        a_upd = QAction("Controlla Aggiornamenti", self)
        a_upd.triggered.connect(lambda: self._check_for_updates(False))
        m.addAction(a_upd)

        # Azione: Guida
        a_guida = QAction("Guida", self)
        a_guida.triggered.connect(
            lambda: QMessageBox.information(
                self,
                "Guida",
                "Seleziona un dispositivo dalla sidebar o inserisci i dati e premi Connetti.\n"
                "Doppio click su una cartella per aprirla, oppure su un file per aprirlo localmente.\n"
                "Usa tasto destro per modificare, rinominare, scaricare o aprire il terminale SSH."
            )
        )
        m.addAction(a_guida)

    def _reset_host_keys(self) -> None:
        host, accepted = QInputDialog.getText(
            self, "Reset chiavi SSH", "Indirizzo IP o nome host", text=self.txt_host.text().strip()
        )
        host = host.strip()
        if accepted and host:
            self._confirm_host_key_reset(host)

    def _confirm_host_key_reset(self, host: "str | None" = None) -> None:
        title = "Reset chiavi SSH"
        scope = f"le chiavi SSH salvate per {host}" if host else "tutte le chiavi SSH salvate"
        answer = QMessageBox.question(
            self, title,
            f"Vuoi rimuovere {scope}?\n\n"
            "Al prossimo collegamento PyExplorer memorizzerà la chiave presentata dal server. "
            "Verifica l’identità del server prima di riconnetterti.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        def _on_reset(removed: bool) -> None:
            message = "Chiavi SSH rimosse." if removed else "Nessuna chiave SSH da rimuovere."
            QMessageBox.information(self, title, message)

        self._run_async(
            lambda: self.sftp_manager.reset_host_keys(host),
            on_success=_on_reset,
            on_error=lambda msg: QMessageBox.warning(self, title, f"Reset non riuscito.\n{msg}"),
            busy_text="Reset delle chiavi SSH in corso…",
        )

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "Informazioni su PyExplorer Pro",
            f"<b>PyExplorer Pro</b><br>Versione: {VERSION}<br>Autore: {AUTHOR}"
        )

    def _refresh_profile_list(self) -> None:
        self.profile_list.clear()
        for alias in self.profiles.keys(): self.profile_list.addItem(alias)
        self._update_profile_buttons()

    def _update_profile_buttons(self) -> None:
        self.btn_del_profile.setEnabled(bool(self.profile_list.selectedItems()))

    def _load_selected_profile(self, item: QListWidgetItem) -> None:
        p = self.profiles.get(item.text(), {})
        self.txt_alias.setText(item.text()); self.txt_host.setText(p.get("host", ""))
        self.txt_user.setText(p.get("user", "")); self.txt_pass.setText(p.get("pass", ""))

    def _save_profile(self) -> None:
        alias = self.txt_alias.text().strip()
        if not alias: return
        if alias in self.profiles and QMessageBox.question(
            self, "Conferma", f"Il profilo '{alias}' esiste già. Sovrascriverlo?"
        ) != QMessageBox.StandardButton.Yes:
            return
        self.profiles[alias] = {"host": self.txt_host.text(), "user": self.txt_user.text(), "pass": self.txt_pass.text()}
        try:
            ProfileManager.save(self.profiles)
        except RuntimeError as e:
            QMessageBox.critical(self, "Errore", str(e))
            return
        self._refresh_profile_list()

    def _delete_selected_profile(self) -> None:
        items = self.profile_list.selectedItems()
        if not items:
            return
        alias = items[0].text()
        if QMessageBox.question(self, "Conferma", f"Eliminare il profilo '{alias}'?") != QMessageBox.StandardButton.Yes:
            return
        self.profiles.pop(alias, None)
        ProfileManager.delete_password(alias)
        try:
            ProfileManager.save(self.profiles)
        except RuntimeError as e:
            QMessageBox.critical(self, "Errore", str(e))
            return
        self._refresh_profile_list()

    def _clear_conn_fields(self) -> None:
        self.profile_list.clearSelection()
        for w in [self.txt_alias, self.txt_host, self.txt_user, self.txt_pass]: w.clear()
        self.txt_alias.setFocus()

    def _run_async(self, fn, on_success=None, on_error=None, busy_text: str = "Operazione in corso...") -> None:
        """Esegue fn() in un QThread mostrando un dialogo di attesa indeterminato."""
        dlg = QProgressDialog(busy_text, None, 0, 0, self)
        dlg.setWindowTitle("Attendere")
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        dlg.setCancelButton(None)
        dlg.setMinimumDuration(0)
        dlg.show()

        worker = TaskWorker(fn)
        self._workers.add(worker)
        worker.finished.connect(lambda w=worker: self._workers.discard(w))

        def _ok(result):
            dlg.close()
            if on_success: on_success(result)

        def _err(msg: str):
            dlg.close()
            (on_error or (lambda m: QMessageBox.critical(self, "Errore", m)))(msg)

        worker.succeeded.connect(_ok)
        worker.failed.connect(_err)
        worker.start()

    def _run_transfer(self, task_fn, on_done=None, on_error=None) -> None:
        """Esegue un trasferimento file in un QThread con progress bar determinata."""
        dlg = QProgressDialog("Preparazione...", None, 0, 100, self)
        dlg.setWindowTitle("Trasferimento in corso")
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        dlg.setCancelButton(None)
        dlg.setMinimumDuration(0)
        dlg.setValue(0)
        dlg.show()

        worker = TransferWorker(task_fn)
        self._workers.add(worker)
        worker.finished.connect(lambda w=worker: self._workers.discard(w))

        def _progress(label: str, pct: int):
            dlg.setLabelText(label); dlg.setValue(max(0, min(100, pct)))

        def _ok():
            dlg.close()
            if on_done: on_done()

        def _err(msg: str):
            dlg.close()
            (on_error or (lambda m: QMessageBox.critical(self, "Errore", f"Trasferimento fallito.\n{m}")))(msg)

        worker.progress.connect(_progress)
        worker.succeeded.connect(_ok)
        worker.failed.connect(_err)
        worker.start()

    def _update_status(self, rows: Optional[list[tuple[str, bool, str, str]]] = None) -> None:
        if not self.sftp_manager.sftp_client:
            self.lbl_status.setText("Pronto — Nessuna connessione attiva")
            return
        if rows is None:
            rows = self.full_list_cache
        dirs_count = sum(1 for _, is_dir, _, _ in rows if is_dir)
        files_count = len(rows) - dirs_count
        self.lbl_status.setText(
            f"Connesso a {self.sftp_manager.user}@{self.sftp_manager.host}  |  "
            f"Percorso: {self.sftp_manager.current_remote_path}  |  "
            f"{dirs_count} cartelle, {files_count} file"
        )

    def _toggle_connection(self) -> None:
        if self.btn_conn.text() == "Connetti":
            host = self.txt_host.text().strip()
            user, psw = self.txt_user.text(), self.txt_pass.text()

            def _do_connect() -> bool:
                try:
                    return self.sftp_manager.connect(host, user, psw)
                except paramiko.BadHostKeyException as exc:
                    raise RuntimeError(
                        f"La chiave SSH di {host} è diversa da quella salvata.\n\n"
                        "Se hai verificato l’identità del server, usa Reset SSH → "
                        "Reimposta chiavi di un host e poi riprova."
                    ) from exc

            def _on_connected(_result):
                self.btn_conn.setText("Disconnetti")
                self.btn_conn.setObjectName("Warning")
                self._repolish(self.btn_conn)
                self.lbl_conn_badge.setText(f"● Connesso: {host}")
                self.lbl_conn_badge.setProperty("connected", "true")
                self._repolish(self.lbl_conn_badge)
                for btn in (self.btn_up, self.btn_up_folder, self.btn_mk, self.btn_term, self.btn_refresh):
                    btn.setEnabled(True)
                self.refresh_list()

            self._run_async(_do_connect, on_success=_on_connected, busy_text="Connessione in corso...")
        else:
            self.sftp_manager.disconnect()
            self.btn_conn.setText("Connetti")
            self.btn_conn.setObjectName("Primary")
            self._repolish(self.btn_conn)
            self.lbl_conn_badge.setText("● Disconnesso")
            self.lbl_conn_badge.setProperty("connected", "false")
            self._repolish(self.lbl_conn_badge)
            for btn in (self.btn_up, self.btn_up_folder, self.btn_mk, self.btn_term, self.btn_up_dir, self.btn_refresh):
                btn.setEnabled(False)
            self.file_list.clear()
            self.full_list_cache = []
            self._set_breadcrumb("/")
            self._update_status()

    def refresh_list(self) -> None:
        path = self.sftp_manager.current_remote_path
        style = self.style()
        self._nav_token += 1
        token = self._nav_token

        def _fetch():
            items = self.sftp_manager.list_dir(path)
            items.sort(key=lambda x: (not stat.S_ISDIR(x.st_mode), x.filename.lower()))
            return [(i.filename, stat.S_ISDIR(i.st_mode), utils.format_permissions(i.st_mode),
                     "-" if stat.S_ISDIR(i.st_mode) else utils.format_size(i.st_size or 0)) for i in items]

        def _on_ok(rows):
            if token != self._nav_token:
                return
            self.file_list.clear(); self.full_list_cache = []
            self._set_breadcrumb(path)
            self.btn_up_dir.setEnabled(path != "/")
            mono_font = QFont("Consolas" if platform.system() == "Windows" else "Monospace", 10)
            if path != "/":
                item = QTreeWidgetItem(["..", "", ""])
                item.setIcon(0, style.standardIcon(QStyle.StandardPixmap.SP_FileDialogToParent))
                item.setData(0, Qt.ItemDataRole.UserRole, "..")
                item.setData(0, ROLE_IS_DIR, True)
                self.file_list.addTopLevelItem(item)
            dir_icon = style.standardIcon(QStyle.StandardPixmap.SP_DirIcon)
            file_icon = style.standardIcon(QStyle.StandardPixmap.SP_FileIcon)
            for filename, is_dir, perms, size in rows:
                li = QTreeWidgetItem([filename, perms, size])
                li.setIcon(0, dir_icon if is_dir else file_icon)
                li.setFont(1, mono_font)
                li.setTextAlignment(2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                li.setData(0, Qt.ItemDataRole.UserRole, filename)
                li.setData(0, ROLE_IS_DIR, is_dir)
                self.file_list.addTopLevelItem(li)
                self.full_list_cache.append((filename, is_dir, perms, size))
            if self.txt_search.text():
                self._filter_list(self.txt_search.text())
            self._update_status(rows)

        self._run_async(_fetch, on_success=_on_ok,
                         on_error=lambda m: QMessageBox.warning(self, "Errore", m),
                         busy_text="Caricamento cartella...")

    def _set_breadcrumb(self, path: str) -> None:
        """Ricostruisce la barra di navigazione a segmenti cliccabili (breadcrumb)."""
        while self.breadcrumb_layout.count():
            child = self.breadcrumb_layout.takeAt(0)
            if child.widget(): child.widget().deleteLater()

        parts = [p for p in path.split("/") if p]

        def _crumb(label: str, target: str, is_last: bool) -> QToolButton:
            btn = QToolButton()
            btn.setObjectName("CrumbBtn")
            btn.setText(label)
            btn.setAutoRaise(True)
            btn.setProperty("active", "true" if is_last else "false")
            btn.clicked.connect(lambda: self._navigate_to(target))
            return btn

        self.breadcrumb_layout.addWidget(_crumb("/", "/", len(parts) == 0))
        cumulative = ""
        for idx, part in enumerate(parts):
            cumulative += "/" + part
            sep = QLabel("›"); sep.setObjectName("CrumbSep")
            self.breadcrumb_layout.addWidget(sep)
            self.breadcrumb_layout.addWidget(_crumb(part, cumulative, idx == len(parts) - 1))
        self.breadcrumb_layout.addStretch()

    def _navigate_to(self, path: str) -> None:
        self.sftp_manager.current_remote_path = path
        self.refresh_list()

    def _go_up(self) -> None:
        path = self.sftp_manager.current_remote_path
        if path != "/":
            self._navigate_to(posixpath.dirname(path) or "/")

    def _edit_path_manually(self) -> None:
        n, ok = QInputDialog.getText(self, "Vai al percorso", "Percorso:", text=self.sftp_manager.current_remote_path)
        if ok and n:
            self._navigate_to(n)

    def _filter_list(self, text: str) -> None:
        q = text.lower()
        for idx in range(self.file_list.topLevelItemCount()):
            item = self.file_list.topLevelItem(idx)
            name = item.data(0, Qt.ItemDataRole.UserRole) or ""
            if name == "..":
                item.setHidden(False)
            else:
                item.setHidden(q not in name.lower())

    def _on_item_double_clicked(self, item: QTreeWidgetItem, _column: int = 0) -> None:
        name = item.data(0, Qt.ItemDataRole.UserRole)
        if item.data(0, ROLE_IS_DIR):
            target = posixpath.dirname(self.sftp_manager.current_remote_path) if name == ".." else posixpath.join(self.sftp_manager.current_remote_path, name)
            self._navigate_to(target or "/")
        else:
            self._download_and_open(name)

    def _download_and_open(self, name: str) -> None:
        fd, local = tempfile.mkstemp(prefix="pyexplorer_", suffix=os.path.splitext(name)[1])
        os.close(fd)
        remote = posixpath.join(self.sftp_manager.current_remote_path, name)

        def _task(emit):
            def cb(done: int, size: int):
                emit(f"Scaricamento {name}", int(done * 100 / size) if size else 0)
            self.sftp_manager.download(remote, local, callback=cb)

        self._run_transfer(_task, on_done=lambda: utils.open_local_path(local),
                            on_error=lambda m: QMessageBox.critical(self, "Errore", f"Impossibile aprire il file.\n{m}"))

    def _show_context_menu(self, pos: QPoint) -> None:
        style = self.style()
        sel = [i for i in self.file_list.selectedItems() if i.data(0, Qt.ItemDataRole.UserRole) != ".."]
        if not sel:
            if not self.sftp_manager.sftp_client:
                return
            menu = QMenu()
            a_term = menu.addAction(style.standardIcon(QStyle.StandardPixmap.SP_ComputerIcon), "Apri Terminale qui")
            a_term.triggered.connect(lambda: self._open_terminal())
            menu.exec(self.file_list.viewport().mapToGlobal(pos))
            return
        menu = QMenu()
        if len(sel) == 1:
            name = sel[0].data(0, Qt.ItemDataRole.UserRole)
            if sel[0].data(0, ROLE_IS_DIR):
                a_term = menu.addAction(style.standardIcon(QStyle.StandardPixmap.SP_ComputerIcon), "Apri Terminale qui")
                target = posixpath.join(self.sftp_manager.current_remote_path, name)
                a_term.triggered.connect(lambda checked=False, p=target: self._open_terminal(p))
            else:
                a = menu.addAction(style.standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView), "Edita (Remoto)")
                a.triggered.connect(lambda: self._edit_remote(name))
            a = menu.addAction(style.standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView), "Rinomina")
            a.triggered.connect(lambda: self._rename_item(name))
        a = menu.addAction(style.standardIcon(QStyle.StandardPixmap.SP_ArrowDown), f"Scarica ({len(sel)})")
        a.triggered.connect(self._download_selected)
        a = menu.addAction(style.standardIcon(QStyle.StandardPixmap.SP_TrashIcon), f"Elimina ({len(sel)})")
        a.triggered.connect(self._delete_selected)
        menu.exec(self.file_list.viewport().mapToGlobal(pos))

    def _edit_remote(self, name: str) -> None:
        p = posixpath.join(self.sftp_manager.current_remote_path, name)

        def _read():
            info = self.sftp_manager.get_info(p)
            if info.st_size and info.st_size > 1_000_000:
                raise ValueError("File troppo grande per l'editor integrato (max 1 MB).")
            return self.sftp_manager.read_text_file(p)

        def _open_editor(content: str):
            d = EditorDialog(name, content, self)
            if d.exec() == QDialog.DialogCode.Accepted:
                new_content = d.get_content()
                self._run_async(
                    lambda: self.sftp_manager.write_text_file(p, new_content),
                    on_success=lambda _: QMessageBox.information(self, "Ok", "Salvato."),
                    on_error=lambda m: QMessageBox.critical(self, "Errore", f"Impossibile salvare il file.\n{m}"),
                    busy_text="Salvataggio in corso...")

        self._run_async(
            _read, on_success=_open_editor,
            on_error=lambda m: QMessageBox.critical(self, "Errore", f"Impossibile leggere il file.\n{m}"),
            busy_text="Apertura file...")

    def _upload_file(self) -> None:
        fs, _ = QFileDialog.getOpenFileNames(self, "Carica")
        if not fs: return
        remote_dir = self.sftp_manager.current_remote_path

        def _task(emit):
            total = len(fs)
            for idx, f in enumerate(fs, start=1):
                name = os.path.basename(f)

                def cb(done: int, size: int, idx=idx, name=name):
                    emit(f"Caricamento {name} ({idx}/{total})", int(done * 100 / size) if size else 0)

                self.sftp_manager.upload(f, posixpath.join(remote_dir, name), callback=cb)

        self._run_transfer(_task, on_done=self.refresh_list,
                            on_error=lambda m: QMessageBox.critical(self, "Errore", f"Impossibile completare il caricamento.\n{m}"))

    def _upload_folder(self) -> None:
        local_dir = QFileDialog.getExistingDirectory(self, "Carica Cartella")
        if not local_dir:
            return
        remote_dir = self.sftp_manager.current_remote_path

        def _task(emit):
            self.sftp_manager.upload_directory(local_dir, remote_dir, progress_callback=emit)

        self._run_transfer(
            _task,
            on_done=self.refresh_list,
            on_error=lambda m: QMessageBox.critical(self, "Errore", f"Impossibile completare il caricamento della cartella.\n{m}")
        )

    def _open_terminal(self, target_path: Optional[str] = None) -> None:
        host = self.sftp_manager.host or self.txt_host.text().strip()
        user = self.sftp_manager.user or self.txt_user.text().strip()
        remote_dir = target_path if isinstance(target_path, str) and target_path else self.sftp_manager.current_remote_path
        try:
            utils.open_ssh_terminal(host, user, remote_dir)
        except Exception as e:
            QMessageBox.critical(self, "Errore Terminale", f"Impossibile aprire il terminale SSH.\n{e}")

    def _create_directory(self) -> None:
        n, ok = QInputDialog.getText(self, "Nuova Cartella", "Nome:")
        if ok and n:
            path = posixpath.join(self.sftp_manager.current_remote_path, n)
            self._run_async(
                lambda: self.sftp_manager.mkdir(path), on_success=lambda _: self.refresh_list(),
                on_error=lambda m: QMessageBox.critical(self, "Errore", f"Impossibile creare la cartella.\n{m}"),
                busy_text="Creazione cartella...")

    def _delete_selected(self) -> None:
        items = [i for i in self.file_list.selectedItems() if i.data(0, Qt.ItemDataRole.UserRole) != ".."]
        if not items: return
        if QMessageBox.question(self, "Conferma", f"Eliminare {len(items)} elementi?") != QMessageBox.StandardButton.Yes:
            return
        targets = [(posixpath.join(self.sftp_manager.current_remote_path, i.data(0, Qt.ItemDataRole.UserRole)), bool(i.data(0, ROLE_IS_DIR))) for i in items]

        def _do_delete():
            for path, is_dir in targets:
                if is_dir:
                    self.sftp_manager.delete_recursive(path)
                else:
                    self.sftp_manager.delete(path, is_dir)

        def _on_error(msg: str):
            # Avvisa l'utente senza far crashare il software
            full_msg = (f"Impossibile completare l'eliminazione.\n"
                        f"Dettagli errore: {msg}\n\n"
                        f"Nota: potresti non avere i permessi di scrittura in questo percorso.")
            QMessageBox.critical(self, "Errore di Eliminazione", full_msg)

        self._run_async(_do_delete, on_success=lambda _: self.refresh_list(), on_error=_on_error,
                         busy_text="Eliminazione in corso...")

    def _download_selected(self) -> None:
        names = [i.data(0, Qt.ItemDataRole.UserRole) for i in self.file_list.selectedItems() if i.data(0, Qt.ItemDataRole.UserRole) != ".."]
        if not names: return
        t = QFileDialog.getExistingDirectory(self, "Salva in...")
        if not t: return
        remote_dir = self.sftp_manager.current_remote_path

        def _task(emit):
            total = len(names)
            for idx, n in enumerate(names, start=1):
                def cb(done: int, size: int, idx=idx, n=n):
                    emit(f"Scaricamento {n} ({idx}/{total})", int(done * 100 / size) if size else 0)
                self.sftp_manager.download(posixpath.join(remote_dir, n), os.path.join(t, n), callback=cb)

        self._run_transfer(_task, on_done=lambda: QMessageBox.information(self, "Ok", "Fatto."),
                            on_error=lambda m: QMessageBox.critical(self, "Errore", f"Impossibile completare lo scaricamento.\n{m}"))

    def _rename_item(self, old: str) -> None:
        n, ok = QInputDialog.getText(self, "Rinomina", "Nuovo nome:", text=old)
        if ok and n:
            old_p = posixpath.join(self.sftp_manager.current_remote_path, old)
            new_p = posixpath.join(self.sftp_manager.current_remote_path, n)
            self._run_async(
                lambda: self.sftp_manager.rename(old_p, new_p), on_success=lambda _: self.refresh_list(),
                on_error=lambda m: QMessageBox.critical(self, "Errore", f"Impossibile rinominare l'elemento.\n{m}"),
                busy_text="Rinomina in corso...")

    def _check_for_updates(self, silent: bool) -> None:
        self.w = UpdateWorker(); self.w.finished.connect(lambda a,v,u,err: self._on_upd(a,v,u,err,silent)); self.w.start()

    def _on_upd(self, av: bool, v: str, u: str, err: str, s: bool) -> None:
        """
        Gestisce la risposta del controllo aggiornamenti.
        Se viene trovato un update, reindirizza l'utente alla sezione download del sito.
        """
        if err:
            if not s:
                QMessageBox.warning(self, "Update", f"Impossibile verificare gli aggiornamenti.\n{err}")
            return
        if av and QMessageBox.question(self, "Update", f"v{v} disponibile. Scaricare?") == QMessageBox.StandardButton.Yes:
            url = u or f"https://github.com/{GITHUB_REPO}/releases/latest"
            QDesktopServices.openUrl(QUrl(url))
        elif not s:
            QMessageBox.information(self, "Update", "Sei all'ultima versione.")

    def closeEvent(self, e) -> None:
        try:
            self.sftp_manager.disconnect()
        except Exception:
            logger.exception("Errore durante la disconnessione")
        e.accept()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = QApplication(sys.argv); app.setStyle("Fusion")
    w = MainWindow(); w.show(); sys.exit(app.exec())
