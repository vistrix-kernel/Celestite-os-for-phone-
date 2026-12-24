#!/usr/bin/env python3
"""Servizio locale di Celestite OS.

Serve la shell (HTML) su 127.0.0.1:8765 e offre alla shell poche azioni:
informazioni di sistema, avvio delle app native e spegnimento/riavvio.
Ascolta solo in locale e accetta richieste solo dalla shell stessa.
"""
import glob
import json
import os
import platform
import re
import shlex
import subprocess
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 8765
SHELL_DIR = os.environ.get("CELESTITE_SHELL_DIR", "/usr/share/celestite/shell")
ORIGIN = f"http://{HOST}:{PORT}"
ALLOWED_HOSTS = {f"{HOST}:{PORT}", f"localhost:{PORT}"}
HOME = os.path.expanduser("~")


def chromium_flags():
    return shlex.split(os.environ.get("CELESTITE_CHROMIUM_FLAGS", ""))


APPS = {
    "browser": lambda: [
        "chromium",
        "--ozone-platform=wayland",
        f"--user-data-dir={HOME}/.config/celestite-browser",
        "--no-first-run",
        "--password-store=basic",
        *chromium_flags(),
        "https://duckduckgo.com",
    ],
    "terminal": lambda: ["foot"],
    "files": lambda: ["thunar"],
    "network": lambda: ["nm-connection-editor"],
    "audio": lambda: ["pavucontrol"],
    "bluetooth": lambda: ["blueman-manager"],
    "video": lambda: ["vlc"],
    "office": lambda: ["libreoffice"],
    "archives": lambda: ["file-roller"],
    "install": lambda: ["foot", "-e", "/usr/local/sbin/celestite-install"],
}


def read_kv_file(path):
    data = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if "=" in line and not line.startswith("#"):
                    k, v = line.rstrip("\n").split("=", 1)
                    data[k] = v.strip().strip('"')
    except OSError:
        pass
    return data


def meminfo():
    info = {}
    try:
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                k, v = line.split(":", 1)
                info[k] = int(v.split()[0])
    except (OSError, ValueError):
        pass
    return info


def cpu_name():
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                key = line.split(":", 1)[0].strip()
                if key in ("model name", "Model", "Hardware") and ":" in line:
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.machine()


def uptime_seconds():
    try:
        with open("/proc/uptime", encoding="utf-8") as f:
            return int(float(f.read().split()[0]))
    except (OSError, ValueError, IndexError):
        return 0


def ip_addresses():
    try:
        out = subprocess.run(
            ["hostname", "-I"], capture_output=True, text=True, timeout=2
        ).stdout
        return out.split()
    except (OSError, subprocess.SubprocessError):
        return []


def sysinfo():
    mem = meminfo()
    total = mem.get("MemTotal", 0)
    avail = mem.get("MemAvailable", 0)
    osr = read_kv_file("/etc/os-release")
    return {
        "os": osr.get("PRETTY_NAME", "Celestite OS"),
        "host": platform.node(),
        "kernel": platform.release(),
        "arch": platform.machine(),
        "cpu": cpu_name(),
        "cores": os.cpu_count() or 1,
        "mem_total_mb": total // 1024,
        "mem_used_mb": max(total - avail, 0) // 1024,
        "uptime_s": uptime_seconds(),
        "ips": ip_addresses(),
        "live": os.path.isdir("/run/live"),
        "battery": battery(),
    }


# Impostazioni dell'utente (blocco automatico, blocco all'avvio)
CONFIG_DIR = os.environ.get("CELESTITE_CONFIG_DIR", os.path.join(HOME, ".config", "celestite"))
SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.json")
DEFAULT_SETTINGS = {"lock_on_boot": False, "autolock_min": 0}
AUTOLOCK_CHOICES = (0, 1, 5, 10, 30)


def _valid_minutes(value):
    return isinstance(value, int) and not isinstance(value, bool) and value in AUTOLOCK_CHOICES


def load_settings():
    data = dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        return data
    if isinstance(saved, dict):
        if isinstance(saved.get("lock_on_boot"), bool):
            data["lock_on_boot"] = saved["lock_on_boot"]
        if _valid_minutes(saved.get("autolock_min")):
            data["autolock_min"] = saved["autolock_min"]
    return data


def save_settings(changes):
    data = load_settings()
    if isinstance(changes.get("lock_on_boot"), bool):
        data["lock_on_boot"] = changes["lock_on_boot"]
    if _valid_minutes(changes.get("autolock_min")):
        data["autolock_min"] = changes["autolock_min"]
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, SETTINGS_FILE)
    except OSError:
        pass
    return data


# Schermata di blocco. Lo stato sta in un file, così resta anche se la shell si riavvia.
LOCK_FILE = os.environ.get("CELESTITE_LOCK_FILE", "/tmp/celestite-locked")
LOCK_STATE = {"fails": 0, "until": 0.0}
LOCK_MUTEX = threading.Lock()


def is_locked():
    return os.path.exists(LOCK_FILE)


def set_locked(value):
    try:
        if value:
            with open(LOCK_FILE, "w", encoding="utf-8") as f:
                f.write("1")
        elif os.path.exists(LOCK_FILE):
            os.remove(LOCK_FILE)
    except OSError:
        return False
    return True


def check_password(password):
    """Controlla la password dell'utente con sudo (che usa la stessa password di sistema)."""
    try:
        res = subprocess.run(
            ["sudo", "-S", "-k", "-v"],
            input=password + "\n",
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return res.returncode == 0


def unlock(password):
    """Restituisce (codice HTTP, messaggio di errore)."""
    if not password or len(password) > 128 or any(c in password for c in "\r\n\0"):
        return 400, "Scrivi la password."
    with LOCK_MUTEX:
        wait = LOCK_STATE["until"] - time.time()
        if wait > 0:
            return 429, "Troppi tentativi. Riprova tra %d secondi." % (int(wait) + 1)
    if check_password(password):
        with LOCK_MUTEX:
            LOCK_STATE.update(fails=0, until=0.0)
        set_locked(False)
        return 200, ""
    with LOCK_MUTEX:
        LOCK_STATE["fails"] += 1
        if LOCK_STATE["fails"] >= 5:
            LOCK_STATE.update(fails=0, until=time.time() + 30)
    time.sleep(1)
    return 403, "Password errata."


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def battery():
    """Batteria del portatile (la prima trovata), oppure None se il computer non ne ha."""
    for base in sorted(glob.glob("/sys/class/power_supply/*")):
        if read_text(base + "/type") != "Battery":
            continue
        if read_text(base + "/scope") == "Device":
            continue  # batterie di mouse, tastiere, ecc.
        try:
            percent = int(read_text(base + "/capacity"))
        except ValueError:
            continue
        status = read_text(base + "/status")
        return {
            "percent": max(0, min(percent, 100)),
            "charging": status == "Charging",
            "plugged": status in ("Charging", "Full", "Not charging"),
        }
    return None


def run_out(cmd, timeout=5):
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def live_disk():
    """Disco da cui è partita la ISO: non va proposto per l'installazione."""
    src = run_out(["findmnt", "-n", "-o", "SOURCE", "/run/live/medium"]).strip()
    if not src:
        return ""
    parent = run_out(["lsblk", "-no", "pkname", src]).split()
    return "/dev/" + parent[0] if parent else src


def list_disks():
    out = run_out(
        ["lsblk", "-J", "-d", "-b", "-p", "-o", "NAME,SIZE,MODEL,TYPE,RM,TRAN"]
    )
    try:
        devices = json.loads(out).get("blockdevices", [])
    except ValueError:
        return []
    skip = live_disk()
    disks = []
    for d in devices:
        name = d.get("name") or ""
        if d.get("type") != "disk" or name == skip:
            continue
        if re.match(r"^/dev/(zram|ram|loop|sr|fd)", name):
            continue
        mounted = run_out(["lsblk", "-nro", "MOUNTPOINT", name]).strip()
        disks.append(
            {
                "name": name,
                "size": int(d.get("size") or 0),
                "model": (d.get("model") or "").strip(),
                "removable": str(d.get("rm")).lower() in ("1", "true"),
                "transport": d.get("tran") or "",
                "busy": bool(mounted),
            }
        )
    return disks


# Stato dell'installazione su disco (la fa /usr/local/sbin/celestite-install)
INSTALL_LOCK = threading.Lock()
INSTALL = {"state": "idle", "percent": 0, "message": "", "log": []}


def install_status():
    with INSTALL_LOCK:
        return {
            "state": INSTALL["state"],
            "percent": INSTALL["percent"],
            "message": INSTALL["message"],
            "log": INSTALL["log"][-14:],
        }


def _install_set(**kw):
    with INSTALL_LOCK:
        INSTALL.update(kw)


def _install_worker(disk, password):
    cmd = ["sudo", "-n", "/usr/local/sbin/celestite-install", "--auto", "--disk", disk]
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
    except OSError as exc:
        _install_set(state="error", message=str(exc))
        return
    try:
        proc.stdin.write(password + "\n")
        proc.stdin.close()
    except OSError:
        pass

    done = False
    error = ""
    for raw in proc.stdout:
        line = raw.rstrip("\n")
        if line.startswith("@@PROGRESS "):
            parts = line.split(" ", 2)
            try:
                pct = int(parts[1])
            except (ValueError, IndexError):
                continue
            _install_set(
                percent=max(0, min(pct, 100)),
                message=parts[2] if len(parts) > 2 else "",
            )
        elif line.startswith("@@ERROR "):
            error = line[8:]
        elif line == "@@DONE":
            done = True
        elif line.strip():
            with INSTALL_LOCK:
                INSTALL["log"].append(line[:300])
                del INSTALL["log"][:-200]

    code = proc.wait()
    if done and code == 0:
        _install_set(state="done", percent=100, message="Installazione completata.")
    else:
        _install_set(
            state="error",
            message=error or f"Installazione non riuscita (codice {code}).",
        )


def install_start(disk, password, confirm):
    """Avvia l'installazione. Restituisce (codice HTTP, messaggio di errore)."""
    if not os.path.isdir("/run/live"):
        return 409, "Celestite OS è già installato su disco."
    if platform.machine() != "x86_64":
        return 409, "L'installazione su disco funziona solo sui PC (x86_64)."
    if confirm != disk:
        return 400, "La conferma non coincide con il nome del disco."
    if not password:
        password = "celestite"
    if len(password) > 128 or any(c in password for c in "\r\n\0"):
        return 400, "Password non valida."
    available = [d["name"] for d in list_disks() if not d["busy"]]
    if disk not in available:
        return 400, "Disco non disponibile o in uso."
    with INSTALL_LOCK:
        if INSTALL["state"] == "running":
            return 409, "Un'installazione è già in corso."
        INSTALL.update(state="running", percent=0, message="Avvio…", log=[])
    threading.Thread(target=_install_worker, args=(disk, password), daemon=True).start()
    return 200, ""


# ---------- telefono (ModemManager) ----------
CALL = {"path": None}
NUMBER_RE = re.compile(r"^[+0-9*#]{1,32}$")


def has_modem():
    return "/Modem/" in run_out(["mmcli", "-L"], timeout=5)


def phone_status():
    if not has_modem():
        return {"modem": False, "call": None}
    state = None
    if CALL["path"]:
        out = run_out(["mmcli", "-o", CALL["path"], "-J"], timeout=5)
        try:
            state = json.loads(out)["call"]["properties"]["state"]
        except (ValueError, KeyError, TypeError):
            state = "terminated"
        if state == "terminated":
            CALL["path"] = None
            return {"modem": True, "call": "terminated"}
    return {"modem": True, "call": state}


def phone_call(number):
    if not NUMBER_RE.match(number):
        return 400, "Numero non valido."
    if not has_modem():
        return 409, "Nessun modem: su questo dispositivo non si può chiamare."
    if CALL["path"]:
        return 409, "C'è già una chiamata in corso."
    try:
        made = subprocess.run(
            ["mmcli", "-m", "any", "--voice-create-call=number=" + number],
            capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return 500, "Non riesco a creare la chiamata."
    m = re.search(r"/Call/(\d+)", made.stdout + made.stderr)
    if made.returncode != 0 or not m:
        return 500, "Non riesco a creare la chiamata."
    path = m.group(1)
    try:
        start = subprocess.run(["mmcli", "-o", path, "--start"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return 500, "La chiamata non è partita."
    if start.returncode != 0:
        return 500, "La chiamata non è partita."
    CALL["path"] = path
    return 200, ""


def phone_hangup():
    if CALL["path"]:
        run_out(["mmcli", "-o", CALL["path"], "--hangup"], timeout=15)
        CALL["path"] = None
    return 200, ""


def spawn(cmd):
    env = dict(os.environ)
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    env.setdefault("WAYLAND_DISPLAY", "wayland-0")
    proc = subprocess.Popen(
        cmd,
        env=env,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    # un thread aspetta la fine del programma, così non restano processi zombie
    threading.Thread(target=proc.wait, daemon=True).start()


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        # Protegge dalle pagine web aperte nel Browser: servono l'header
        # personalizzato, un Host locale e (se presente) l'Origin della shell.
        if self.headers.get("X-Celestite") != "1":
            return False
        if self.headers.get("Host") not in ALLOWED_HOSTS:
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin == ORIGIN

    def do_GET(self):
        if self.path == "/api/ping":
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/api/"):
            if not self._authorized():
                return self._send(403, {"error": "vietato"})
            if self.path == "/api/sysinfo":
                return self._send(200, sysinfo())
            if self.path == "/api/disks":
                return self._send(200, {"disks": list_disks()})
            if self.path == "/api/install/status":
                return self._send(200, install_status())
            if self.path == "/api/phone":
                return self._send(200, phone_status())
            if self.path == "/api/lock":
                return self._send(200, {"locked": is_locked()})
            if self.path == "/api/settings":
                return self._send(200, load_settings())
            return self._send(404, {"error": "non trovato"})
        return super().do_GET()

    def do_POST(self):
        if not self._authorized():
            return self._send(403, {"error": "vietato"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._send(400, {"error": "richiesta non valida"})

        if self.path == "/api/launch":
            maker = APPS.get(payload.get("app"))
            if maker is None:
                return self._send(404, {"error": "app sconosciuta"})
            try:
                spawn(maker())
            except OSError as exc:
                return self._send(500, {"error": str(exc)})
            return self._send(200, {"ok": True})

        if self.path == "/api/call":
            code, error = phone_call(str(payload.get("number", "")))
            return self._send(code, {"error": error} if code != 200 else {"ok": True})

        if self.path == "/api/hangup":
            phone_hangup()
            return self._send(200, {"ok": True})

        if self.path == "/api/lock":
            if payload.get("action") != "lock":
                return self._send(400, {"error": "azione non valida"})
            if not set_locked(True):
                return self._send(500, {"error": "Non riesco a bloccare lo schermo."})
            return self._send(200, {"locked": True})

        if self.path == "/api/unlock":
            code, error = unlock(str(payload.get("password", "")))
            if code != 200:
                return self._send(code, {"error": error})
            return self._send(200, {"locked": False})

        if self.path == "/api/settings":
            return self._send(200, save_settings(payload))

        if self.path == "/api/install/start":
            code, error = install_start(
                str(payload.get("disk", "")),
                str(payload.get("password", "")),
                str(payload.get("confirm", "")),
            )
            if code != 200:
                return self._send(code, {"error": error})
            return self._send(200, {"ok": True})

        if self.path == "/api/power":
            action = payload.get("action")
            if action not in ("poweroff", "reboot"):
                return self._send(400, {"error": "azione non valida"})
            proc = subprocess.Popen(["sudo", "-n", "/usr/bin/systemctl", action])
            threading.Thread(target=proc.wait, daemon=True).start()
            return self._send(200, {"ok": True})

        return self._send(404, {"error": "non trovato"})


def main():
    if load_settings()["lock_on_boot"]:
        set_locked(True)
    handler = partial(Handler, directory=SHELL_DIR)
    server = ThreadingHTTPServer((HOST, PORT), handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
