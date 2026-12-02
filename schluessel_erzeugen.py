"""Legt /etc/partnership/daten_key an, aber nur, wenn es ihn noch nicht gibt.

Aufruf (als root, weil /etc/partnership root gehört):
    sudo /opt/partnership/.venv/bin/python /opt/partnership/schluessel_erzeugen.py
"""
import grp
import os
import sys

from cryptography.fernet import Fernet

PFAD = os.environ.get("PARTNERSHIP_DATENSCHLUESSEL", "/etc/partnership/daten_key")

try:
    # O_EXCL: Das Betriebssystem bricht ab, wenn die Datei schon existiert.
    datei = os.open(PFAD, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
except FileExistsError:
    print(f"{PFAD} gibt es schon. Es wurde NICHTS geändert.")
    print("Ein neuer Schlüssel würde alle gespeicherten Einträge unlesbar machen.")
    sys.exit(1)

with os.fdopen(datei, "w") as ziel:
    ziel.write(Fernet.generate_key().decode() + "\n")
if os.geteuid() == 0:
    os.chown(PFAD, 0, grp.getgrnam("partnership").gr_gid)
os.chmod(PFAD, 0o640)
print(f"Schlüssel {PFAD} angelegt. Jetzt getrennt sichern!")
