"""Push-Mitteilungen: Abos der Geräte speichern und Mitteilungen senden (Teil 7)."""
import base64
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import serialization
from flask import Blueprint, jsonify
from pywebpush import WebPushException, webpush

from datenbank import verbindung
from einstellungen import einstellungen_lesen
from konten import aktuelles_konto, fehler, jetzt, json_daten, nur_json_von_eigener_seite, zeit_text
from verschluesselung import eintrag_id, entschluesseln, verschluesseln

bp = Blueprint("push", __name__, url_prefix="/api/push")
bp.before_request(nur_json_von_eigener_seite)

VAPID_PFAD = Path(os.environ.get("PARTNERSHIP_VAPID", "/etc/partnership/vapid_private.pem"))

# Nur an diese Push-Dienste wird gesendet (Ende des Servernamens).
ERLAUBTE_DIENSTE = (
    ".push.apple.com",          # iPhone, Safari
    ".googleapis.com",          # Chrome
    ".notify.windows.com",      # Edge
    ".push.services.mozilla.com",  # Firefox
)


def oeffentlicher_schluessel():
    privat = serialization.load_pem_private_key(VAPID_PFAD.read_bytes(), password=None)
    roh = privat.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return base64.urlsafe_b64encode(roh).decode().rstrip("=")


def abo_pruefen(abo):
    """Gibt (abo, None) oder (None, Fehlertext) zurück."""
    if not isinstance(abo, dict):
        return None, "Ungültiges Abo."
    endpoint = abo.get("endpoint")
    schluessel = abo.get("keys")
    if not isinstance(endpoint, str) or len(endpoint) > 1000 or not isinstance(schluessel, dict):
        return None, "Ungültiges Abo."
    teile = urlsplit(endpoint)
    host = teile.hostname or ""
    if teile.scheme != "https" or not host.endswith(ERLAUBTE_DIENSTE):
        return None, f"Unbekannter Push-Dienst: {host}"
    p256dh = schluessel.get("p256dh")
    auth = schluessel.get("auth")
    if not isinstance(p256dh, str) or not isinstance(auth, str) or len(p256dh) > 200 or len(auth) > 100:
        return None, "Ungültiges Abo."
    return {"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}}, None


def an_konto_senden(konto_id, titel, text, adresse=""):   # Teil 15b: adresse öffnet sich beim Antippen
    """Schickt eine Mitteilung an alle Geräte eines Kontos. Gibt (gesendet, fehler) zurück."""
    with verbindung() as v:
        zeilen = v.execute("SELECT id, abo FROM push_abos WHERE konto_id = ?", (konto_id,)).fetchall()
    # Kontakt für die Push-Dienste (Pflichtangabe), steht unter Einstellungen > Sicherung und Server
    kontakt = einstellungen_lesen()["push_kontakt"]
    if zeilen and not kontakt:
        return 0, ["Keine Kontakt-E-Mail eingetragen (Einstellungen > Sicherung und Server)."]
    nachricht = json.dumps({"titel": titel, "text": text, "adresse": adresse}, ensure_ascii=False)
    gesendet = 0
    fehlerliste = []
    for zeile in zeilen:
        abo = entschluesseln(zeile["abo"])
        try:
            webpush(
                subscription_info=abo,
                data=nachricht,
                vapid_private_key=str(VAPID_PFAD),
                vapid_claims={"sub": "mailto:" + kontakt},   # jedes Mal neu: webpush ergänzt das Feld "aud"
                ttl=12 * 60 * 60,
                timeout=10,
            )
            gesendet += 1
        except WebPushException as e:
            status = e.response.status_code if e.response is not None else None
            if status in (404, 410):
                # Abo gibt es beim Push-Dienst nicht mehr: hier auch löschen
                with verbindung() as v:
                    v.execute("DELETE FROM push_abos WHERE id = ?", (zeile["id"],))
            fehlerliste.append(f"{urlsplit(abo['endpoint']).hostname}: {status or e}")
        except Exception as e:   # z. B. keine Verbindung ins Internet
            fehlerliste.append(f"{urlsplit(abo['endpoint']).hostname}: {type(e).__name__}: {str(e)[:150]}")
    return gesendet, fehlerliste


@bp.get("/schluessel")
def schluessel():
    with verbindung() as v:
        if aktuelles_konto(v) is None:
            return fehler("Nicht angemeldet.", 401)
    return jsonify(schluessel=oeffentlicher_schluessel())


@bp.post("/abo")
def abo_speichern():
    abo, text = abo_pruefen(json_daten().get("abo"))
    if text:
        return fehler(text, 400)
    with verbindung() as v:
        konto = aktuelles_konto(v)
        if konto is None:
            return fehler("Nicht angemeldet.", 401)
        v.execute(
            "INSERT INTO push_abos (id, konto_id, abo, erstellt_am) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET konto_id = excluded.konto_id, abo = excluded.abo",
            (eintrag_id("push", abo["endpoint"]), konto["id"], verschluesseln(abo), zeit_text(jetzt())),
        )
    return jsonify(ok=True)


@bp.post("/abo/loeschen")
def abo_loeschen():
    # Ohne Anmeldung erlaubt: Wer die geheime Endpoint-Adresse kennt, ist das Gerät selbst.
    endpoint = json_daten().get("endpoint")
    if not isinstance(endpoint, str):
        return fehler("Ungültiges Abo.", 400)
    with verbindung() as v:
        v.execute("DELETE FROM push_abos WHERE id = ?", (eintrag_id("push", endpoint),))
    return jsonify(ok=True)


@bp.post("/test")
def test():
    with verbindung() as v:
        konto = aktuelles_konto(v)
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    gesendet, fehlerliste = an_konto_senden(konto["id"], "Test von Partnership", "Mitteilungen funktionieren 💜")
    return jsonify(gesendet=gesendet, fehler=fehlerliste)
