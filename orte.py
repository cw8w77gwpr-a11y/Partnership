"""Ortssuche und Weltkarte für die Meilensteine (Teil 14a).

Die Daten liegen nur auf diesem Server (aufbereitet mit karte_aufbereiten.py):
Orte von GeoNames (CC BY 4.0), Ländergrenzen von Natural Earth (gemeinfrei).
Es werden keine Anfragen an fremde Dienste geschickt.
"""
import sqlite3
import unicodedata

from flask import Blueprint, jsonify, request, send_file

from datenbank import DATENBANK_PFAD, verbindung
from konten import aktuelles_konto, fehler

ORTE_PFAD = DATENBANK_PFAD.parent / "orte.db"
WELT_PFAD = DATENBANK_PFAD.parent / "welt.json"

bp = Blueprint("orte", __name__)


def normalisieren(text):
    """Klein, ohne Akzente, ß als ss: "München" -> "munchen"."""
    text = unicodedata.normalize("NFKD", text.casefold().replace("ß", "ss"))
    return "".join(z for z in text if not unicodedata.combining(z)).strip()


def orte_verbindung():
    return sqlite3.connect(f"file:{ORTE_PFAD}?mode=ro", uri=True)


def ort_lesen(ort_id, anzeige):
    """Den Ort mit dieser ID, wenn "anzeige" einer seiner Namen ist. Sonst None."""
    if not ORTE_PFAD.exists():
        return None
    with orte_verbindung() as db:
        zeile = db.execute(
            "SELECT o.id, n.anzeige, o.land, o.lat, o.lon FROM orte o JOIN namen n ON n.ort_id = o.id"
            " WHERE o.id = ? AND n.anzeige = ? LIMIT 1", (ort_id, anzeige)).fetchone()
    if zeile is None:
        return None
    return {"id": zeile[0], "name": zeile[1], "land": zeile[2], "lat": zeile[3], "lon": zeile[4]}


@bp.get("/api/orte")
def suchen():
    with verbindung() as v:
        if aktuelles_konto(v) is None:
            return fehler("Nicht angemeldet.", 401)
    if not ORTE_PFAD.exists():
        return fehler("Die Ortsliste fehlt auf dem Server (Teil 14a, Schritt 1).", 503)
    roh = request.args.get("q", "").strip().casefold()[:50]
    suche = normalisieren(roh)
    if len(suche) < 2:
        return jsonify(orte=[])
    with orte_verbindung() as db:
        zeilen = db.execute(
            "SELECT o.id, n.anzeige, o.name, o.land, o.lat, o.lon, o.einwohner, n.rang FROM namen n"
            " JOIN orte o ON o.id = n.ort_id WHERE n.schluessel >= ? AND n.schluessel < ?"
            " ORDER BY o.einwohner DESC LIMIT 5000",
            (suche, suche + "\U0010ffff")).fetchall()

    def reihenfolge(z):
        # Genau so geschrieben wie eingetippt (z. B. "Mün" -> "München") zählt voll,
        # andere Schreibweisen nur mit einem Zwanzigstel der Einwohner. Treffer im zweiten Wort zuletzt.
        wie_getippt = z[1].casefold().startswith(roh)
        gewicht = 1.0 if (z[7] == 0 or wie_getippt) else 0.05
        genau = z[1].casefold() == roh                     # Teil 14b: beim selben Ort "Prag" statt "Prague"
        return (z[7] == 2, not wie_getippt, -z[6] * gewicht, not genau, z[7])   # dann der Hauptname

    treffer, gesehen = [], set()
    for z in sorted(zeilen, key=reihenfolge):
        if z[0] in gesehen:
            continue
        gesehen.add(z[0])
        treffer.append({"id": z[0], "name": z[1], "original": z[2] if z[2] != z[1] else "",
                        "land": z[3], "lat": z[4], "lon": z[5], "einwohner": z[6]})
        if len(treffer) == 8:
            break
    return jsonify(orte=treffer)


@bp.get("/karte/welt.json")
def welt():
    """Teil 14b: Ländergrenzen für die Kartenansicht. Liegt nicht unter /api/,
    damit der Service Worker die Datei für den Offline-Betrieb speichert."""
    with verbindung() as v:
        if aktuelles_konto(v) is None:
            return fehler("Nicht angemeldet.", 401)
    if not WELT_PFAD.exists():
        return fehler("Die Weltkarte fehlt auf dem Server (Teil 14a, Schritt 4).", 503)
    return send_file(WELT_PFAD, mimetype="application/json")
