#!/usr/bin/env python3
"""Servizio locale di Celestite OS.

Serve la shell (HTML) su 127.0.0.1:8765 e offre alla shell poche azioni:
informazioni di sistema, avvio delle app native e spegnimento/riavvio.
Ascolta solo in locale e accetta richieste solo dalla shell stessa.
"""
import json
import os
import platform
import shlex
import signal
import subprocess
import sys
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
    }


def spawn(cmd):
    env = dict(os.environ)
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    env.setdefault("WAYLAND_DISPLAY", "wayland-0")
    subprocess.Popen(
        cmd,
        env=env,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def setup_status():
    return {"complete": os.path.isfile("/var/lib/celestite-setup-complete")}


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
            if self.path == "/api/setup/status":
                return self._send(200, setup_status())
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

        if self.path == "/api/power":
            action = payload.get("action")
            if action not in ("poweroff", "reboot"):
                return self._send(400, {"error": "azione non valida"})
            subprocess.Popen(["sudo", "-n", "/usr/bin/systemctl", action])
            return self._send(200, {"ok": True})

        if self.path == "/api/setup/save":
            try:
                result = subprocess.run(
                    ["sudo", "-n", "/usr/bin/python3", "/usr/local/lib/celestite/setup.py"],
                    input=json.dumps(payload),
                    text=True,
                    capture_output=True,
                    timeout=20,
                )
            except (OSError, subprocess.SubprocessError) as exc:
                return self._send(500, {"error": str(exc)})
            if result.returncode != 0:
                return self._send(400, {"error": result.stderr.strip() or "configurazione non riuscita"})
            return self._send(200, {"ok": True})

        return self._send(404, {"error": "non trovato"})


def main():
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)  # nessun processo zombie
    handler = partial(Handler, directory=SHELL_DIR)
    server = ThreadingHTTPServer((HOST, PORT), handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
