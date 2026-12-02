"""Periode: Tage mit Periode eintragen und anzeigen."""
from datetime import date, timedelta

from flask import Blueprint, g, jsonify

from datenbank import verbindung
from konten import (aktuelles_konto, fehler, jetzt, json_daten, nur_besitzerin,
                    nur_json_von_eigener_seite, zeit_text)
from verschluesselung import eintrag_id, entschluesseln, verschluesseln

bp = Blueprint("perioden", __name__, url_prefix="/api/perioden")
bp.before_request(nur_json_von_eigener_seite)

def alle_tage(v):
    zeilen = v.execute(
        "SELECT inhalt FROM eintraege WHERE art = 'periode' AND geloescht = 0"
    ).fetchall()
    return sorted(entschluesseln(z["inhalt"])["datum"] for z in zeilen)


@bp.get("")
def liste():
    with verbindung() as v:
        if aktuelles_konto(v) is None:
            return fehler("Nicht angemeldet.", 401)
        tage = alle_tage(v)
    return jsonify(tage=tage)


@bp.post("/tag")
@nur_besitzerin
def tag_setzen():
    daten = json_daten()
    datum_text = str(daten.get("datum", ""))
    periode = daten.get("periode")
    try:
        datum = date.fromisoformat(datum_text)
    except ValueError:
        return fehler("Ungültiges Datum.", 400)
    if datum.isoformat() != datum_text or datum > date.today() + timedelta(days=1):
        return fehler("Ungültiges Datum.", 400)
    if not isinstance(periode, bool):
        return fehler("Ungültige Angabe.", 400)
    if periode:
        inhalt, geloescht = {"datum": datum_text}, 0
    else:
        inhalt, geloescht = {}, 1
    with verbindung() as v:
        v.execute(
            "INSERT INTO eintraege (id, art, inhalt, geaendert_am, geaendert_von, geloescht)"
            " VALUES (?, 'periode', ?, ?, ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET inhalt = excluded.inhalt,"
            " geaendert_am = excluded.geaendert_am, geaendert_von = excluded.geaendert_von,"
            " geloescht = excluded.geloescht",
            (eintrag_id("periode", datum_text), verschluesseln(inhalt),
             zeit_text(jetzt()), g.konto["id"], geloescht),
        )
        tage = alle_tage(v)
    if periode:
        from meldungen import periodenbeginn_melden   # erst hier, sonst greifen die Dateien im Kreis aufeinander zu
        periodenbeginn_melden(tage, datum_text)
    return jsonify(tage=tage)
