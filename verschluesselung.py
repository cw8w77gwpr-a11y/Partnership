"""Verschlüsselung der Gesundheitsdaten mit Fernet (Paket cryptography)."""
import hashlib
import hmac
import json
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from datenbank import verbindung

SCHLUESSEL_PFAD = Path(os.environ.get("PARTNERSHIP_DATENSCHLUESSEL", "/etc/partnership/daten_key"))

_schluessel = SCHLUESSEL_PFAD.read_bytes().strip()
_fernet = Fernet(_schluessel)
_id_schluessel = hashlib.sha256(b"partnership-eintrag-id|" + _schluessel).digest()


def verschluesseln(daten):
    return _fernet.encrypt(json.dumps(daten, ensure_ascii=False).encode("utf-8"))


def entschluesseln(geheimtext):
    return json.loads(_fernet.decrypt(geheimtext))


def eintrag_id(art, schluessel):
    """Feste, nicht zurückrechenbare ID, z. B. für 'periode' + Datum."""
    text = f"{art}|{schluessel}".encode("utf-8")
    return hmac.new(_id_schluessel, text, hashlib.sha256).hexdigest()


def schluessel_pruefen():
    """Beim Start: Passt daten_key zur Datenbank? Sonst Start abbrechen."""
    with verbindung() as v:
        v.execute(
            "INSERT OR IGNORE INTO schluessel_pruefung (id, pruefwert) VALUES (1, ?)",
            (verschluesseln({"pruefung": "partnership"}),),
        )
        pruefwert = v.execute("SELECT pruefwert FROM schluessel_pruefung WHERE id = 1").fetchone()[0]
    try:
        entschluesseln(pruefwert)
    except InvalidToken:
        raise RuntimeError(
            f"FEHLER: {SCHLUESSEL_PFAD} passt nicht zur Datenbank. "
            "Partnership startet nicht, damit nichts mit dem falschen Schlüssel gespeichert wird. "
            "Bitte den richtigen Schlüssel aus der Sicherung zurückspielen."
        )
