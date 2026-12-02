"""Beziehungs-Meilensteine für den Zeitstrahl (Teil 13a).

Beide sehen alle Meilensteine und dürfen sie anlegen, ändern und löschen.
Gespeichert wird in der Tabelle eintraege (art 'meilenstein'), verschlüsselt,
mit einer zufälligen ID.
"""
import base64
import binascii
import re
import secrets
from datetime import date

from flask import Blueprint, Response, jsonify

from datenbank import verbindung
from konten import aktuelles_konto, fehler, jetzt, json_daten, nur_json_von_eigener_seite, zeit_text
from orte import ort_lesen
from verschluesselung import eintrag_id, entschluesseln, verschluesseln

bp = Blueprint("meilensteine", __name__, url_prefix="/api/meilensteine")
bp.before_request(nur_json_von_eigener_seite)

MAX_TITEL = 100
MAX_BESCHREIBUNG = 2000
MAX_ORT = 200
MAX_BILD = 650_000      # Bytes; das Bild wird schon im Browser verkleinert (nginx lässt höchstens 1 MB durch)


def bild_id(mid):
    return eintrag_id("bild", mid)


def konto_oder_none():
    with verbindung() as v:
        return aktuelles_konto(v)


def alle_lesen(v):
    """Alle Meilensteine, ältester zuerst."""
    konten = {k["id"]: {"name": k["benutzername"], "emoji": k["emoji"]}
              for k in v.execute("SELECT id, benutzername, emoji FROM konten")}
    # Teil 13b: Stand des Bildes (Zeitpunkt der letzten Änderung), damit die App ein neues Bild neu lädt
    bilder = {z["id"]: z["geaendert_am"] for z in v.execute("SELECT id, geaendert_am FROM eintraege WHERE art = 'bild'")}
    liste = []
    for zeile in v.execute("SELECT id, inhalt FROM eintraege WHERE art = 'meilenstein' AND geloescht = 0"):
        m = entschluesseln(zeile["inhalt"])
        liste.append({
            "id": zeile["id"], "datum": m["datum"], "uhrzeit": m["uhrzeit"], "titel": m["titel"],
            "beschreibung": m["beschreibung"], "ort": m["ort"], "erinnern": m["erinnern"],
            "von": konten.get(m["von"]), "angelegt_am": m["angelegt_am"],
            "bild": bilder.get(bild_id(zeile["id"])),
            "karte": m.get("karte"),                      # Teil 14a
            "enddatum": m.get("enddatum", ""), "endzeit": m.get("endzeit", ""),   # Teil 13d
        })
    liste.sort(key=lambda m: (m["datum"], m["uhrzeit"], m["angelegt_am"]))
    return liste


def daten_pruefen(daten):
    """Gibt (sauber, None) oder (None, Fehlertext) zurück."""
    datum = daten.get("datum")
    uhrzeit = daten.get("uhrzeit", "")
    titel = daten.get("titel")
    beschreibung = daten.get("beschreibung", "")
    ort = daten.get("ort", "")
    erinnern = daten.get("erinnern", False)
    try:
        tag = date.fromisoformat(str(datum))
    except ValueError:
        return None, "Bitte ein gültiges Datum angeben."
    if tag.isoformat() != datum or tag.year < 1900:
        return None, "Bitte ein gültiges Datum angeben."
    if not isinstance(uhrzeit, str) or (uhrzeit and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", uhrzeit)):
        return None, "Bitte eine gültige Uhrzeit angeben oder das Feld leer lassen."
    if not isinstance(titel, str) or not titel.strip() or len(titel.strip()) > MAX_TITEL:
        return None, f"Der Titel muss zwischen 1 und {MAX_TITEL} Zeichen haben."
    if not isinstance(beschreibung, str) or len(beschreibung.strip()) > MAX_BESCHREIBUNG:
        return None, f"Die Beschreibung darf höchstens {MAX_BESCHREIBUNG} Zeichen haben."
    if not isinstance(ort, str) or len(ort.strip()) > MAX_ORT:
        return None, f"Der Ort darf höchstens {MAX_ORT} Zeichen haben."
    if not isinstance(erinnern, bool):
        return None, "Ungültige Angabe."
    # Teil 13d: Ende (freiwillig). Die Reihenfolge im Zeitstrahl richtet sich weiter nur nach dem Beginn.
    enddatum = daten.get("enddatum", "")
    endzeit = daten.get("endzeit", "")
    if not isinstance(enddatum, str) or not isinstance(endzeit, str):
        return None, "Ungültige Angabe."
    if enddatum:
        try:
            ende = date.fromisoformat(enddatum)
        except ValueError:
            return None, "Bitte ein gültiges Enddatum angeben."
        if ende.isoformat() != enddatum or ende < tag:
            return None, "Das Enddatum darf nicht vor dem Datum liegen."
    if endzeit and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", endzeit):
        return None, "Bitte eine gültige Uhrzeit für das Ende angeben oder das Feld leer lassen."
    if endzeit and not enddatum:
        return None, "Für eine Uhrzeit am Ende bitte auch das Enddatum angeben."
    if enddatum == datum and uhrzeit and endzeit and endzeit <= uhrzeit:
        return None, "Das Ende muss nach dem Beginn liegen."
    # Teil 14a: Ort auf der Weltkarte, aus der Ortsliste auf dem Server
    karte = daten.get("karte")
    if karte is not None:
        if not isinstance(karte, dict) or not isinstance(karte.get("id"), int) or not isinstance(karte.get("name"), str):
            return None, "Ungültige Angabe."
        karte = ort_lesen(karte["id"], karte["name"])
        if karte is None:
            return None, "Diesen Ort gibt es in der Ortsliste nicht."
    return {"datum": datum, "uhrzeit": uhrzeit, "titel": titel.strip(),
            "beschreibung": beschreibung.strip(), "ort": ort.strip(), "erinnern": erinnern, "karte": karte,
            "enddatum": enddatum, "endzeit": endzeit}, None


def speichern(v, mid, inhalt, konto_id):
    v.execute(
        "INSERT INTO eintraege (id, art, inhalt, geaendert_am, geaendert_von, geloescht)"
        " VALUES (?, 'meilenstein', ?, ?, ?, 0)"
        " ON CONFLICT(id) DO UPDATE SET inhalt = excluded.inhalt,"
        " geaendert_am = excluded.geaendert_am, geaendert_von = excluded.geaendert_von",
        (mid, verschluesseln(inhalt), zeit_text(jetzt()), konto_id),
    )


@bp.get("")
def liste():
    with verbindung() as v:
        if aktuelles_konto(v) is None:
            return fehler("Nicht angemeldet.", 401)
        return jsonify(meilensteine=alle_lesen(v))


@bp.post("")
def anlegen():
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    sauber, text = daten_pruefen(json_daten())
    if text:
        return fehler(text, 400)
    sauber.update(von=konto["id"], angelegt_am=zeit_text(jetzt()))
    mid = secrets.token_hex(16)
    with verbindung() as v:
        speichern(v, mid, sauber, konto["id"])
        return jsonify(meilensteine=alle_lesen(v), id=mid)   # id: damit die App danach das Bild hochladen kann


@bp.post("/<mid>")
def aendern(mid):
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    sauber, text = daten_pruefen(json_daten())
    if text:
        return fehler(text, 400)
    with verbindung() as v:
        zeile = v.execute("SELECT inhalt FROM eintraege WHERE id = ? AND art = 'meilenstein' AND geloescht = 0",
                          (mid,)).fetchone()
        if zeile is None:
            return fehler("Diesen Meilenstein gibt es nicht mehr.", 404)
        alt = entschluesseln(zeile["inhalt"])
        sauber.update(von=alt["von"], angelegt_am=alt["angelegt_am"])   # wer ihn angelegt hat, bleibt
        speichern(v, mid, sauber, konto["id"])
        return jsonify(meilensteine=alle_lesen(v))


@bp.post("/<mid>/loeschen")
def loeschen(mid):
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    with verbindung() as v:
        # Ganz löschen, nicht nur ausblenden: Es soll nichts davon übrig bleiben
        v.execute("DELETE FROM eintraege WHERE id = ? AND art = 'meilenstein'", (mid,))
        v.execute("DELETE FROM eintraege WHERE id = ? AND art = 'bild'", (bild_id(mid),))   # Teil 13b
        return jsonify(meilensteine=alle_lesen(v))
# ---------- Teil 13b: Bild je Meilenstein ----------

@bp.get("/<mid>/bild")
def bild_zeigen(mid):
    with verbindung() as v:
        if aktuelles_konto(v) is None:
            return fehler("Nicht angemeldet.", 401)
        zeile = v.execute("SELECT inhalt FROM eintraege WHERE id = ? AND art = 'bild'", (bild_id(mid),)).fetchone()
    if zeile is None:
        return fehler("Kein Bild.", 404)
    return Response(base64.b64decode(entschluesseln(zeile["inhalt"])["bild"]), mimetype="image/jpeg")


@bp.post("/<mid>/bild")
def bild_speichern(mid):
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    text = json_daten().get("bild")
    try:
        roh = base64.b64decode(text, validate=True) if isinstance(text, str) else b""
    except (binascii.Error, ValueError):
        roh = b""
    if not roh.startswith(b"\xff\xd8\xff"):          # nur JPEG, so wie es die App erzeugt
        return fehler("Ungültiges Bild.", 400)
    if len(roh) > MAX_BILD:
        return fehler("Das Bild ist zu groß.", 400)
    with verbindung() as v:
        if v.execute("SELECT 1 FROM eintraege WHERE id = ? AND art = 'meilenstein'", (mid,)).fetchone() is None:
            return fehler("Diesen Meilenstein gibt es nicht mehr.", 404)
        v.execute(
            "INSERT INTO eintraege (id, art, inhalt, geaendert_am, geaendert_von, geloescht)"
            " VALUES (?, 'bild', ?, ?, ?, 0)"
            " ON CONFLICT(id) DO UPDATE SET inhalt = excluded.inhalt,"
            " geaendert_am = excluded.geaendert_am, geaendert_von = excluded.geaendert_von",
            (bild_id(mid), verschluesseln({"bild": text}), zeit_text(jetzt()), konto["id"]),
        )
        return jsonify(meilensteine=alle_lesen(v))


@bp.post("/<mid>/bild/loeschen")
def bild_loeschen(mid):
    konto = konto_oder_none()
    if konto is None:
        return fehler("Nicht angemeldet.", 401)
    with verbindung() as v:
        v.execute("DELETE FROM eintraege WHERE id = ? AND art = 'bild'", (bild_id(mid),))
        return jsonify(meilensteine=alle_lesen(v))
# ---------- Teil 13c: Erinnerung am Jahrestag ----------

def jahrestag_in(datum_text, jahr):
    """Der Jahrestag im angegebenen Jahr. Der 29. Februar fällt in anderen Jahren auf den 28. Februar."""
    tag = date.fromisoformat(datum_text)
    try:
        return tag.replace(year=jahr)
    except ValueError:
        return date(jahr, 2, 28)


def jahrestage_senden():
    """Für den Timer um 8 Uhr: Erinnerung an beide, höchstens einmal am Tag je Meilenstein."""
    from meldungen import heute, schon_gesendet
    from push import an_konto_senden
    tag = heute()
    with verbindung() as v:
        konten = [k["id"] for k in v.execute("SELECT id FROM konten")]
        auftraege = []
        for m in alle_lesen(v):
            jahre = tag.year - int(m["datum"][:4])
            if not m["erinnern"] or jahre < 1 or jahrestag_in(m["datum"], tag.year) != tag:
                continue
            for konto_id in konten:
                if not schon_gesendet(v, "jahrestag|" + m["id"], konto_id, tag):
                    auftraege.append((konto_id, m, jahre))
    for konto_id, m, jahre in auftraege:
        text = f"Heute vor {jahre} {'Jahr' if jahre == 1 else 'Jahren'}: {m['titel']} 💜"
        gesendet, fehlerliste = an_konto_senden(konto_id, "Jahrestag", text)
        print(f"Jahrestag: an {gesendet} Gerät(e) gesendet", *fehlerliste)
