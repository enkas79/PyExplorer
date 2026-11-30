"""
Modulo Utility per PyExplorer.
Contiene funzioni stateless per la gestione del sistema locale.

Versione: 0.1.1
"""
import os
import platform
import shutil
import subprocess
import stat


def open_local_path(path: str) -> None:
    """
    Apre un file o una cartella utilizzando l'applicazione predefinita del sistema operativo.
    """
    if platform.system() == "Windows":
        os.startfile(path)
    elif platform.system() == "Darwin":
        subprocess.call(["open", path])
    else:
        subprocess.call(["xdg-open", path])


def format_permissions(mode: int) -> str:
    """Converte i bit di modo in una stringa leggibile (es. drwxr-xr-x)."""
    return stat.filemode(mode)


def format_size(size_bytes: int) -> str:
    """Formatta la dimensione dei file in formato leggibile."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"


def posix_single_quote(value: str) -> str:
    """Esegue l'escape sicuro per shell POSIX usando solo apici singoli."""
    return "'" + value.replace("'", "'\\''") + "'"


def build_remote_cd_command(remote_path: str) -> str:
    """Costruisce il comando remoto per spostarsi nella cartella target e avviare la shell."""
    quoted = posix_single_quote(remote_path or "/")
    return f"(cd {quoted} || true) && exec ${{SHELL:-/bin/bash}} -l"


def open_ssh_terminal(host: str, user: str, remote_path: str) -> None:
    """Apre un terminale di sistema connesso via SSH al percorso remoto indicato."""
    host = host.strip()
    user = user.strip()
    if not host or not user:
        raise ValueError("Host e utente sono obbligatori per aprire il terminale SSH.")

    ssh_bin = shutil.which("ssh")
    if not ssh_bin:
        raise FileNotFoundError("Client SSH ('ssh') non trovato nel sistema.")

    target = f"{user}@{host}"
    remote_cmd = build_remote_cd_command(remote_path)
    system = platform.system()

    if system == "Windows":
        wt_bin = shutil.which("wt")
        if wt_bin and ";" not in (remote_path or ""):
            subprocess.Popen([wt_bin, "new-tab", "--title", target, ssh_bin, "-t", target, remote_cmd])
        else:
            flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            subprocess.Popen([ssh_bin, "-t", target, remote_cmd], creationflags=flags)
    elif system == "Darwin":
        cmd_str = " ".join([
            posix_single_quote(ssh_bin),
            "-t",
            posix_single_quote(target),
            posix_single_quote(remote_cmd),
        ])
        escaped = cmd_str.replace("\\", "\\\\").replace('"', '\\"')
        subprocess.Popen(["osascript", "-e", f'tell application "Terminal" to do script "{escaped}"', "-e", 'tell application "Terminal" to activate'])
    else:
        candidates = [
            ("x-terminal-emulator", ["-e"]),
            ("gnome-terminal", ["--"]),
            ("konsole", ["-e"]),
            ("xfce4-terminal", ["-x"]),
            ("mate-terminal", ["--"]),
            ("alacritty", ["-e"]),
            ("kitty", []),
            ("xterm", ["-e"]),
        ]
        for term_name, prefix in candidates:
            term_bin = shutil.which(term_name)
            if term_bin:
                subprocess.Popen([term_bin, *prefix, ssh_bin, "-t", target, remote_cmd])
                return
        raise FileNotFoundError("Nessun emulatore di terminale supportato trovato nel sistema.")