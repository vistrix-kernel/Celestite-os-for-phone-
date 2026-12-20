#!/usr/bin/env python3
import json
import os
import pwd
import subprocess
import sys


LOCALES = {
    "it": ("it_IT.UTF-8", "it", "Europe/Rome"),
    "en": ("en_US.UTF-8", "us", "Europe/London"),
    "es": ("es_ES.UTF-8", "es", "Europe/Madrid"),
    "fr": ("fr_FR.UTF-8", "fr", "Europe/Paris"),
    "de": ("de_DE.UTF-8", "de", "Europe/Berlin"),
}


def fail(message):
    print(message, file=sys.stderr)
    raise SystemExit(1)


def run(cmd):
    subprocess.run(cmd, check=True)


def main():
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        fail("Dati non validi")

    language = data.get("language")
    if language not in LOCALES:
        fail("Lingua non valida")
    locale, keyboard, timezone = LOCALES[language]

    try:
        with open("/etc/locale.gen", encoding="utf-8") as source:
            lines = source.readlines()
        replacement = locale + " UTF-8\n"
        with open("/etc/locale.gen", "w", encoding="utf-8") as target:
            wrote = False
            for line in lines:
                if line.strip().startswith(locale):
                    target.write(replacement)
                    wrote = True
                else:
                    target.write(line)
            if not wrote:
                target.write(replacement)
        run(["locale-gen"])
    except (OSError, subprocess.SubprocessError):
        pass

    with open("/etc/default/locale", "w", encoding="utf-8") as target:
        target.write("LANG=" + locale + "\n")

    timezone = data.get("timezone") or timezone
    timezone_path = "/usr/share/zoneinfo/" + timezone
    if not os.path.isfile(timezone_path):
        fail("Fuso orario non valido")
    os.makedirs("/etc", exist_ok=True)
    if os.path.lexists("/etc/localtime"):
        os.unlink("/etc/localtime")
    os.symlink(timezone_path, "/etc/localtime")
    with open("/etc/timezone", "w", encoding="utf-8") as target:
        target.write(timezone + "\n")

    with open("/etc/default/keyboard", "w", encoding="utf-8") as target:
        target.write('XKBMODEL="pc105"\n')
        target.write('XKBLAYOUT="' + keyboard + '"\n')
        target.write('XKBVARIANT=""\n')
        target.write('XKBOPTIONS=""\n')

    password = data.get("password")
    if password is not None:
        if len(password) < 6:
            fail("Password troppo corta")
        process = subprocess.run(
            ["chpasswd"],
            input="celestite:" + password + "\n",
            text=True,
            capture_output=True,
        )
        if process.returncode != 0:
            fail(process.stderr.strip() or "Password non aggiornata")

    try:
        pwd.getpwnam("celestite")
    except KeyError:
        fail("Utente Celestite non trovato")

    os.makedirs("/var/lib", exist_ok=True)
    with open("/var/lib/celestite-setup-complete", "w", encoding="utf-8") as target:
        target.write(locale + "\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
