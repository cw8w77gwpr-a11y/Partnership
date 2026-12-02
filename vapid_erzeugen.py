"""Legt den Server-Schlüssel für Push-Mitteilungen an (VAPID), aber nur, wenn es ihn noch nicht gibt.

Aufruf (als root, weil /etc/partnership root gehört):
    sudo /opt/partnership/.venv/bin/python /opt/partnership/vapid_erzeugen.py
"""
import grp
import os
import sys

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

PFAD = os.environ.get("PARTNERSHIP_VAPID", "/etc/partnership/vapid_private.pem")

try:
    # O_EXCL: Das Betriebssystem bricht ab, wenn die Datei schon existiert.
    datei = os.open(PFAD, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
except FileExistsError:
    print(f"{PFAD} gibt es schon. Es wurde NICHTS geändert.")
    sys.exit(1)

schluessel = ec.generate_private_key(ec.SECP256R1())
pem = schluessel.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
with os.fdopen(datei, "wb") as ziel:
    ziel.write(pem)
if os.geteuid() == 0:
    os.chown(PFAD, 0, grp.getgrnam("partnership").gr_gid)
os.chmod(PFAD, 0o640)
print(f"Push-Schlüssel {PFAD} angelegt.")
